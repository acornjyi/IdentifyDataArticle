"""
Atomic Data and Nuclear Data Tables / Nuclear Data Sheets 재수집.

사용자 지정 기준: 논문 유형이 'full-length article' 또는 'research article'인
논문만 데이터 논문으로 간주.

방법: ScienceDirect 이슈 TOC의 논문 유형을 사용.
 - TOC 페이지에 내장된 JSON(application/json, 이중 인코딩)의
   articles.ihp.data.issueBody.includeItem[].documentSubtype 이 유형 코드
 - 검증: documentSubtype='fla' → 화면 표시 라벨 '.js-article-subtype' = "Research article"
         'mis' → "Miscellaneous", 'prp' → 서문/추모 등
 - 따라서 fla(=full-length article = 화면상 Research article)만 채택

접근: 정적 requests는 403 → curl_cffi impersonate="chrome" (TLS 지문) + 세션 워밍업.
      요청 간 지연으로 부하 억제. 증분 저장으로 재개 가능.
"""
import warnings, sys, re, json, time, random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from curl_cffi import requests as cr

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'elsevier_fla_dois.json'
SD = 'https://www.sciencedirect.com'

# 채택할 documentSubtype 코드
#  fla = Full-Length Article (화면 라벨 'Research article')
ACCEPT_SUBTYPES = {'fla'}

JOURNALS = {
    'Atomic Data and Nuclear Data Tables': dict(slug='atomic-data-and-nuclear-data-tables',
                                                issn='0092640X', pub='Elsevier'),
    'Nuclear Data Sheets':                  dict(slug='nuclear-data-sheets',
                                                issn='00903752', pub='Elsevier'),
}


def make_session():
    s = cr.Session(impersonate='chrome', timeout=50)
    s.headers.update({'Accept-Language': 'en-US,en;q=0.9'})
    try:
        s.get(SD + '/')
        time.sleep(1.0)
    except Exception:
        pass
    return s


def fetch(s, url, referer=None, retries=2, backoff=3):
    """403은 대체로 일시적 → 짧게 재시도하고, 남은 실패는 말미 재시도 라운드에서 처리.
    (긴 백오프를 인라인으로 두면 전체 크롤이 수십 배 느려짐)"""
    for i in range(retries):
        try:
            hdr = {'Referer': referer} if referer else None
            r = s.get(url, headers=hdr)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(backoff * (i + 1) + random.uniform(0, 1))
                continue
            return None
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def data_island(html):
    """TOC/issues 페이지에 내장된 이중 인코딩 JSON 파싱."""
    m = re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
                  html, re.S)
    if not m:
        return None
    try:
        return json.loads(json.loads(m.group(1)))
    except Exception:
        try:
            return json.loads(m.group(1))
        except Exception:
            return None


def list_issue_uris(s, slug, issn):
    """연도별 아카이브 API를 순회해 모든 이슈 uriLookup 수집."""
    uris = []
    page = 1
    while True:
        url = f'{SD}/journal/{issn}/years?page-size=20&page={page}&enrich=true'
        html = fetch(s, url, referer=f'{SD}/journal/{slug}/issues')
        if not html:
            break
        try:
            d = json.loads(html)
            # years API는 결과를 {"data": {...}} 로 감싼다
            if isinstance(d, dict) and 'data' in d and 'results' not in d:
                d = d['data']
        except Exception:
            d = data_island(html)
            if isinstance(d, dict):
                d = d.get('issuesArchive', {}).get('data', {})
        if not isinstance(d, dict):
            break
        results = d.get('results', [])
        if not results:
            break
        for yr in results:
            year = yr.get('year')
            for key in ('firstIssue', 'lastIssue'):
                iss = yr.get(key) or {}
                u = iss.get('uriLookup')
                if u:
                    uris.append((year, u))
            # 연도 내 중간 이슈들
            for iss in (yr.get('issues') or []):
                u = iss.get('uriLookup')
                if u:
                    uris.append((year, u))
        nop = d.get('noOfPages') or 1
        if page >= nop:
            break
        page += 1
        time.sleep(0.4)
    return sorted(set(uris))


def expand_all_issues(s, slug, issn, seed_uris):
    """연도 API 결과를 기준으로 이슈 URI를 정리(중복 제거).

    연도 API의 results[].issues 가 연도별 전체 이슈를 담고 있어 이것으로 충분하다.
    (issues 페이지 HTML은 현재 연도만 노출하므로 보조 수단으로만 사용)
    """
    uniq = {}
    for year, uri in seed_uris:
        if uri not in uniq or (year and not uniq[uri]):
            uniq[uri] = year
    if not uniq:   # 연도 API 실패 시 폴백
        html = fetch(s, f'{SD}/journal/{slug}/issues')
        if html:
            for m in re.finditer(rf'/journal/{slug}(/vol/\d+(?:/suppl/[\w\d]+)?)', html):
                uniq.setdefault(m.group(1), None)
    return sorted(((y, u) for u, y in uniq.items()), key=lambda x: str(x[1]))


def parse_toc(s, slug, uri):
    """이슈 TOC 1건에서 (연도, 항목 리스트) 추출."""
    url = f'{SD}/journal/{slug}{uri}'
    html = fetch(s, url, referer=f'{SD}/journal/{slug}/issues')
    if not html:
        return None, []
    d = data_island(html)
    if not isinstance(d, dict):
        return None, []
    try:
        data = d['articles']['ihp']['data']
        items = data['issueBody']['includeItem']
    except (KeyError, TypeError):
        return None, []
    cover = str(data.get('coverDateStart', ''))[:4]
    out = []
    for it in items:
        out.append({
            'doi': it.get('doi', '') or '',
            'title': it.get('title', '') or '',
            'subtype': it.get('documentSubtype', '') or '',
            'year': str(it.get('coverDateStart', '') or cover)[:4],
        })
    return cover, out


SUBTYPE_LABEL = {
    'fla': 'Full-length article (화면 라벨: Research article)',
    'mis': 'Miscellaneous', 'prp': 'Preface/Personal', 'rev': 'Review article',
    'sco': 'Short communication', 'edi': 'Editorial', 'err': 'Erratum',
    'cor': 'Correspondence', 'ind': 'Index', 'con': 'Contents',
    'abs': 'Abstract', 'pub': "Publisher's note", 'ann': 'Announcement',
    'brv': 'Book review', 'dis': 'Discussion', 'edb': 'Editorial board',
}


def collect(name, cfg):
    s = make_session()
    slug, issn = cfg['slug'], cfg['issn']
    print(f'[{name}] 이슈 목록 수집 ...', flush=True)
    seed = list_issue_uris(s, slug, issn)
    uris = expand_all_issues(s, slug, issn, seed)
    print(f'  이슈 {len(uris)}개', flush=True)

    dps, subtypes, seen = [], Counter(), set()
    n_items, n_ok = 0, 0
    failed = []

    # curl_cffi Session은 스레드 안전하지 않아 병렬 공유 시 요청이 대량 실패한다.
    # → 단일 세션으로 순차 처리하고, 실패 이슈는 새 세션으로 재시도.
    for i, (year, uri) in enumerate(uris, 1):
        _, items = parse_toc(s, slug, uri)
        if not items:
            failed.append(uri)
        else:
            n_ok += 1
        for it in items:
            n_items += 1
            subtypes[it['subtype'] or '(없음)'] += 1
            if it['subtype'] in ACCEPT_SUBTYPES and it['doi'] and it['doi'] not in seen:
                seen.add(it['doi'])
                dps.append({'doi': it['doi'], 'title': it['title'],
                            'year': it['year'],
                            'type': SUBTYPE_LABEL.get(it['subtype'], it['subtype'])})
        if i % 50 == 0:
            print(f'    {i}/{len(uris)} 이슈(성공 {n_ok}), 항목 {n_items}, '
                  f'채택 {len(dps)}', flush=True)
        time.sleep(0.25 + random.uniform(0, 0.2))

    # 실패 이슈 재시도 (세션 재생성 + 더 긴 지연)
    for rnd in range(4):
        if not failed:
            break
        print(f'    재시도 {rnd+1}회차: 실패 이슈 {len(failed)}개', flush=True)
        s = make_session()
        retry, still = list(failed), []
        for j, uri in enumerate(retry, 1):
            _, items = parse_toc(s, slug, uri)
            if not items:
                still.append(uri)
                continue
            n_ok += 1
            for it in items:
                n_items += 1
                subtypes[it['subtype'] or '(없음)'] += 1
                if it['subtype'] in ACCEPT_SUBTYPES and it['doi'] and it['doi'] not in seen:
                    seen.add(it['doi'])
                    dps.append({'doi': it['doi'], 'title': it['title'],
                                'year': it['year'],
                                'type': SUBTYPE_LABEL.get(it['subtype'], it['subtype'])})
            if j % 50 == 0:
                print(f'      재시도 {j}/{len(retry)}, 누적 성공 {n_ok}', flush=True)
            time.sleep(0.6 + random.uniform(0, 0.4))
        failed = still

    return {
        'publisher': cfg['pub'], 'issn': issn,
        'source': 'ScienceDirect 이슈 TOC (내장 JSON documentSubtype)',
        'basis': ("사용자 지정 기준: 논문 유형이 full-length article / research article "
                  "인 논문만 데이터 논문으로 간주. "
                  "documentSubtype='fla' 채택 — 화면 라벨 '.js-article-subtype'="
                  "'Research article' 로 검증됨. mis/prp/rev 등은 제외"),
        'issues_total': len(uris), 'issues_parsed': n_ok,
        'issues_failed': len(failed), 'failed_uris': failed[:50],
        'items_seen': n_items,
        'subtype_dist': {f'{k} ({SUBTYPE_LABEL.get(k, "?")})': v
                         for k, v in subtypes.most_common()},
        'fetched': n_items,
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
            print(f'[{name}] 이미 수집됨, 건너뜀')
            continue
        try:
            res = collect(name, cfg)
        except Exception as e:
            res = {'publisher': cfg['pub'], 'error': str(e),
                   'data_papers': [], 'data_paper_count': 0, 'fetched': 0}
        results[name] = res
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f'>>> {name}: 데이터논문 {res.get("data_paper_count",0)}건 '
              f'/ 항목 {res.get("items_seen",0)}건', flush=True)
        if res.get('subtype_dist'):
            print(f'    유형 분포: {res["subtype_dist"]}', flush=True)

    print(f'\n저장: {OUT}')


if __name__ == '__main__':
    main()
