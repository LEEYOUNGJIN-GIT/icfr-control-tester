#!/usr/bin/env python3
"""ICFR·내부통제 전표 이상치 자동 점검 데모 (표준 라이브러리만 사용).

`data/sample_journal.csv` (합성 샘플)에 5개 통제 테스트를 수행하고,
터미널 요약과 함께 `docs/index.html` 예외 리포트를 생성한다.

통제 테스트
  CT-01 직무분리(SoD) 위반       — 작성자·승인자·전기자 중복
  CT-02 주말·공휴일 전기          — 비영업일에 전기된 전표
  CT-03 중복 전표(중복 매입)      — 거래처·금액·전기일 동일 조합
  CT-04 승인 한도 우회            — 승인 단계 부족 / 임계값 직전(90% 이상) 금액
  CT-05 증빙 미첨부               — 10만 원 이상 전표의 증빙 N

사용 예:
    python3 scripts/run_control_tests.py
    python3 scripts/run_control_tests.py --input data/sample_journal.csv --output docs/index.html
"""
from __future__ import annotations

import argparse
import csv
import html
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

RULES = [
    {
        "id": "CT-01",
        "name": "직무분리(SoD) 위반",
        "description": "전표 작성자·승인자·전기자 중 둘 이상이 같은 사람인지 검사",
        "logic": "prepared_by = approved_by 또는 approved_by = posted_by 또는 prepared_by = posted_by",
    },
    {
        "id": "CT-02",
        "name": "주말·공휴일 전기",
        "description": "토·일요일 또는 공휴일에 전기된 전표 검사",
        "logic": "posting_date.weekday() ∈ {토, 일} 또는 공휴일 목록",
    },
    {
        "id": "CT-03",
        "name": "중복 전표(중복 매입)",
        "description": "거래처·금액·전기일이 모두 같은 전표가 2건 이상인지 검사",
        "logic": "(vendor_id, amount_krw, posting_date) 그룹 크기 ≥ 2",
    },
    {
        "id": "CT-04",
        "name": "승인 한도 우회",
        "description": "금액 대비 승인 단계가 부족하거나, 승인 임계값의 90% 이상~미만 구간에 걸린 전표 검사",
        "logic": "required_level > approval_level 또는 threshold × 0.9 ≤ amount < threshold",
    },
    {
        "id": "CT-05",
        "name": "증빙 미첨부",
        "description": "10만 원 이상 전표 중 증빙 첨부가 N인 전표 검사",
        "logic": "evidence_attached = 'N' and amount_krw ≥ 100,000",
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
                raise TestError(f"CSV에 필요한 컬럼이 없습니다: {', '.join(missing)}")
            rows: list[dict] = []
            for line_no, raw in enumerate(reader, start=2):
                if not raw or not (raw.get("entry_id") or "").strip():
                    continue
                row = {k: (raw.get(k) or "").strip() for k in REQUIRED_COLUMNS}
                try:
                    row["amount_krw"] = int(float(row["amount_krw"].replace(",", "")))
                except ValueError as exc:
                    raise TestError(
                        f"{path.name} {line_no}행: amount_krw 가 숫자가 아닙니다: {raw.get('amount_krw')!r}"
                    ) from exc
                try:
                    row["approval_level"] = int(row["approval_level"])
                except ValueError as exc:
                    raise TestError(
                        f"{path.name} {line_no}행: approval_level 이 정수가 아닙니다: {raw.get('approval_level')!r}"
                    ) from exc
                try:
                    row["_date"] = date.fromisoformat(row["posting_date"])
                except ValueError as exc:
                    raise TestError(
                        f"{path.name} {line_no}행: posting_date 형식(YYYY-MM-DD) 오류: {row['posting_date']!r}"
                    ) from exc
                rows.append(row)
    except OSError as exc:
        raise TestError(f"CSV를 읽을 수 없습니다: {path} ({exc})") from exc

    if not rows:
        raise TestError(f"CSV에 전표 데이터가 없습니다: {path}")
    return rows


# ---------------------------------------------------------------------------
# 통제 테스트
# ---------------------------------------------------------------------------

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
.rule-block{margin-top:14px}
.rule-block h3{margin:0 0 6px;font-size:13px;color:#3538cd}
.rule-block .logic{margin:0 0 8px;font-size:12px;color:#667085}
.note{margin:10px 0 0;font-size:12px;color:#667085}
footer{color:#667085;font-size:12px}
code{background:#f2f4f7;border-radius:4px;padding:1px 5px;font-size:12px}
"""


def esc(v) -> str:
    return html.escape(str(v), quote=True)


def render_html(data: dict) -> str:
    cards = f"""
    <section class="cards">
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
            f"<td class='amount'>{len(excs)}</td><td>{status}</td></tr>"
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
            f"<div class='rule-block'>"
            f"<h3>{esc(rule['id'])} · {esc(rule['name'])} — {len(excs)}건</h3>"
            f"<p class='logic'>{esc(rule['description'])} ({esc(rule['logic'])})</p>"
            "<div class='table-wrap'><table><thead><tr>"
            "<th>전표번호</th><th>전기일</th><th>계정</th><th>거래처</th><th class='amount'>금액</th>"
            "<th>적요</th><th>작성/승인/전기</th><th>예외 사유</th>"
            "</tr></thead><tbody>" + rows_html + "</tbody></table></div></div>"
        )

    blocks_html = "\n".join(blocks) if blocks else "<p class='note'>예외가 발견되지 않았습니다.</p>"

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
    <p class="eyebrow">ICFR · Internal Control over Financial Reporting — Demo</p>
    <h1>ICFR 내부통제 전표 이상치·SoD 점검 리포트 <span class="tag">샘플 데이터</span></h1>
    <p class="sub">대상 기간 {esc(data['date_from'])} ~ {esc(data['date_to'])} · 전표 {data['total_entries']}건 전수 테스트 · 규칙 {len(RULES)}종</p>
  </div>
</header>
<main class="wrap">
{cards}
  <section class="panel">
    <h2>통제별 테스트 결과</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>ID</th><th>통제명</th><th>테스트 논리</th><th class="amount">예외 건수</th><th>판정</th></tr></thead>
        <tbody>{''.join(matrix_rows)}</tbody>
      </table>
    </div>
    <p class="note">모든 수치는 합성(synthetic) 샘플 데이터에서 생성된 데모 결과입니다.</p>
  </section>
  <section class="panel">
    <h2>예외 상세</h2>
    {blocks_html}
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
    <p class="note">임계값·공휴일 목록·증빙 기준은 데모용 설정이며, 실제 적용 시 회사 정책·공휴일 데이터로 교체해야 합니다.</p>
  </section>
  <footer>
    <p>이 리포트는 <code>scripts/run_control_tests.py</code> 가 <code>data/sample_journal.csv</code> 로부터 자동 생성했습니다(표준 라이브러리만 사용). 데이터는 합성 샘플이며 실존 회사·거래·개인 정보를 포함하지 않습니다.</p>
  </footer>
</main>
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
            doc = render_html(data)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(doc, encoding="utf-8")
        except OSError as exc:
            print(f"오류: HTML 리포트를 쓸 수 없습니다: {out_path} ({exc})", file=sys.stderr)
            return 2
        print(f"HTML 리포트 생성: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
