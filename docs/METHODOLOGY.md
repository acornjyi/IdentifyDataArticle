# 수집 방법론

## 1. 문제 정의

표준 서지 DB(OpenAlex·Scopus·WoS·Crossref)는 **데이터 논문을 별도 article type으로 세분화하지 않는다.**

- Crossref: 모든 논문이 `type=journal-article`, `subtype`은 대부분 `null`
- Scopus: `subtypeDescription`이 "Article"까지만 (데이터 논문 하위유형 없음)
- OpenAlex: `type_crossref` 그룹핑이 빈 값 반환

따라서 데이터 논문을 식별하려면 **출판사·플랫폼이 자체 노출하는 유형 라벨**을 찾아야 한다. 이 문서는 플랫폼별로 어떤 필드를 근거로 삼았는지 기록한다.

## 2. 대상 선정

입력: `journals_summary_0730.xlsx` (선행 연구 DataPubStats의 저널 173종 집계)

| 배치 | 조건 | 저널 수 |
|---|---|---|
| A. 데이터저널 | `Djournal ≠ 'No'` AND `DP>1 = 'Yes'` AND `Hold = 'No'` | 55 |
| B. 데이터저널(BMC) | `Djournal ≠ 'No'` AND `DP>1 = 'Yes'` AND 출판사=BMC | 26 |
| C. 기존 비데이터저널 | `Djournal = 'No'` OR `DP>1 = 'No'` | 92 |

판별 유형은 `논문 유형 리스트_0805.xlsx`의 "Data Article 이명" 38종을 기준으로 했다
(data paper/papers, data note/notes, data article/articles, data descriptor,
database article, Database, data report, data compilation, data release,
dataset description, metadata paper, Data Resource Profile,
List of Species, Notes on Geographic Distribution 등).

## 3. 플랫폼별 수집 경로

정확도 순으로 배치했다. 상단이 실제 유형 라벨을 직접 제공하는 경로다.

### 3.1 Pensoft — OAI-PMH `dc:type` (가장 정확)

`https://{host}/oai.php?verb=ListRecords&metadataPrefix=oai_dc&set={set}`

레코드마다 `<dc:type>Data Paper</dc:type>` 형태로 실제 유형이 있고, `<dc:identifier>info:doi:...</dc:identifier>`로 DOI를 얻는다. `resumptionToken`으로 전수 순회.

- 16종 823건 (Biodiversity Data Journal 627, ZooKeys 100, PhytoKeys 26 등)
- Check List는 `List of Species`·`Notes on Geographic Distribution`·`Annotated List of Species`가 데이터 기록 유형 → 3,553건 (Editorial·Book Review·Corrigenda 9건 제외)

### 3.2 Springer Nature — Meta API `genre` (가장 정확)

`https://api.springernature.com/meta/v2/json?q=issn:{issn}&s={offset}&p=25`

`records[].genre`에 `["OriginalPaper", "Data Descriptor"]`처럼 실제 유형이 온다.

- Scientific Data 7,219 / Human Genome Variation 269 (Data Report) / Neuroinformatics 10
- **제약 1**: 무료 tier는 페이지 크기 25 초과 시 403 (premium 전용)
- **제약 2**: 일일 요청 쿼터 소진 시 429 → `openaccess/json` + OA 키로 폴백. 단 OA 엔드포인트는 **OA 논문만** 반환하므로 hybrid 저널은 부분 수집이 된다 (Neuroinformatics: OA 220건 vs 전수 925건)
- 유형 판별은 토큰 기반으로 해야 한다. `'Data Original Article'`은 `'data article'` 부분문자열과 불일치하므로, "첫 토큰이 `data` + 문헌유형 명사 포함" 규칙을 추가했다

### 3.3 Elsevier — Article Retrieval `coredata.pubType` (정확)

2단계: ① Crossref 또는 Scopus로 저널 전체 DOI 목록 확보 → ② DOI별 개별 조회

`https://api.elsevier.com/content/article/doi/{doi}?view=META`

`pubType` 코드: `dat`=Data article, `fla`=Full-length article, `rev`=Review,
`mis`=Miscellaneous, `abs`=Abstract, `ind`=Index, `edi`=Editorial …

- Genomics Data: `dat` 243건 / 662건
- ADNDT: `fla` 797 / 1,727 · Nuclear Data Sheets: `fla` 1,295 / 2,818
- Scopus Search는 쿼리당 5,000건 페이징 상한이 있어, 초과 저널(Data in Brief 12,978건)은 `PUBYEAR IS {y}`로 연도 분할해 전수 수집

### 3.4 F1000 계열 — extapi 유형 필터 (정확)

`https://{host}/extapi/search?q=type:DATA_NOTE&page={n}` → `<doi>` 직접 반환

F1000Research 197 · Wellcome Open Research 1,973 · Open Research Europe 74 · Gates Open Research 13. 연도는 Europe PMC 배치 조회로 보강.

### 3.5 Wiley — 이슈 TOC 섹션 헤딩 (크롤링)

Wiley TDM API는 **PDF 전문만** 반환해 유형 식별이 불가하고, Crossref에도 Wiley 유형 정보가 없다. 따라서 `onlinelibrary.wiley.com`의 연도별 이슈 TOC를 크롤링한다.

- `/loi/{issn}` → 연도 목록 → `/loi/{issn}/year/{y}` → `/toc/{issn}/{vol}/{iss}`
- `.toc__heading` 섹션 라벨로 유형 판별, `.issue-item` 내 `/doi/` 링크에서 DOI 추출
- **오탐 방지**: 25자 이하 짧은 유형 라벨만 인정 (긴 헤딩은 주제 섹션 — 예 `MACROECOLOGICAL METHOD`)
- Geoscience Data Journal 282 · Ecology 67 · Global Ecology and Biogeography 81 · Ecological Research 68 · Journal of Environmental Quality 3

### 3.6 BMC — 저널 웹사이트 논문목록 (크롤링)

Springer Meta API는 일일 쿼터 제약으로 BMC 저널군(총 30만 건 규모) 순회가 **불가능**하다. 대신 BMC 저널 사이트의 논문 목록이 카드마다 유형 라벨과 DOI를 함께 노출한다.

- `/articles` → `select#filter-by-volume` 파싱 → volume↔year 매핑
- `/articles?filter-by-volume={vol}&page={p}` 전수 순회 (50건/페이지, 상한 없음)
- `span.c-meta__item.c-meta__type` = 유형 라벨, `a[href*="/article/"]` = DOI
- 데이터저널 26종 1,089건 + 비데이터저널 50종 434건, **실패 0페이지**
- **표기 변형 주의**: 같은 유형을 `Data note`/`Data Note`, `Database`/`DATABASE`로 혼용한다. 대소문자 무시 정규식으로 모두 포착해야 한다 (BMC Research Notes: 단일 표기만 잡으면 340 → 실제 373)

### 3.7 Ubiquity Press — OJS API

`https://api.account.{code}.ubiquityjournal.website/api/journal/1/article?page={n}` → `doi`, `section`, `date_published`

- 단일섹션 데이터지 6종 1,058건 (Journal of Open Humanities Data 362 등)
- **예외**: Data Science Journal은 API `section`이 빈 값 → 논문 웹페이지의 `"section":"..."` 값을 읽는 별도 핸들러 사용 (API 0건 → 실제 5건)

### 3.8 ScienceDirect 이슈 TOC (참고 — API로 대체)

TOC 페이지에 이중 인코딩된 `<script type="application/json">`이 있고
`articles.ihp.data.issueBody.includeItem[].documentSubtype`이 유형 코드다.
`documentSubtype='fla'`가 화면 라벨 `.js-article-subtype`="Research article"로 표시됨을 확인했다(= `full-length article`과 동일 유형).

다만 946개 이슈 크롤링 시 **실패율 76%**로 차단이 심해, 동일 정보를 주는 §3.3 API 경로로 전환했다.

### 3.9 Crossref 제목 접두어 스캔

유형 필드가 없고 제목에 유형이 접두어로 표기되는 저널에 사용.

- International Journal of Epidemiology: `Data Resource Profile` 139 + Update 3 = 142
- Journal of Physical and Chemical Reference Data: `IUPAC-NIST Solubility Data Series` 72
- **필수 임계값**: 접두어가 **3회 이상 반복**될 때만 유형 라벨로 인정. 1회성 접두어는 우연 일치(오탐)다. 이 규칙으로 IJE 159→142, JPCRD 76→72로 정정

### 3.10 순수 데이터지 = 전수

전 게재물이 데이터 논문 성격인 저널은 Crossref/Europe PMC ISSN 전수를 데이터 논문으로 채택하고, 유형 칸에 근거를 명시했다.

Acta Crystallographica E 4,712 · ESSD 2,327 · IUCrData 2,077 · microPublication Biology 1,845 · Database(OUP) 1,805 · Journal of Open* 계열 등

## 4. 봇 차단 대응

정적 `requests`로 403을 반환하는 플랫폼(Wiley·ScienceDirect·MDPI·OUP·APS·SAGE)에 대해 다음을 적용했다. 선행 연구 [`DataPubStats/docs/METHODOLOGY.md`](../../DataPubStats/datapubstats/docs/METHODOLOGY.md) §5의 방식을 준용했다.

1. **`curl_cffi`의 브라우저 임퍼소네이션** — `cr.Session(impersonate="chrome")`으로 TLS 지문을 Chrome과 일치시킨다. Wiley·ScienceDirect는 이것만으로 200 응답을 얻는다
2. **세션 워밍업** — 홈페이지 방문으로 쿠키 획득 후 지연
3. **Referer 연결** — 목록→이슈→논문 순서로 실제 탐색 경로처럼 Referer를 채운다
4. **부하 억제** — 요청 간 0.25~0.7초 랜덤 지연, 저널 동시 처리 2~3개로 제한
5. **백오프 + 재시도 라운드** — 403/429/503은 점진 백오프. 인라인 재시도는 짧게(2회·3초) 하고, 실패 목록은 **말미에 세션을 새로 만들어 재시도**한다. 긴 백오프를 인라인에 두면 전체 크롤이 수십 배 느려진다
6. **순차 처리** — `curl_cffi` Session은 **스레드 안전하지 않다.** 스레드 간 공유 시 요청이 대량 실패한다(이슈 파싱 성공률 23%). 저널 내부는 순차로 돌리고 병렬은 저널 단위로만 둔다

### 우회하지 않은 것

**MDPI**는 Akamai 봇 검증 인터스티셜(JS 챌린지)을 반환한다. 이런 능동적 챌린지는 우회하지 않고 "출판사 데이터 요청 대상"으로 분류했다. 선행 연구 `ProjectDescription.txt`의 *"대형 출판사는 데이터 요청"* 방침과 이용약관 준수를 따른 판단이다.

## 5. 검증

- **교차 검증**: 수집값을 선행 연구의 건수 집계와 대조. 일치 예 — Global Ecology and Biogeography 81 vs 80, Journal of Environmental Quality 3 vs 3, Human Genome Variation 269 vs 269, Neuroinformatics 10 vs 10, Nuclear Data Sheets(2000–2026) 1,189 vs 1,189
- **유형 분포 기록**: 저널마다 실측된 전체 유형 라벨 분포를 `비고` 컬럼에 남겨, 무엇을 채택하고 무엇을 배제했는지 추적 가능하게 했다
- **연도 구분**: 선행 집계는 2000–2026 기준이나 이번 수집은 전 기간이다. `연도 구분` 컬럼으로 구분해 비교 가능하게 했다 (예: Nuclear Data Sheets 2,818건 = 2000년 이전 1,629 + 2000–2026 1,189)
- **중복 제거**: 원본 목록의 동일 저널 이중 등재는 별칭으로 표기하고 DOI 기준 dedup. 상세는 [`FINDINGS.md`](FINDINGS.md)
- **재개 안전성**: 모든 스크립트가 저널 단위 증분 저장. 중단·쿼터 소진 후 재실행하면 이어서 수집한다
