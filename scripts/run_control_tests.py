#!/usr/bin/env python3
"""ICFR·내부통제 전표 이상치 자동 점검 데모 (표준 라이브러리만 사용) — v0.7.

`data/sample_journal.csv` (합성 샘플)에 5개 통제 테스트를 수행하고,
터미널 요약과 함께 `docs/index.html` 예외 리포트를 생성한다.

통제 테스트
  CT-01 직무분리(SoD) 위반       — 작성자·승인자·전기자 중복            (심각도 높음)
  CT-02 주말·공휴일 전기          — 비영업일에 전기된 전표               (심각도 낮음)
  CT-03 중복 전표(중복 매입)      — 거래처·금액·전기일 동일 조합         (심각도 높음)
  CT-04 승인 한도 우회            — 승인 단계 부족 / 임계값 직전 금액     (심각도 높음)
  CT-05 증빙 미첨부               — 10만 원 이상 전표의 증빙 N           (심각도 중간)

v0.3 추가 (HTML 리포트)
  · 통제 필터 칩(ALL / CT-01~CT-05) — 선택한 통제의 예외 상세만 표시
  · 심각도(높음/중간/낮음) 인라인 SVG 도넛 + 범례
  · 브라우저 내 전표 CSV 업로드 — 5개 통제 규칙을 JavaScript로 그 자리에서 실행

v0.4 추가
  · 인쇄 / PDF 저장 버튼 + @media print 스타일 — 툴바·관련 데모 바를 숨긴 깔끔한 감사용 PDF
  · Related Open-Source Demos 바닥글 — 6개 공개 데모 상호 링크
  · 모발일(≤480px) 레이아웃 보정

v0.5 추가
  · 샘플 전표 CSV 다운로드 버튼 — 헤더와 합성 샘플 전표 8건을 브라우저에서
    바로 CSV로 만들어 내려받고, 그대로 다시 업로드해 검증할 수 있다
  · 예외 건 CSV 내보내기 버튼 — 현재 필터(전체/CT-0x)의 예외 건만 UTF-8 BOM CSV로
    내려받아 감사 워킹페이퍼·Excel에서 바로 검토할 수 있다

v0.6 추가
  · 심각도(높음/중간/낮음) 요약 카운트 칩 — 클릭하면 해당 심각도만 필터(다시 클릭 시 전체)
  · 테스트 리포트 요약 복사 버튼 — 현재 필터 기준 요약을 클립보드로 복사
  · 전표 CSV 업로드 오류 안내 강화 — 행·컴럼·받은 헤더·고치는 예시를 오류 상자에 표시

v0.7 추가
  · 통제 항목별 예외율 요약 테이블 — 통제별 예외 건수·예외 건 고유 전표 수·예외율(%)을
    미니 막대(SVG)와 함께 한 표로 보여 준다
  · 심각도·통제 필터 한 번에 초기화 버튼(필터 초기화)과 현재 필터 요약 줄
  · 필터 결과가 0건일 때 빈 상태 안내 상자(현재 필터 설명 + 필터 초기화 버튼)
  · 페이지 어디에나 전표 CSV를 끌어다 놓을 수 있는 전체 화면 드롭 오버레이 + 드롭 안내

사용 예:
    python3 scripts/run_control_tests.py
    python3 scripts/run_control_tests.py --input data/sample_journal.csv --output docs/index.html
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "data" / "sample_journal.csv"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "index.html"

REQUIRED_COLUMNS = [
    "entry_id", "posting_date", "period", "je_type",
    "account_code", "account_name", "cost_center",
    "vendor_id", "vendor_name", "description",
    "amount_krw", "prepared_by", "approved_by", "posted_by",
    "approval_level", "evidence_attached",
]

DEMO_BASE = "https://leeyoungjin-git.github.io/"
SISTER_DEMOS = [
    ("g2b-b2b-kpi-template", "G2B·B2B KPI Dashboard", "주간 KPI·실적 대시보드 템플릿"),
    ("icfr-control-tester", "ICFR Control Tester", "전표 이상치·SoD 내부통제 테스트"),
    ("cognitive-ledger", "Cognitive Ledger", "의사결정 감사로그·인지편향 분석"),
    ("personal-stress-engine", "Personal Stress Engine", "금리·환율·물가 → 현금흐름 스트레스 테스트"),
    ("saksin-motion-diff", "Sākṣin Motion Diff", "프라이버시 우선 모션 델타 라이브러리"),
    ("yoga-pose-check-poc", "Yoga Pose Check PoC", "온디바이스 요가 자세 각도 PoC"),
]


def related_demos_nav(current: str) -> str:
    """모든 공개 데모가 공유하는 'Related Open-Source Demos' 바닥글."""
    items = []
    for slug, name, desc in SISTER_DEMOS:
        cur = ' aria-current="page"' if slug == current else ""
        items.append(
            f'<li><a href="{DEMO_BASE}{slug}/"{cur} title="{html.escape(desc)}">{html.escape(name)}</a></li>'
        )
    return (
        '<nav class="related-demos" aria-label="Related Open-Source Demos">\n'
        '    <p class="rd-title">Related Open-Source Demos</p>\n'
        '    <p class="rd-sub">같은 시리즈의 다른 오픈소스 데모 6종 — 모두 표준 라이브러리만 쓰는 무의존(zero-dependency) 데모입니다.</p>\n'
        '    <ul class="rd-list">' + "".join(items) + '</ul>\n'
        '  </nav>'
    )

# 승인 한도 정책 (샘플 데모용 설정 — 실제 회사 정책으로 교체)
#   LEVEL 1: 500만 원 미만 / LEVEL 2: 5,000만 미만(=500만~2,000만 미만) / LEVEL 3: 2,000만 원 이상
APPROVAL_THRESHOLDS = [
    (5_000_000, 2, "LEVEL 1→2"),
    (20_000_000, 3, "LEVEL 2→3"),
]
NEAR_THRESHOLD_RATIO = 0.90      # 임계값의 90% 이상 ~ 미만 구간을 "분할 의심"으로 본다
EVIDENCE_MIN_AMOUNT = 100_000    # 10만 원 이상 전표는 증빙 필수

# 한국 공휴일 (데모 기간 중심, 근사 목록) — 실무에서는 공휴일 API/달력으로 교체
KR_PUBLIC_HOLIDAYS = {
    "2026-10-03": "개천절",
    "2026-10-05": "대체공휴일(개천절)",
    "2026-10-09": "한글날",
    "2026-12-25": "성탄절",
}

SEVERITY_ORDER = ["high", "medium", "low"]
SEVERITY_LABEL = {"high": "높음", "medium": "중간", "low": "낮음"}
SEVERITY_COLOR = {"high": "#b42318", "medium": "#f79009", "low": "#2f5df5"}

# v0.5 — 예외 건 CSV 내보내기 열 순서 (브라우저 JS 와 동일)
EXCEPTION_CSV_COLUMNS = [
    "rule_id", "rule_name", "severity", "severity_label", "entry_id", "posting_date",
    "account", "cost_center", "vendor", "description", "amount_krw",
    "prepared_by", "approved_by", "posted_by", "detail",
]

RULES = [
    {
        "id": "CT-01",
        "name": "직무분리(SoD) 위반",
        "description": "전표 작성자·승인자·전기자 중 둘 이상이 같은 사람인지 검사",
        "logic": "prepared_by = approved_by 또는 approved_by = posted_by 또는 prepared_by = posted_by",
        "severity": "high",
    },
    {
        "id": "CT-02",
        "name": "주말·공휴일 전기",
        "description": "토·일요일 또는 공휴일에 전기된 전표 검사",
        "logic": "posting_date.weekday() ∈ {토, 일} 또는 공휴일 목록",
        "severity": "low",
    },
    {
        "id": "CT-03",
        "name": "중복 전표(중복 매입)",
        "description": "거래처·금액·전기일이 모두 같은 전표가 2건 이상인지 검사",
        "logic": "(vendor_id, amount_krw, posting_date) 그룹 크기 ≥ 2",
        "severity": "high",
    },
    {
        "id": "CT-04",
        "name": "승인 한도 우회",
        "description": "금액 대비 승인 단계가 부족하거나, 승인 임계값의 90% 이상~미만 구간에 걸린 전표 검사",
        "logic": "required_level > approval_level 또는 threshold × 0.9 ≤ amount < threshold",
        "severity": "high",
    },
    {
        "id": "CT-05",
        "name": "증빙 미첨부",
        "description": "10만 원 이상 전표 중 증빙 첨부가 N인 전표 검사",
        "logic": "evidence_attached = 'N' and amount_krw ≥ 100,000",
        "severity": "medium",
    },
]
RULE_BY_ID = {r["id"]: r for r in RULES}


class TestError(Exception):
    """사용자에게 그대로 보여 줄 입력 오류."""


# ---------------------------------------------------------------------------
# 데이터 로딩
# ---------------------------------------------------------------------------

def load_journal(path: Path) -> list[dict]:
    if not path.is_file():
        raise TestError(f"전표 CSV를 찾을 수 없습니다: {path}")
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames or []
            missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
            if missing:
                raise TestError(
                    f"CSV에 필요한 컬럼이 없습니다: {', '.join(missing)}\n"
                    f"받은 헤더: {', '.join(fieldnames) or '(없음)'}\n"
                    f"필요 컬럼({len(REQUIRED_COLUMNS)}개): {', '.join(REQUIRED_COLUMNS)}"
                )
            rows: list[dict] = []
            for line_no, raw in enumerate(reader, start=2):
                if not raw or not (raw.get("entry_id") or "").strip():
                    continue
                row = {k: (raw.get(k) or "").strip() for k in REQUIRED_COLUMNS}
                try:
                    row["amount_krw"] = int(float(row["amount_krw"].replace(",", "")))
                except ValueError as exc:
                    raise TestError(
                        f"{path.name} {line_no}행: amount_krw 가 숫자가 아닙니다: {raw.get('amount_krw')!r} "
                        "— 쉼표 없는 숫자(예: 500000)로 적어 주세요."
                    ) from exc
                try:
                    row["approval_level"] = int(row["approval_level"])
                except ValueError as exc:
                    raise TestError(
                        f"{path.name} {line_no}행: approval_level 이 정수가 아닙니다: {raw.get('approval_level')!r} "
                        "— 1·2·3 같은 정수로 적어 주세요."
                    ) from exc
                try:
                    row["_date"] = date.fromisoformat(row["posting_date"])
                except ValueError as exc:
                    raise TestError(
                        f"{path.name} {line_no}행: posting_date 형식(YYYY-MM-DD) 오류: {row['posting_date']!r} "
                        "— 예: 2026-11-05"
                    ) from exc
                # JS getUTCDay 기준(일=0, 토=6)으로도 보관 — 브라우저 재실행 로직과 동일하게 맞춘다
                row["_weekday"] = (row["_date"].weekday() + 1) % 7
                rows.append(row)
    except OSError as exc:
        raise TestError(f"CSV를 읽을 수 없습니다: {path} ({exc})") from exc

    if not rows:
        raise TestError(f"CSV에 전표 데이터가 없습니다: {path}")
    return rows


# ---------------------------------------------------------------------------
# 통제 테스트
# ---------------------------------------------------------------------------

def build_template_csv(rows: list[dict], limit: int = 8) -> str:
    """샘플 전표 CSV 템플릿 텍스트(헤더 + 합성 샘플 행) — 브라우저 JS 템플릿과 같은 규칙."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=REQUIRED_COLUMNS, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    for row in rows[:limit]:
        writer.writerow(row)
    return buf.getvalue()


def exceptions_to_csv(data: dict, rule_id: str = "all", severity: str = "all") -> str:
    """예외 건만 담은 CSV 텍스트 (UTF-8 BOM 은 내려받을 때 붙인다)."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=EXCEPTION_CSV_COLUMNS, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    for rule in RULES:
        if rule_id != "all" and rule_id != rule["id"]:
            continue
        if severity != "all" and severity != rule["severity"]:
            continue
        for exc in data["results"].get(rule["id"], []):
            rec = dict(exc)
            rec["severity"] = rule["severity"]
            rec["severity_label"] = SEVERITY_LABEL[rule["severity"]]
            writer.writerow(rec)
    return buf.getvalue()


def build_report_summary(data: dict, rule_id: str = "all", severity: str = "all") -> str:
    """브라우저의 ‘테스트 리포트 요약 복사’ 버튼과 같은 플레인텍스트 요약 (v0.6)."""
    lines = ["[ICFR 내부통제 전표 테스트 요약]"]
    lines.append(f"대상 기간: {data['date_from']} ~ {data['date_to']}")
    lines.append(
        f"전표: {data['total_entries']}건 · 예외 전표(고유) {data['flagged_entries']}건 "
        f"(예외율 {data['exception_rate']:.1f}%) · 예외 발생 {data['exception_count']}건 · "
        f"예외 금액 {data['flagged_amount']:,}원 / 전체 {data['total_amount']:,}원"
    )
    sc = data["severity_counts"]
    lines.append("심각도: " + " · ".join(f"{SEVERITY_LABEL[k]} {sc.get(k, 0)}건" for k in SEVERITY_ORDER))
    lines.append("규칙별:")
    shown = 0
    for rule in RULES:
        if rule_id != "all" and rule_id != rule["id"]:
            continue
        if severity != "all" and severity != rule["severity"]:
            continue
        n = len(data["results"].get(rule["id"], []))
        shown += n
        lines.append(f"  - {rule['id']} {rule['name']} ({SEVERITY_LABEL[rule['severity']]}): {n}건")
    filters = []
    if rule_id != "all":
        filters.append(f"통제 {rule_id}")
    if severity != "all":
        filters.append(f"심각도 {SEVERITY_LABEL.get(severity, severity)}")
    lines.append(f"필터: {' · '.join(filters) if filters else '전체'} (표시 예외 {shown}건)")
    lines.append("※ 합성 샘플 데이터 · 브라우저 로컬 계산(업로드 없음)")
    return "\n".join(lines)


def _exc(row: dict, rule_id: str, detail: str) -> dict:
    return {
        "rule_id": rule_id,
        "rule_name": RULE_BY_ID[rule_id]["name"],
        "entry_id": row["entry_id"],
        "posting_date": row["posting_date"],
        "account": f"{row['account_code']} {row['account_name']}",
        "cost_center": row["cost_center"],
        "vendor": f"{row['vendor_id']} {row['vendor_name']}",
        "description": row["description"],
        "amount_krw": row["amount_krw"],
        "prepared_by": row["prepared_by"],
        "approved_by": row["approved_by"],
        "posted_by": row["posted_by"],
        "detail": detail,
    }


def test_sod(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        pairs = []
        if r["prepared_by"] and r["prepared_by"] == r["approved_by"]:
            pairs.append(f"작성자=승인자({r['prepared_by']})")
        if r["approved_by"] and r["approved_by"] == r["posted_by"]:
            pairs.append(f"승인자=전기자({r['approved_by']})")
        if r["prepared_by"] and r["prepared_by"] == r["posted_by"]:
            pairs.append(f"작성자=전기자({r['prepared_by']})")
        if pairs:
            out.append(_exc(r, "CT-01", "동일인 중복: " + ", ".join(pairs)))
    return out


def test_weekend_holiday(rows: list[dict]) -> list[dict]:
    out = []
    weekday_kr = {5: "토요일", 6: "일요일"}
    for r in rows:
        d: date = r["_date"]
        if d.weekday() in weekday_kr:
            out.append(_exc(r, "CT-02", f"{weekday_kr[d.weekday()]} 전기({r['posting_date']})"))
        elif r["posting_date"] in KR_PUBLIC_HOLIDAYS:
            out.append(_exc(r, "CT-02", f"공휴일 전기({r['posting_date']} {KR_PUBLIC_HOLIDAYS[r['posting_date']]})"))
    return out


def test_duplicates(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        key = (r["vendor_id"], r["amount_krw"], r["posting_date"])
        groups[key].append(r)
    out = []
    for (vendor_id, amount, pdate), members in sorted(groups.items(), key=lambda kv: kv[0][2]):
        if len(members) < 2:
            continue
        ids = [m["entry_id"] for m in sorted(members, key=lambda m: m["entry_id"])]
        detail = (f"동일 조합 {len(members)}건: {', '.join(ids)} "
                  f"({vendor_id}, {amount:,}원, {pdate})")
        for m in sorted(members, key=lambda m: m["entry_id"]):
            out.append(_exc(m, "CT-03", detail))
    return out


def _required_level(amount: int) -> int:
    level = 1
    for threshold, need, _ in APPROVAL_THRESHOLDS:
        if amount >= threshold:
            level = max(level, need)
    return level


def test_approval_limit(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        amount = r["amount_krw"]
        notes = []
        needed = _required_level(amount)
        if r["approval_level"] < needed:
            notes.append(f"승인 단계 부족: {amount:,}원은 LEVEL {needed} 이상 필요, 실제 LEVEL {r['approval_level']}")
        for threshold, need, label in APPROVAL_THRESHOLDS:
            lo = int(threshold * NEAR_THRESHOLD_RATIO)
            if lo <= amount < threshold:
                ratio = amount / threshold * 100
                notes.append(f"한도 직전 구간: {label} 임계값 {threshold:,}원의 {ratio:.1f}% — 분할 승인 여부 확인")
        if notes:
            out.append(_exc(r, "CT-04", " / ".join(notes)))
    return out


def test_missing_evidence(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        if r["evidence_attached"].upper() == "N" and r["amount_krw"] >= EVIDENCE_MIN_AMOUNT:
            out.append(_exc(r, "CT-05", f"증빙 미첨부 (금액 {r['amount_krw']:,}원 ≥ 기준 {EVIDENCE_MIN_AMOUNT:,}원)"))
    return out


def severity_counts(results: dict[str, list[dict]]) -> dict[str, int]:
    """규칙별 심각도(rule["severity"])로 예외 건수를 묶는다."""
    counts = {k: 0 for k in SEVERITY_ORDER}
    for rid, excs in results.items():
        sev = RULE_BY_ID[rid]["severity"]
        counts[sev] += len(excs)
    return counts


def run_all_tests(rows: list[dict]) -> dict:
    results = {
        "CT-01": test_sod(rows),
        "CT-02": test_weekend_holiday(rows),
        "CT-03": test_duplicates(rows),
        "CT-04": test_approval_limit(rows),
        "CT-05": test_missing_evidence(rows),
    }
    all_exc = [e for rid in results for e in results[rid]]
    flagged_entries = {e["entry_id"] for e in all_exc}
    total_amount = sum(r["amount_krw"] for r in rows)
    flagged_amount = sum(r["amount_krw"] for r in rows if r["entry_id"] in flagged_entries)
    return {
        "results": results,
        "total_entries": len(rows),
        "total_amount": total_amount,
        "exception_count": len(all_exc),
        "flagged_entries": len(flagged_entries),
        "flagged_amount": flagged_amount,
        "exception_rate": (len(flagged_entries) / len(rows) * 100) if rows else 0.0,
        "date_from": min(r["posting_date"] for r in rows),
        "date_to": max(r["posting_date"] for r in rows),
        "severity_counts": severity_counts(results),
    }


# ---------------------------------------------------------------------------
# 터미널 출력
# ---------------------------------------------------------------------------

def print_summary(data: dict, input_path: Path) -> None:
    rows = data["total_entries"]
    print("=" * 78)
    print("  ICFR 내부통제 전표 테스트 리포트 — 샘플(합성) 데이터")
    print("=" * 78)
    print(f"입력: {input_path.name} | 전표 {rows}건 | 기간 {data['date_from']} ~ {data['date_to']}")
    print(f"전표 합계: {data['total_amount']:,}원")
    print("\n[통제별 결과]")
    for rule in RULES:
        excs = data["results"][rule["id"]]
        flag = "⚠ 예외" if excs else "✓ 이상 없음"
        print(f"  {rule['id']} {rule['name']:<18} 예외 {len(excs):>2}건   {flag}")

    sc = data["severity_counts"]
    print("\n[심각도 분포] " + " · ".join(f"{SEVERITY_LABEL[k]} {sc[k]}건" for k in SEVERITY_ORDER))

    print("\n[예외 상세]")
    for rule in RULES:
        excs = data["results"][rule["id"]]
        if not excs:
            continue
        print(f"\n  {rule['id']} {rule['name']}")
        for e in excs:
            print(f"    · {e['entry_id']} | {e['posting_date']} | {e['account']} | "
                  f"{e['amount_krw']:,}원 | {e['vendor']}")
            print(f"      ↳ {e['detail']}")

    print("\n" + "-" * 78)
    print(f"요약: 통제 {len(RULES)}개 중 예외 발생 {sum(1 for r in RULES if data['results'][r['id']])}개 · "
          f"예외 전표 {data['flagged_entries']}건 / {rows}건 ({data['exception_rate']:.1f}%) · "
          f"예외 금액 {data['flagged_amount']:,}원 / {data['total_amount']:,}원")


# ---------------------------------------------------------------------------
# HTML 리포트
# ---------------------------------------------------------------------------

CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",system-ui,-apple-system,"Segoe UI",sans-serif;background:#f5f6fb;color:#101828;line-height:1.5}
.top{background:linear-gradient(135deg,#1e1b4b 0%,#3730a3 55%,#6366f1 100%);color:#fff;padding:30px 0 26px}
.wrap{width:min(1160px,94vw);margin:0 auto}
.eyebrow{margin:0 0 6px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#c7d2fe;font-weight:600}
.top h1{margin:0;font-size:27px;letter-spacing:-.01em}
.top .sub{margin:8px 0 0;color:#dbeafe;font-size:13px}
.tag{display:inline-block;padding:2px 9px;border-radius:999px;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.28);font-size:11px;font-weight:700;margin-left:6px;vertical-align:middle}
main{padding:22px 0 48px;display:flex;flex-direction:column;gap:16px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card{background:#fff;border:1px solid #e4e7ec;border-radius:14px;padding:15px 17px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.card .label{margin:0;font-size:12px;color:#667085;font-weight:600}
.card .value{margin:6px 0 2px;font-size:24px;font-weight:700;letter-spacing:-.02em}
.card .sub{margin:0;font-size:12px;color:#667085}
.card.alert{border-color:#fecdca;background:#fffbfa}
.card.alert .value{color:#b42318}
.panel{background:#fff;border:1px solid #e4e7ec;border-radius:16px;padding:20px 22px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.panel h2{margin:0 0 12px;font-size:16px;letter-spacing:-.01em}
.table-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:9px 10px;border-bottom:1px solid #eaecf0;text-align:left;vertical-align:top}
th{font-size:12px;color:#667085;font-weight:600;background:#f9fafb;white-space:nowrap}
tbody tr:hover{background:#f8faff}
td.amount,th.amount{text-align:right;white-space:nowrap}
td.nowrap{white-space:nowrap}
.pill{display:inline-block;padding:1px 9px;border-radius:999px;font-size:11px;font-weight:700;white-space:nowrap}
.pill.bad{background:#fdecea;color:#b42318}
.pill.good{background:#e7f6ee;color:#067647}
.sev{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11px;font-weight:700;white-space:nowrap}
.sev.high{background:#fdecea;color:#b42318}
.sev.medium{background:#fef4e6;color:#b54708}
.sev.low{background:#eef2ff;color:#3538cd}
.rule-block{margin-top:14px}
.rule-block h3{margin:0 0 6px;font-size:13px;color:#3538cd}
.rule-block .logic{margin:0 0 8px;font-size:12px;color:#667085}
.note{margin:10px 0 0;font-size:12px;color:#667085}
footer{color:#667085;font-size:12px}
code{background:#f2f4f7;border-radius:4px;padding:1px 5px;font-size:12px}
.toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.chip{border:1px solid #d0d5dd;background:#fff;color:#344054;border-radius:999px;padding:5px 13px;font-size:12.5px;font-weight:600;cursor:pointer}
.chip:hover{border-color:#4f46e5;color:#4f46e5}
.chip.active{background:#4f46e5;border-color:#4f46e5;color:#fff}
.dropzone{margin-left:auto;display:flex;align-items:center;gap:8px;border:1.5px dashed #98a2b3;border-radius:12px;padding:6px 12px;font-size:12.5px;color:#475467;background:#f8faff;transition:background .15s,border-color .15s}
.dropzone.drag{border-color:#4f46e5;background:#eef2ff}
.drop-hint{margin:8px 0 0;font-size:11.5px;color:#667085}
.drop-overlay{position:fixed;inset:0;z-index:50;display:flex;align-items:center;justify-content:center;background:rgba(79,70,229,.10);border:3px dashed #4f46e5;pointer-events:none}
.drop-overlay[hidden]{display:none}
.drop-overlay-box{background:#fff;border:1px solid #4f46e5;border-radius:14px;padding:18px 26px;font-size:16px;font-weight:700;color:#3730a3;box-shadow:0 8px 24px rgba(16,24,40,.14)}
.filter-summary{margin:10px 0 0;font-size:12px;color:#475467}
.filter-summary .pill{margin-left:4px}
.empty-state{margin:8px 0 0;padding:20px 16px;border:1.5px dashed #d0d5dd;border-radius:12px;background:#f9fafb;text-align:center;font-size:13px;color:#475467}
.empty-state p{margin:0 0 10px}
.empty-state .empty-title{display:block;font-size:14px;font-weight:700;color:#344054;margin-bottom:4px}
.rate-cell{white-space:nowrap}
.rate-num{display:inline-block;min-width:46px;margin-left:8px;font-weight:700;font-variant-numeric:tabular-nums}
.rate-bar{vertical-align:middle}
.btn{border:1px solid #4f46e5;background:#4f46e5;color:#fff;border-radius:8px;padding:6px 12px;font-size:12.5px;font-weight:600;cursor:pointer}
.btn.ghost{background:#fff;color:#344054;border-color:#d0d5dd}
.status{margin:8px 0 0;font-size:12px;color:#667085}
.status.err{color:#b42318;font-weight:600}
.status.ok{color:#067647;font-weight:600}
.csv-error{margin:8px 0 0;padding:10px 12px;border:1px solid #fecdca;background:#fffbfa;border-radius:10px;font-size:12.5px;color:#b42318}
.csv-error[hidden]{display:none}
.csv-error ul{margin:4px 0 0;padding-left:18px}
.csv-error .hint{color:#667085;font-weight:500}
.copy-msg{margin:6px 0 0;font-size:12px;color:#667085;white-space:pre-wrap}
.sev-wrap{display:grid;grid-template-columns:220px 1fr;gap:18px;align-items:center}
@media (max-width:720px){.sev-wrap{grid-template-columns:1fr}}
.sev-legend{display:flex;flex-direction:column;gap:8px}
.sev-row{display:flex;align-items:center;gap:8px;font-size:13px}
.sev-dot{width:12px;height:12px;border-radius:50%;flex:none}
.sev-row .cnt{margin-left:auto;font-weight:700;font-variant-numeric:tabular-nums}
.sev-row small{color:#667085;font-size:11.5px}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.related-demos{margin:4px 0 0;padding:14px 16px;border:1px solid #e4e7ec;border-radius:14px;background:#fff}
.related-demos .rd-title{margin:0;font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#667085}
.related-demos .rd-sub{margin:4px 0 10px;font-size:12px;color:#667085}
.related-demos .rd-list{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px}
.related-demos a{display:inline-block;text-decoration:none;color:#344054;border:1px solid #e4e7ec;border-radius:999px;padding:5px 11px;font-size:12px;font-weight:600;line-height:1.35}
.related-demos a:hover{border-color:#475467;color:#101828}
.related-demos a[aria-current="page"]{background:#101828;border-color:#101828;color:#fff}
@media (max-width:480px){.top h1{font-size:22px}.panel{padding:16px 14px}.card .value{font-size:21px}.dropzone{margin-left:0;width:100%;flex-wrap:wrap}}
@media (max-width:420px){.related-demos{padding:12px}.related-demos .rd-sub{font-size:11.5px}.related-demos a{font-size:11.5px;padding:4px 9px}}
@media print{body{background:#fff}.top{background:#fff;color:#101828;padding:14px 0 10px;border-bottom:2px solid #101828}.top .eyebrow,.top .sub{color:#475467}.toolbar,.related-demos,.drop-hint,.drop-overlay,.filter-summary{display:none!important}.panel,.card{box-shadow:none;border-color:#98a2b3;break-inside:avoid}main{padding:12px 0}.table-wrap{overflow:visible}}
"""

REPORT_JS = r"""
(function () {
  "use strict";
  var REQUIRED = ["entry_id","posting_date","period","je_type","account_code","account_name","cost_center",
    "vendor_id","vendor_name","description","amount_krw","prepared_by","approved_by","posted_by",
    "approval_level","evidence_attached"];
  var RULES = __RULES_JSON__;
  var THRESHOLDS = __THRESHOLDS_JSON__;
  var NEAR = __NEAR_JSON__, EVIDENCE_MIN = __EVIDENCE_MIN_JSON__;
  var HOLIDAYS = __HOLIDAYS_JSON__;
  var SEV_ORDER = ["high", "medium", "low"];
  var SEV_LABEL = {high: "높음", medium: "중간", low: "낮음"};
  var SEV_COLOR = {high: "#b42318", medium: "#f79009", low: "#2f5df5"};

  var initialRows = JSON.parse(document.getElementById("initialJournal").textContent);
  var state = { rows: initialRows, rule: "all", severity: "all", dataset: "샘플(합성) 데이터", data: null };

  function esc(v) {
    return String(v).replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }
  function fmt(n) { return Math.round(n).toLocaleString("ko-KR"); }
  function ruleById(id) {
    for (var i = 0; i < RULES.length; i++) if (RULES[i].id === id) return RULES[i];
    return null;
  }
  function sevOf(id) { var r = ruleById(id); return r ? r.severity : "low"; }

  // ---------- CSV 파서 ----------
  function parseCsv(text) {
    if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
    var rows = [], row = [], field = "", inQ = false, i = 0, c;
    while (i < text.length) {
      c = text[i];
      if (inQ) {
        if (c === '"') {
          if (text[i + 1] === '"') { field += '"'; i += 2; continue; }
          inQ = false; i++; continue;
        }
        field += c; i++; continue;
      }
      if (c === '"') { inQ = true; i++; continue; }
      if (c === ",") { row.push(field); field = ""; i++; continue; }
      if (c === "\r") { i++; continue; }
      if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; i++; continue; }
      field += c; i++;
    }
    if (field.length > 0 || row.length > 0) { row.push(field); rows.push(row); }
    return rows.filter(function (r) { return r.length > 1 || (r.length === 1 && r[0].trim() !== ""); });
  }

  function parseIsoDate(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (!m) return null;
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    if (d.getUTCFullYear() !== +m[1] || d.getUTCMonth() !== +m[2] - 1 || d.getUTCDate() !== +m[3]) return null;
    return d;
  }

  function csvError(message, row, col, hint) {
    var err = new Error(message);
    err.row = row || null; err.col = col || null; err.hint = hint || "";
    return err;
  }

  function rowsFromCsv(text) {
    var table = parseCsv(text);
    if (!table.length) {
      throw csvError("CSV가 비어 있습니다.", null, null, "1행에 헤더(16개 컬럼), 2행부터 전표 데이터를 넣어 주세요. 헤더와 8건 예시는 ‘샘플 전표 CSV 다운로드’로 받을 수 있습니다.");
    }
    var header = table[0].map(function (h) { return h.trim(); });
    if (header.length === 1 && header[0].indexOf(";") !== -1) {
      throw csvError("헤더가 세미콜론(;)으로 구분되어 있습니다.", 1, null, "쉼표(,)로 구분된 CSV로 저장한 뒤 다시 올려 주세요.");
    }
    if (table.length < 2) {
      throw csvError("헤더 행만 있고 전표 데이터 행이 없습니다.", 1, null, "2행부터 최소 1건의 전표를 채워 주세요.");
    }
    var missing = REQUIRED.filter(function (c) { return header.indexOf(c) === -1; });
    if (missing.length) {
      throw csvError("필수 컬럼 " + missing.length + "개가 없습니다: " + missing.join(", "), 1, missing.join(", "),
        "받은 헤더: " + header.join(", ") + " — 필요한 16개 컬럼: " + REQUIRED.join(", "));
    }
    var idx = {};
    REQUIRED.forEach(function (c) { idx[c] = header.indexOf(c); });
    var out = [];
    for (var r = 1; r < table.length; r++) {
      var raw = table[r];
      var eid = (raw[idx.entry_id] || "").trim();
      if (!eid) continue;
      var row = {};
      REQUIRED.forEach(function (c) { row[c] = (raw[idx[c]] || "").trim(); });
      var amt = Number(row.amount_krw.replace(/,/g, ""));
      if (row.amount_krw === "" || !isFinite(amt)) {
        throw csvError((r + 1) + "행 amount_krw 가 숫자가 아닙니다: '" + row.amount_krw + "'", r + 1, "amount_krw",
          "쉼표 없는 숫자(예: 500000 · 500,000도 허용)로 적어 주세요.");
      }
      row.amount_krw = Math.round(amt);
      var lvl = Number(row.approval_level);
      if (row.approval_level === "" || !isFinite(lvl) || Math.floor(lvl) !== lvl) {
        throw csvError((r + 1) + "행 approval_level 이 정수가 아닙니다: '" + row.approval_level + "'", r + 1, "approval_level",
          "1·2·3 같은 정수로 적어 주세요.");
      }
      row.approval_level = lvl;
      var d = parseIsoDate(row.posting_date);
      if (!d) {
        throw csvError((r + 1) + "행 posting_date 형식(YYYY-MM-DD) 오류: '" + row.posting_date + "'", r + 1, "posting_date",
          "YYYY-MM-DD 형식의 실제 달력 날짜로 적어 주세요 (예: 2026-11-05).");
      }
      row._weekday = d.getUTCDay();   // 0=일요일, 6=토요일
      out.push(row);
    }
    if (!out.length) {
      throw csvError("CSV에 전표 데이터가 없습니다.", null, "entry_id", "entry_id 가 비어 있지 않은 행이 최소 1건 필요합니다.");
    }
    return out;
  }

  // ---------- 5개 통제 규칙 (Python 과 동일 로직) ----------
  function mkExc(row, ruleId, detail) {
    var rule = ruleById(ruleId);
    return {
      rule_id: ruleId, rule_name: rule ? rule.name : ruleId, entry_id: row.entry_id,
      posting_date: row.posting_date,
      account: row.account_code + " " + row.account_name, cost_center: row.cost_center,
      vendor: row.vendor_id + " " + row.vendor_name, description: row.description,
      amount_krw: row.amount_krw, prepared_by: row.prepared_by, approved_by: row.approved_by,
      posted_by: row.posted_by, detail: detail
    };
  }

  function testSod(rows) {
    var out = [];
    rows.forEach(function (r) {
      var pairs = [];
      if (r.prepared_by && r.prepared_by === r.approved_by) pairs.push("작성자=승인자(" + r.prepared_by + ")");
      if (r.approved_by && r.approved_by === r.posted_by) pairs.push("승인자=전기자(" + r.approved_by + ")");
      if (r.prepared_by && r.prepared_by === r.posted_by) pairs.push("작성자=전기자(" + r.prepared_by + ")");
      if (pairs.length) out.push(mkExc(r, "CT-01", "동일인 중복: " + pairs.join(", ")));
    });
    return out;
  }

  function testWeekendHoliday(rows) {
    var out = [];
    rows.forEach(function (r) {
      // JS getUTCDay: 0=일, 6=토 / Python weekday: 5=토, 6=일
      if (r._weekday === 6) out.push(mkExc(r, "CT-02", "토요일 전기(" + r.posting_date + ")"));
      else if (r._weekday === 0) out.push(mkExc(r, "CT-02", "일요일 전기(" + r.posting_date + ")"));
      else if (Object.prototype.hasOwnProperty.call(HOLIDAYS, r.posting_date)) {
        out.push(mkExc(r, "CT-02", "공휴일 전기(" + r.posting_date + " " + HOLIDAYS[r.posting_date] + ")"));
      }
    });
    return out;
  }

  function testDuplicates(rows) {
    var groups = {}, keys = [];
    rows.forEach(function (r) {
      var k = r.vendor_id + "\u0001" + r.amount_krw + "\u0001" + r.posting_date;
      if (!groups[k]) { groups[k] = []; keys.push(k); }
      groups[k].push(r);
    });
    keys.sort(function (a, b) {
      var pa = a.split("\u0001"), pb = b.split("\u0001");
      return pa[2] < pb[2] ? -1 : (pa[2] > pb[2] ? 1 : 0);
    });
    var out = [];
    keys.forEach(function (k) {
      var members = groups[k];
      if (members.length < 2) return;
      members.sort(function (a, b) { return a.entry_id < b.entry_id ? -1 : (a.entry_id > b.entry_id ? 1 : 0); });
      var ids = members.map(function (m) { return m.entry_id; });
      var p = k.split("\u0001");
      var detail = "동일 조합 " + members.length + "건: " + ids.join(", ") + " (" + p[0] + ", " + fmt(+p[1]) + "원, " + p[2] + ")";
      members.forEach(function (m) { out.push(mkExc(m, "CT-03", detail)); });
    });
    return out;
  }

  function requiredLevel(amount) {
    var level = 1;
    THRESHOLDS.forEach(function (t) { if (amount >= t[0]) level = Math.max(level, t[1]); });
    return level;
  }

  function testApprovalLimit(rows) {
    var out = [];
    rows.forEach(function (r) {
      var amount = r.amount_krw, notes = [], needed = requiredLevel(amount);
      if (r.approval_level < needed) {
        notes.push("승인 단계 부족: " + fmt(amount) + "원은 LEVEL " + needed + " 이상 필요, 실제 LEVEL " + r.approval_level);
      }
      THRESHOLDS.forEach(function (t) {
        var lo = Math.floor(t[0] * NEAR);
        if (lo <= amount && amount < t[0]) {
          var ratio = amount / t[0] * 100;
          notes.push("한도 직전 구간: " + t[2] + " 임계값 " + fmt(t[0]) + "원의 " + ratio.toFixed(1) + "% — 분할 승인 여부 확인");
        }
      });
      if (notes.length) out.push(mkExc(r, "CT-04", notes.join(" / ")));
    });
    return out;
  }

  function testMissingEvidence(rows) {
    var out = [];
    rows.forEach(function (r) {
      if (String(r.evidence_attached).toUpperCase() === "N" && r.amount_krw >= EVIDENCE_MIN) {
        out.push(mkExc(r, "CT-05", "증빙 미첨부 (금액 " + fmt(r.amount_krw) + "원 ≥ 기준 " + fmt(EVIDENCE_MIN) + "원)"));
      }
    });
    return out;
  }

  function runAll(rows) {
    var results = {
      "CT-01": testSod(rows), "CT-02": testWeekendHoliday(rows), "CT-03": testDuplicates(rows),
      "CT-04": testApprovalLimit(rows), "CT-05": testMissingEvidence(rows)
    };
    var allExc = [], flagged = {}, totalAmount = 0, flaggedAmount = 0;
    RULES.forEach(function (rule) {
      results[rule.id].forEach(function (e) { allExc.push(e); flagged[e.entry_id] = true; });
    });
    rows.forEach(function (r) {
      totalAmount += r.amount_krw;
      if (flagged[r.entry_id]) flaggedAmount += r.amount_krw;
    });
    var flaggedCount = Object.keys(flagged).length;
    var sev = {high: 0, medium: 0, low: 0};
    RULES.forEach(function (rule) { sev[rule.severity] += results[rule.id].length; });
    var dates = rows.map(function (r) { return r.posting_date; }).sort();
    return {
      results: results, total_entries: rows.length, total_amount: totalAmount,
      exception_count: allExc.length, flagged_entries: flaggedCount, flagged_amount: flaggedAmount,
      exception_rate: rows.length ? flaggedCount / rows.length * 100 : 0,
      date_from: dates[0], date_to: dates[dates.length - 1], severity_counts: sev
    };
  }

  // ---------- severity donut SVG ----------
  function svgDonut(counts) {
    var size = 200, cx = 100, cy = 100, r = 70, sw = 26;
    var C = 2 * Math.PI * r;
    var total = counts.high + counts.medium + counts.low;
    var out = ['<svg viewBox="0 0 ' + size + " " + size + '" width="200" height="200" role="img" ' +
      'aria-label="심각도 분포 도넛 차트" xmlns="http://www.w3.org/2000/svg">'];
    out.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="#f2f4f7" stroke-width="' + sw + '"/>');
    var offset = 0;
    SEV_ORDER.forEach(function (key) {
      var v = counts[key] || 0;
      if (!v || !total) return;
      var frac = v / total;
      var dash = C * frac;
      out.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="' + SEV_COLOR[key] +
        '" stroke-width="' + sw + '" stroke-dasharray="' + dash.toFixed(2) + " " + (C - dash).toFixed(2) +
        '" stroke-dashoffset="' + (-offset).toFixed(2) + '" transform="rotate(-90 ' + cx + " " + cy + ')"/>');
      offset += dash;
    });
    out.push('<text x="' + cx + '" y="' + (cy + 2) + '" text-anchor="middle" font-size="30" font-weight="800" fill="#101828">' + total + "</text>");
    out.push('<text x="' + cx + '" y="' + (cy + 22) + '" text-anchor="middle" font-size="11.5" fill="#667085">예외 건수</text>');
    out.push("</svg>");
    return out.join("");
  }

  // ---------- v0.7: 통제 항목별 예외율 · 필터 초기화 · 빈 상태 ----------
  function ruleRates(data) {
    var total = Math.max(1, data.total_entries);
    return RULES.map(function (rule) {
      var excs = data.results[rule.id] || [];
      var seen = {};
      excs.forEach(function (e) { seen[e.entry_id] = true; });
      var affected = Object.keys(seen).length;
      return {
        rule_id: rule.id, name: rule.name, severity: rule.severity,
        exceptions: excs.length, affected: affected,
        rate: excs.length / total * 100, affected_rate: affected / total * 100
      };
    });
  }
  function rateBarSvg(rate) {
    var width = 150, height = 12;
    var p = Math.max(0, Math.min(100, rate));
    var w = width * p / 100;
    var color = p >= 20 ? "#b42318" : (p >= 10 ? "#f79009" : "#2f5df5");
    return '<svg class="rate-bar" viewBox="0 0 ' + width + " " + height + '" width="' + width + '" height="' + height +
      '" role="img" aria-label="예외율 ' + rate.toFixed(1) + '% 막대" xmlns="http://www.w3.org/2000/svg">' +
      '<rect x="0" y="0" width="' + width + '" height="' + height + '" rx="6" fill="#f2f4f7"/>' +
      '<rect x="0" y="0" width="' + (p > 0 ? Math.max(w, 2) : 0).toFixed(1) + '" height="' + height + '" rx="6" fill="' + color + '"/></svg>';
  }
  function filterDescription() {
    var parts = [];
    if (state.rule !== "all") parts.push("통제 " + state.rule);
    if (state.severity !== "all") parts.push("심각도 " + (SEV_LABEL[state.severity] || state.severity));
    return parts.length ? parts.join(" · ") : "전체";
  }
  function visibleExceptionCount(data) {
    var n = 0;
    RULES.forEach(function (rule) {
      if (state.rule !== "all" && state.rule !== rule.id) return;
      if (state.severity !== "all" && state.severity !== rule.severity) return;
      n += (data.results[rule.id] || []).length;
    });
    return n;
  }

  // ---------- 렌더 ----------
  var $ = function (id) { return document.getElementById(id); };

  function render() {
    var rows = state.rows, data = state.data;
    var sc = data.severity_counts;

    $("subline").innerHTML = "대상 기간 " + esc(data.date_from) + " ~ " + esc(data.date_to) +
      " · 전표 " + data.total_entries + "건 전수 테스트 · 규칙 " + RULES.length + "종 · <span class=\"tag\">" + esc(state.dataset) + "</span>";

    $("cards").innerHTML =
      '<div class="card"><p class="label">테스트 모집단</p><p class="value">' + data.total_entries +
        '건</p><p class="sub">' + esc(data.date_from) + " ~ " + esc(data.date_to) + "</p></div>" +
      '<div class="card"><p class="label">적용 통제 테스트</p><p class="value">' + RULES.length +
        '개</p><p class="sub">전수 검사(full population)</p></div>' +
      '<div class="card' + (data.flagged_entries ? " alert" : "") + '"><p class="label">예외 전표(고유)</p><p class="value">' +
        data.flagged_entries + '건</p><p class="sub">예외율 ' + data.exception_rate.toFixed(1) + "%</p></div>" +
      '<div class="card"><p class="label">예외 발생 건수</p><p class="value">' + data.exception_count +
        '건</p><p class="sub">규칙별 합산(중복 포함)</p></div>' +
      '<div class="card"><p class="label">예외 금액</p><p class="value">' + fmt(data.flagged_amount) +
        '원</p><p class="sub">전체 ' + fmt(data.total_amount) + "원</p></div>";

    $("severityDonut").innerHTML = svgDonut(sc);
    var legend = SEV_ORDER.map(function (key) {
      var rules = RULES.filter(function (r) { return r.severity === key; })
        .map(function (r) { return r.id; }).join(" · ");
      return '<div class="sev-row"><span class="sev-dot" style="background:' + SEV_COLOR[key] + '"></span>' +
        '<span><strong>' + SEV_LABEL[key] + '</strong> <small>' + rules + '</small></span>' +
        '<span class="cnt">' + (sc[key] || 0) + "건</span></div>";
    }).join("");
    $("severityLegend").innerHTML = legend;

    // 통제 필터 칩
    var chips = '<button type="button" class="chip' + (state.rule === "all" ? " active" : "") + '" data-rule="all">ALL (' + data.exception_count + ")</button>";
    RULES.forEach(function (r) {
      chips += '<button type="button" class="chip' + (state.rule === r.id ? " active" : "") + '" data-rule="' + r.id + '">' +
        r.id + " (" + data.results[r.id].length + ")</button>";
    });
    $("ruleChips").innerHTML = chips;

    // v0.6 심각도 요약 카운트 칩 (클릭 → 해당 심각도만 필터, 다시 클릭 → 전체)
    var sevChips = '<span class="tb-label">심각도</span>' +
      '<button type="button" class="chip' + (state.severity === "all" ? " active" : "") + '" data-severity="all" aria-pressed="' + (state.severity === "all") + '">전체 (' + data.exception_count + ")</button>";
    SEV_ORDER.forEach(function (key) {
      sevChips += '<button type="button" class="chip' + (state.severity === key ? " active" : "") + '" data-severity="' + key + '" aria-pressed="' + (state.severity === key) + '">' +
        SEV_LABEL[key] + " (" + (sc[key] || 0) + ")</button>";
    });
    $("severityChips").innerHTML = sevChips;

    // 통제별 매트릭스
    $("matrixBody").innerHTML = RULES.map(function (rule) {
      var excs = data.results[rule.id];
      var status = excs.length ? '<span class="pill bad">예외 있음</span>' : '<span class="pill good">이상 없음</span>';
      return "<tr><td class='nowrap'><strong>" + rule.id + "</strong></td>" +
        "<td><strong>" + esc(rule.name) + "</strong><br><span style='color:#667085;font-size:12px'>" + esc(rule.description) + "</span></td>" +
        "<td><code>" + esc(rule.logic) + "</code></td>" +
        "<td><span class='sev " + rule.severity + "'>" + SEV_LABEL[rule.severity] + "</span></td>" +
        "<td class='amount'>" + excs.length + "</td><td>" + status + "</td></tr>";
    }).join("");

    // 예외 상세 블록 (통제·심각도 필터 적용)
    $("filterSummary").innerHTML = "현재 필터 <span class='pill good'>" + esc(filterDescription()) +
      "</span> — 표시 예외 <strong>" + visibleExceptionCount(data) + "건</strong> / 전체 " + data.exception_count +
      "건" + (state.rule !== "all" || state.severity !== "all" ? " · <span style='color:#667085'>‘필터 초기화’를 누르면 한 번에 전체로 돌아갑니다.</span>" : "");
    var clearBtn = $("clearFiltersBtn");
    if (clearBtn) clearBtn.disabled = (state.rule === "all" && state.severity === "all");

    // v0.7: 통제 항목별 예외율 요약 테이블 (미니 막대)
    $("ruleRateBody").innerHTML = ruleRates(data).map(function (r) {
      return "<tr data-rate-rule='" + r.rule_id + "'><td class='nowrap'><strong>" + r.rule_id + "</strong></td>" +
        "<td>" + esc(r.name) + "</td>" +
        "<td><span class='sev " + r.severity + "'>" + SEV_LABEL[r.severity] + "</span></td>" +
        "<td class='amount'>" + r.exceptions + "건</td><td class='amount'>" + r.affected + "건</td>" +
        "<td class='rate-cell'>" + rateBarSvg(r.rate) + "<span class='rate-num'>" + r.rate.toFixed(1) + "%</span></td></tr>";
    }).join("");

    var blocks = [];
    RULES.forEach(function (rule) {
      if (state.rule !== "all" && state.rule !== rule.id) return;
      if (state.severity !== "all" && state.severity !== rule.severity) return;
      var excs = data.results[rule.id];
      if (!excs.length) return;
      var rowsHtml = excs.map(function (e) {
        return "<tr><td class='nowrap'><strong>" + esc(e.entry_id) + "</strong></td>" +
          "<td class='nowrap'>" + esc(e.posting_date) + "</td>" +
          "<td><span class='sev " + sevOf(e.rule_id) + "'>" + SEV_LABEL[sevOf(e.rule_id)] + "</span></td>" +
          "<td>" + esc(e.account) + "</td><td>" + esc(e.vendor) + "</td>" +
          "<td class='amount'>" + fmt(e.amount_krw) + "원</td><td>" + esc(e.description) + "</td>" +
          "<td class='nowrap'>" + esc(e.prepared_by) + " / " + esc(e.approved_by) + " / " + esc(e.posted_by) + "</td>" +
          "<td>" + esc(e.detail) + "</td></tr>";
      }).join("");
      blocks.push("<div class='rule-block' data-rule='" + rule.id + "'>" +
        "<h3>" + rule.id + " · " + esc(rule.name) + " — " + excs.length + "건</h3>" +
        "<p class='logic'>" + esc(rule.description) + " (" + esc(rule.logic) + ")</p>" +
        "<div class='table-wrap'><table><thead><tr><th>전표번호</th><th>전기일</th><th>심각도</th><th>계정</th><th>거래처</th>" +
        "<th class='amount'>금액</th><th>적요</th><th>작성/승인/전기</th><th>예외 사유</th></tr></thead><tbody>" +
        rowsHtml + "</tbody></table></div></div>");
    });
    $("excBlocks").innerHTML = blocks.length ? blocks.join("") :
      "<div class='empty-state' id='excEmpty' data-empty='true'>" +
      "<p><span class='empty-title'>표시할 예외가 없습니다 — 필터 결과 0건</span>" +
      "현재 필터(" + esc(filterDescription()) + ")에 해당하는 예외 건이 없습니다. 통제와 심각도 조합을 바꾸거나 필터를 초기화해 보세요.</p>" +
      "<button type='button' class='btn' id='emptyClearBtn' data-clear-filters='1'>통제·심각도 필터 초기화</button></div>";
  }

  function clearFilters() {
    state.rule = "all";
    state.severity = "all";
    render();
    setStatus("통제·심각도 필터를 초기화했습니다 — 전체 통제의 예외를 다시 표시합니다.", "ok");
  }

  // ---------- 이벤트 ----------
  $("ruleChips").addEventListener("click", function (ev) {
    var btn = ev.target.closest ? ev.target.closest("button.chip") : null;
    if (!btn) return;
    var val = btn.getAttribute("data-rule") || "all";
    state.rule = (val !== "all" && state.rule === val) ? "all" : val;
    render();
  });
  var sevChipsEl = $("severityChips");
  if (sevChipsEl) sevChipsEl.addEventListener("click", function (ev) {
    var btn = ev.target.closest ? ev.target.closest("button.chip") : null;
    if (!btn) return;
    var val = btn.getAttribute("data-severity") || "all";
    state.severity = (val !== "all" && state.severity === val) ? "all" : val;
    render();
  });
  // v0.7: 통제·심각도 필터 한 번에 초기화
  var clearFiltersBtn = $("clearFiltersBtn");
  if (clearFiltersBtn) clearFiltersBtn.addEventListener("click", clearFilters);
  var excBlocksEl = $("excBlocks");
  if (excBlocksEl) excBlocksEl.addEventListener("click", function (ev) {
    var btn = ev.target.closest ? ev.target.closest("[data-clear-filters]") : null;
    if (btn) clearFilters();
  });

  function setStatus(msg, cls) {
    var el = $("csvStatus");
    el.textContent = msg;
    el.className = "status" + (cls ? " " + cls : "");
  }

  function clearCsvError() {
    var box = $("csvError");
    if (!box) return;
    box.hidden = true;
    box.innerHTML = "";
  }

  function renderCsvError(err) {
    var box = $("csvError");
    if (!box) return;
    var where = [];
    if (err && err.row) where.push("행: " + err.row + "행");
    if (err && err.col) where.push("컬럼: " + err.col);
    box.innerHTML = "<strong>CSV를 불러오지 못했습니다 — 기존 데이터는 그대로 유지합니다.</strong>" +
      "<ul><li>" + esc(err && err.message ? err.message : err) + "</li>" +
      (where.length ? "<li>" + esc(where.join(" · ")) + "</li>" : "") +
      (err && err.hint ? "<li class='hint'>" + esc(err.hint) + "</li>" : "") + "</ul>";
    box.hidden = false;
  }

  function loadCsvText(text, name) {
    try {
      var rows = rowsFromCsv(text);
      state.rows = rows;
      state.rule = "all";
      state.severity = "all";
      state.dataset = name + " (" + rows.length + "건)";
      state.data = runAll(rows);
      clearCsvError();
      render();
      setStatus("불러옴: " + name + " — " + rows.length + "건 전표에 5개 통제 규칙을 브라우저에서 실행했습니다 (업로드 없음).", "ok");
    } catch (err) {
      renderCsvError(err);
      setStatus("CSV 오류: " + (err && err.message ? err.message : err), "err");
    }
  }

  var csvInput = $("csvInput");
  $("csvPickBtn").addEventListener("click", function () { csvInput.click(); });
  csvInput.addEventListener("change", function () {
    var f = csvInput.files && csvInput.files[0];
    if (!f) return;
    var reader = new FileReader();
    reader.onload = function () { loadCsvText(String(reader.result), f.name); };
    reader.readAsText(f, "utf-8");
    csvInput.value = "";
  });

  // ---------- 드래그 앤 드롭 (v0.7: 페이지 어디에나 끌어다 놓기) ----------
  var dz = $("dropZone");
  var dropOverlay = $("dropOverlay");
  var dragDepth = 0;
  function hasFiles(ev) {
    var dt = ev.dataTransfer;
    if (!dt) return false;
    if (dt.types && Array.prototype.indexOf.call(dt.types, "Files") !== -1) return true;
    return !!(dt.files && dt.files.length);
  }
  function showOverlay(show) {
    if (!dropOverlay) return;
    if (show) dropOverlay.removeAttribute("hidden"); else dropOverlay.setAttribute("hidden", "");
  }
  function readDroppedFile(f) {
    if (!f) return;
    if (!/\.csv$/i.test(f.name) && String(f.type || "").indexOf("csv") === -1) {
      var err = csvError("CSV 파일만 불러올 수 있습니다: " + f.name, null, null,
        "확장자가 .csv 인 전표 파일을 끌어다 놓아 주세요.");
      renderCsvError(err);
      setStatus("CSV 오류: " + f.name + " 은(는) CSV 파일이 아닙니다.", "err");
      return;
    }
    var reader = new FileReader();
    reader.onload = function () { loadCsvText(String(reader.result), f.name); };
    reader.readAsText(f, "utf-8");
  }
  ["dragenter", "dragover"].forEach(function (evName) {
    dz.addEventListener(evName, function (ev) { ev.preventDefault(); dz.classList.add("drag"); });
  });
  ["dragleave", "drop"].forEach(function (evName) {
    dz.addEventListener(evName, function (ev) { ev.preventDefault(); dz.classList.remove("drag"); });
  });
  dz.addEventListener("drop", function (ev) {
    dragDepth = 0; showOverlay(false);
    var f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
    if (f) readDroppedFile(f);
  });
  window.addEventListener("dragenter", function (ev) {
    if (!hasFiles(ev)) return;
    ev.preventDefault(); dragDepth++; showOverlay(true);
  });
  window.addEventListener("dragover", function (ev) {
    if (!hasFiles(ev)) return;
    ev.preventDefault(); showOverlay(true);
  });
  window.addEventListener("dragleave", function (ev) {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) showOverlay(false);
  });
  window.addEventListener("drop", function (ev) {
    ev.preventDefault();
    dragDepth = 0; showOverlay(false);
    if (dz.contains(ev.target)) return;
    var f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
    if (f) readDroppedFile(f);
  });

  $("resetBtn").addEventListener("click", function () {
    state.rows = initialRows;
    state.rule = "all";
    state.severity = "all";
    state.dataset = "샘플(합성) 데이터";
    state.data = runAll(initialRows);
    clearCsvError();
    render();
    setStatus("샘플 전표 데이터로 초기화했습니다 — 샘플(합성) 전표 " + initialRows.length + "건으로 되돌아왔습니다.", "");
  });

  // 인쇄 / PDF 저장 (v0.4) — @media print 에서 툴바·관련 데모 바를 숨긴다
  var printBtn = $("printBtn");
  if (printBtn) printBtn.addEventListener("click", function () { window.print(); });

  // ---------- v0.5: 샘플 전표 CSV 템플릿 / 예외 건 CSV 내보내기 ----------
  var EXC_COLUMNS = ["rule_id","rule_name","severity","severity_label","entry_id","posting_date",
    "account","cost_center","vendor","description","amount_krw",
    "prepared_by","approved_by","posted_by","detail"];
  function csvCell(v) {
    var s = String(v === null || v === undefined ? "" : v);
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function buildTemplateCsv(rows, limit) {
    var out = [REQUIRED.join(",")];
    rows.slice(0, limit || 8).forEach(function (r) {
      out.push(REQUIRED.map(function (c) { return csvCell(r[c]); }).join(","));
    });
    return out.join("\r\n") + "\r\n";
  }
  function buildExceptionsCsv(data, ruleId, severity) {
    var lines = [EXC_COLUMNS.join(",")];
    RULES.forEach(function (rule) {
      if (ruleId && ruleId !== "all" && ruleId !== rule.id) return;
      if (severity && severity !== "all" && severity !== rule.severity) return;
      (data.results[rule.id] || []).forEach(function (e) {
        var rec = {
          rule_id: e.rule_id, rule_name: e.rule_name, severity: rule.severity,
          severity_label: SEV_LABEL[rule.severity], entry_id: e.entry_id,
          posting_date: e.posting_date, account: e.account, cost_center: e.cost_center,
          vendor: e.vendor, description: e.description, amount_krw: e.amount_krw,
          prepared_by: e.prepared_by, approved_by: e.approved_by, posted_by: e.posted_by,
          detail: e.detail
        };
        lines.push(EXC_COLUMNS.map(function (c) { return csvCell(rec[c]); }).join(","));
      });
    });
    return lines.join("\r\n") + "\r\n";
  }
  function buildReportSummary(data, ruleId, severity) {
    var sc = data.severity_counts;
    var lines = ["[ICFR 내부통제 전표 테스트 요약]"];
    lines.push("대상 기간: " + data.date_from + " ~ " + data.date_to);
    lines.push("전표: " + data.total_entries + "건 · 예외 전표(고유) " + data.flagged_entries + "건 (예외율 " + data.exception_rate.toFixed(1) + "%) · 예외 발생 " + data.exception_count + "건 · 예외 금액 " + fmt(data.flagged_amount) + "원 / 전체 " + fmt(data.total_amount) + "원");
    lines.push("심각도: " + SEV_ORDER.map(function (k) { return SEV_LABEL[k] + " " + (sc[k] || 0) + "건"; }).join(" · "));
    lines.push("규칙별:");
    var shown = 0;
    RULES.forEach(function (rule) {
      if (ruleId && ruleId !== "all" && ruleId !== rule.id) return;
      if (severity && severity !== "all" && severity !== rule.severity) return;
      var n = (data.results[rule.id] || []).length;
      shown += n;
      lines.push("  - " + rule.id + " " + rule.name + " (" + SEV_LABEL[rule.severity] + "): " + n + "건");
    });
    var filters = [];
    if (ruleId && ruleId !== "all") filters.push("통제 " + ruleId);
    if (severity && severity !== "all") filters.push("심각도 " + (SEV_LABEL[severity] || severity));
    lines.push("필터: " + (filters.length ? filters.join(" · ") : "전체") + " (표시 예외 " + shown + "건)");
    lines.push("※ 합성 샘플 데이터 · 브라우저 로컬 계산(업로드 없음)");
    return lines.join("\n");
  }
  function downloadText(name, text, mime) {
    var blob = new Blob(["\ufeff" + text], { type: mime || "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  var templateBtn = $("templateBtn");
  if (templateBtn) templateBtn.addEventListener("click", function () {
    downloadText("sample_journal_template.csv", buildTemplateCsv(initialRows, 8));
    setStatus("샘플 전표 CSV 템플릿(sample_journal_template.csv)을 내려받았습니다 — 헤더와 8건 샘플 전표가 들어 있어 그대로 다시 업로드해 볼 수 있습니다.", "ok");
  });
  var exportExcBtn = $("exportExcBtn");
  if (exportExcBtn) exportExcBtn.addEventListener("click", function () {
    var suffix = state.rule === "all" ? "all" : state.rule;
    if (state.severity !== "all") suffix += "_" + state.severity;
    var n = 0;
    RULES.forEach(function (rule) {
      if (state.rule !== "all" && state.rule !== rule.id) return;
      if (state.severity !== "all" && state.severity !== rule.severity) return;
      n += (state.data.results[rule.id] || []).length;
    });
    downloadText("icfr_exceptions_" + suffix + ".csv", buildExceptionsCsv(state.data, state.rule, state.severity));
    setStatus("예외 건 " + n + "건을 icfr_exceptions_" + suffix + ".csv 로 내보냈습니다 (UTF-8 BOM — Excel에서 바로 열립니다).", "ok");
  });

  // ---------- v0.6: 테스트 리포트 요약 복사 ----------
  var copySummaryBtn = $("copySummaryBtn");
  function copyTextFallback(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "readonly");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch (err) { return false; }
  }
  if (copySummaryBtn) copySummaryBtn.addEventListener("click", function () {
    var text = buildReportSummary(state.data, state.rule, state.severity);
    var msg = $("copyMsg");
    function done(ok) {
      var line = (ok ? "요약을 클립보드에 복사했습니다 — 붙여넣기(Ctrl+V)로 메일·문서에 바로 사용할 수 있습니다." : "클립보드에 접근할 수 없습니다 — 아래 요약을 직접 선택해 복사하세요.");
      if (msg) msg.textContent = ok ? line : line + "\n" + text;
      setStatus(ok ? "테스트 리포트 요약(" + text.split("\n").length + "줄)을 복사했습니다." : "클립보드 복사 실패 — 요약을 화면에 표시했습니다.", ok ? "ok" : "err");
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(copyTextFallback(text)); });
    } else { done(copyTextFallback(text)); }
  });

  state.data = runAll(initialRows);
  render();
  setStatus("샘플 데이터 표시 중 — 같은 컬럼의 전표 CSV를 선택하거나 끌어다 놓으면 5개 통제 규칙을 브라우저에서 바로 실행합니다.", "");
})();
"""


def esc(v) -> str:
    return html.escape(str(v), quote=True)


def svg_donut(counts: dict[str, int], size: int = 200) -> str:
    cx = cy = size / 2
    r = 70
    sw = 26
    circ = 2 * math.pi * r
    total = sum(counts.get(k, 0) for k in SEVERITY_ORDER)
    out = [f'<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" role="img" '
           f'aria-label="심각도 분포 도넛 차트" xmlns="http://www.w3.org/2000/svg">']
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#f2f4f7" stroke-width="{sw}"/>')
    offset = 0.0
    for key in SEVERITY_ORDER:
        v = counts.get(key, 0)
        if not v or not total:
            continue
        dash = circ * v / total
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{SEVERITY_COLOR[key]}" '
            f'stroke-width="{sw}" stroke-dasharray="{dash:.2f} {circ - dash:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})"/>'
        )
        offset += dash
    out.append(f'<text x="{cx}" y="{cy + 2}" text-anchor="middle" font-size="30" font-weight="800" '
               f'fill="#101828">{total}</text>')
    out.append(f'<text x="{cx}" y="{cy + 22}" text-anchor="middle" font-size="11.5" '
               f'fill="#667085">예외 건수</text>')
    out.append("</svg>")
    return "".join(out)


def rule_exception_rates(data: dict) -> list[dict]:
    """v0.7: 통제 항목별 예외율 — 예외 건수 / 전체 전표 수 (브라우저 JS ruleRates 와 동일)."""
    total = max(1, data["total_entries"])
    out = []
    for rule in RULES:
        excs = data["results"][rule["id"]]
        affected = len({e["entry_id"] for e in excs})
        out.append({
            "rule_id": rule["id"], "name": rule["name"], "severity": rule["severity"],
            "exceptions": len(excs), "affected": affected,
            "rate": len(excs) / total * 100.0,
            "affected_rate": affected / total * 100.0,
        })
    return out


def rate_bar_svg(rate: float, width: int = 150, height: int = 12) -> str:
    """v0.7: 예외율 미니 막대 (0~100% 고정 스케일)."""
    p = max(0.0, min(100.0, rate))
    w = width * p / 100.0
    color = "#b42318" if p >= 20 else ("#f79009" if p >= 10 else "#2f5df5")
    return (
        f'<svg class="rate-bar" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="예외율 {rate:.1f}% 막대" xmlns="http://www.w3.org/2000/svg">'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="6" fill="#f2f4f7"/>'
        f'<rect x="0" y="0" width="{(max(w, 2.0) if p > 0 else 0.0):.1f}" height="{height}" rx="6" fill="{color}"/></svg>'
    )


def render_html(data: dict, rows: list[dict], dataset_label: str = "샘플(합성) 데이터") -> str:
    sc = data["severity_counts"]
    cards = f"""
    <section class="cards" id="cards">
      <div class="card"><p class="label">테스트 모집단</p><p class="value">{data['total_entries']}건</p><p class="sub">{esc(data['date_from'])} ~ {esc(data['date_to'])}</p></div>
      <div class="card"><p class="label">적용 통제 테스트</p><p class="value">{len(RULES)}개</p><p class="sub">전수 검사(full population)</p></div>
      <div class="card{' alert' if data['flagged_entries'] else ''}"><p class="label">예외 전표(고유)</p><p class="value">{data['flagged_entries']}건</p><p class="sub">예외율 {data['exception_rate']:.1f}%</p></div>
      <div class="card"><p class="label">예외 발생 건수</p><p class="value">{data['exception_count']}건</p><p class="sub">규칙별 합산(중복 포함)</p></div>
      <div class="card"><p class="label">예외 금액</p><p class="value">{data['flagged_amount']:,}원</p><p class="sub">전체 {data['total_amount']:,}원</p></div>
    </section>"""

    matrix_rows = []
    for rule in RULES:
        excs = data["results"][rule["id"]]
        status = '<span class="pill bad">예외 있음</span>' if excs else '<span class="pill good">이상 없음</span>'
        matrix_rows.append(
            f"<tr><td class='nowrap'><strong>{esc(rule['id'])}</strong></td>"
            f"<td><strong>{esc(rule['name'])}</strong><br><span style='color:#667085;font-size:12px'>{esc(rule['description'])}</span></td>"
            f"<td><code>{esc(rule['logic'])}</code></td>"
            f"<td><span class='sev {rule['severity']}'>{SEVERITY_LABEL[rule['severity']]}</span></td>"
            f"<td class='amount'>{len(excs)}</td><td>{status}</td></tr>"
        )

    rate_rows = []
    for rr in rule_exception_rates(data):
        rate_rows.append(
            f"<tr data-rate-rule='{esc(rr['rule_id'])}'>"
            f"<td class='nowrap'><strong>{esc(rr['rule_id'])}</strong></td>"
            f"<td>{esc(rr['name'])}</td>"
            f"<td><span class='sev {rr['severity']}'>{SEVERITY_LABEL[rr['severity']]}</span></td>"
            f"<td class='amount'>{rr['exceptions']}건</td><td class='amount'>{rr['affected']}건</td>"
            f"<td class='rate-cell'>{rate_bar_svg(rr['rate'])}<span class='rate-num'>{rr['rate']:.1f}%</span></td></tr>"
        )

    blocks = []
    for rule in RULES:
        excs = data["results"][rule["id"]]
        if not excs:
            continue
        rows_html = "".join(
            "<tr>"
            f"<td class='nowrap'><strong>{esc(e['entry_id'])}</strong></td>"
            f"<td class='nowrap'>{esc(e['posting_date'])}</td>"
            f"<td><span class='sev {rule['severity']}'>{SEVERITY_LABEL[rule['severity']]}</span></td>"
            f"<td>{esc(e['account'])}</td>"
            f"<td>{esc(e['vendor'])}</td>"
            f"<td class='amount'>{e['amount_krw']:,}원</td>"
            f"<td>{esc(e['description'])}</td>"
            f"<td class='nowrap'>{esc(e['prepared_by'])} / {esc(e['approved_by'])} / {esc(e['posted_by'])}</td>"
            f"<td>{esc(e['detail'])}</td>"
            "</tr>"
            for e in excs
        )
        blocks.append(
            f"<div class='rule-block' data-rule='{esc(rule['id'])}'>"
            f"<h3>{esc(rule['id'])} · {esc(rule['name'])} — {len(excs)}건</h3>"
            f"<p class='logic'>{esc(rule['description'])} ({esc(rule['logic'])})</p>"
            "<div class='table-wrap'><table><thead><tr>"
            "<th>전표번호</th><th>전기일</th><th>심각도</th><th>계정</th><th>거래처</th><th class='amount'>금액</th>"
            "<th>적요</th><th>작성/승인/전기</th><th>예외 사유</th>"
            "</tr></thead><tbody>" + rows_html + "</tbody></table></div></div>"
        )
    blocks_html = "\n".join(blocks) if blocks else (
        "<div class='empty-state' id='excEmpty' data-empty='true'>"
        "<p><span class='empty-title'>표시할 예외가 없습니다 — 필터 결과 0건</span>"
        "현재 필터(전체)에 해당하는 예외 건이 없습니다. 통제와 심각도 조합을 바꾸거나 필터를 초기화해 보세요.</p>"
        "<button type='button' class='btn' id='emptyClearBtn' data-clear-filters='1'>통제·심각도 필터 초기화</button></div>"
    )

    legend = "".join(
        f'<div class="sev-row"><span class="sev-dot" style="background:{SEVERITY_COLOR[k]}"></span>'
        f"<span><strong>{SEVERITY_LABEL[k]}</strong> <small>"
        f"{' · '.join(r['id'] for r in RULES if r['severity'] == k)}</small></span>"
        f'<span class="cnt">{sc.get(k, 0)}건</span></div>'
        for k in SEVERITY_ORDER
    )

    chips = f'<button type="button" class="chip active" data-rule="all">ALL ({data["exception_count"]})</button>'
    for rule in RULES:
        chips += (f'<button type="button" class="chip" data-rule="{rule["id"]}">'
                  f'{rule["id"]} ({len(data["results"][rule["id"]])})</button>')

    # 브라우저에서 실행할 규칙/설정을 그대로 내보낸다 (JS 와 Python 로직 동치성 유지)
    serializable = [{k: v for k, v in r.items() if k != "_date"} for r in rows]
    payload = json.dumps(serializable, ensure_ascii=False).replace("</", "<\\/")
    rules_json = json.dumps([{k: r[k] for k in ("id", "name", "description", "logic", "severity")} for r in RULES],
                            ensure_ascii=False).replace("</", "<\\/")
    thresholds_json = json.dumps(APPROVAL_THRESHOLDS, ensure_ascii=False)
    holidays_json = json.dumps(KR_PUBLIC_HOLIDAYS, ensure_ascii=False)
    js = (REPORT_JS
          .replace("__RULES_JSON__", rules_json)
          .replace("__THRESHOLDS_JSON__", thresholds_json)
          .replace("__NEAR_JSON__", repr(NEAR_THRESHOLD_RATIO))
          .replace("__EVIDENCE_MIN_JSON__", str(EVIDENCE_MIN_AMOUNT))
          .replace("__HOLIDAYS_JSON__", holidays_json))

    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ICFR 내부통제 전표 예외 리포트 — 샘플(합성) 데이터</title>
<style>{CSS}</style>
</head>
<body>
<header class="top">
  <div class="wrap">
    <p class="eyebrow">ICFR · Internal Control over Financial Reporting — Demo · v0.7</p>
    <h1>ICFR 내부통제 전표 이상치·SoD 점검 리포트 <span class="tag">샘플 데이터</span></h1>
    <p class="sub" id="subline">대상 기간 {esc(data['date_from'])} ~ {esc(data['date_to'])} · 전표 {data['total_entries']}건 전수 테스트 · 규칙 {len(RULES)}종 · <span class="tag">{esc(dataset_label)}</span></p>
  </div>
</header>
<main class="wrap">
{cards}
  <section class="panel">
    <h2>심각도(또는 위험 등급) 분포</h2>
    <div class="sev-wrap">
      <div id="severityDonut">{svg_donut(sc)}</div>
      <div class="sev-legend" id="severityLegend">{legend}</div>
    </div>
    <p class="note">심각도는 규칙별 위험 등급(높음 = 부정·중복·한도 우회 / 중간 = 증빙 / 낮음 = 주말 전기 단독)입니다. 실제 적용 시 회사 정책으로 조정하세요.</p>
  </section>
  <section class="panel">
    <div class="toolbar" style="margin-bottom:12px">
      <div id="ruleChips" style="display:flex;gap:8px;flex-wrap:wrap">{chips}</div>
      <div id="severityChips" role="group" aria-label="심각도별 예외 요약 카운트 칩" style="display:flex;gap:8px;flex-wrap:wrap"></div>
      <button type="button" class="btn ghost" id="clearFiltersBtn" title="통제 필터와 심각도 필터를 한 번에 모두 전체로 되돌립니다">필터 초기화 (통제·심각도)</button>
      <div class="dropzone" id="dropZone" data-dropzone="csv">
        <span>전표 CSV를 여기로 끌어다 놓거나 (페이지 어디에나 드롭 가능)</span>
        <button type="button" class="btn" id="csvPickBtn">CSV 파일 선택</button>
        <button type="button" class="btn ghost" id="resetBtn" title="불러온 CSV를 버리고 초기 샘플(합성) 전표로 되돌립니다">샘플 데이터로 초기화</button>
        <button type="button" class="btn ghost" id="templateBtn" title="헤더와 합성 샘플 전표 8건이 든 CSV를 내려받아 바로 다시 업로드해 볼 수 있습니다">샘플 전표 CSV 다운로드</button>
        <button type="button" class="btn ghost" id="exportExcBtn" title="현재 필터의 예외 건만 UTF-8 BOM CSV로 내보냅니다">예외 건 CSV 내보내기</button>
        <button type="button" class="btn ghost" id="copySummaryBtn" title="현재 필터 기준 테스트 리포트 요약을 클립보드로 복사합니다">테스트 리포트 요약 복사</button>
        <button type="button" class="btn ghost" id="printBtn">인쇄 / PDF 저장</button>
        <input type="file" id="csvInput" class="sr-only" accept=".csv,text/csv" aria-label="전표 CSV 파일 선택">
      </div>
    </div>
    <p class="filter-summary" id="filterSummary" role="status" aria-live="polite"></p>
    <p class="status" id="csvStatus">샘플 데이터 표시 중 — 같은 컬럼의 전표 CSV를 선택하거나 끌어다 놓으면 5개 통제 규칙을 브라우저에서 바로 실행합니다.</p>
    <p class="drop-hint" id="dropHint">.csv 전표 파일을 이 영역 또는 페이지 어디에나 끌어다 놓으면 브라우저 안에서 바로 검증·재실행합니다 (파일은 어디로도 전송되지 않음).</p>
    <div class="csv-error" id="csvError" role="alert" hidden></div>
    <p class="copy-msg" id="copyMsg" role="status" aria-live="polite"></p>
    <div class="table-wrap" style="margin-top:12px">
      <table>
        <thead><tr><th>ID</th><th>통제명</th><th>테스트 논리</th><th>심각도</th><th class="amount">예외 건수</th><th>판정</th></tr></thead>
        <tbody id="matrixBody">{''.join(matrix_rows)}</tbody>
      </table>
    </div>
    <p class="note">모든 수치는 합성(synthetic) 샘플 데이터에서 생성된 데모 결과입니다.</p>
  </section>
  <section class="panel">
    <h2>통제 항목별 예외율</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>통제</th><th>통제명</th><th>심각도</th><th class="amount">예외 건수</th><th class="amount">예외 전표(고유)</th><th>예외율 (미니 막대)</th></tr></thead>
        <tbody id="ruleRateBody">{''.join(rate_rows)}</tbody>
      </table>
    </div>
    <p class="note">예외율 = 통제별 예외 건수 ÷ 전체 전표 수. 막대는 0~100% 고정 스케일(파랑 &lt;10% · 주황 10~20% · 빨강 ≥20%). 같은 전표가 여러 통제에 걸리면 통제별 건수에는 각각 중복 포함됩니다.</p>
  </section>
  <section class="panel">
    <h2>예외 상세</h2>
    <div id="excBlocks">
    {blocks_html}
    </div>
  </section>
  <section class="panel">
    <h2>테스트 방법론</h2>
    <ul style="margin:0;padding-left:18px;font-size:13px;color:#344054">
      <li><strong>모집단</strong>: 테스트 기간의 전체 전표(전수 검사). 표본 추출 없음.</li>
      <li><strong>CT-01 직무분리(SoD)</strong>: 작성자·승인자·전기자 중 둘 이상이 동일인인 전표를 예외로 본다.</li>
      <li><strong>CT-02 주말·공휴일 전기</strong>: 토·일요일 및 공휴일 전기 전표를 예외로 본다.</li>
      <li><strong>CT-03 중복 전표</strong>: 거래처·금액·전기일이 같은 조합이 2건 이상이면 구성 전표 모두 예외로 본다.</li>
      <li><strong>CT-04 승인 한도 우회</strong>: 금액별 필요 승인 단계(LEVEL 1 &lt; 500만 원 ≤ LEVEL 2 &lt; 2,000만 원 ≤ LEVEL 3)보다 낮은 승인,
        또는 다음 임계값의 90% 이상~미만 금액(분할 승인 의심)을 예외로 본다.</li>
      <li><strong>CT-05 증빙 미첨부</strong>: 10만 원 이상 전표 중 증빙 첨부가 N인 경우 예외로 본다.</li>
    </ul>
    <p class="note">임계값·공휴일 목록·증빙 기준은 데모용 설정이며, 실제 적용 시 회사 정책·공휴일 데이터로 교체해야 합니다. CSV 파일 선택 기능은 브라우저 안에서만 동작하며 어디로도 파일을 보내지 않습니다. <strong>샘플 전표 CSV 다운로드</strong> 버튼으로 헤더와 샘플 전표가 든 CSV를 받아 바로 다시 업로드해 볼 수 있고, <strong>예외 건 CSV 내보내기</strong> 버튼으로 현재 필터의 예외 건만 UTF-8 BOM CSV로 내려받을 수 있습니다. <strong>테스트 리포트 요약 복사</strong> 버튼은 현재 필터 기준 요약을 클립보드로 복사합니다.</p>
  </section>
  {related_demos_nav("icfr-control-tester")}
  <footer>
    <p>이 리포트는 <code>scripts/run_control_tests.py</code> 가 <code>data/sample_journal.csv</code> 로부터 자동 생성했습니다(표준 라이브러리만 사용). 데이터는 합성 샘플이며 실존 회사·거래·개인 정보를 포함하지 않습니다. <strong>샘플 전표 CSV 다운로드</strong>와 <strong>예외 건 CSV 내보내기</strong> 버튼을 제공하며, <strong>인쇄 / PDF 저장</strong> 버튼으로 브라우저 인쇄 대화상자에서 감사 제출용 PDF로 내보낼 수 있습니다.</p>
  </footer>
</main>
<script id="initialJournal" type="application/json">{payload}</script>
<div class="drop-overlay" id="dropOverlay" hidden aria-hidden="true"><div class="drop-overlay-box">전표 CSV 파일을 놓으면 바로 불러옵니다 (.csv)</div></div>
<script>{js}</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ICFR 내부통제 전표 테스트: CSV를 읽어 터미널 요약과 docs/index.html 리포트를 생성합니다.",
    )
    parser.add_argument("--input", "-i", default=str(DEFAULT_INPUT),
                        help="전표 CSV 경로 (기본: data/sample_journal.csv)")
    parser.add_argument("--output", "-o", default=str(DEFAULT_OUTPUT),
                        help="HTML 리포트 출력 경로 (기본: docs/index.html)")
    parser.add_argument("--no-html", action="store_true", help="HTML 리포트 생성 생략")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    in_path = Path(args.input)
    out_path = Path(args.output)
    try:
        rows = load_journal(in_path)
        data = run_all_tests(rows)
    except TestError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2

    print_summary(data, in_path)

    if not args.no_html:
        try:
            doc = render_html(data, rows)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(doc, encoding="utf-8")
        except OSError as exc:
            print(f"오류: HTML 리포트를 쓸 수 없습니다: {out_path} ({exc})", file=sys.stderr)
            return 2
        print(f"HTML 리포트 생성: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
