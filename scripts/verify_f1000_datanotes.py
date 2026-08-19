"""
F1000 계열 저널의 Data Note 수집 누락 여부 교차 검증.

방법 3가지를 대조한다.
 A) extapi  : /extapi/search?q=type:DATA_NOTE  (기존 수집에 사용한 경로)
 B) 웹 목록  : /browse/articles?articleTypes=DATA_NOTE&page=N  (사이트 실제 필터)
 C) EuropePMC: ISSN + PUB_TYPE:"data-paper"

B의 article ID(예: 15-1021)를 DOI로 해석해 A와 차집합을 낸다.

대상: F1000Research / Wellcome Open Research / Open Research Europe / Gates Open Research
"""
import re, sys, json, time
import requests, warnings
from curl_cffi import requests as cr
from bs4 import BeautifulSoup

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'f1000_verify.json'
EPMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'

JOURNALS = {
    'F1000Research':          {'host': 'f1000research.com',              'issn': '2046-1402'},
    'Wellcome Open Research': {'host': 'wellcomeopenresearch.org',       'issn': '2398-502X'},
    'Open Research Europe':   {'host': 'open-research-europe.ec.europa.eu', 'issn': '2732-5121'},
    'Gates Open Research':    {'host': 'gatesopenres.org',               'issn': '2572-4754'},
}


def sess():
    return cr.Session(impersonate='chrome', timeout=45)


def get(s, url, params=None, retries=3):
    for i in range(retries):
        try:
            r = s.get(url, params=params)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(4 * (i + 1)); continue
            return None
        except Exception:
            time.sleep(2 * (i + 1))
    return None


# ── A) extapi ───────────────────────────────────────────────────────────────
def via_extapi(s, host):
    dois, page = [], 1
    while True:
        t = get(s, f'https://{host}/extapi/search',
                {'q': 'type:DATA_NOTE', 'page': page})
        if not t:
            break
        found = re.findall(r'<doi>([^<]+)</doi>', t)
        if not found:
            break
        dois += found
        tp = re.search(r'totalNumberOfPages="(\d+)"', t)
        if not tp or page >= int(tp.group(1)):
            break
        page += 1
        time.sleep(0.3)
    return sorted(set(dois))


# ── B) 웹 목록 (사이트 실제 필터) ────────────────────────────────────────────
def via_browse(s, host):
    """/browse/articles?articleTypes=DATA_NOTE 를 끝까지 순회.
    각 항목의 article ID(예: 15-1021)와, 상세 링크에서 DOI를 얻는다."""
    ids, page, empty = [], 1, 0
    while page <= 400:
        t = get(s, f'https://{host}/browse/articles',
                {'articleTypes': 'DATA_NOTE', 'page': page})
        if not t:
            break
        got = sorted(set(re.findall(r'/articles/(\d+-\d+)', t)))
        if not got:
            empty += 1
            if empty >= 2:
                break
        else:
            empty = 0
            ids += got
        page += 1
        time.sleep(0.25)
    return sorted(set(ids))


def ids_to_dois(s, host, ids):
    """article ID → DOI (상세 페이지의 citation_doi 메타 태그)."""
    out = {}
    for i, aid in enumerate(ids, 1):
        t = get(s, f'https://{host}/articles/{aid}')
        doi = ''
        if t:
            m = (re.search(r'name="citation_doi"\s+content="([^"]+)"', t)
                 or re.search(r'(10\.12688/[a-z]+\.\d+\.\d+)', t))
            if m:
                doi = m.group(1)
        out[aid] = doi
        if i % 50 == 0:
            print(f'      DOI 해석 {i}/{len(ids)}', flush=True)
        time.sleep(0.2)
    return out


# ── C) Europe PMC ───────────────────────────────────────────────────────────
def via_epmc(issn):
    dois, cursor = [], '*'
    while True:
        try:
            r = requests.get(EPMC, params={
                'query': f'ISSN:"{issn}" AND PUB_TYPE:"data-paper"',
                'format': 'json', 'pageSize': 1000, 'cursorMark': cursor,
                'resultType': 'lite'}, timeout=90, verify=False)
            j = r.json()
        except Exception:
            break
        recs = j.get('resultList', {}).get('result', [])
        if not recs:
            break
        dois += [(x.get('doi') or '').strip() for x in recs if x.get('doi')]
        nxt = j.get('nextCursorMark')
        if not nxt or nxt == cursor:
            break
        cursor = nxt
        time.sleep(0.2)
    return sorted(set(d for d in dois if d))


def base(doi):
    """버전 접미어 제거: 10.12688/f1000research.8950.3 → ...8950"""
    return re.sub(r'\.\d+$', '', (doi or '').lower())


def main():
    results = {}
    for name, cfg in JOURNALS.items():
        s = sess()
        print(f'\n=== {name} ===', flush=True)

        a = via_extapi(s, cfg['host'])
        print(f'  A) extapi        : {len(a)}건', flush=True)

        ids = via_browse(s, cfg['host'])
        print(f'  B) 웹 목록 항목   : {len(ids)}건 → DOI 해석 중...', flush=True)
        idmap = ids_to_dois(s, cfg['host'], ids)
        b = sorted(set(d for d in idmap.values() if d))
        print(f'  B) 웹 목록 DOI    : {len(b)}건', flush=True)

        c = via_epmc(cfg['issn'])
        print(f'  C) EuropePMC     : {len(c)}건', flush=True)

        ab, bb, cb = set(map(base, a)), set(map(base, b)), set(map(base, c))
        only_b = sorted(bb - ab)      # 웹에는 있는데 extapi에 없음 = 누락
        only_c = sorted(cb - ab)      # EPMC에는 있는데 extapi에 없음
        only_a = sorted(ab - bb)

        print(f'  → 웹에만 있음(extapi 누락): {len(only_b)}건')
        print(f'  → EPMC에만 있음          : {len(only_c)}건')
        print(f'  → extapi에만 있음        : {len(only_a)}건')

        # 누락분의 실제 DOI(버전 포함) 복원
        b_by_base = {base(d): d for d in b}
        c_by_base = {base(d): d for d in c}
        missing = []
        for k in sorted(set(only_b) | set(only_c)):
            missing.append({'doi': b_by_base.get(k) or c_by_base.get(k) or k,
                            'found_in': ('web' if k in bb else '') +
                                        ('+epmc' if k in cb else '')})

        results[name] = {
            'extapi_count': len(a), 'web_count': len(b), 'epmc_count': len(c),
            'extapi_dois': a, 'web_dois': b, 'epmc_dois': c,
            'missing_from_extapi': missing,
            'missing_count': len(missing),
        }
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)

    print(f'\n저장: {OUT}')
    print('\n요약')
    for n, v in results.items():
        print(f'  {n:<24} extapi {v["extapi_count"]:>5} / web {v["web_count"]:>5} / '
              f'epmc {v["epmc_count"]:>5} → 누락 {v["missing_count"]}')


if __name__ == '__main__':
    main()
