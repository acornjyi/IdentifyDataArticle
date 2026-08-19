"""
F1000 계열 4종의 데이터 논문 DOI 재수집 (DATA_NOTE + GENOME_NOTE).

기존 수집의 한계:
  extapi를 'type:DATA_NOTE' 로만 조회해, F1000 플랫폼의 또 다른 데이터 유형인
  'GENOME_NOTE'(게놈 서열 데이터 논문)를 통째로 놓쳤다.
  Europe PMC의 PUB_TYPE:"data-paper" 는 두 유형을 모두 포함하므로,
  EPMC에만 있고 extapi(DATA_NOTE)에는 없는 항목이 다수 발생했다.

검증 결과(2026-08-19):
  F1000Research 사이트의 자체 필터(/browse/articles?articleTypes=DATA_NOTE)도
  199건으로, 기존 수집치(197)와 사실상 동일했다. 즉 Data Note 자체의 누락은
  거의 없었고, 실제 누락분은 GENOME_NOTE 유형이었다.

수집 방식:
  각 저널 host의 extapi 를 유형별로 순회 → 합집합
  추가로 Europe PMC PUB_TYPE:"data-paper" 를 대조해 잔여 누락을 보완한다.

출력: f1000_family_dp_dois.json
"""
import re, sys, json, time
import requests, warnings
from collections import Counter
from curl_cffi import requests as cr

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'f1000_family_dp_dois.json'
EPMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'

# F1000 플랫폼의 데이터 논문 유형
DATA_TYPES = {'DATA_NOTE': 'Data Note', 'GENOME_NOTE': 'Genome Note'}

JOURNALS = {
    'F1000Research':          {'host': 'f1000research.com',                'issn': '2046-1402'},
    'Wellcome Open Research': {'host': 'wellcomeopenresearch.org',         'issn': '2398-502X'},
    'Open Research Europe':   {'host': 'open-research-europe.ec.europa.eu', 'issn': '2732-5121'},
    'Gates Open Research':    {'host': 'gatesopenresearch.org',            'issn': '2572-4754'},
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


def extapi_type(s, host, artype):
    """extapi 유형 필터로 DOI 전수 수집."""
    dois, page = [], 1
    while page <= 200:
        t = get(s, f'https://{host}/extapi/search',
                {'q': f'type:{artype}', 'page': page})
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


def epmc_datapapers(issn):
    """Europe PMC PUB_TYPE:data-paper (DOI, 연도, 제목)."""
    out, cursor = {}, '*'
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
        for x in recs:
            doi = (x.get('doi') or '').strip()
            if doi:
                out[doi] = {'year': str(x.get('pubYear') or ''),
                            'title': (x.get('title') or '').strip().rstrip('.')}
        nxt = j.get('nextCursorMark')
        if not nxt or nxt == cursor:
            break
        cursor = nxt
        time.sleep(0.2)
    return out


def fill_years(recs, batch=40):
    """연도·제목 미상 항목을 Europe PMC 배치 조회로 보강."""
    todo = [r for r in recs if not r.get('year')]
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        q = ' OR '.join(f'DOI:"{r["doi"]}"' for r in chunk)
        try:
            rr = requests.get(EPMC, params={'query': q, 'format': 'json',
                                            'pageSize': 100, 'resultType': 'lite'},
                              timeout=60, verify=False)
            m = {}
            for x in rr.json().get('resultList', {}).get('result', []):
                doi = (x.get('doi') or '').lower()
                if doi:
                    m[doi] = (str(x.get('pubYear') or ''),
                              (x.get('title') or '').strip().rstrip('.'))
            for r in chunk:
                y, t = m.get(r['doi'].lower(), ('', ''))
                r['year'] = r.get('year') or y
                r['title'] = r.get('title') or t
        except Exception:
            pass
        time.sleep(0.2)


def base(doi):
    return re.sub(r'\.\d+$', '', (doi or '').lower())


def main():
    results = {}
    for name, cfg in JOURNALS.items():
        s = sess()
        print(f'\n=== {name} ({cfg["host"]}) ===', flush=True)

        by_type, recs, seen = {}, [], set()
        for code, label in DATA_TYPES.items():
            dois = extapi_type(s, cfg['host'], code)
            by_type[label] = len(dois)
            print(f'  extapi {code:<12}: {len(dois):>5}건', flush=True)
            for d in dois:
                if base(d) in seen:
                    continue
                seen.add(base(d))
                recs.append({'doi': d, 'title': '', 'year': '', 'type': label})

        # Europe PMC 대조 보완
        ep = epmc_datapapers(cfg['issn'])
        added = 0
        for doi, meta in ep.items():
            if base(doi) in seen:
                continue
            seen.add(base(doi))
            recs.append({'doi': doi, 'title': meta['title'], 'year': meta['year'],
                         'type': 'Data paper (EuropePMC PUB_TYPE=data-paper)',
                         'source_note': 'EuropePMC 보완 (extapi 유형 필터 미포착)'})
            added += 1
        print(f'  EuropePMC 대조   : {len(ep):>5}건 → 보완 +{added}', flush=True)

        fill_years(recs)
        yrs = Counter(r['year'] for r in recs if r['year'])

        results[name] = {
            'journal': name, 'publisher': 'F1000Research (Taylor & Francis)',
            'issn': cfg['issn'], 'host': cfg['host'],
            'source': 'F1000 extapi 유형 필터(DATA_NOTE + GENOME_NOTE) + EuropePMC 보완',
            'basis': ("F1000 플랫폼의 데이터 논문 유형은 Data Note와 Genome Note 두 가지다. "
                      "기존 수집은 DATA_NOTE만 조회해 GENOME_NOTE를 놓쳤다. "
                      "두 유형을 합집합으로 수집하고, EuropePMC PUB_TYPE='data-paper'로 "
                      "잔여 누락을 보완했다. 버전 접미어(.1/.2/.3)는 base DOI 기준 중복 제거"),
            'counts_by_type': by_type,
            'epmc_total': len(ep), 'epmc_supplemented': added,
            'data_paper_count': len(recs), 'data_papers': recs,
            'years': dict(sorted(yrs.items())),
        }
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f'  → 최종 {len(recs):,}건', flush=True)

    print(f'\n저장: {OUT}')
    print('\n요약 (기존 → 신규)')
    prev = {'F1000Research': 197, 'Wellcome Open Research': 1973,
            'Open Research Europe': 74, 'Gates Open Research': 13}
    tot_prev = tot_new = 0
    for n, v in results.items():
        p, c = prev.get(n, 0), v['data_paper_count']
        tot_prev += p; tot_new += c
        print(f'  {n:<24} {p:>5} → {c:>5}  (+{c-p})  {v["counts_by_type"]}')
    print(f'  {"합계":<24} {tot_prev:>5} → {tot_new:>5}  (+{tot_new-tot_prev})')


if __name__ == '__main__':
    main()
