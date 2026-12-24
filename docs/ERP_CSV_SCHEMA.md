# ERP 전표 추출 CSV → 표준 입력 CSV 매핑 스키마

> 대상: `icfr-control-tester` 의 5개 통제 규칙(CT-01~CT-05)에 넣을 **표준 전표 CSV(16컬럼)** 를
> **더존(Smart A / iCUBE / ERP 10)** 이나 **SAP(S/4HANA · ECC)** 에서 내보낸 전표(분개) 데이터로 만드는 방법.
> 모든 예시는 **합성(synthetic)** 이며 실존 회사·거래·개인 정보를 포함하지 않습니다.

---

## 1. 표준 입력 CSV — 16개 필수 컬럼

헤더 이름은 아래 영문 소문자 그대로여야 합니다(대소문자·공백 구분). 인코딩은 **UTF-8(또는 UTF-8 BOM)**, 구분자는 **쉼표(,)**, 한 행 = 전표 1건입니다.

| # | 컬럼 | 필수 | 형식 | 설명 | 변환 예 |
|---|---|---|---|---|---|
| 1 | `entry_id` | ✔ | 문자열(공백 불가) | 전표번호. 비어 있으면 해당 행은 건너뜀 | `JE-2026-0001` |
| 2 | `posting_date` | ✔ | `YYYY-MM-DD` (실제 달력 날짜) | 전기일 | `2026-11-05` |
| 3 | `period` | ✔ | `YYYY-MM` | 회계 기간(귀속 월) | `2026-11` |
| 4 | `je_type` | ✔ | 문자열 | 전표 유형(AP·JV·GL 등) | `AP` |
| 5 | `account_code` | ✔ | 문자열 | 계정 코드(앞자리 0 유지) | `6400` |
| 6 | `account_name` | ✔ | 문자열 | 계정 과목명 | `지급수수료` |
| 7 | `cost_center` | ✔ | 문자열 | 원가부문·코스트센터(코드+이름 또는 코드) | `CC-200 영업` |
| 8 | `vendor_id` | ✔ | 문자열 | 거래처 코드(앞자리 0 유지) | `V-1004` |
| 9 | `vendor_name` | ✔ | 문자열 | 거래처명 | `세종인쇄` |
| 10 | `description` | ✔ | 문자열 | 적요(줄바꿈은 공백으로) | `시스템 운영 외주 용역` |
| 11 | `amount_krw` | ✔ | 정수(원, 쉼표 허용) | 전표 금액(원화). 음수·차변/대변 부호는 절대값 또는 정책에 맞게 통일 | `5674000` |
| 12 | `prepared_by` | ✔ | 문자열 | 작성자 사번·ID | `E1002` |
| 13 | `approved_by` | ✔ | 문자열 | 승인자 사번·ID | `E1007` |
| 14 | `posted_by` | ✔ | 문자열 | 전기자 사번·ID | `E1010` |
| 15 | `approval_level` | ✔ | 정수 | 승인 단계(1·2·3 …) | `2` |
| 16 | `evidence_attached` | ✔ | `Y` / `N` | 증빙 첨부 여부 | `Y` |

> 통제 규칙의 임계값·공휴일·증빙 기준·중복 기준은 `config/rules.json` 에서 바꿉니다. 기본값은 아래 4절 기준과 같습니다.

### 통제 규칙이 이 컬럼들을 쓰는 방식

| 통제 | 쓰는 컬럼 |
|---|---|
| CT-01 직무분리(SoD) | `prepared_by`, `approved_by`, `posted_by` |
| CT-02 주말·공휴일 전기 | `posting_date` (+ `config/rules.json` 의 `holidays`) |
| CT-03 중복 전표 | `vendor_id`, `amount_krw`, `posting_date` |
| CT-04 승인 한도 우회 | `amount_krw`, `approval_level` (+ `settings.approval_thresholds`, `settings.near_threshold_ratio`) |
| CT-05 증빙 미첨부 | `evidence_attached`, `amount_krw` (+ `settings.evidence_min_amount_krw`) |

---

## 2. 더존 (Smart A · iCUBE · ERP 10) 전표 내보내기 → 표준 컬럼

더존 제품·버전마다 엑셀/CSV 내보내기의 **열 이름이 다릅니다**. 아래 표의 왼쪽 “흔히 쓰는 열 이름”은 일반적인 전표 조회 화면의 내보내기 예시이므로, 실제 파일의 헤더를 먼저 확인한 뒤 해당 열을 매핑하세요.

| 표준 컬럼 | 더존 전표 내보내기에서 흔히 쓰는 열 이름(예) | 변환 규칙 |
|---|---|---|
| `entry_id` | `전표번호`, `번호` | 문자열 그대로. 전표번호가 회계단위·일자별로 중복되면 `전표일자-전표번호` 로 합친다 |
| `posting_date` | `회계일자`, `전표일자`, `일자` | `20261105` → `2026-11-05` (또는 `2026.11.05` → `-`), 빈 값은 오류 |
| `period` | `귀속월`, `회계월` | `202611` → `2026-11`. 없으면 `posting_date` 앞 7자리 |
| `je_type` | `전표구분`, `전표유형` | 코드/이름 그대로(예: `AP`, `JV`, `일반`) |
| `account_code` | `계정코드`, `계정과목코드` | 문자열로 강제(앞자리 0 유지) |
| `account_name` | `계정과목`, `계정과목명` | 그대로 |
| `cost_center` | `부서코드`, `원가부문`, `코스트센터` | 코드만 있으면 `코드 이름` 형태로 합쳐도 허용 |
| `vendor_id` | `거래처코드`, `거래처` | 문자열로 강제 |
| `vendor_name` | `거래처명` | 그대로 |
| `description` | `적요`, `적요명`, `메모` | 줄바꿈·연속 공백을 공백 1개로 치환 |
| `amount_krw` | `금액`, `전표금액`, `차변금액` + `대변금액` | 차변·대변이 나뉘어 있으면 **차변 - 대변** 또는 절대값 정책을 정해 하나의 `amount_krw` 로. 쉼표·공백·`원` 제거 |
| `prepared_by` | `작성자`, `입력자`, `전표입력자` | ID/사번. 이름만 있으면 사번 체계로 통일 |
| `approved_by` | `승인자`, `결재자` | 결재 로그가 별도면 전표번호로 조인 |
| `posted_by` | `전기자`, `확정자` | 없으면 작성자와 같은 값으로 두지 말고 `전기자_미상` 정책을 정한다(빈 값은 SoD 검사에서 제외됨) |
| `approval_level` | `승인단계`, `결재차수`, `전표상태` | 결재 단계 수를 정수로. 승인 이력이 없으면 1 |
| `evidence_attached` | `증빙구분`, `증빙첨부`, `첨부여부`, `증빙번호` | `Y/N/1/0/O/X` 를 `Y` 또는 `N` 으로 정규화. 증빙번호가 있으면 `Y` |

### 2-1. 더존 예시 (합성)

원본 내보내기 (예시 헤더):

```csv
전표일자,귀속월,전표구분,계정코드,계정과목,부서코드,거래처코드,거래처명,적요,금액,작성자,승인자,전기자,승인단계,증빙구분
20261105,202611,AP,6600,외주용역비,CC-200,V-1004,세종인쇄,시스템 운영 외주 용역,"5,674,000",E1002,E1007,E1010,2,Y
20261201,202612,AP,6400,지급수수료,CC-400,V-1006,청솔컨설팅,월간 전문가 자문 수수료,"2,926,000",E1002,E1002,E1010,1,Y
```

변환 결과 (표준 CSV):

```csv
entry_id,posting_date,period,je_type,account_code,account_name,cost_center,vendor_id,vendor_name,description,amount_krw,prepared_by,approved_by,posted_by,approval_level,evidence_attached
JE-2026-0001,2026-11-05,2026-11,AP,6600,외주용역비,CC-200,V-1004,세종인쇄,시스템 운영 외주 용역,5674000,E1002,E1007,E1010,2,Y
JE-2026-0007,2026-12-01,2026-12,AP,6400,지급수수료,CC-400,V-1006,청솔컨설팅,월간 전문가 자문 수수료,2926000,E1002,E1002,E1010,1,Y
```

(두 번째 행은 `prepared_by = approved_by = E1002` 이므로 CT-01 예외로 잡힙니다.)

---

## 3. SAP (S/4HANA · ECC) 전표 테이블 → 표준 컬럼

SAP 표준 전표는 **헤더 `BKPF` + 라인 `BSEG`** 입니다. 아래 매핑은 `SE16N`/`SE16`·CDS 뷰·`FBL3N` 내보내기에서 얻는 표준 필드 기준입니다.

| 표준 컬럼 | SAP 테이블-필드 | 변환 규칙 |
|---|---|---|
| `entry_id` | `BKPF-BELNR` (+ `BKPF-GJAHR`, `BKPF-BUKRS`) | 회사코드·회계연도가 다르면 전표번호가 겹치므로 `BUKRS-GJAHR-BELNR` 로 합성 권장 |
| `posting_date` | `BKPF-BUDAT` (`CPUDT` 는 입력일이므로 사용 금지) | `YYYYMMDD` → `YYYY-MM-DD` |
| `period` | `BKPF-MONAT` (+ `BKPF-GJAHR`) | `GJAHR` 4자리 + `MONAT` 2자리 → `YYYY-MM` |
| `je_type` | `BKPF-BLART` | 전표유형 그대로(예: `SA`, `KR`, `ZP`) |
| `account_code` | `BSEG-HKONT` | 문자열(앞자리 0 유지) |
| `account_name` | `SKAT-TXT50` (회사코드·언어 키 `BUKRS`, `SPRAS`) | `SKAT` 조인. 없으면 `SKB1-TXT50` |
| `cost_center` | `BSEG-KOSTL` (또는 `BSEG-AUFNR`·`BSEG-PRCTR`) | 코드 대신 `CSKS-KTEXT` 와 합쳐도 허용 |
| `vendor_id` | `BSEG-LIFNR` | 문자열(앞자리 0 유지) |
| `vendor_name` | `LFA1-NAME1` | `LFA1` 조인 |
| `description` | `BSEG-SGTXT` (없으면 `BKPF-BKTXT`) | 줄바꿈 제거 |
| `amount_krw` | `BSEG-DMBTR` (회사 통화) | 한 전표의 라인이 여러 개면 **전표 단위로 합산하거나 대표 라인만** 남긴다. 부호(차변/대변 `BSEG-SHKZG`: S=차변, H=대변)는 절대값 정책으로 통일 |
| `prepared_by` | `BKPF-USNAM` (입력자) | SAP 표준에는 “작성·승인·전기”가 나뉘지 않으므로 입력자를 작성자로 매핑 |
| `approved_by` | **표준 테이블에 없음** — 승인 워크플로 로그(예: 결재 이력 테이블·워크플로 로그) | 전표번호로 조인. 승인 이력이 없으면 `UNKNOWN_APPROVER` 같은 자리표시자로 정책 수립 |
| `posted_by` | **표준 테이블에 없음** — 전기 실행자(배치 잡·전기 담당자·전표 생성자) | 위와 동일. `USNAM` 을 그대로 쓰지 않는다(같은 사람으로 넣으면 SoD 가 전부 예외가 됨) |
| `approval_level` | 승인 워크플로 로그의 결재 단계 수 | 없으면 1. SAP 승인 단계와 `config/rules.json` 의 LEVEL 기준(기본 500만/2,000만 원)을 먼저 맞춘다 |
| `evidence_attached` | 첨부 오브젝트(`BDS`·첨부 테이블·`GOS`) 또는 증빙 체크리스트 | 첨부가 있으면 `Y`, 없으면 `N` |

> **SAP 실무 주의**: `BKPF-USNAM` 하나만으로는 작성·승인·전기 3자 분리(CT-01)를 판정할 수 없습니다.
> SoD 테스트를 하려면 승인 워크플로(결재선) 데이터를 전표번호 기준으로 붙여 `approved_by`·`posted_by`·`approval_level` 을 채워야 합니다.
> 이 세 값이 비어 있으면 CT-01 은 “동일인 중복 없음”으로 통과해 버립니다.

### 3-1. SAP 예시 (합성)

`BKPF` + `BSEG` + `SKAT`/`LFA1` 조인 결과 (예시):

```text
BELNR     BUKRS GJAHR BUDAT    MONAT BLART HKONT SGTXT                 DMBTR     KOSTL  LIFNR     NAME1       USNAM
0100000123 1000  2026  20261105 11    SA    6600  시스템 운영 외주 용역  5674000   CC-200 0000100004 세종인쇄    E1002
```

승인 워크플로 로그 조인 후 표준 CSV:

```csv
entry_id,posting_date,period,je_type,account_code,account_name,cost_center,vendor_id,vendor_name,description,amount_krw,prepared_by,approved_by,posted_by,approval_level,evidence_attached
1000-2026-0100000123,2026-11-05,2026-11,SA,6600,외주용역비,CC-200,0000100004,세종인쇄,시스템 운영 외주 용역,5674000,E1002,E1007,E1010,2,Y
```

---

## 4. 변환 체크리스트 (내보내기 직후 확인)

1. **헤더 16개**가 정확히 있는가 — `entry_id, posting_date, period, je_type, account_code, account_name, cost_center, vendor_id, vendor_name, description, amount_krw, prepared_by, approved_by, posted_by, approval_level, evidence_attached`. 하나라도 없으면 로더가 누락 컬럼 이름과 받은 헤더를 보여 주며 종료코드 2로 멈춥니다.
2. **인코딩**: UTF-8 또는 UTF-8 BOM으로 저장. Excel에서 “CSV UTF-8(쉼표로 분리)”를 고르면 됩니다. 세미콜론(;) 구분 파일은 오류입니다.
3. **날짜**: `posting_date` 는 `YYYY-MM-DD`. `20261105`, `2026.11.05`, `2026/11/05` 는 변환 후 넣습니다. 주말·공휴일 판정은 이 날짜로 하므로 `CPUDT`(입력일) 같은 대체 날짜를 넣지 않습니다.
4. **금액**: `amount_krw` 는 쉼표 없는 정수(예: `5674000`) 또는 쉼표 포함 숫자 모두 로더가 받습니다. 통화 단위·부호(차대) 정책을 먼저 정하고 한 가지로 통일합니다.
5. **코드 앞자리 0**: `account_code`·`vendor_id`·`cost_center` 는 문자열입니다. Excel에서 숫자로 바뀌어 `0100004 → 100004` 가 되지 않게 텍스트 서식으로 내보냅니다.
6. **한 전표 = 한 행**: SAP 라인아이템처럼 한 전표에 여러 행이 있으면 전표번호로 합산하거나 대표 행만 남깁니다. 그대로 두면 CT-03(중복 전표)이 같은 전표 안의 라인을 중복으로 오인할 수 있습니다.
7. **승인·전기자 분리**: `prepared_by`/`approved_by`/`posted_by` 에 같은 값을 부지런히 채우면 CT-01 이 전부 예외로 잡힙니다. 실제 승인 로그와 전기 실행자를 매핑하고, 미상은 빈 값 대신 `UNKNOWN_*` 같은 명시적 자리표시자를 씁니다.
8. **증빙 플래그**: `evidence_attached` 는 반드시 `Y` 또는 `N`(대소문자 무관, `N` 만 예외로 봄). `0/1`, `O/X` 는 `N/Y` 로 정규화합니다.
9. **공휴일**: CT-02 는 `config/rules.json` 의 `holidays`(`{ "YYYY-MM-DD": "이름" }`)와 대조합니다. 테스트 기간의 공휴일을 먼저 채워 넣습니다(기본값은 2026년 10월·12월의 데모용 4건).
10. **이전 기간 비교**: 전기 CSV도 같은 16컬럼으로 만든 뒤 `--prior-input` 으로 넘기면 예외 지문을 대조해 신규(New)·반복(Recurring)·해소(Resolved)를 표시합니다.

---

## 5. 실행 예

```bash
# 표준 CSV 로 실행 (기본 규칙 config/rules.json)
python3 scripts/run_control_tests.py --input data/erp_2026_12.csv --output build/report_2026_12.html

# 회사 정책 규칙 파일을 따로 쓸 때
python3 scripts/run_control_tests.py --input data/erp_2026_12.csv --config config/rules_acme.json

# 전기 CSV 와 비교 (신규/해소/반복)
python3 scripts/run_control_tests.py \
  --input data/erp_2026_12.csv \
  --prior-input data/erp_2026_09.csv \
  --output build/report_2026_12_vs_09.html

# 브라우저 데모(docs/index.html)는 같은 16컬럼 CSV를 끌어다 놓으면 그 자리에서 재실행합니다.
```

`config/rules.json` 주요 키:

| 키 | 기본값 | 설명 |
|---|---|---|
| `settings.approval_thresholds` | 5,000,000→LEVEL 2 / 20,000,000→LEVEL 3 | 금액 이상이면 필요한 승인 단계 |
| `settings.near_threshold_ratio` | `0.90` | 임계값의 이 비율 이상~미만이면 “분할 승인 의심” |
| `settings.evidence_min_amount_krw` | `100000` | 이 금액 이상 전표는 증빙 필수 |
| `settings.duplicate_min_count` | `2` | 같은 (거래처, 금액, 전기일) 조합이 이 건수 이상이면 중복 |
| `settings.sod_pairs` | 작성자-승인자 / 승인자-전기자 / 작성자-전기자 | SoD 로 보는 역할 쌍 |
| `holidays` | 2026-10-03·10-05·10-09·12-25 | 토·일 외에 전기 예외로 보는 공휴일 |
| `rules[].severity` | high·medium·low | 규칙별 심각도(보고서·내보내기에 반영) |
