# icfr-control-tester

> **ICFR·내부통제 전표 이상치 · SoD(직무분리) 위반 자동 점검 데모** — 표준 라이브러리만 쓰는 zero-dependency 데모

[![Demo](https://img.shields.io/badge/demo-GitHub%20Pages-6366f1)](https://leeyoungjin-git.github.io/icfr-control-tester/)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Dependencies](https://img.shields.io/badge/dependencies-none-12b76a)
![Data](https://img.shields.io/badge/data-synthetic%20only-12b76a)
![Tests](https://img.shields.io/badge/tests-unittest%2050%20passing-12b76a)

**라이브 데모** → <https://leeyoungjin-git.github.io/icfr-control-tester/>
*(GitHub Pages — `main` 브랜치 `/docs` 폴더에서 자동 배포. `python3 scripts/run_control_tests.py` 로 `docs/index.html` 을 다시 만들고 커밋하면 사이트에 반영됩니다.)*

### v0.3 — 브라우저에서 바로 돌리는 통제 테스트

| 기능 | 설명 |
|---|---|
| **통제 필터 칩** | `ALL` / `CT-01`~`CT-05` 칩으로 선택한 통제의 예외 상세만 표시 |
| **심각도 분포 도넛** | 규칙별 심각도(높음 3 · 중간 1 · 낮음 1)를 인라인 SVG 도넛 + 범례로 표시 |
| **전표 CSV 업로드 (브라우저 내 실행)** | 같은 컬럼의 전표 CSV를 고르거나 드롭하면 5개 통제 규칙을 JavaScript로 재실행 (서버 전송 0) |
| **테스트** | `python3 -m unittest discover -s tests` — 23개 테스트 (5개 규칙 예외 탐지 · 파싱 오류 · HTML 렌더 · v0.4 인쇄/관련 데모) |

### v0.4 — 인쇄 / PDF 저장 + Related Open-Source Demos

| 기능 | 설명 |
|---|---|
| **인쇄 / PDF 저장 버튼** | 툴바의 `인쇄 / PDF 저장` 버튼이 브라우저 인쇄 대화상자를 엽니다. `@media print` 에서 툴바·관련 데모 바를 숨겨 감사 제출용 PDF 보고서를 1클릭으로 뽑을 수 있습니다 |
| **Related Open-Source Demos 바닥글** | 같은 시리즈의 공개 데모 6종 상호 링크 (현재 페이지는 `aria-current` 로 표시) |
| **모바일 보정** | ≤480px 폭에서 툴바·드롭존이 줄바꿈되고 제목·카드 크기를 조정해 가로 스크롤이 없습니다 |

### v0.5 — 샘플 전표 CSV 템플릿 + 예외 건 CSV 내보내기

| 기능 | 설명 |
|---|---|
| **샘플 전표 CSV 다운로드** | 툴바의 `샘플 전표 CSV 다운로드` 버튼이 헤더 + 합성 샘플 전표 8건을 브라우저 안에서 `sample_journal_template.csv` 로 만들어 내려받습니다. 받은 파일을 그대로 다시 업로드해 5개 통제 규칙이 도는지 바로 확인할 수 있습니다 |
| **예외 건 CSV 내보내기** | `예외 건 CSV 내보내기` 버튼이 현재 필터(전체 또는 선택한 `CT-0x`)의 예외 건만 UTF-8 BOM CSV(`icfr_exceptions_all.csv` / `icfr_exceptions_CT-01.csv` …)로 내려받습니다. 규칙·심각도·전표번호·전기일·계정·거래처·금액·작성/승인/전기·예외 사유 열이 들어 있어 Excel·감사 워킹페이퍼에서 바로 검토할 수 있습니다 |
| **테스트** | `python3 -m unittest discover -s tests` — 28개 테스트 (v0.5 템플릿·예외 내보내기 5개 포함) |

### v0.6 — 심각도 요약 칩 + 리포트 요약 복사 + CSV 오류 안내 강화

| 기능 | 설명 |
|---|---|
| **심각도 요약 카운트 칩** | `높음 (9)` · `중간 (2)` · `낮음 (3)` 칩을 누르면 해당 심각도의 예외 블록만 표시됩니다. 같은 칩을 다시 누르면 전체로 토글됩니다 (통제 필터와 함께 적용) |
| **테스트 리포트 요약 복사** | `테스트 리포트 요약 복사` 버튼이 현재 필터 기준 요약(대상 기간 · 전표/예외/예외율/예외 금액 · 심각도별 · 규칙별 건수)을 클립보드로 복사합니다. 클립보드가 막힌 환경에서는 요약을 화면에 표시합니다 |
| **CSV 업로드 오류 안내 강화** | 빈 파일 · 세미콜론 구분 · 헤더만 있는 경우 · 필수 컬럼 누락(누락 컬럼 · 받은 헤더 · 필요 16개 컬럼) · 숫자/정수/날짜 오류(해당 행 번호 · 컬럼명 · 고치는 예시)를 오류 상자(`#csvError`)에 보여 주고, 기존 데이터는 그대로 유지합니다 |
| **테스트** | `python3 -m unittest discover -s tests` — 32개 테스트 (v0.6 심각도 칩·요약 복사·오류 안내 4개 포함) |

### v0.7 — 통제 항목별 예외율 + 필터 초기화 + 빈 상태 안내 + 전체 화면 드롭

| 기능 | 설명 |
|---|---|
| **통제 항목별 예외율 요약 테이블** | `통제 항목별 예외율` 패널이 CT-01~CT-05 각각의 예외 건수 · 예외 전표(고유) · 예외율(%)을 미니 막대(SVG, 0~100% 고정 스케일 — 파랑 <10% · 주황 10~20% · 빨강 ≥20%)와 함께 보여 줍니다. 필터·CSV 업로드 때마다 다시 계산됩니다 |
| **통제·심각도 필터 한 번에 초기화** | 툴바의 `필터 초기화 (통제·심각도)` 버튼이 두 필터를 동시에 `all` 로 되돌립니다. 필터가 모두 전체일 때는 버튼이 비활성화되고, `현재 필터` 요약 줄에 표시 예외 건수가 나옵니다 |
| **필터 0건 빈 상태 안내** | 선택한 통제·심각도 조합에 예외가 0건이면 현재 필터 설명과 함께 `통제·심각도 필터 초기화` 버튼이 있는 빈 상태 상자(`#excEmpty`)를 보여 줍니다 |
| **페이지 어디에나 전표 CSV 드래그 앤 드롭** | 창 어디에나 `.csv` 를 끌어다 놓으면 전체 화면 드롭 오버레이(`#dropOverlay`)가 뜨고, 놓으면 브라우저 안에서 5개 통제 규칙을 다시 실행합니다. `.csv` 가 아닌 파일은 오류로 안내하고, 초기화 버튼은 `샘플 데이터로 초기화`로 정리했습니다 |
| **테스트** | `python3 -m unittest discover -s tests` — 37개 테스트 (v0.7 예외율·빈 상태·드롭 5개 포함) |

### v0.8 — 규칙 설정 외부화(`config/rules.json`) + ERP 전표 CSV 스키마 + 전기 대비 신규·해소·반복

| 기능 | 설명 |
|---|---|
| **규칙 설정 외부화** | 하드코딩돼 있던 승인 한도 임계값·근접 비율(0.90)·증빙 기준(10만 원)·중복 최소 건수(2)·공휴일 목록·규칙 메타데이터를 `config/rules.json` 으로 분리했습니다. 기본값은 v0.7 과 동일하며 `--config <파일>` 로 회사 정책별 설정을 지정해 실행할 수 있습니다. 설정이 잘못되면 어떤 키가 문제인지 알려 주고 종료코드 2로 멈춥니다. 브라우저 재실행(JS)도 같은 설정 파일의 값을 그대로 내려받아 동일하게 계산합니다 |
| **ERP 전표 CSV 매핑 스키마** | [docs/ERP_CSV_SCHEMA.md](docs/ERP_CSV_SCHEMA.md) — 표준 16컬럼 정의, **더존**(Smart A·iCUBE·ERP 10)과 **SAP**(BKPF·BSEG: `BELNR`·`BUDAT`·`HKONT`·`DMBTR`·`LIFNR`·`KOSTL` 등) 전표 추출 CSV를 표준 입력 CSV로 옮기는 컬럼 매핑·예시·변환 체크리스트 |
| **전기 대비 신규 · 해소 · 반복** | `--prior-input <전기 CSV>` 로 이전 기간 전표를 함께 넣으면 규칙별 **예외 지문(fingerprint)** 을 대조해 당기 예외를 **신규(New)** · **반복(Recurring)** 로 표시하고, 전기에는 있었는데 당기에 없는 예외를 **해소(Resolved)** 로 보여 줍니다. 통제별 전기→당기 건수·판정표, 신규/반복/해소 목록이 리포트 패널과 터미널 요약·복사 요약에 추가됩니다. 샘플 전기 CSV `data/sample_journal_prior.csv`(합성 22건)로 바로 확인할 수 있습니다 — 샘플 기준 신규 4 · 반복 10 · 해소 6 |
| **테스트** | `python3 -m unittest discover -s tests` — 50개 테스트 (v0.8 설정 외부화·전기 비교·ERP 스키마 문서 13개 포함) |

**빠른 시작** — 표준 라이브러리만 사용, 설치할 것 없음:

```bash
python3 scripts/run_control_tests.py               # data/sample_journal.csv → docs/index.html
python3 scripts/run_control_tests.py --prior-input data/sample_journal_prior.csv   # 전기 대비 비교 포함
python3 scripts/run_control_tests.py --config config/rules.json                    # 규칙 설정 지정
python3 -m unittest discover -s tests              # 50개 테스트
```

---

## 무엇을 보여 주나요?

내부회계관리제도(ICFR) 점검에서 반복되는 **전표 단위 통제 테스트**를
작은 파이썬 스크립트 하나로 재현한 데모입니다.

- 전표 CSV(합성 40건)에 **5개 통제 테스트**를 전수 수행합니다.
- 결과를 **터미널 요약**과 **단독 HTML 예외 리포트**(`docs/index.html`)로 냅니다.
- 리포트에는 통제별 판정표, 예외 상세(전표번호·전기일·계정·거래처·금액·작성/승인/전기자·사유),
  테스트 방법론이 담깁니다.

| 통제 ID | 통제명 | 테스트 논리 |
|---|---|---|
| **CT-01** | 직무분리(SoD) 위반 | `prepared_by = approved_by` 또는 `approved_by = posted_by` 또는 `prepared_by = posted_by` |
| **CT-02** | 주말·공휴일 전기 | 전기일이 토·일요일 또는 공휴일 |
| **CT-03** | 중복 전표(중복 매입) | `(vendor_id, amount_krw, posting_date)` 조합이 2건 이상 |
| **CT-04** | 승인 한도 우회 | 승인 단계 부족(`required_level > approval_level`) **또는** 임계값의 90% 이상~미만 금액(분할 승인 의심) |
| **CT-05** | 증빙 미첨부 | 10만 원 이상 전표 중 `evidence_attached = N` |

샘플 데이터에는 각 통제에 걸리는 전표가 **의도적으로 심어져** 있어, 실행 즉시
"무엇을 어떻게 잡아내는지"를 확인할 수 있습니다.

---

## 빠른 시작

```bash
# 1) 샘플 전표로 즉시 실행 (설치할 것 없음 — 표준 라이브러리만 사용)
python3 scripts/run_control_tests.py

# 2) 경로 지정
python3 scripts/run_control_tests.py \
  --input data/sample_journal.csv \
  --output docs/index.html
```

실행 결과(샘플 데이터, 2026-12-23 기준):

```text
[통제별 결과]
  CT-01 직무분리(SoD) 위반       예외  3건   ⚠ 예외
  CT-02 주말·공휴일 전기          예외  3건   ⚠ 예외
  CT-03 중복 전표(중복 매입)       예외  2건   ⚠ 예외
  CT-04 승인 한도 우회           예외  4건   ⚠ 예외
  CT-05 증빙 미첨부             예외  2건   ⚠ 예외
...
요약: 통제 5개 중 예외 발생 5개 · 예외 전표 14건 / 40건 (35.0%)
HTML 리포트 생성: docs/index.html
```

- 종료코드: `0` 정상, `2` 입력·컬럼 오류 (몇 행 몇 열이 문제인지 stderr에 출력)

---

## 입력 데이터 스키마 (`data/sample_journal.csv`)

| 컬럼 | 설명 | 예시 |
|---|---|---|
| `entry_id` | 전표번호 | `JE-2026-0001` |
| `posting_date` | 전기일 (YYYY-MM-DD) | `2026-11-05` |
| `period` | 회계기간 | `2026-11` |
| `je_type` | 분개 유형 (`AP`/`JV`) | `AP` |
| `account_code` / `account_name` | 계정 코드 / 계정명 | `6600` / `외주용역비` |
| `cost_center` | 코스트센터 | `CC-200 영업` |
| `vendor_id` / `vendor_name` | 거래처 코드 / 거래처명 | `V-1004` / `세종인쇄` |
| `description` | 적요 | `시스템 운영 외주 용역` |
| `amount_krw` | 금액(원) | `5674000` |
| `prepared_by` | 작성자 | `E1002` |
| `approved_by` | 승인자 | `E1007` |
| `posted_by` | 전기자 | `E1010` |
| `approval_level` | 적용 승인 단계 (1/2/3) | `2` |
| `evidence_attached` | 증빙 첨부 여부 (`Y`/`N`) | `Y` |

**승인 한도 정책(데모 기본값, `config/rules.json`)** — `settings.approval_thresholds` 에서 수정

| 금액 구간 | 필요 승인 단계 |
|---|---|
| 500만 원 미만 | LEVEL 1 |
| 500만 원 이상 ~ 2,000만 원 미만 | LEVEL 2 이상 |
| 2,000만 원 이상 | LEVEL 3 |

- **분할 승인 의심 구간**: 다음 임계값의 90% 이상 ~ 임계값 미만 (`settings.near_threshold_ratio = 0.90`)
- **공휴일 목록**: `holidays` (데모 기간 중심 목록 → 실무에서는 공휴일 데이터로 교체)
- **증빙 기준 금액**: `settings.evidence_min_amount_krw = 100000`
- **중복 최소 건수**: `settings.duplicate_min_count = 2`
- **SoD 역할 쌍**: `settings.sod_pairs` (작성자-승인자 · 승인자-전기자 · 작성자-전기자)
- ERP(더존·SAP) 전표 추출 CSV를 표준 16컬럼으로 바꾸는 방법은 [docs/ERP_CSV_SCHEMA.md](docs/ERP_CSV_SCHEMA.md) 를 참고하세요.

> ⚠ `data/sample_journal.csv` 는 **합성(synthetic) 데이터**입니다. 실존 회사·계좌·거래처·세금 정보를
> 포함하지 않으며, 금액·이름·코드는 모두 데모용으로 지어낸 값입니다.

---

## 프로젝트 구조

```text
icfr-control-tester/
├── config/
│   └── rules.json                   # v0.8 규칙 설정 (임계값·근접 비율·증빙 기준·공휴일·규칙 메타)
├── data/
│   ├── sample_journal.csv           # 합성 전표 40건 (통제 예외 시드 포함)
│   └── sample_journal_prior.csv     # 합성 전기 전표 22건 (전기 대비 비교 데모)
├── scripts/
│   └── run_control_tests.py         # 5개 통제 테스트 + HTML 리포트 (stdlib only)
├── docs/
│   ├── index.html                   # 생성된 예외 리포트 (GitHub Pages 루트)
│   └── ERP_CSV_SCHEMA.md            # 더존·SAP 전표 CSV → 표준 16컬럼 매핑 스키마
├── tests/
│   └── test_controls.py             # 단위 테스트 50개
├── .gitignore
└── README.md
```

---

## 무엇을 검증하는 도구인가요 (도메인 관점)

- **직무분리(SoD)** — 작성·승인·전기가 한 사람에게 몰리면 내부통제가 무너집니다.
  스크립트는 세 역할의 중복 조합을 모두 검사합니다.
- **기간 마감 통제** — 주말·공휴일 전기는 마감 조작이나 일괄 처리의 신호일 수 있어 별도로 봅니다.
- **중복 지급** — 같은 거래처·금액·전기일의 전표가 두 번 생기면 중복 매입(이중 지급) 위험입니다.
- **승인 한도 우회** — 큰 건을 쪼개거나 한도 직전 금액으로 승인 단계를 피하는 패턴을 잡습니다.
- **증빙** — 적격 증빙 없는 지출은 감사 지적 1순위입니다.

실무 확장 아이디어:

| 확장 | 내용 |
|---|---|
| 규칙 설정 외부화 | `config/rules.json` 으로 임계값·공휴일·증빙 기준 분리 (v0.8 구현 완료) |
| ERP 연동 | SAP·더존 등에서 전표 추출 CSV를 그대로 `--input` 으로 투입 (매핑 스키마 `docs/ERP_CSV_SCHEMA.md`) |
| 예외 워크플로 | 예외 전표별 담당자·조치상태·재검토일 추적 (`exceptions.csv`) |
| 표본·전수 모드 | 대용량은 표본 추출(MUS 등) 옵션 추가 |
| 리포트 확장 | PDF 인쇄용 스타일(v0.4 내장), 통제별 추이 비교, 전기 대비 신규 예외 강조 (v0.8 구현 완료) |

---

## 관련 오픈소스 데모 (Related Open-Source Demos)

같은 시리즈의 무의존(zero-dependency) 공개 데모 6종입니다 — 모두 GitHub Pages에서 바로 열립니다.

| 데모 | 한 줄 소개 |
|---|---|
| [G2B·B2B KPI Dashboard](https://leeyoungjin-git.github.io/g2b-b2b-kpi-template/) | 주간 KPI·실적 대시보드 템플릿 |
| **ICFR Control Tester** (이 저장소) | 전표 이상치·SoD 내부통제 테스트 |
| [Cognitive Ledger](https://leeyoungjin-git.github.io/cognitive-ledger/) | 의사결정 감사로그·인지편향 분석 |
| [Personal Stress Engine](https://leeyoungjin-git.github.io/personal-stress-engine/) | 금리·환율·물가 → 현금흐름 스트레스 테스트 |
| [Sākṣin Motion Diff](https://leeyoungjin-git.github.io/saksin-motion-diff/) | 프라이버시 우선 모션 델타 라이브러리 |
| [Yoga Pose Check PoC](https://leeyoungjin-git.github.io/yoga-pose-check-poc/) | 온디바이스 요가 자세 각도 PoC |

---

## 라이선스 / 주의

- MIT License — [LICENSE](LICENSE)
- 샘플 데이터는 전부 합성이며 실존 기업·개인 정보가 없습니다.
- 본 데모는 ICFR 점검 자동화의 개념 검증용이며, 공인 감사 의견이나 법적 결론을 제공하지 않습니다.
