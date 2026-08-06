"""
Atomic Data and Nuclear Data Tables / Nuclear Data Sheets 재수집 (API 기반).

사용자 지정 기준: 논문 유형이 'full-length article' 또는 'research article'인
논문만 데이터 논문으로 간주.

왜 API인가:
  ScienceDirect 이슈 TOC 크롤링을 시도했으나 서버가 강하게 제한(실패율 76%)했다.
  Elsevier API 키가 있으므로 정식 경로를 사용한다 — 결과도 더 정확하다.

경로:
  1) Crossref ISSN 전수로 DOI 목록 확보 (Scopus보다 커버리지 넓음)
  2) 각 DOI를 Elsevier Article Retrieval API(view=META)로 조회 → coredata.pubType
  3) pubType == 'fla' 만 채택
     'fla' = Full-Length Article. ScienceDirect 이슈 TOC에서 이 코드가
     화면 라벨 '.js-article-subtype' = "Research article" 로 표시되는 것을 확인함
     (즉 사용자가 지정한 두 표현이 동일 유형을 가리킴).

증분 저장으로 재개 가능.
"""
import sys, json, time, re, threading
import requests, warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'elsevier_fla_dois.json'
CACHE = D + 'elsevier_pubtype_cache.json'
MAIL = 'acorn@kisti.re.kr'
KEY = open(D + '.elsevier_key').read().strip()
HDR = {'X-ELS-APIKey': KEY, 'Accept': 'application/json'}

ACCEPT = {'fla'}          # Full-length article (= 화면 라벨 'Research article')

JOURNALS = {
    'Atomic Data and Nuclear Data Tables': dict(issn='0092-640X', pub='Elsevier'),
    'Nuclear Data Sheets':                  dict(issn='0090-3752', pub='Elsevier'),
}

SUBTYPE_LABEL = {
    'fla': 'Full-length article (= Research article)',
    'mis': 'Miscellaneous', 'rev': 'Review article', 'sco': 'Short communication',
    'edi': 'Editorial', 'err': 'Erratum', 'cor': 'Correspondence',
    'ind': 'Index', 'con': 'Contents', 'abs': 'Abstract', 'prp': 'Preface',
    'ann': 'Announcement', 'brv': 'Book review', 'edb': 'Editorial board',
    'pub': "Publisher's note", 'dis': 'Discussion', 'nws': 'News',
    'cnf': 'Conference info', 'dat': 'Data article', 'mic': 'Micro article',
}

_lock = threading.Lock()
try:
    with open(CACHE, encoding='utf-8') as f:
        PT_CACHE = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    PT_CACHE = {}


def crossref_dois(issn):
    """Crossref ISSN 전수 DOI 목록."""
    out, cursor = [], '*'
    while True:
        url = (f'https://api.crossref.org/journals/{issn}/works'
               f'?rows=1000&cursor={cursor}&mailto={MAIL}'
               f'&select=DOI,title,issued,type')
        try:
            r = requests.get(url, timeout=90, verify=False)
            if r.status_code != 200:
                break
            msg = r.json()['message']
        except Exception:
            break
        items = msg.get('items', [])
        if not items:
            break
        for it in items:
            if it.get('type') != 'journal-article':
                continue
            t = it.get('title') or ['']
            parts = (it.get('issued', {}).get('date-parts') or [[None]])[0]
            out.append({'doi': it.get('DOI', ''),
                        'title': re.sub(r'<[^>]+>', '', t[0] if t else ''),
                        'year': str(parts[0]) if parts and parts[0] else ''})
        nxt = msg.get('next-cursor')
        if not nxt or len(items) < 1000:
            break
        cursor = nxt
        time.sleep(0.2)
    return out


def pub_type(doi):
    """DOI → pubType (캐시 사용)."""
    with _lock:
        if doi in PT_CACHE:
            return PT_CACHE[doi]
    val = None
    for attempt in range(3):
        try:
            r = requests.get(f'https://api.elsevier.com/content/article/doi/{doi}',
                             params={'httpAccept': 'application/json', 'view': 'META'},
                             headers=HDR, timeout=40, verify=False)
            if r.status_code == 200:
                cd = (r.json().get('full-text-retrieval-response', {})
                        .get('coredata', {}))
                val = cd.get('pubType') or ''
                break
            if r.status_code == 429:
                time.sleep(3 * (attempt + 1)); continue
            val = f'HTTP{r.status_code}'
            break
        except Exception:
            time.sleep(2 * (attempt + 1))
    if val is None:
        val = 'FETCH_FAIL'
    with _lock:
        PT_CACHE[doi] = val
    return val


def save_cache():
    with _lock:
        with open(CACHE, 'w', encoding='utf-8') as f:
            json.dump(PT_CACHE, f)


def collect(name, cfg):
    print(f'[{name}] Crossref DOI 목록 ...', flush=True)
    arts = crossref_dois(cfg['issn'])
    print(f'  전체 {len(arts)}건 → pubType 조회', flush=True)

    dist = Counter()
    dps, done = [], 0
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(pub_type, a['doi']): a for a in arts}
        for f in as_completed(futs):
            a = futs[f]
            pt = (f.result() or '').strip()
            dist[pt or '(없음)'] += 1
            if pt in ACCEPT:
                dps.append({'doi': a['doi'], 'title': a['title'],
                            'year': a['year'],
                            'type': SUBTYPE_LABEL.get(pt, pt)})
            done += 1
            if done % 250 == 0:
                print(f'    {done}/{len(arts)}, 채택 {len(dps)}', flush=True)
                save_cache()
    save_cache()

    n_fail = sum(v for k, v in dist.items() if k.startswith(('HTTP', 'FETCH_FAIL')))
    return {
        'publisher': cfg['pub'], 'issn': cfg['issn'],
        'source': 'Elsevier Article Retrieval API (coredata.pubType) + Crossref DOI 전수',
        'basis': ("사용자 지정 기준: full-length article / research article 만 채택. "
                  "pubType='fla' = Full-Length Article이며, ScienceDirect 이슈 TOC에서 "
                  "이 코드가 화면 라벨 'Research article'로 표시됨을 확인 "
                  "(두 표현이 동일 유형). mis/rev/edi 등은 제외"),
        'crossref_total': len(arts), 'fetched': len(arts),
        'pubtype_dist': {f'{k} ({SUBTYPE_LABEL.get(k, "?")})': v
                         for k, v in dist.most_common()},
        'lookup_failed': n_fail,
        'data_paper_count': len(dps),
        'data_papers': dps,
    }


def main():
    results = {}
    try:
        with open(OUT, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}개 로드')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    for name, cfg in JOURNALS.items():
        if name in results and not results[name].get('error'):
            print(f'[{name}] 이미 수집됨, 건너뜀'); continue
        try:
            res = collect(name, cfg)
        except Exception as e:
            res = {'publisher': cfg['pub'], 'error': str(e),
                   'data_papers': [], 'data_paper_count': 0, 'fetched': 0}
        results[name] = res
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f'>>> {name}: 데이터논문 {res.get("data_paper_count",0)} '
              f'/ 전체 {res.get("fetched",0)} (조회실패 {res.get("lookup_failed",0)})',
              flush=True)
        if res.get('pubtype_dist'):
            print(f'    유형 분포: {res["pubtype_dist"]}', flush=True)

    print(f'\n저장: {OUT}')


if __name__ == '__main__':
    main()
