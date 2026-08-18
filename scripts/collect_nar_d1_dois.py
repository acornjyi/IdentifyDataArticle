"""
Nucleic Acids Research (OUP) 의 Database Issue 데이터 논문 DOI 수집.

가설(사용자 제시): NAR의 data article은 'Database' 섹션에서 발간되는
journal article이며, 매년 1월 발간되는 D1 issue(Database Issue)로 나온다.
→ 실측으로 확인됨. 다만 issue 라벨이 연도에 따라 6종으로 제각각이었다.

판별 기준:
  type == 'journal-article' AND 페이지가 D 접두어(^D\\d) — 예: D1243-D1249
  NAR은 Database Issue 게재물에만 D 접두어 페이지를 부여하므로, 이것이
  issue 라벨보다 안정적인 식별자다.

  issue 라벨을 그대로 쓰면 안 되는 이유 (실측 분포):
    'D1' 2585 / 'Database' 603 / 'suppl_1' 252 / '90001' 163 /
    'Database issue' 139 / 'Supplement_1' 2
  → 'D1'만 채택하면 2012년 이전 Database Issue 1,159건이 통째로 누락된다.

  편집자료(Editorial / Correction 등)는 제목 패턴으로 제외한다.

접근: academic.oup.com 은 봇 차단(403)이라 크롤링 불가 → Crossref works API 사용.

출력: nar_d1_dp_dois.json
"""
import sys, json, re, time
import requests, warnings
from collections import Counter

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'nar_d1_dp_dois.json'
CACHE = D + 'nar_all_items.json'
MAIL = 'acorn@kisti.re.kr'
ISSN = '1362-4962'
ISSN_PRINT = '0305-1048'

D_PAGE = re.compile(r'^D\d')
NON_ARTICLE = re.compile(
    r'^(editorial|erratum|corrigend|correction|preface|foreword|introduction|'
    r'acknowledg|index|contents|masthead|in this issue)', re.I)


def harvest(issn):
    items, cursor, n = [], '*', 0
    while True:
        url = (f'https://api.crossref.org/journals/{issn}/works'
               f'?rows=1000&cursor={cursor}&mailto={MAIL}'
               f'&select=DOI,title,issue,volume,page,type,issued')
        for a in range(4):
            try:
                r = requests.get(url, timeout=120, verify=False)
                if r.status_code == 200:
                    break
                time.sleep(3 * (a + 1))
            except Exception:
                time.sleep(3 * (a + 1))
        else:
            print('  요청 실패 — 중단', flush=True); break
        try:
            msg = r.json()['message']
        except Exception:
            break
        got = msg.get('items', [])
        if not got:
            break
        items += got; n += len(got)
        if n % 10000 < 1000:
            print(f'  ... {n:,}건', flush=True)
        nxt = msg.get('next-cursor')
        if not nxt or len(got) < 1000:
            break
        cursor = nxt
        time.sleep(0.2)
    return items


def main():
    # 캐시 재사용 (Crossref 5만여 건 재조회 회피)
    try:
        with open(CACHE, encoding='utf-8') as f:
            items = json.load(f)
        print(f'[NAR] 캐시 사용: {len(items):,}건')
    except (FileNotFoundError, json.JSONDecodeError):
        print(f'[NAR] Crossref 전체 works 순회 (issn={ISSN}) ...', flush=True)
        items = harvest(ISSN)
        with open(CACHE, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False)
        print(f'  전체 {len(items):,}건')

    issue_dist, excluded = Counter(), []
    seen, dps = set(), []

    for it in items:
        if it.get('type') != 'journal-article':
            continue
        page = (it.get('page') or '').strip()
        if not D_PAGE.match(page):
            continue
        title = re.sub(r'<[^>]+>', '', (it.get('title') or [''])[0]).strip()
        iss = (it.get('issue') or '').strip()
        issue_dist[iss or '(없음)'] += 1
        parts = (it.get('issued', {}).get('date-parts') or [[None]])[0]
        rec = {'doi': it.get('DOI', ''), 'title': title,
               'year': str(parts[0]) if parts and parts[0] else '',
               'volume': (it.get('volume') or '').strip(),
               'issue': iss, 'page': page,
               'type': f'Database Issue article (issue={iss or "-"})'}
        if NON_ARTICLE.match(title):
            excluded.append(rec); continue
        if rec['doi'] and rec['doi'] not in seen:
            seen.add(rec['doi']); dps.append(rec)

    # ── Crossref 등록 누락 보완 (Europe PMC) ────────────────────────────────
    # volume 48(2020 Database Issue)은 Crossref에 63건만 등록돼 있으나
    # Europe PMC에는 153건이 있다. 누락 volume을 EPMC로 채운다.
    EPMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
    by_vol = Counter(r['volume'] for r in dps if r['volume'])
    median = sorted(by_vol.values())[len(by_vol) // 2] if by_vol else 0
    thin = [v for v, n in by_vol.items() if n < median * 0.6]
    epmc_added = 0
    for vol in sorted(thin, key=lambda x: int(x) if x.isdigit() else 0):
        cursor, got_any = '*', 0
        while True:
            try:
                rr = requests.get(EPMC, params={
                    'query': f'ISSN:"{ISSN}" AND VOLUME:{vol} AND ISSUE:"D1"',
                    'format': 'json', 'pageSize': 1000, 'cursorMark': cursor,
                    'resultType': 'core'}, timeout=90, verify=False)
                j = rr.json()
            except Exception:
                break
            recs = j.get('resultList', {}).get('result', [])
            if not recs:
                break
            for x in recs:
                doi = (x.get('doi') or '').strip()
                title = (x.get('title') or '').strip().rstrip('.')
                if not doi or doi in seen or NON_ARTICLE.match(title):
                    continue
                seen.add(doi)
                dps.append({'doi': doi, 'title': title,
                            'year': str(x.get('pubYear') or ''),
                            'volume': vol, 'issue': 'D1',
                            'page': (x.get('pageInfo') or ''),
                            'type': 'Database Issue article (issue=D1)',
                            'source_note': 'Europe PMC 보완 (Crossref 미등록)'})
                epmc_added += 1; got_any += 1
            nxt = j.get('nextCursorMark')
            if not nxt or nxt == cursor:
                break
            cursor = nxt
            time.sleep(0.2)
        print(f'  EPMC 보완 vol {vol}: +{got_any}건', flush=True)

    yrs = Counter(r['year'] for r in dps if r['year'])
    vols = Counter(r['volume'] for r in dps if r['volume'])
    lbls = Counter(r['issue'] or '(없음)' for r in dps)

    res = {'Nucleic Acids Research': {
        'journal': 'Nucleic Acids Research',
        'publisher': 'Oxford University Press',
        'issn': f'{ISSN_PRINT}, {ISSN}',
        'source': 'Crossref works API (page D 접두어 + issue 라벨)',
        'basis': ("NAR의 data article은 'Database' 섹션에서 발간되는 journal article "
                  "(Database Issue)이라는 가설을 실측 확인. 판별은 페이지 D 접두어"
                  "(^D\\d, 예: D1243-D1249) 기준 — issue 라벨이 연도별로 6종"
                  "('D1','Database','suppl_1','90001','Database issue','Supplement_1')"
                  "으로 제각각이어서 'D1'만 쓰면 2012년 이전이 누락된다. "
                  "Editorial/Correction 등 편집자료는 제목 패턴으로 제외. "
                  "academic.oup.com 봇 차단(403)으로 크롤링 불가 → Crossref 사용"),
        'crossref_total': len(items), 'fetched': len(items),
        'issue_labels_of_D_pages': dict(issue_dist.most_common()),
        'issue_labels_adopted': dict(lbls.most_common()),
        'excluded_editorial_count': len(excluded),
        'excluded_editorial_sample': excluded[:10],
        'data_paper_count': len(dps), 'data_papers': dps,
        'years': dict(sorted(yrs.items())),
        'volumes': dict(sorted(vols.items(),
                               key=lambda x: int(x[0]) if x[0].isdigit() else 0)),
        'epmc_supplemented': epmc_added,
        'caveat': ('volume 48(2020 Database Issue)은 Crossref에 63건만 등록돼 있어 '
                   'Europe PMC로 보완 수집했다. 보완 후에도 타 volume 평균보다 '
                   '다소 적을 수 있다 — Crossref/EPMC 양측 등록 상태에 따른 한계'),
    }}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)

    print(f'\nD 접두어 페이지 journal-article: {sum(issue_dist.values()):,}건')
    print(f'  issue 라벨 분포: {dict(issue_dist.most_common())}')
    print(f'  편집자료 제외: {len(excluded)}건')
    print(f'\n채택 데이터 논문: {len(dps):,}건')
    print(f'  연도: {min(yrs)} ~ {max(yrs)} ({len(yrs)}개 연도)')
    print(f'  volume: {len(vols)}개')
    print(f'\n저장: {OUT}')
    print('\n연도별:')
    for y in sorted(yrs):
        print(f'  {y}: {yrs[y]:>4}')


if __name__ == '__main__':
    main()
