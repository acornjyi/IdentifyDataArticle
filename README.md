# DataPaperStats — 데이터 저널의 데이터 논문 DOI 수집

전 세계 데이터 저널을 대상으로 **데이터 논문(data paper / data note / data descriptor / database article 등)의 DOI를 저널별로 전수 수집**한 데이터셋과 수집 파이프라인입니다.

선행 연구([DataPubStats](../DataPubStats/datapubstats))가 저널별·연도별 **건수**를 집계한 데 이어, 이 저장소는 개별 논문의 **DOI 식별자**를 확보해 후속 분석(인용·재사용·저장소 연계 분석 등)의 기반을 만드는 것을 목표로 합니다.

## 핵심 결과

| 구분 | 저널 | 고유 DOI |
|---|---|---|
| **데이터저널** (`Djournal≠No` & `DP>1=Yes`) | 81행 (고유 77종) | **41,148** |
| **기존 비데이터저널** (`Djournal=No` 또는 `DP>1=No`) | 92행 (고유 90종) | **5,226** |
| **합계** | 173행 | **46,367** |

연도 분포(데이터저널): 2000–2026년 40,297건 / 2000년 이전 847건

상위 저널: Data in Brief 12,120 · Scientific Data 7,219 · Acta Crystallographica E 4,712 · Check List 3,553 · Nuclear Data Sheets 1,295 · ESSD 2,327 · IUCrData 2,077 · Wellcome Open Research 1,973 · microPublication Biology 1,845

> **표준 서지 DB의 한계**: OpenAlex·Scopus·WoS·Crossref는 데이터 논문을 별도 article type으로 세분화하지 않습니다. 따라서 출판사·플랫폼별 공식 API·OAI-PMH·웹 구조를 조합해 유형을 식별했습니다. 상세: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)

## 저장소 구조

```
.
├── README.md
├── docs/
│   ├── METHODOLOGY.md      # 플랫폼별 수집 방법 · 봇 차단 대응 · 판별 근거
│   └── FINDINGS.md         # 수집 과정에서 교정한 분류 오류·별칭 정리
├── data/                   # 집계 결과 (CSV)
│   ├── dois_datajournals.csv              # 데이터저널 DOI 목록
│   ├── dois_nondatajournals.csv           # 비데이터저널 DOI 목록
│   ├── journal_summary_datajournals.csv   # 저널별 수집 현황·근거
│   ├── journal_summary_nondatajournals.csv
│   ├── by_publisher.csv                   # 출판사별 집계
│   ├── by_year.csv                        # 연도별 집계
│   └── by_article_type.csv                # 논문 유형별 집계
└── scripts/                # 수집 파이프라인
    ├── collect_pensoft_dois.py            # Pensoft OAI-PMH
    ├── collect_publisher_dois.py          # Elsevier / Springer / Wiley (병렬)
    ├── collect_wiley_dois.py              # Wiley 이슈 TOC 크롤링
    ├── collect_genomics_data.py           # Elsevier pubType 개별 조회
    ├── collect_remaining_dois.py          # F1000·Ubiquity·Gigabyte 등 플랫폼별
    ├── recollect_elsevier_fla_api.py      # ADNDT·Nuclear Data Sheets (fla 기준)
    ├── recollect_neuroinformatics.py      # Springer 전수 재수집
    ├── collect_bmc_dois.py                # BMC 웹 크롤링 (데이터저널 26종)
    ├── collect_nondj_bmc.py               # BMC 웹 크롤링 (비데이터저널 50종)
    ├── collect_nondj_others.py            # 비BMC 42종
    ├── build_doi_excel.py                 # 통합 엑셀 생성
    ├── build_nondj_excel.py               # 비데이터저널 엑셀 생성
    └── make_repo_data.py                  # 저장소용 CSV 생성
```

## 재현 방법

### 요구 사항

```bash
pip install pandas openpyxl requests beautifulsoup4 lxml curl_cffi
```

API 키는 저장소에 포함하지 않았습니다. 아래 파일을 각자 발급받아 배치하세요(모두 `.gitignore` 처리됨).

| 파일 | 발급처 | 용도 |
|---|---|---|
| `.elsevier_key` | https://dev.elsevier.com | Scopus Search / Article Retrieval |
| `.springer_meta_key` | https://dev.springernature.com | Meta API v2 (`genre` 필드) |
| `.springer_oa_key` | 동일 | Open Access API (meta 쿼터 소진 시 폴백) |

입력 파일 `journals_summary_0730.xlsx`, `논문 유형 리스트_0805.xlsx`도 출처 제약으로 제외했습니다.

### 실행

```bash
# 1) 데이터저널 (Djournal≠No & DP>1=Yes)
python scripts/collect_pensoft_dois.py
python scripts/collect_publisher_dois.py
python scripts/collect_wiley_dois.py
python scripts/collect_remaining_dois.py
python scripts/recollect_elsevier_fla_api.py
python scripts/collect_bmc_dois.py
python scripts/build_doi_excel.py

# 2) 기존 비데이터저널 (Djournal=No 또는 DP>1=No)
python scripts/collect_nondj_bmc.py
python scripts/collect_nondj_others.py
python scripts/build_nondj_excel.py

# 3) 저장소용 집계 CSV
python scripts/make_repo_data.py
```

모든 수집 스크립트는 **증분 저장 방식으로 재개 가능(resume-safe)** 합니다. 중단 후 재실행하면 이미 완료된 저널을 건너뜁니다.

## 데이터 사전

`data/dois_*.csv`

| 컬럼 | 설명 |
|---|---|
| `저널명` | 저널명 (원본 목록 표기) |
| `출판사` | 출판사 |
| `DOI` | 데이터 논문 DOI |
| `출판연도` | 출판 연도 |
| `연도 구분` | `2000-2026` / `2000년 이전` / `연도 미상` |
| `논문 유형` | 플랫폼에서 실측한 유형 라벨 (판별 근거) |
| `제목` | 논문 제목 |

`data/journal_summary_*.csv`

| 컬럼 | 설명 |
|---|---|
| `DOI 수집 건수` | 해당 저널에서 수집한 DOI 수 |
| `수집 경로` | 사용한 API·OAI·크롤링 경로 |
| `판별 근거` | 어떤 필드/라벨로 데이터 논문을 판정했는지 |
| `비고` | 조회 규모, 유형 분포, 미수집 사유 |
| `별칭 여부` | 동일 저널 이중 등재 표시 (합계 중복 제외 대상) |

## 한계

- **MDPI Data**: Akamai 봇 검증 인터스티셜(JS 챌린지)로 자동 수집 불가. Crossref·Europe PMC에도 MDPI 유형 정보 없음 → 출판사 데이터 요청 필요
- **Forest Ecosystems**: 802건 중 341건이 pubType 미확인 (Springer→Elsevier 이관으로 구논문이 ScienceDirect 미등록)
- **T&F·SAGE·Frontiers·Copernicus 등 10종**: 봇 차단 또는 유형별 목록 API 미제공 → 출판사 데이터 요청 대상으로 분류
- 유형 라벨이 없는 순수 데이터지는 "전 게재물 = 데이터 논문" 근거로 포함했으며, 해당 셀에 근거를 명시했습니다

## 라이선스

수집 스크립트: MIT. 수집된 DOI·서지 메타데이터는 각 출판사·Crossref의 원 출처를 따릅니다.
