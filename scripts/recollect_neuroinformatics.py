"""
Neuroinformatics 전수 재수집.

문제: openaccess 엔드포인트는 OA 논문만 반환 → hybrid 저널인 Neuroinformatics는
      220건(전체 769건 중)만 조회되어 부분 수집.
해결: meta/v2 엔드포인트는 전수를 반환하나 일일 요청 한도(429)에 걸려 있음.
      → 한도 회복까지 주기적으로 재시도한 뒤 전수 수집.
      두 ISSN(1539-2791 print / 1559-0089 electronic) 모두 조회해 합집합.

유형 판별: genre 필드. Springer는 'Data Original Article' 처럼 'data'+문헌유형
          조합 라벨을 사용하므로 토큰 기반으로 판별.
"""
import sys, json, time
import requests, warnings

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
MK = open(D + '.springer_meta_key').read().strip()
OA = open(D + '.springer_oa_key').read().strip()
ISSNS = ['1559-0089', '1539-2791']

DOC_NOUNS = ('article', 'paper', 'report', 'note', 'descriptor',
             'compilation', 'release', 'record', 'collection')
DA_KEYWORDS = ['data paper', 'data article', 'data descriptor', 'data note',
               'data report', 'data compilation', 'data release',
               'database article', 'dataset paper', 'metadata paper']


def genre_is_data(g_list):
    for g in g_list:
        gl = str(g).lower().strip()
        if any(kw in gl for kw in DA_KEYWORDS):
            return True
        toks = gl.split()
        if toks and toks[0] == 'data' and any(n in toks for n in DOC_NOUNS):
            return True
    return False


def probe_meta_v2():
    try:
        r = requests.get('https://api.springernature.com/meta/v2/json',
                         params={'q': 'issn:1559-0089', 's': 1, 'p': 1,
                                 'api_key': MK}, timeout=30, verify=False)
        return r.status_code
    except Exception:
        return None


def harvest(endpoint, key, issn):
    recs, start, PAGE, total = [], 1, 25, None
    while True:
        try:
            r = requests.get(f'https://api.springernature.com/{endpoint}',
                             params={'q': f'issn:{issn}', 's': start,
                                     'p': PAGE, 'api_key': key},
                             timeout=40, verify=False)
        except Exception:
            time.sleep(5); continue
        if r.status_code == 429:
            print(f'    429 — 60초 대기', flush=True)
            time.sleep(60); continue
        if r.status_code != 200:
            print(f'    중단 status={r.status_code} (수집 {len(recs)})', flush=True)
            break
        d = r.json()
        if total is None:
            try:
                total = int(d['result'][0]['total'])
            except Exception:
                total = 0
            print(f'    {endpoint} issn={issn} total={total}', flush=True)
        got = d.get('records', [])
        if not got:
            break
        for rec in got:
            doi = rec.get('doi')
            if not doi:
                continue
            g = rec.get('genre') or []
            if isinstance(g, str):
                g = [g]
            recs.append({'doi': doi, 'title': rec.get('title', ''),
                         'year': (rec.get('publicationDate') or '')[:4],
                         'genre': g})
        start += PAGE
        if start > total:
            break
        time.sleep(0.4)
    return recs, total


def main():
    # 1) meta/v2 한도 회복 대기 (최대 40분)
    endpoint, key, mode = None, None, ''
    for attempt in range(20):
        st = probe_meta_v2()
        if st == 200:
            endpoint, key, mode = 'meta/v2/json', MK, 'meta/v2 (전수)'
            print(f'meta/v2 사용 가능 (시도 {attempt+1})')
            break
        print(f'[{attempt+1}/20] meta/v2 status={st} — 120초 후 재시도', flush=True)
        time.sleep(120)

    if endpoint is None:
        endpoint, key, mode = 'openaccess/json', OA, 'openaccess (OA 한정, 부분)'
        print('meta/v2 한도 회복 실패 → openaccess 폴백 (부분 수집)')

    # 2) 두 ISSN 합집합 수집
    seen, all_recs, totals = set(), [], {}
    for issn in ISSNS:
        recs, total = harvest(endpoint, key, issn)
        totals[issn] = total
        for r in recs:
            if r['doi'] not in seen:
                seen.add(r['doi'])
                all_recs.append(r)
        print(f'  issn={issn}: {len(recs)}건 (누적 고유 {len(all_recs)})', flush=True)

    dps = [r for r in all_recs if genre_is_data(r['genre'])]
    genres = sorted({g for r in all_recs for g in r['genre']})

    partial = endpoint == 'openaccess/json'
    res = {
        'publisher': 'Springer Nature', 'issn': ', '.join(ISSNS),
        'source': f'Springer API {endpoint} (genre 필드)',
        'basis': ('genre 필드의 실제 논문 유형 (Data Original Article 등)'
                  + (' | openaccess 엔드포인트는 OA 논문만 반환 → 부분 수집'
                     if partial else ' | meta/v2 전수 수집')),
        'api_total': max(totals.values()) if totals else 0,
        'issn_totals': totals,
        'fetched': len(all_recs),
        'genres_seen': genres,
        'data_paper_count': len(dps),
        'data_papers': dps,
        'partial': partial,
    }

    pf = D + 'publisher_dp_dois.json'
    d = json.load(open(pf, encoding='utf-8'))
    d['Neuroinformatics'] = res
    json.dump(d, open(pf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'\n=== Neuroinformatics ({mode}) ===')
    print(f'조회 {len(all_recs)}건 / API total {res["api_total"]}')
    print(f'데이터 논문 {len(dps)}건')
    print(f'genres: {genres}')
    print(f'저장: {pf}')


if __name__ == '__main__':
    main()
