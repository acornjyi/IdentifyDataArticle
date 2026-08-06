"""
Wiley Online Library: 이슈 TOC 크롤링으로 데이터 논문 DOI 수집.

배경:
 - Wiley TDM API는 PDF 전문만 반환 → 논문 유형 식별 불가
 - Crossref에도 Wiley 논문의 article type 정보 없음
 - 따라서 onlinelibrary.wiley.com 이슈 TOC의 섹션 헤딩(.toc__heading)으로 유형 판별

기법 (D:/DataPubStats/datapubstats/docs/METHODOLOGY.md §5 준용):
 - curl_cffi impersonate="chrome" 으로 TLS 지문 위장 (정적 requests는 403)
 - 세션 워밍업(홈 방문 후 지연) + Referer 헤더
 - 요청 간 지연으로 서버 부하 억제

판별 규칙:
 - 섹션 헤딩에 'data'가 포함되고 길이 ≤25자인 짧은 유형 라벨만 데이터 유형으로 인정
   (예: 'DATA ARTICLE', 'DATA ARTICLES' / 주제 섹션인 긴 헤딩은 제외)
 - 각 .issue-item 의 /doi/ 링크에서 DOI 추출
"""
import re, sys, json, time, random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from curl_cffi import requests as cr
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding='utf-8')

OUT_JSON = 'D:/DataPaperStats_260803/wiley_dp_dois.json'
BASE = 'https://onlinelibrary.wiley.com'

# 대상 Wiley 저널 (저널명 → ISSN(하이픈 없음))
WILEY_JOURNALS = {
    'Global Ecology and Biogeography':  '14668238',
    'Journal of Environmental Quality': '15372537',
    'Ecological Research':              '14401703',
    'Geoscience Data Journal':          '20496060',
}

YEAR_MIN, YEAR_MAX = 2000, 2026


def is_data_heading(h):
    """짧은 유형 라벨 중 'data' 포함 → 데이터 논문 유형으로 인정."""
    if not h:
        return False
    hl = h.strip().lower()
    if len(h.strip()) > 25:
        return False
    return 'data' in hl


def make_session():
    """브라우저 임퍼소네이션 세션 + 워밍업."""
    s = cr.Session(impersonate='chrome', timeout=40)
    s.headers.update({
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    })
    try:
        s.get(BASE + '/')          # 세션 워밍업 (쿠키 획득)
        time.sleep(1.2)
    except Exception:
        pass
    return s


def fetch(s, url, referer=None, retries=4):
    for i in range(retries):
        try:
            hdr = {'Referer': referer} if referer else None
            r = s.get(url, headers=hdr)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                # 차단 감지 → 점진적 백오프 (서버 부하 억제)
                time.sleep(6 * (i + 1) + random.uniform(0, 2))
                continue
            return None
        except Exception:
            time.sleep(3 * (i + 1))
    return None


def parse_toc(html, year):
    """TOC 1개 페이지에서 (전체 항목수, 데이터논문 리스트, 헤딩 카운터) 추출."""
    soup = BeautifulSoup(html, 'lxml')
    cur = None
    total = 0
    dps = []
    heads = Counter()

    for el in soup.select('.toc__heading, .issue-item'):
        cls = el.get('class', [])
        if 'toc__heading' in cls:
            cur = el.get_text(strip=True)
        elif 'issue-item' in cls and cur:
            if cur.upper() == 'ISSUE INFORMATION':
                continue
            total += 1
            heads[cur] += 1
            if is_data_heading(cur):
                a = el.select_one('a[href*="/doi/"]')
                doi = ''
                if a and a.get('href'):
                    m = re.search(r'/doi/(?:abs/|full/|epdf/)?(10\.\d{4,9}/[^\s?#]+)',
                                  a['href'])
                    if m:
                        doi = m.group(1)
                title_el = el.select_one('.issue-item__title, h2, h3')
                title = title_el.get_text(strip=True) if title_el else ''
                dps.append({
                    'doi': doi, 'title': title,
                    'year': year, 'section_heading': cur,
                })
    return total, dps, heads


def collect_journal(name, issn):
    s = make_session()
    print(f'[{name}] ISSN={issn} 시작', flush=True)

    # 1) 연도 목록
    loi = f'{BASE}/loi/{issn}'
    html = fetch(s, loi)
    if not html:
        return {'journal': name, 'issn': issn, 'error': 'loi 페이지 접근 실패',
                'data_papers': []}
    years = sorted({y for y in re.findall(rf'/loi/{issn}/year/(\d{{4}})', html)
                    if YEAR_MIN <= int(y) <= YEAR_MAX})
    if not years:
        years = [str(y) for y in range(YEAR_MIN, YEAR_MAX + 1)]
    print(f'  연도 {len(years)}개: {years[0]}~{years[-1]}', flush=True)

    all_dps = []
    total_by_year = Counter()
    heads_all = Counter()
    n_issues = 0
    seen_doi = set()

    # 2) 연도별 이슈 TOC 순회
    for y in years:
        yurl = f'{BASE}/loi/{issn}/year/{y}'
        yhtml = fetch(s, yurl, referer=loi)
        if not yhtml:
            print(f'  {y}: 연도 페이지 실패', flush=True)
            continue
        tocs = sorted(set(re.findall(rf'/toc/{issn}/\d+/\d+/[\w-]+', yhtml)))
        if not tocs:
            tocs = sorted(set(re.findall(rf'/toc/{issn}/\d+/\d+', yhtml)))

        for t in tocs:
            thtml = fetch(s, BASE + t, referer=yurl)
            if not thtml:
                continue
            tot, dps, heads = parse_toc(thtml, int(y))
            total_by_year[int(y)] += tot
            heads_all.update(heads)
            for d in dps:
                if d['doi'] and d['doi'] not in seen_doi:
                    seen_doi.add(d['doi'])
                    all_dps.append(d)
            n_issues += 1
            time.sleep(0.4 + random.uniform(0, 0.3))   # 서버 부하 억제
        print(f'  {y}: 이슈 {len(tocs)}개, 누적 DP {len(all_dps)}건', flush=True)
        time.sleep(0.5)

    data_heads = {h: c for h, c in heads_all.items() if is_data_heading(h)}
    return {
        'journal': name, 'issn': issn,
        'source': 'Wiley Online Library 이슈 TOC 크롤링 (curl_cffi chrome impersonation)',
        'basis': '.toc__heading 섹션 라벨로 유형 판별 (≤25자 & "data" 포함)',
        'issues_crawled': n_issues,
        'toc_total_by_year': dict(sorted(total_by_year.items())),
        'toc_total': sum(total_by_year.values()),
        'data_heading_labels': data_heads,
        'data_paper_count': len(all_dps),
        'data_papers': all_dps,
    }


def main():
    results = {}
    try:
        with open(OUT_JSON, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}개 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    todo = [(n, i) for n, i in WILEY_JOURNALS.items()
            if n not in results or results[n].get('error')]
    print(f'대상 {len(todo)}개 저널\n')

    # 저널 단위 병렬 (동시 2개로 제한 — 서버 부하 억제)
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {ex.submit(collect_journal, n, i): n for n, i in todo}
        for f in as_completed(futs):
            n = futs[f]
            try:
                res = f.result()
            except Exception as e:
                res = {'journal': n, 'error': str(e), 'data_papers': []}
            results[n] = res
            with open(OUT_JSON, 'w', encoding='utf-8') as fp:
                json.dump(results, fp, ensure_ascii=False, indent=1)
            print(f'>>> {n} 완료: DP {res.get("data_paper_count", 0)}건 '
                  f'(헤딩={list(res.get("data_heading_labels", {}))})', flush=True)

    print(f'\n저장: {OUT_JSON}')
    for j, v in results.items():
        print(f'  {j:<40} DP {v.get("data_paper_count", 0):>5} / TOC {v.get("toc_total", 0):>6}')


if __name__ == '__main__':
    main()
