# 수집 과정에서 교정한 사항

DOI 단위로 실제 유형 라벨을 확인하는 과정에서, 선행 집계(건수 기반)의 오류를 다수 발견했다. 판정 근거와 함께 기록한다.

## 1. 과대계상 교정

### 1.1 Geoscience Data Journal — "순수 데이터지" 가정 오류

기존에는 "전 게재물 = 데이터 논문"으로 가정해 402건으로 집계했다. 그러나 이슈 TOC의 실제 유형 라벨을 확인하니 **311개 항목 중 282건만** 데이터 유형이었다(나머지는 editorial·correction 등).

검출 라벨: `DATA ARTICLE` 109, `DATA PAPERS` 68, `Data Papers` 35, `DATA ARTICLES` 31, `DATA SERVICES ARTICLE` 15, `DATA SERVICES ARTICLES` 17, `DATA PAPER` 2, `DATA SERVICE PAPER` 1, `Data Analysis Paper` 1

→ 실측치 **282건** 채택.

### 1.2 Nucleic Acids Research — 208건 전량 오탐

Crossref 제목 접두어 스캔이 208건을 반환했으나, 반복되는 접두어는 **유형 라벨이 아니라 데이터베이스 이름**이었다.

```
'the ucsc genome browser database'  19회   ← 매년 갱신되는 연간판
'the biogrid interaction database'   6회
'the rcsb protein data bank'         4회
'bovine genome database'             4회
...
```

이는 데이터베이스를 소개하는 일반 연구논문이다. NAR에는 Data paper/Data note 유형이 없고 "Database Issue"는 특별호 개념이다. 선행 METHODOLOGY의 `NO_DATA_TYPE` 판정과 일치.

→ **0건 (데이터 논문 유형 미발행)** 확정.

### 1.3 제목 접두어 반복 임계값 도입

1회성 접두어를 걸러내기 위해 **3회 이상 반복**만 유형 라벨로 인정하도록 했다.

| 저널 | 이전 | 교정 | 제외된 오탐 |
|---|---|---|---|
| International Journal of Epidemiology | 159 | **142** | `All your data are always missing`, `DataSHIELD`, `Data sharing` 등 |
| Journal of Physical and Chemical Reference Data | 76 | **72** | `Spectral Data for Gallium`, `Molten Salts Data` 등 |

### 1.4 Check List — 비논문 항목 제외

순수 데이터지지만 `Editorial` 1, `Book Review` 2, `Corrigenda` 6이 포함돼 있어 제외했다. 3,562 → **3,553건**.

### 1.5 ADNDT · Nuclear Data Sheets — 사용자 지정 기준 적용

"전 게재물 = 데이터 논문" 가정 대신 `full-length article`(= 화면 라벨 `Research article`, `pubType=fla`)만 채택했다.

| 저널 | 전체 | 채택(fla) | 제외 |
|---|---|---|---|
| Atomic Data and Nuclear Data Tables | 1,727 | **797** | rev 496, mis 185, edb 131, err 41, ind 40 … |
| Nuclear Data Sheets | 2,818 | **1,295** | mis 735, abs 262, ind 261, rev 81, edi 68 … |

Review·Miscellaneous·Index·Editorial 등이 절반 이상을 차지했다.

## 2. 과소계상 교정 (누락 발견)

### 2.1 BMC — 표기 변형 누락

BMC는 같은 유형을 대소문자·단복수로 혼용한다. 단일 표기만 잡으면 누락된다.

| 저널 | 기존 | 교정 | 발견된 변형 |
|---|---|---|---|
| BMC Research Notes | 340 | **373** | `Data note` 192 + `Data Note` 181 |
| BMC Bioinformatics | 182 | **281** | `Database` 278 + `DATABASE` 3 |
| BMC Genomic Data | 155 | **177** | `Data Note` 141 + `Data note` 20 + `Database` 16 |
| BMC Genomics | — | **236** | `Database` 232 + `Database Article` 2 + `DATABASE` 2 |

### 2.2 API 쿼터 소진으로 0건이던 저널들

Springer 쿼터 제약으로 미수집이던 저널을 크롤링으로 확보했다.

BMC Plant Biology 61 · Journal of Cheminformatics 49 · BMC Microbiology 22 · BMC Medical Informatics and Decision Making 19 · BMC Medical Genomics 17 · BMC Nephrology 9 · Journal of Biomedical Semantics 27 · Annals of Forest Science 52 · Genome Medicine 13 · Plant Methods 13 등

### 2.3 Ecological Research · Neuroinformatics · Data Science Journal

| 저널 | 기존 | 교정 | 원인 |
|---|---|---|---|
| Ecological Research | 0 | **68** | Wiley TOC에 `Data Paper`/`DATA PAPERS` 헤딩 실재 |
| Neuroinformatics | 5 (부분) | **10** | OA 전용 220건 → meta/v2 전수 925건 재수집 |
| Data Science Journal | 0 | **5** | Ubiquity API `section`이 빈 값 → 논문 웹페이지 라벨로 판별 |

### 2.4 Springer genre 토큰 매칭 오류

`'Data Original Article'`은 `'data article'` 부분문자열과 일치하지 않아 누락됐다. "첫 토큰이 `data` + 문헌유형 명사" 규칙을 추가해 Neuroinformatics 5건을 포착했다. (`'Original Data Article'`은 부분문자열로 이미 매칭됨)

## 3. 동일 저널 별칭 (합계 중복 제외)

원본 목록에 같은 저널이 이름만 달리해 이중 등재된 건들이다.

| 별칭 | 실체 | 판정 근거 |
|---|---|---|
| BMC Cell Biology | BMC Molecular and Cell Biology | 동일 URL(`bmcmolcellbiol`), DOI 집합 완전 일치 |
| BMC Genetics | BMC Genomic Data | 2021년 개칭. `bmcgenet` → `link.springer.com/journal/12863` 리다이렉트 |
| Earth System Science Data (ESSD) | Earth System Science Data | 동일 ISSN |
| F1000Research | F1000 Research | 동일 ISSN |
| Codata data science journal | Data Science Journal | 동일 Ubiquity 코드(`up-j-dsj`) |
| Research Ideas and Outcomes (RIO) | Research Ideas and Outcomes | 동일 Pensoft set(`rio`) |

> 참고: 원본 요약의 BMC Genetics `total_all=72,144`는 실제 사이트 수치(2,686건)와 크게 달라 원본 데이터 오류로 판단된다.

## 4. 데이터 논문 유형 미발행 확정

선행 검증과 이번 실측이 일치해 "해당 유형을 발행하지 않음"으로 확정한 저널들이다.

| 저널 | 근거 |
|---|---|
| PLoS ONE · PLOS Pathogens | PLOS Solr API `article_type` facet에 data report/database 유형 부재 |
| Phytopathology · Plant Disease · Phytobiomes · Molecular Plant-Microbe Interactions (APS 4종) | 이슈 TOC에 Data Note 섹션 없음 |
| Nucleic Acids Research | §1.2 참조 |
| Deutsche Entomologische Zeitschrift | OAI 실측 유형: Research Article 200, Editorial 4, Short Communication 5, Review 6 — Data Paper 없음 |
| HardwareX | pubType 분포: fla 604, mic 182, err 7 … `dat` 없음 (원본의 "data in brief"는 파트너 저널 링크 오독) |
| Plant and Cell Physiology | 제목/유형에 데이터 논문 유형 없음 |
| eLife · Cybergeo | 유형 체계에 데이터 논문 없음 |
| Journal of Statistical Software | 【유형 재분류】 소프트웨어 논문지 |
| NCHS Data Briefs | 【유형 재분류】 CDC/NCHS 정부 통계 보고 시리즈 |
| RIDE | 【유형 재분류】 디지털 에디션 "리뷰" 저널 |
| Ecological Archives | 2016년 폐간, 데이터페이퍼가 Ecosphere·Ecology로 이관 |

## 5. 미해결 / 판단 필요

### 5.1 Italian Botanist — 유형 리스트 등재 여부 판단 필요

OAI 실측 유형에 `Data Paper`는 없으나, 데이터 기록형 유형이 다수 있다.

```
Flora and Funga records   51
Red List assessments      17
Karyological records      16
Checklist                  2
Research Article         103   (일반 연구논문)
```

이는 Check List의 `List of Species`·`Notes on Geographic Distribution`과 성격이 같다. 그쪽은 `논문 유형 리스트_0805.xlsx`에 등재돼 3,553건으로 집계했으나, Italian Botanist의 유형들은 리스트에 없어 기준대로 **0건 처리**했다. 포함 여부는 유형 리스트 갱신으로 결정할 사안이다.

### 5.2 수집 불가 (출판사 데이터 요청 대상)

| 저널 | 사유 |
|---|---|
| Data (MDPI) | Akamai 봇 검증 인터스티셜(JS 챌린지). Crossref·Europe PMC에 MDPI 유형 정보 없음 |
| Big Earth Data · Ecosystems and People (T&F) | 봇 차단 + 유형별 목록 미제공 |
| International Journal of Robotic Research · The IJRR (SAGE) | 봇 차단, 유형 미표기 |
| Frontiers in Marine Science | `Data Report` 유형은 존재하나 frontiersin.org 접속 불가 |
| Geoscientific Model Development (Copernicus) | OAI 미제공, 유형별 목록 API 없음 |
| Internet Archaeology | 데이터페이퍼 실재하나 커스텀 사이트 구조 |
| ing.grid · Journal of Astronomical Data · Biomedical Data Journal | 소규모·API 미제공 → 수동 확인 |

### 5.3 부분 수집

- **Forest Ecosystems**: 802건 중 341건 pubType 미확인 (Springer→Elsevier 이관으로 구논문이 ScienceDirect 미등록). 조회된 461건에 `dat` 없음
