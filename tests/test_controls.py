"""tests/test_controls.py — icfr-control-tester 5개 통제 규칙 단위 테스트 (표준 unittest)."""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "run_control_tests.py"
SAMPLE = REPO_ROOT / "data" / "sample_journal.csv"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_control_tests", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


rc = _load_module()


def _row(**kw):
    base = {
        "entry_id": "JE-T-0001", "posting_date": "2026-11-05", "period": "2026-11",
        "je_type": "AP", "account_code": "6400", "account_name": "지급수수료",
        "cost_center": "CC-100", "vendor_id": "V-1", "vendor_name": "테스트상사",
        "description": "테스트", "amount_krw": 500000,
        "prepared_by": "E1", "approved_by": "E2", "posted_by": "E3",
        "approval_level": 1, "evidence_attached": "Y",
    }
    base.update(kw)
    d = date.fromisoformat(base["posting_date"])
    base["_date"] = d
    base["_weekday"] = (d.weekday() + 1) % 7
    return base


class TestLoadJournal(unittest.TestCase):
    def test_loads_sample_40(self):
        rows = rc.load_journal(SAMPLE)
        self.assertEqual(len(rows), 40)
        self.assertEqual(rows[0]["entry_id"], "JE-2026-0001")
        self.assertEqual(rows[0]["amount_krw"], 5674000)
        self.assertEqual(rows[0]["approval_level"], 2)
        # 2026-11-05 is Thursday → JS weekday 4
        self.assertEqual(rows[0]["_weekday"], 4)
        # 2026-12-25 (성탄절, Friday) → JS weekday 5
        holiday = [r for r in rows if r["posting_date"] == "2026-12-25"][0]
        self.assertEqual(holiday["_weekday"], 5)

    def test_missing_column_raises(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=[c for c in rc.REQUIRED_COLUMNS if c != "vendor_id"])
                w.writeheader()
            with self.assertRaises(rc.TestError) as ctx:
                rc.load_journal(p)
            self.assertIn("vendor_id", str(ctx.exception))

    def test_bad_amount_raises(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=rc.REQUIRED_COLUMNS)
                w.writeheader()
                r = {k: v for k, v in _row().items() if not k.startswith("_")}
                r["amount_krw"] = "abc"
                w.writerow(r)
            with self.assertRaises(rc.TestError) as ctx:
                rc.load_journal(p)
            self.assertIn("amount_krw", str(ctx.exception))

    def test_bad_date_raises(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=rc.REQUIRED_COLUMNS)
                w.writeheader()
                r = {k: v for k, v in _row().items() if not k.startswith("_")}
                r["posting_date"] = "2026-13-40"
                w.writerow(r)
            with self.assertRaises(rc.TestError):
                rc.load_journal(p)

    def test_missing_file_raises(self):
        with self.assertRaises(rc.TestError):
            rc.load_journal(Path("/no/such/journal.csv"))


class TestRuleDetection(unittest.TestCase):
    """통제 5개 각각이 심어 둔 예외를 잡아내는지 검증."""

    def test_ct01_sod_detects_all_three_pairs(self):
        rows = [
            _row(entry_id="A", prepared_by="E1", approved_by="E1", posted_by="E3"),
            _row(entry_id="B", prepared_by="E1", approved_by="E2", posted_by="E2"),
            _row(entry_id="C", prepared_by="E1", approved_by="E2", posted_by="E1"),
            _row(entry_id="D", prepared_by="E1", approved_by="E2", posted_by="E3"),
        ]
        excs = rc.test_sod(rows)
        self.assertEqual([e["entry_id"] for e in excs], ["A", "B", "C"])
        self.assertIn("작성자=승인자(E1)", excs[0]["detail"])
        self.assertIn("승인자=전기자(E2)", excs[1]["detail"])
        self.assertIn("작성자=전기자(E1)", excs[2]["detail"])

    def test_ct02_weekend_and_holiday(self):
        rows = [
            _row(entry_id="SAT", posting_date="2026-11-14"),   # 토
            _row(entry_id="SUN", posting_date="2026-11-15"),   # 일
            _row(entry_id="HOL", posting_date="2026-12-25"),   # 성탄절(금)
            _row(entry_id="OK", posting_date="2026-11-05"),    # 목
        ]
        excs = rc.test_weekend_holiday(rows)
        by_id = {e["entry_id"]: e for e in excs}
        self.assertEqual(sorted(by_id), ["HOL", "SAT", "SUN"])
        self.assertIn("토요일", by_id["SAT"]["detail"])
        self.assertIn("일요일", by_id["SUN"]["detail"])
        self.assertIn("성탄절", by_id["HOL"]["detail"])

    def test_ct03_duplicates_flags_all_members(self):
        rows = [
            _row(entry_id="D2", vendor_id="V-9", amount_krw=1000, posting_date="2026-11-10"),
            _row(entry_id="D1", vendor_id="V-9", amount_krw=1000, posting_date="2026-11-10"),
            _row(entry_id="D3", vendor_id="V-9", amount_krw=1001, posting_date="2026-11-10"),
            _row(entry_id="D4", vendor_id="V-9", amount_krw=1000, posting_date="2026-11-11"),
        ]
        excs = rc.test_duplicates(rows)
        self.assertEqual([e["entry_id"] for e in excs], ["D1", "D2"])
        self.assertIn("동일 조합 2건", excs[0]["detail"])
        self.assertIn("D1, D2", excs[0]["detail"])

    def test_ct04_approval_level_shortage(self):
        rows = [_row(entry_id="L1", amount_krw=5_000_000, approval_level=1),
                _row(entry_id="L2", amount_krw=20_000_000, approval_level=2),
                _row(entry_id="L3", amount_krw=20_000_000, approval_level=3)]
        excs = rc.test_approval_limit(rows)
        self.assertEqual([e["entry_id"] for e in excs], ["L1", "L2"])
        self.assertIn("LEVEL 2 이상 필요", excs[0]["detail"])
        self.assertIn("LEVEL 3 이상 필요", excs[1]["detail"])

    def test_ct04_near_threshold_split_suspicion(self):
        # 5,000,000 × 0.9 = 4,500,000 ~ 4,999,999 구간
        rows = [_row(entry_id="NEAR", amount_krw=4_600_000, approval_level=1),
                _row(entry_id="LOW", amount_krw=4_499_999, approval_level=1)]
        excs = rc.test_approval_limit(rows)
        self.assertEqual([e["entry_id"] for e in excs], ["NEAR"])
        self.assertIn("한도 직전 구간", excs[0]["detail"])
        self.assertIn("92.0%", excs[0]["detail"])

    def test_ct05_missing_evidence_threshold(self):
        rows = [_row(entry_id="N_BIG", amount_krw=100_000, evidence_attached="N"),
                _row(entry_id="N_SMALL", amount_krw=99_999, evidence_attached="N"),
                _row(entry_id="Y_BIG", amount_krw=200_000, evidence_attached="Y"),
                _row(entry_id="n_lower", amount_krw=150_000, evidence_attached="n")]
        excs = rc.test_missing_evidence(rows)
        self.assertEqual([e["entry_id"] for e in excs], ["N_BIG", "n_lower"])

    def test_sample_seeded_exception_counts(self):
        rows = rc.load_journal(SAMPLE)
        data = rc.run_all_tests(rows)
        counts = {rid: len(excs) for rid, excs in data["results"].items()}
        self.assertEqual(counts, {"CT-01": 3, "CT-02": 3, "CT-03": 2, "CT-04": 4, "CT-05": 2})
        self.assertEqual(data["exception_count"], 14)
        self.assertEqual(data["flagged_entries"], 14)
        self.assertAlmostEqual(data["exception_rate"], 35.0)
        self.assertEqual(data["severity_counts"], {"high": 9, "medium": 2, "low": 3})

    def test_severity_counts_sum_to_exception_count(self):
        rows = rc.load_journal(SAMPLE)
        data = rc.run_all_tests(rows)
        self.assertEqual(sum(data["severity_counts"].values()), data["exception_count"])
        for rule in rc.RULES:
            self.assertIn(rule["severity"], rc.SEVERITY_ORDER)


class TestRenderHtml(unittest.TestCase):
    def setUp(self):
        self.rows = rc.load_journal(SAMPLE)
        self.data = rc.run_all_tests(self.rows)
        self.doc = rc.render_html(self.data, self.rows)

    def test_contains_static_and_v03_parts(self):
        for needle in ("<svg", "심각도", 'stroke-dasharray', 'id="ruleChips"', 'data-rule="CT-01"',
                       'data-rule="CT-05"', 'data-rule="all"', 'id="csvInput"', 'type="file"',
                       'id="dropZone"', 'id="resetBtn"', 'id="severityDonut"', 'id="excBlocks"',
                       'id="matrixBody"', 'id="cards"', 'id="initialJournal"',
                       "testSod", "testWeekendHoliday", "testDuplicates",
                       "testApprovalLimit", "testMissingEvidence"):
            self.assertIn(needle, self.doc)

    def test_embedded_journal_roundtrip(self):
        m = re.search(r'<script id="initialJournal" type="application/json">(.*?)</script>', self.doc, re.S)
        self.assertIsNotNone(m)
        payload = json.loads(m.group(1).replace("<\\/", "</"))
        self.assertEqual(len(payload), 40)
        self.assertNotIn("_date", payload[0])
        self.assertEqual(payload[0]["_weekday"], 4)
        self.assertEqual(payload[0]["amount_krw"], 5674000)

    def test_donut_geometry(self):
        counts = self.data["severity_counts"]
        svg = rc.svg_donut(counts)
        self.assertTrue(svg.startswith("<svg"))
        self.assertEqual(svg.count("<circle"), 1 + sum(1 for v in counts.values() if v))
        self.assertIn(">14<", svg)

    def test_rule_chips_counts(self):
        for rid in ("CT-01", "CT-02", "CT-03", "CT-04", "CT-05"):
            self.assertIn(f'data-rule="{rid}"', self.doc)

    def test_escapes_user_text(self):
        rows = [_row(entry_id="<img src=x>", amount_krw=200000, evidence_attached="N")]
        data = rc.run_all_tests(rows)
        self.assertEqual(data["exception_count"], 1)
        doc = rc.render_html(data, rows)
        visible = re.sub(r"<script[^>]*>.*?</script>", "", doc, flags=re.S | re.I)
        self.assertNotIn("<img src=x>", visible)
        self.assertIn("&lt;img src=x&gt;", visible)

    def test_embedded_json_escapes_script_close(self):
        rows = [_row(entry_id="</script><img src=x>", amount_krw=200000, evidence_attached="N")]
        data = rc.run_all_tests(rows)
        doc = rc.render_html(data, rows)
        self.assertNotIn("</script><img", doc)
        self.assertIn("<\\/script>", doc)

    def test_v04_print_pdf_and_related_demos(self):
        for needle in ('id="printBtn"', "window.print()", "@media print",
                       "related-demos", "Related Open-Source Demos"):
            self.assertIn(needle, self.doc)
        self.assertIn('href="https://leeyoungjin-git.github.io/icfr-control-tester/" aria-current="page"',
                      self.doc)
        for slug in ("g2b-b2b-kpi-template", "cognitive-ledger", "personal-stress-engine",
                     "saksin-motion-diff", "yoga-pose-check-poc"):
            self.assertIn(f"https://leeyoungjin-git.github.io/{slug}/", self.doc)


class TestV05CsvTemplateAndExceptionExport(unittest.TestCase):
    def setUp(self):
        self.rows = rc.load_journal(SAMPLE)
        self.data = rc.run_all_tests(self.rows)
        self.doc = rc.render_html(self.data, self.rows)

    def test_buttons_and_client_js_present(self):
        for needle in ('id="templateBtn"', "샘플 전표 CSV 다운로드", 'id="exportExcBtn"',
                       "예외 건 CSV 내보내기", "buildTemplateCsv", "buildExceptionsCsv",
                       "sample_journal_template.csv", "icfr_exceptions_", "URL.createObjectURL",
                       "text/csv;charset=utf-8"):
            self.assertIn(needle, self.doc)
        self.assertIn("v0.5", self.doc)

    def test_template_csv_roundtrips_through_loader(self):
        text = rc.build_template_csv(self.rows, limit=8)
        self.assertEqual(text.splitlines()[0], ",".join(rc.REQUIRED_COLUMNS))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sample_journal_template.csv"
            p.write_text("\ufeff" + text, encoding="utf-8")
            loaded = rc.load_journal(p)
        self.assertEqual(len(loaded), 8)
        self.assertEqual(loaded[0]["entry_id"], "JE-2026-0001")
        self.assertEqual(loaded[0]["amount_krw"], 5674000)
        data = rc.run_all_tests(loaded)
        self.assertEqual(data["total_entries"], 8)

    def test_exceptions_csv_contains_only_exceptions(self):
        text = rc.exceptions_to_csv(self.data)
        parsed = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(parsed), self.data["exception_count"])
        self.assertEqual(list(parsed[0].keys()), rc.EXCEPTION_CSV_COLUMNS)
        self.assertTrue(all(r["rule_id"].startswith("CT-0") for r in parsed))
        self.assertTrue(all(r["severity_label"] in ("높음", "중간", "낮음") for r in parsed))

    def test_exceptions_csv_filtered_by_rule(self):
        for rule_id in ("CT-01", "CT-05"):
            text = rc.exceptions_to_csv(self.data, rule_id=rule_id)
            parsed = list(csv.DictReader(io.StringIO(text)))
            self.assertEqual(len(parsed), len(self.data["results"][rule_id]))
            self.assertTrue(all(r["rule_id"] == rule_id for r in parsed))

    def test_exceptions_csv_escapes_commas_and_quotes(self):
        rows = [_row(entry_id="JE-X", description='용역, "특수" 건', amount_krw=200000, evidence_attached="N")]
        data = rc.run_all_tests(rows)
        parsed = list(csv.DictReader(io.StringIO(rc.exceptions_to_csv(data))))
        self.assertEqual(parsed[0]["description"], '용역, "특수" 건')


class TestV06SeverityChipsAndSummaryCopy(unittest.TestCase):
    def setUp(self):
        self.rows = rc.load_journal(SAMPLE)
        self.data = rc.run_all_tests(self.rows)
        self.doc = rc.render_html(self.data, self.rows)

    def test_severity_chips_and_summary_copy_present(self):
        for needle in ('id="severityChips"', 'data-severity="all"', "severityChips",
                       "state.severity", "aria-pressed", 'id="copySummaryBtn"',
                       "테스트 리포트 요약 복사", "buildReportSummary", "navigator.clipboard.writeText",
                       "copyTextFallback", 'id="copyMsg"', 'id="csvError"', "renderCsvError",
                       "clearCsvError", "받은 헤더", "쉼표 없는 숫자",
                       "YYYY-MM-DD 형식의 실제 달력 날짜", "기존 데이터는 그대로 유지합니다", "v0.6"):
            self.assertIn(needle, self.doc)

    def test_exceptions_csv_filtered_by_severity(self):
        for sev, expected in (("high", 9), ("medium", 2), ("low", 3)):
            parsed = list(csv.DictReader(io.StringIO(rc.exceptions_to_csv(self.data, severity=sev))))
            self.assertEqual(len(parsed), expected)
            self.assertTrue(all(r["severity"] == sev for r in parsed))

    def test_report_summary_all_and_filtered(self):
        text = rc.build_report_summary(self.data)
        self.assertIn("[ICFR 내부통제 전표 테스트 요약]", text)
        self.assertIn("전표: 40건", text)
        self.assertIn("예외 전표(고유) 14건", text)
        self.assertIn("예외율 35.0%", text)
        self.assertIn("심각도: 높음 9건 · 중간 2건 · 낮음 3건", text)
        self.assertIn("CT-01", text)
        self.assertIn("필터: 전체 (표시 예외 14건)", text)
        high = rc.build_report_summary(self.data, severity="high")
        self.assertIn("심각도 높음", high)
        self.assertIn("표시 예외 9건", high)
        self.assertNotIn("CT-02", high)
        self.assertNotIn("CT-05", high)
        rule_only = rc.build_report_summary(self.data, rule_id="CT-05")
        self.assertIn("통제 CT-05", rule_only)
        self.assertIn("표시 예외 2건", rule_only)

    def test_loader_errors_include_header_and_hints(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.csv"
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=[c for c in rc.REQUIRED_COLUMNS if c != "vendor_id"])
                w.writeheader()
            with self.assertRaises(rc.TestError) as ctx:
                rc.load_journal(p)
            self.assertIn("받은 헤더", str(ctx.exception))
            self.assertIn("필요 컬럼(16개)", str(ctx.exception))


class TestV07RuleRatesClearFiltersEmptyState(unittest.TestCase):
    def setUp(self):
        self.rows = rc.load_journal(SAMPLE)
        self.data = rc.run_all_tests(self.rows)
        self.doc = rc.render_html(self.data, self.rows)

    def test_rule_exception_rates(self):
        rates = rc.rule_exception_rates(self.data)
        self.assertEqual([r["rule_id"] for r in rates], ["CT-01", "CT-02", "CT-03", "CT-04", "CT-05"])
        by_id = {r["rule_id"]: r for r in rates}
        self.assertEqual(by_id["CT-01"]["exceptions"], 3)
        self.assertAlmostEqual(by_id["CT-01"]["rate"], 7.5)
        self.assertEqual(by_id["CT-04"]["exceptions"], 4)
        self.assertAlmostEqual(by_id["CT-04"]["rate"], 10.0)
        self.assertEqual(by_id["CT-04"]["affected"], 4)
        self.assertEqual(sum(r["exceptions"] for r in rates), self.data["exception_count"])
        for r in rates:
            self.assertAlmostEqual(r["rate"], r["exceptions"] / self.data["total_entries"] * 100)

    def test_rate_bar_svg_scales_and_colors(self):
        low = rc.rate_bar_svg(7.5)
        self.assertIn('aria-label="예외율 7.5% 막대"', low)
        self.assertIn('fill="#2f5df5"', low)
        self.assertIn('width="11.', low)
        self.assertIn('fill="#f79009"', rc.rate_bar_svg(10.0))
        self.assertIn('fill="#b42318"', rc.rate_bar_svg(25.0))
        self.assertIn('width="0.0"', rc.rate_bar_svg(0.0))
        self.assertIn('width="150.0"', rc.rate_bar_svg(150.0))

    def test_v07_markers_rate_table_and_empty_state(self):
        for needle in ("v0.7", 'id="ruleRateBody"', "통제 항목별 예외율", "rateBarSvg", "ruleRates",
                       "rate-cell", "rate-num", "예외 전표(고유)", 'id="filterSummary"',
                       'id="clearFiltersBtn"', "필터 초기화 (통제·심각도)", "clearFilters",
                       "data-clear-filters", "excEmpty", "data-empty",
                       "표시할 예외가 없습니다 — 필터 결과 0건", "통제·심각도 필터 초기화",
                       "filterDescription", "visibleExceptionCount", "clearBtn.disabled"):
            self.assertIn(needle, self.doc)
        # SSR 예외율 표에 CT-04 10.0% 행이 미니 막대와 함께 렌더된다
        self.assertIn("data-rate-rule='CT-04'", self.doc)
        self.assertIn("<span class='rate-num'>10.0%</span>", self.doc)

    def test_drop_overlay_and_reset_label(self):
        for needle in ('id="dropOverlay"', "drop-overlay-box", "hasFiles", "readDroppedFile",
                       'window.addEventListener("dragenter"', 'window.addEventListener("drop"',
                       'data-dropzone="csv"', "drop-hint", "샘플 데이터로 초기화",
                       "CSV 파일만 불러올 수 있습니다"):
            self.assertIn(needle, self.doc)
        self.assertNotIn("샘플로 되돌리기", self.doc)

    def test_empty_state_when_no_exceptions(self):
        clean = [_row(entry_id="JE-CLEAN1", posting_date="2026-11-05", amount_krw=50000,
                      approval_level=1, evidence_attached="Y")]
        data = rc.run_all_tests(clean)
        self.assertEqual(data["exception_count"], 0)
        doc = rc.render_html(data, clean)
        self.assertIn("data-empty='true'", doc)
        self.assertIn("필터 결과 0건", doc)
        self.assertIn("data-clear-filters='1'", doc)


class TestCLI(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "report.html"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = rc.main(["--input", str(SAMPLE), "--output", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue(out.is_file())
            self.assertIn("심각도 분포", buf.getvalue())
            self.assertIn("CT-05", buf.getvalue())

    def test_no_html(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "should_not_exist.html"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = rc.main(["--input", str(SAMPLE), "--output", str(out), "--no-html"])
            self.assertEqual(code, 0)
            self.assertFalse(out.exists())

    def test_missing_input_returns_2(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            code = rc.main(["--input", "/no/such.csv", "--no-html"])
        self.assertEqual(code, 2)
        self.assertIn("오류", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
