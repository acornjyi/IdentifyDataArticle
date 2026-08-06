"""
Genomics Data (Elsevier): ScienceDirect Article Retrieval API의 pubType으로 데이터 논문 판별.

Scopus Search API에는 데이터 논문 하위유형이 없어 제목 판별이 실패했다.
대신 각 논문의 ScienceDirect 메타데이터(coredata.pubType)를 조회하면
데이터 논문은 pubType='dat' 로 표기된다.
(D:/DataPubStats/datapubstats/scripts/scrape_manual.py 의 do_elsevier 방식)
"""
import sys, json, time
import requests, warnings
from concurrent.futures import ThreadPoolExecutor, as_completed

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
KEY = open(D + '.elsevier_key').read().strip()
HDR = {'X-ELS-APIKey': KEY, 'Accept': 'application/json'}

TARGETS = [('Genomics Data', '2213-5960')]


def list_articles(issn):
    """Scopus로 저널 전체 논문의 (pii, doi, year) 목록 확보."""
    arts, start = [], 0
    while True:
        try:
            r = requests.get('https://api.elsevier.com/content/search/scopus',
                             params={'query': f'ISSN({issn})', 'count': 25,
                                     'start': start,
                                     'field': 'pii,prism:doi,prism:coverDate,dc:title'},
                             headers=HDR, timeout=60, verify=False)
        except Exception:
            time.sleep(3); continue
        if r.status_code != 200:
            break
        j = r.json().get('search-results', {})
        ents = j.get('entry', [])
        if not ents or (len(ents) == 1 and 'error' in ents[0]):
            break
        for e in ents:
            y = (e.get('prism:coverDate') or '')[:4]
            arts.append({
                'pii': e.get('pii'), 'doi': e.get('prism:doi'),
                'year': y if y.isdigit() else '',
                'title': e.get('dc:title', ''),
            })
        tot = int(j.get('opensearch:totalResults', '0'))
        start += 25
        if start >= tot:
            break
        time.sleep(0.15)
    return arts


def pub_type(a):
    """논문 1건의 pubType 조회."""
    url = (f"https://api.elsevier.com/content/article/pii/{a['pii']}" if a.get('pii')
           else f"https://api.elsevier.com/content/article/doi/{a['doi']}")
    for _ in range(3):
        try:
            rr = requests.get(url, params={'httpAccept': 'application/json',
                                           'view': 'META'},
                              headers=HDR, timeout=40, verify=False)
            if rr.status_code == 200:
                cd = (rr.json().get('full-text-retrieval-response', {})
                        .get('coredata', {}))
                return a, cd.get('pubType')
            if rr.status_code == 429:
                time.sleep(3); continue
            return a, None
        except Exception:
            time.sleep(2)
    return a, None


def main():
    out = {}
    for name, issn in TARGETS:
        print(f'[{name}] Scopus 목록 조회 ...', flush=True)
        arts = list_articles(issn)
        print(f'  전체 {len(arts)}건 → pubType 조회 시작', flush=True)

        dps, ptc, done = [], {}, 0
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(pub_type, a) for a in arts]
            for f in as_completed(futs):
                a, pt = f.result()
                ptc[pt] = ptc.get(pt, 0) + 1
                if pt == 'dat':
                    dps.append({'doi': a['doi'], 'title': a['title'],
                                'year': a['year'], 'type': 'Data article (pubType=dat)'})
                done += 1
                if done % 100 == 0:
                    print(f'    {done}/{len(arts)} 조회, dat={len(dps)}', flush=True)

        out[name] = {
            'publisher': 'Elsevier', 'issn': issn,
            'source': 'ScienceDirect Article Retrieval API (coredata.pubType)',
            'basis': "pubType='dat' = 데이터 논문 (Scopus에는 하위유형 없어 개별 조회)",
            'scopus_total': len(arts), 'fetched': len(arts),
            'pubtype_dist': dict(sorted(ptc.items(), key=lambda x: -x[1])),
            'data_paper_count': len(dps), 'data_papers': dps,
        }
        print(f'  → dat={len(dps)} / {len(arts)}  분포={out[name]["pubtype_dist"]}',
              flush=True)

    # 기존 결과에 병합
    pubf = D + 'publisher_dp_dois.json'
    d = json.load(open(pubf, encoding='utf-8'))
    d.update(out)
    json.dump(d, open(pubf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n병합 저장: {pubf}')


if __name__ == '__main__':
    main()
