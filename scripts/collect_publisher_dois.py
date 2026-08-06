"""
Elsevier / Springer Nature / Wiley 출판사 저널의 Data paper DOI 수집.
세 출판사를 병렬(스레드)로 동시 수집.

수집 근거:
 - Elsevier : Scopus Search API (ISSN 기준 전수) → prism:doi
              Pure 저널은 전체가 데이터 논문. Mixed는 ScienceDirect 초록/제목 기반 판별.
 - Springer : Springer Meta API v2 → records[].genre 에 'Data Descriptor' 등 실제 유형 존재 (가장 정확)
 - Wiley    : Crossref (ISSN 기준 전수). Pure 저널은 전체가 데이터 논문.
              Mixed 저널은 Crossref에 유형 정보가 없어 제목 기반 판별.
"""
import requests, warnings, sys, json, time, re
from concurrent.futures import ThreadPoolExecutor, as_completed

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

MAILTO = 'acorn@kisti.re.kr'
OUT_JSON = 'D:/DataPaperStats_260803/publisher_dp_dois.json'

ELS_KEY = open('D:/DataPaperStats_260803/.elsevier_key').read().strip()
SPR_KEY = open('D:/DataPaperStats_260803/.springer_meta_key').read().strip()
SPR_OA_KEY = open('D:/DataPaperStats_260803/.springer_oa_key').read().strip()

DA_KEYWORDS = [
    'data paper', 'data papers', 'data article', 'data articles',
    'data descriptor', 'data descriptors', 'data note', 'data notes',
    'database article', 'dataset paper', 'data report', 'data compilation',
    'data release', 'metadata paper', 'dataset description',
    'data description paper', 'data services paper',
]

# ── 대상 저널 정의 ───────────────────────────────────────────────────────────
ELSEVIER = [
    # (저널명, ISSN, pure)
    ('Atomic Data and Nuclear Data Tables', '0092-640X', True),
    ('Chemical Data Collections',           '2405-8300', True),
    ('Data in Brief',                       '2352-3409', True),
    ('Nuclear Data Sheets',                 '0090-3752', True),
    ('Genomics Data',                       '2213-5960', False),
]

SPRINGER = [
    ('Scientific Data',        '2052-4463'),
    ('Human Genome Variation', '2054-345X'),
    ('Neuroinformatics',       '1559-0089'),
]

WILEY = [
    ('Geoscience Data Journal',         '2049-6060', True),
    ('Global Ecology and Biogeography', '1466-8238', False),
    ('Journal of Environmental Quality','1537-2537', False),
    ('Ecological Research',             '1440-1703', False),
]


def http_get(url, headers=None, retries=6, timeout=40, retry_403=False):
    """retry_403: Springer는 과부하 시 403(rate limit)을 반환하므로 백오프 후 재시도."""
    for i in range(retries):
        try:
            r = requests.get(url, headers=headers, timeout=timeout, verify=False)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 502, 503) or (retry_403 and r.status_code == 403):
                time.sleep(5 * (i + 1))
                continue
            return r
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def title_is_data(title):
    if not title:
        return False
    tl = title.lower()
    # 제목 앞부분에 유형 표기가 있는 경우 (예: "Data paper: ...", "[Data note] ...")
    head = tl[:60]
    return any(kw in head for kw in DA_KEYWORDS)


# ── Elsevier (Scopus Search API) ─────────────────────────────────────────────
def _scopus_query(query, hdr):
    """단일 Scopus 쿼리를 5000건 상한까지 페이징."""
    recs, start, COUNT, total = [], 0, 25, None
    while True:
        url = (f'https://api.elsevier.com/content/search/scopus'
               f'?query={query}&count={COUNT}&start={start}')
        r = http_get(url, headers=hdr)
        if r is None or r.status_code != 200:
            break
        sr = r.json().get('search-results', {})
        if total is None:
            total = int(sr.get('opensearch:totalResults', 0))
        entries = sr.get('entry', [])
        if not entries or 'error' in entries[0]:
            break
        for e in entries:
            doi = e.get('prism:doi')
            if not doi:
                continue
            recs.append({
                'doi': doi,
                'title': e.get('dc:title', ''),
                'year': (e.get('prism:coverDate') or '')[:4],
                'subtype': e.get('subtypeDescription', ''),
            })
        start += COUNT
        # Scopus는 쿼리당 최대 5000건까지만 페이징 가능
        if start >= min(total or 0, 5000):
            break
        time.sleep(0.15)
    return recs, total


def elsevier_journal(name, issn, pure):
    hdr = {'X-ELS-APIKey': ELS_KEY, 'Accept': 'application/json'}

    recs, total = _scopus_query(f'ISSN({issn})', hdr)

    # 5000건 상한에 걸린 경우 연도별로 쪼개어 전수 수집
    if total and total > 5000:
        seen = set()
        recs = []
        for yr in range(2000, 2027):
            yr_recs, _ = _scopus_query(f'ISSN({issn})%20AND%20PUBYEAR%20IS%20{yr}', hdr)
            for r in yr_recs:
                if r['doi'] not in seen:
                    seen.add(r['doi'])
                    recs.append(r)

    if pure:
        dps = recs
        basis = 'pure journal: 전체 논문 = 데이터 논문'
    else:
        dps = [r for r in recs if title_is_data(r['title'])]
        basis = '제목 기반 판별 (Scopus에 데이터 논문 하위유형 없음)'

    return {
        'publisher': 'Elsevier', 'issn': issn, 'source': 'Scopus Search API',
        'scopus_total': total, 'fetched': len(recs),
        'data_paper_count': len(dps), 'basis': basis, 'data_papers': dps,
    }


# ── Springer Nature (Meta API v2, genre 필드) ────────────────────────────────
def springer_journal(name, issn, endpoint=None, api_key=None):
    """endpoint/api_key 미지정 시 meta/v2 사용.
    meta/v2가 한도 초과(429)면 openaccess 엔드포인트 + OA 키로 폴백."""
    if endpoint is None:
        # meta/v2 가용성 사전 점검
        probe = http_get(f'https://api.springernature.com/meta/v2/json'
                         f'?q=issn:{issn}&s=1&p=1&api_key={SPR_KEY}')
        if probe is not None and probe.status_code == 200:
            endpoint, api_key = 'meta/v2/json', SPR_KEY
        else:
            code = getattr(probe, 'status_code', None)
            print(f'      [Springer] meta/v2 사용 불가(status={code}) '
                  f'→ openaccess 엔드포인트로 폴백', flush=True)
            endpoint, api_key = 'openaccess/json', SPR_OA_KEY

    recs = []
    start = 1
    PAGE = 25          # 무료 tier 상한 (50 이상은 premium)
    total = None
    while True:
        url = (f'https://api.springernature.com/{endpoint}'
               f'?q=issn:{issn}&s={start}&p={PAGE}&api_key={api_key}')
        r = http_get(url, retry_403=True)
        if r is None or r.status_code != 200:
            print(f'      [Springer] 중단: status={getattr(r, "status_code", None)} '
                  f'(수집 {len(recs)}/{total})', flush=True)
            break
        d = r.json()
        if total is None:
            try:
                total = int(d['result'][0]['total'])
            except Exception:
                total = 0
        got = d.get('records', [])
        if not got:
            break
        for rec in got:
            doi = rec.get('doi')
            if not doi:
                continue
            genres = rec.get('genre') or []
            if isinstance(genres, str):
                genres = [genres]
            recs.append({
                'doi': doi,
                'title': rec.get('title', ''),
                'year': (rec.get('publicationDate') or '')[:4],
                'genre': genres,
            })
        start += PAGE
        if start > (total or 0):
            break
        time.sleep(0.4)

    def genre_is_data(g_list):
        """genre 라벨이 데이터 논문 유형인지 판별.

        Springer는 'Data Original Article', 'Data Report' 처럼 'data' + 문헌유형
        조합 라벨을 쓴다. 'data article' 같은 연속 부분문자열 매칭만으로는
        'Data Original Article'을 놓치므로, 'data'로 시작하고 문헌유형 명사를
        포함하는 라벨도 데이터 유형으로 인정한다.
        (단 'Software Original Article' 등 비데이터 유형은 제외)
        """
        DOC_NOUNS = ('article', 'paper', 'report', 'note', 'descriptor',
                     'compilation', 'release', 'record', 'collection')
        for g in g_list:
            gl = str(g).lower().strip()
            if any(kw in gl for kw in DA_KEYWORDS):
                return True
            toks = gl.split()
            if toks and toks[0] == 'data' and any(n in toks for n in DOC_NOUNS):
                return True
        return False

    dps = [r for r in recs if genre_is_data(r['genre'])]
    return {
        'publisher': 'Springer Nature', 'issn': issn,
        'source': f'Springer API {endpoint} (genre 필드)',
        'api_total': total, 'fetched': len(recs),
        'data_paper_count': len(dps),
        'basis': 'genre 필드에 실제 논문 유형 존재 (정확)',
        'genres_seen': sorted({g for r in recs for g in r['genre']}),
        'data_papers': dps,
    }


# ── Wiley (Crossref) ────────────────────────────────────────────────────────
def wiley_journal(name, issn, pure):
    recs = []
    cursor = '*'
    total = None
    while True:
        url = (f'https://api.crossref.org/journals/{issn}/works'
               f'?rows=1000&cursor={cursor}&mailto={MAILTO}'
               f'&select=DOI,title,issued,type,group-title')
        r = http_get(url)
        if r is None or r.status_code != 200:
            break
        msg = r.json().get('message', {})
        if total is None:
            total = msg.get('total-results', 0)
        items = msg.get('items', [])
        if not items:
            break
        for it in items:
            titles = it.get('title') or ['']
            parts = (it.get('issued', {}).get('date-parts') or [[None]])[0]
            recs.append({
                'doi': it.get('DOI', ''),
                'title': titles[0] if titles else '',
                'year': str(parts[0]) if parts and parts[0] else '',
                'group_title': it.get('group-title', ''),
            })
        nxt = msg.get('next-cursor')
        if not nxt or len(items) < 1000:
            break
        cursor = nxt
        time.sleep(0.15)

    if pure:
        dps = recs
        basis = 'pure journal: 전체 논문 = 데이터 논문'
    else:
        def is_dp(r):
            if any(kw in str(r['group_title']).lower() for kw in DA_KEYWORDS):
                return True
            return title_is_data(r['title'])
        dps = [r for r in recs if is_dp(r)]
        basis = 'Crossref group-title + 제목 기반 판별 (Wiley TDM은 전문 전용으로 유형 미제공)'

    return {
        'publisher': 'Wiley', 'issn': issn, 'source': 'Crossref API',
        'crossref_total': total, 'fetched': len(recs),
        'data_paper_count': len(dps), 'basis': basis, 'data_papers': dps,
    }


# ── 출판사별 워커 ────────────────────────────────────────────────────────────
import threading
_LOCK = threading.Lock()
_RESULTS = {}


def _load_existing():
    try:
        with open(OUT_JSON, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save(name, payload):
    """저널 하나가 끝날 때마다 즉시 저장 (중단 시 재개 가능)."""
    with _LOCK:
        _RESULTS[name] = payload
        with open(OUT_JSON, 'w', encoding='utf-8') as f:
            json.dump(_RESULTS, f, ensure_ascii=False, indent=1)


def _run_group(label, entries, fn):
    for entry in entries:
        name = entry[0]
        if name in _RESULTS and _RESULTS[name].get('data_papers') is not None \
           and not _RESULTS[name].get('error'):
            print(f'  [{label}] {name} — 이미 수집됨, 건너뜀', flush=True)
            continue
        print(f'  [{label}] {name} ...', flush=True)
        try:
            payload = fn(*entry)
        except Exception as e:
            payload = {'publisher': label, 'error': str(e), 'data_papers': []}
        _save(name, payload)
        print(f'     → {payload.get("data_paper_count", 0)} / {payload.get("fetched", 0)}', flush=True)


def main():
    print('=== 출판사별 병렬 수집 시작 (Elsevier / Springer Nature / Wiley) ===')
    _RESULTS.update(_load_existing())
    if _RESULTS:
        print(f'기존 결과 {len(_RESULTS)}개 저널 로드, 재개합니다.')

    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {
            ex.submit(_run_group, 'Elsevier', ELSEVIER, elsevier_journal): 'Elsevier',
            ex.submit(_run_group, 'Springer Nature', SPRINGER, springer_journal): 'Springer Nature',
            ex.submit(_run_group, 'Wiley', WILEY, wiley_journal): 'Wiley',
        }
        for f in as_completed(futs):
            pub = futs[f]
            try:
                f.result()
            except Exception as e:
                print(f'{pub} 실패: {e}')
            print(f'>>> {pub} 완료', flush=True)

    results = _RESULTS

    print(f'\n저장: {OUT_JSON}')
    print(f'{"저널":<45} {"DP":>6} {"수집":>8}  근거')
    for j, v in results.items():
        print(f'  {j:<45} {v.get("data_paper_count",0):>5} {v.get("fetched",0):>8}  {v.get("source","")}')


if __name__ == '__main__':
    main()
