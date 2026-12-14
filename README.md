# DataPaperStats — 데이터 저널의 데이터 논문 DOI 수집

전 세계 데이터 저널을 대상으로 **데이터 논문(data paper / data note / data descriptor / database article 등)의 DOI를 저널별로 전수 수집**한 데이터셋과 수집 파이프라인입니다.

선행 연구([DataPubStats](../DataPubStats/datapubstats))가 저널별·연도별 **건수**를 집계한 데 이어, 이 저장소는 개별 논문의 **DOI 식별자**를 확보해 후속 분석(인용·재사용·저장소 연계 분석 등)의 기반을 만드는 것을 목표로 합니다.

## 핵심 결과

**52,914건 / 135종 / 출판사 19곳 / 유형 라벨 80종** (통합 목록 v6 기준)

| 출판사 유형 | 저널 | DOI | 점유율 |
|---|---|---|---|
| Commercial Publisher | 85 | 31,292 | 59.1% |
| OA Publisher | 42 | 12,407 | 23.4% |
| Society Publisher | 4 | 7,071 | 13.4% |
| Institutional Publisher | 4 | 2,144 | 4.1% |

연도 분포: 1969–2026년 / 2000년 이후 52,067건 · 2000년 이전 847건

상위 저널: Data in Brief 12,120 · Scientific Data 7,219 · Acta Crystallographica E 4,712 · Nucleic Acids Research 3,818 · Check List 3,555 · ESSD 2,327 · IUCrData 2,077 · Wellcome Open Research 1,988 · microPublication Biology 1,845

OA 상태(OpenAlex → Unpaywall 폴백, 52,893건 해결 = 99.96%): **OA 49,833건(94.2%)** / 비OA 3,060건. 세부 — gold 46,179 · green 2,242 · diamond 784 · hybrid 515 · bronze 113

> **표준 서지 DB의 한계**: OpenAlex·Scopus·WoS·Crossref는 데이터 논문을 별도 article type으로 세분화하지 않습니다. 따라서 출판사·플랫폼별 공식 API·OAI-PMH·웹 구조를 조합해 유형을 식별했습니다. 상세: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)

## 식별 전략 — 증거 필드

플랫폼마다 출판사 자신의 유형 선언을 담은 필드를 사전에 지정하고(이를 **증거 필드**라 부릅니다), 그 필드만 근거로 판정했습니다. 직접성 순서로 네 종류입니다.

| 유형 | 증거 필드 | 예 |
|---|---|---|
| 구조화 메타데이터 | 기계 판독 유형 요소 | Pensoft `dc:type`, Elsevier `coredata.pubType`, Springer `genre`, F1000 `type:DATA_NOTE` |
| 세트·컬렉션 멤버십 | 출판사가 이미 분리해 둔 집합 | MDPI OAI `set=data-descriptor` |
| 목록 페이지 유형 라벨 | 독자에게 보이는 라벨 | BMC `span.c-meta__type`, Wiley `.toc__heading`, Ubiquity `section` |
| 저널 수준 증거 | 순수 데이터 저널 — 전 게재물 채택 | ESSD, Data in Brief, IUCrData, GEO DATA |

같은 저널이라도 **뷰에 따라, 시기에 따라 라벨이 달라진다**는 점이 반복해서 확인됐습니다. BMC의 volume 필터 뷰는 권 미배정 논문을 누락했고, GEO DATA는 `Article`(2019–2022) → `Original Paper`(2023–2024) → `Data Article`(2024–)로 라벨을 바꿨습니다. 현재 라벨만 맞췄다면 GEO DATA 210건 중 93건만 수집됐을 것입니다.

## 저장소 구조

```
.
├── README.md
├── docs/
│   ├── METHODOLOGY.md      # 플랫폼별 수집 방법 · 봇 차단 대응 · 판별 근거
│   └── FINDINGS.md         # 수집 과정에서 교정한 분류 오류·별칭 정리
├── data/                   # 수집·집계 결과 (CSV)
│   │  # ── 통합 목록 v6 (단일 출처) ──
│   ├── dois_v6.csv                        # 전체 52,914건 + OA 상태
│   ├── journal_summary_v6.csv             # 저널별 집계 (135종)
│   ├── by_publisher.csv                   # 출판사별 (19곳)
│   ├── by_publisher_type.csv              # 출판사 유형별
│   ├── by_year.csv                        # 연도별
│   ├── by_article_type.csv                # 유형 라벨별 (80종)
│   ├── oa_summary.csv                     # OA 상태별
│   │  # ── 출처별 수집 결과 ──
│   ├── geodata_dataarticles.csv           # GEO DATA 데이터 논문 (메타데이터 포함)
│   ├── mdpi_data_descriptor_dois.csv      # MDPI Data — Data Descriptor
│   ├── kisti2023_datapaper_dois.csv       # 2023 KISTI 크롤 데이터에서 추출
│   ├── nar_database_issue_dois.csv        # NAR Database Issue
│   ├── discover_datapaper_dois.csv        # Springer Discover 시리즈
│   ├── discover_series_journals.csv
│   ├── observed_article_types.csv         # 관측 유형 라벨 전수 (채택 여부 포함)
│   │  # ── 이전 단계 스냅샷 (v3 통합 이전) ──
│   ├── dois_expanded.csv                  # 확장 유형 포함 DOI 목록
│   ├── dois_datajournals.csv              # 데이터저널 DOI 목록
│   ├── dois_nondatajournals.csv           # 비데이터저널 DOI 목록
│   ├── journal_summary_datajournals.csv   # 저널별 수집 현황·근거
│   └── journal_summary_nondatajournals.csv
├── figures/                # 시각화 결과 (PNG + 플롯 값 CSV)
│   ├── publisher_*          # 출판사별 저널당 데이터 논문 분포·추세
│   ├── top15_*              # 상위 15개 저널 특성
│   ├── oa_*                 # OA 상태 분포
│   ├── je_*                 # 데이터 저널의 등장과 퇴장
│   └── venue_expansion.*    # 게재 지면 확장 추이
└── scripts/                # 수집 파이프라인 + 시각화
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
    ├── collect_nar_d1_dois.py             # NAR Database Issue
    ├── collect_discover_dois.py           # Springer Discover 시리즈
    ├── collect_expanded_types.py          # 분야 특화 유형 재탐색
    ├── scan_missed_types.py               # 유형 라벨 전수 감사
    ├── build_*.py                         # 결과 엑셀 생성
    ├── make_repo_data_v6.py               # 저장소용 CSV 생성 (v6 기준)
    ├── make_repo_data.py                  # 〃 (이전 단계 스냅샷용)
    ├── make_report_docx.py / _en.py       # 보고서 생성
    └── plot_*.R                           # R 시각화 (아래 참조)
```

## R 시각화

집계 결과를 **R(ggplot2)** 로 시각화합니다. 각 스크립트는 `figures/`에 PNG와 함께 **플롯에 쓰인 값을 담은 동명 CSV**를 남겨, 그림의 수치를 그대로 검증할 수 있게 합니다.

| 스크립트 | 산출 |
|---|---|
| `scripts/plot_publisher_datajournals.R` | `figures/publisher_*` |
| `scripts/plot_top_journals.R` | `figures/top15_*` |
| `scripts/plot_oa_distribution.R` | `figures/oa_*` |
| `scripts/plot_journal_evolution.R` | `figures/je_*` |
| `scripts/plot_venue_expansion.R` | `figures/venue_expansion.*` |

```bash
Rscript scripts/plot_publisher_datajournals.R   # 프로젝트 루트에서 실행
```

필요한 패키지(`readxl`, `dplyr`, `tidyr`, `ggplot2`, `forcats`, `scales`, `jsonlite`, `ggrepel`)는 각 스크립트가 없을 때 자동 설치합니다.

## 재현 방법

### 요구 사항

```bash
pip install pandas openpyxl requests beautifulsoup4 lxml curl_cffi python-docx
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

# 3) 저장소용 집계 CSV (통합 목록 v6 기준)
python scripts/make_repo_data_v6.py

# 4) 시각화
Rscript scripts/plot_publisher_datajournals.R
Rscript scripts/plot_top_journals.R
Rscript scripts/plot_oa_distribution.R
Rscript scripts/plot_journal_evolution.R
Rscript scripts/plot_venue_expansion.R
```

모든 수집 스크립트는 **증분 저장 방식으로 재개 가능(resume-safe)** 합니다. 중단 후 재실행하면 이미 완료된 저널을 건너뜁니다.

## 데이터 사전

`data/dois_v6.csv` — 통합 목록 전체

| 컬럼 | 설명 |
|---|---|
| `저널명` | 저널명 (원본 목록 표기) |
| `출판사` | 수집 당시 표기된 출판사명 |
| `출판사-통제` | 통제어로 정규화한 출판사명 (집계 기준) |
| `출판사유형` | Commercial / OA / Society / Institutional Publisher |
| `DOI` | 데이터 논문 DOI |
| `출판연도` | 출판 연도 |
| `연도 구분` | `2000-2026` / `2000년 이전` / `연도 미상` |
| `논문 유형` | 플랫폼에서 실측한 유형 라벨 (판별 근거) |
| `제목` | 논문 제목 |
| `수집 배치` | 어느 수집 회차에서 들어왔는지 |
| `유형 분류` | 정규화한 분류 (표준 유형 / 분야 특화 / 경계) |
| `판정 신뢰도` | 높음 / 중간 / 경계 |
| `OA 여부` | `True` / `False` / 공백(미확인) |
| `OA 유형` | gold / green / diamond / hybrid / bronze / closed |
| `OA 출처` | 판정에 쓴 출처 (OpenAlex 또는 Unpaywall) |

출판사명은 동일 기관이 `Oxford University Press` · `OUP` 등으로 달리 적히는 경우가 많아, 원본 표기(`출판사`)를 보존한 채 별도 통제어 컬럼(`출판사-통제`)을 두고 모든 집계는 후자로 수행합니다.

`data/journal_summary_*.csv`

| 컬럼 | 설명 |
|---|---|
| `DOI 수집 건수` | 해당 저널에서 수집한 DOI 수 |
| `수집 경로` | 사용한 API·OAI·크롤링 경로 |
| `판별 근거` | 어떤 필드/라벨로 데이터 논문을 판정했는지 |
| `비고` | 조회 규모, 유형 분포, 미수집 사유 |
| `별칭 여부` | 동일 저널 이중 등재 표시 (합계 중복 제외 대상) |

## 채택·제외 기준

사전은 세 계층입니다. **표준 유형**(Data Paper·Data Article·Data Note·Data Descriptor·Database 등)은 부분 문자열이 아니라 라벨 전체로 매칭합니다. **분야 특화 유형**은 "data"라는 단어를 쓰지 않는 데이터 산출물로, 사전에 추측하지 않고 수집 중 기록한 유형 라벨 전수를 감사해 찾아냈습니다 — Taxonomy & Inventories, Checklist, Single Taxon Treatment, Species Conservation Profiles, Catalogue, Genome Note, Genome Database, Hazard Map 등. **경계 유형**(Primer Validation, Ecosystem Service Mapping, Monitoring Schema)은 포함하되 필터 한 번으로 제외할 수 있게 표시했습니다.

제외도 같은 수준으로 명시했습니다.

- **소프트웨어·도구 산출물**: Pensoft의 Software Description·R Package·Interactive Key. 같은 기준을 저널 수준에도 적용해 **Journal of Open Research Software 394건 전량을 제외**했습니다(소프트웨어 메타페이퍼이지 데이터셋 기술이 아님)
- **단보(短報)**: Research Note·Technical Note·Project Note — BMC 코퍼스에서만 5천 건이 넘지만 데이터 논문이 아닙니다
- **비연구 콘텐츠**: Erratum, Editorial Note, Review, Opinion 등
- **주제 섹션 헤딩**: Wiley의 `Data Acquisition and Assimilation` 등 — 유형 라벨이 아니라 주제 구분

## 검증

네 가지 검증을 적용했고, 각각이 결과를 바꿨습니다.

- **커버리지 대조** — 사이트가 보고하는 총계와 실제 관측 건수를 저널별로 대조. BMC 76종에서 volume 필터 뷰가 389,229건 중 7,631건(1.96%)을 누락한 것을 발견해(67종에 결손) 플랫 리스팅으로 재수집
- **독립 출처 교차** — Ecological Research는 이슈 TOC 크롤링과 출판사 공식 정정 공고를 모두 수집. 크롤링 단독으로 16건, 공고 단독으로 14건을 놓쳐 합집합으로만 98건 전수 확보
- **라벨 전수 감사** — 사전에 매칭된 라벨만이 아니라 관측된 라벨 전부를 검토(BMC 210종 · Pensoft 74종). 분야 특화 유형을 찾아낸 경로이자, NAR에서 데이터베이스 이름을 유형 라벨로 오인한 208건의 위양성을 적발한 경로
- **레코드 단위 검증** — DOI 정규화·버전 접미어 통합·중복 제거, Crossref 대조 표본 확인, 공고에 섞인 데이터셋 DOI(`10.20783/DIAS.*`) 제거

## 한계

- **Forest Ecosystems**: 802건 중 341건이 pubType 미확인 (Springer→Elsevier 이관으로 구논문이 ScienceDirect 미등록)
- **BMC Genetics · International Journal of Food Contamination**: 저널 웹 목록이 `page`·`filter-by-volume` 파라미터를 무시하고 최신 50건만 반환 → Springer Meta API(`genre`)로 전수 보완
- **T&F·SAGE 등 일부 출판사**: 봇 차단 또는 유형별 목록 API 미제공 → 출판사 데이터 요청 대상으로 분류
- **능동적 봇 차단은 우회하지 않음**: MDPI의 Akamai JS 챌린지와 ScienceDirect의 차단에 대해서는 공식 경로(OAI-PMH·Article Retrieval API)를 사용했습니다
- **OA 미확인 21건**: OpenAlex·Unpaywall 어디에도 색인되지 않아 추정하지 않고 미확인으로 남겼습니다
- 유형 라벨이 없는 순수 데이터지는 "전 게재물 = 데이터 논문" 근거로 포함했으며, 해당 셀에 근거를 명시했습니다
- 이 코퍼스는 **세계 문헌의 데이터 논문 전수가 아니라 본 연구의 저널 목록에 포함된 venue 내 전수**입니다. 경계·저널수준 판정은 레코드에 표시돼 있어 되돌릴 수 있습니다

## 라이선스

수집 스크립트: MIT. 수집된 DOI·서지 메타데이터는 각 출판사·Crossref의 원 출처를 따릅니다.
