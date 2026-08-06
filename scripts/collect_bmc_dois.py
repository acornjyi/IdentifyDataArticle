"""
BMC 저널 데이터 논문 DOI 수집 (웹 크롤링).

대상: journals_summary_0730.xlsx 에서
      Djournal != 'No' AND DP>1 == 'Yes' AND 출판사가 BioMed Central 인 저널

왜 크롤링인가:
  Springer Meta API는 무료 일일 쿼터(~500 요청)로 제한되어 총 17만여 건 규모의
  BMC 저널군을 API로 순회할 수 없다 (D:/DataPubStats METHODOLOGY §4.5 제약 기재).
  BMC 저널 웹사이트의 논문 목록은 카드마다 유형 라벨과 DOI 링크를 함께 노출하므로
  이를 직접 수집한다.

기법 (D:/DataPubStats/datapubstats/docs/METHODOLOGY.md §5 준용):
  - curl_cffi impersonate="chrome" 으로 TLS 지문 위장 (정적 requests 대비 차단 회피)
  - 세션 워밍업 + Referer 헤더 연결
  - 요청 간 랜덤 지연, 차단(403/429/503) 시 백오프, 실패 페이지는 말미 재시도
  - 저널 단위 증분 저장으로 재개 가능

수집 구조:
  {journal}/articles 에서 'Filter by Volume' 옵션 파싱 → volume→year
  각 volume 을 page=1..N 순회 (50건/페이지, 상한 없음 — 전수 수집)
  카드에서 (DOI, 유형 라벨) 추출 → 유형이 데이터 논문 유형인 것만 채택

판별 기준: '논문 유형 리스트_0805.xlsx' 의 BMC 관련 유형
  data note / database article / Database  (대소문자 무시, 단복수 허용)
"""
import re, sys, json, time, random
from collections import Counter
from curl_cffi import requests as cr
from bs4 import BeautifulSoup
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'bmc_dp_dois.json'
SUMMARY_XLSX = D + 'journals_summary_0730.xlsx'
MERGED_XLSX = 'D:/DataPubStats/2026/DJ_merged_result.xlsx'

# ── 데이터 논문 유형 판별 ('논문 유형 리스트_0805.xlsx' BMC 항목 기준) ──────────
# BMC 저널의 데이터 논문 유형: Data Note, Database Article, Database
DATA_TYPE_PATTERNS = [
    r'^data\s*notes?$',
    r'^database\s*articles?$',
    r'^database$',
    r'^data\s*articles?$',
    r'^data\s*papers?$',
    r'^data\s*descriptors?$',
]
_DT_RE = [re.compile(p, re.I) for p in DATA_TYPE_PATTERNS]


def is_data_type(label):
    if not label:
        return False
    t = ' '.join(label.split()).strip()
    return any(rx.match(t) for rx in _DT_RE)


def make_session():
    s = cr.Session(impersonate='chrome', timeout=45)
    s.headers.update({'Accept-Language': 'en-US,en;q=0.9'})
    return s


def fetch(s, url, referer=None, retries=3, backoff=4):
    for i in range(retries):
        try:
            hdr = {'Referer': referer} if referer else None
            r = s.get(url, headers=hdr)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(backoff * (i + 1) + random.uniform(0, 1.5))
                continue
            return None
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def volume_year_map(s, base):
    """저널 /articles 페이지에서 volume→year 매핑 파싱."""
    html = fetch(s, base.rstrip('/') + '/articles')
    if not html:
        return {}, None
    soup = BeautifulSoup(html, 'lxml')
    m = {}
    for opt in soup.select('select#filter-by-volume option[data-test=volume-option]'):
        val = opt.get('value')
        mm = re.search(r'\((\d{4})\)', opt.get_text(strip=True))
        if val and mm:
            m[val] = int(mm.group(1))
    total = parse_total(html)
    return m, total


def parse_total(html):
    mm = re.search(r'Showing\s+[\d,]+[-–][\d,]+\s+of\s+([\d,]+)\s+articles', html)
    if mm:
        return int(mm.group(1).replace(',', ''))
    mm = re.search(r'of\s+([\d,]+)\s+articles', html)
    return int(mm.group(1).replace(',', '')) if mm else 0


def parse_cards(html):
    """목록 페이지에서 (DOI, 유형 라벨) 추출."""
    soup = BeautifulSoup(html, 'lxml')
    out = []
    for art in soup.select('article'):
        link = art.select_one('a[href*="/article/"]')
        if not link or not link.get('href'):
            continue
        mm = re.search(r'/article/(10\.\d{4,9}/[^\s?#"]+)', link['href'])
        if not mm:
            continue
        doi = mm.group(1)
        ty = art.select_one('span.c-meta__item.c-meta__type')
        label = ty.get_text(strip=True) if ty else ''
        title = link.get_text(strip=True)
        date_el = None
        for sp in art.select('span.c-meta__item'):
            txt = sp.get_text(strip=True)
            if re.match(r'^\d{1,2}\s+\w+\s+\d{4}$', txt):
                date_el = txt
        year = ''
        if date_el:
            ym = re.search(r'(\d{4})$', date_el)
            year = ym.group(1) if ym else ''
        out.append({'doi': doi, 'label': label, 'title': title, 'year': year})
    return out


def collect_journal(name, base):
    s = make_session()
    # 세션 워밍업
    fetch(s, base.rstrip('/') + '/')
    time.sleep(0.8)

    vmap, total = volume_year_map(s, base)
    if not vmap:
        return {'journal': name, 'url': base, 'error': 'volume 목록 파싱 실패',
                'data_papers': [], 'data_paper_count': 0, 'fetched': 0}

    print(f'[{name}] volume {len(vmap)}개, 전체 약 {total}건', flush=True)

    dps, labels, seen = [], Counter(), set()
    n_items, n_pages, failed = 0, 0, []
    articles_url = base.rstrip('/') + '/articles'

    for vol, year in sorted(vmap.items(), key=lambda x: -x[1]):
        if not (2000 <= year <= 2026):
            continue
        p = 1
        vol_total = None
        while True:
            url = f'{articles_url}?filter-by-volume={vol}&page={p}'
            html = fetch(s, url, referer=articles_url)
            if not html:
                failed.append((vol, p))
                break
            if vol_total is None:
                vol_total = parse_total(html)
            cards = parse_cards(html)
            if not cards:
                break
            for c in cards:
                n_items += 1
                labels[c['label'] or '(없음)'] += 1
                if is_data_type(c['label']) and c['doi'] not in seen:
                    seen.add(c['doi'])
                    dps.append({'doi': c['doi'], 'title': c['title'],
                                'year': c['year'] or str(year),
                                'type': c['label']})
            n_pages += 1
            if vol_total and p * 50 >= vol_total:
                break
            if len(cards) < 50:
                break
            p += 1
            time.sleep(0.35 + random.uniform(0, 0.25))
        time.sleep(0.2)
        if n_pages and n_pages % 40 == 0:
            print(f'    ...{n_pages}p, 항목 {n_items}, 채택 {len(dps)}', flush=True)

    # 실패 페이지 재시도
    for rnd in range(2):
        if not failed:
            break
        print(f'    재시도 {rnd+1}: 실패 {len(failed)}p', flush=True)
        s = make_session()
        fetch(s, base.rstrip('/') + '/')
        still = []
        for vol, p in failed:
            url = f'{articles_url}?filter-by-volume={vol}&page={p}'
            html = fetch(s, url, referer=articles_url, retries=4, backoff=8)
            if not html:
                still.append((vol, p)); continue
            for c in parse_cards(html):
                n_items += 1
                labels[c['label'] or '(없음)'] += 1
                if is_data_type(c['label']) and c['doi'] not in seen:
                    seen.add(c['doi'])
                    dps.append({'doi': c['doi'], 'title': c['title'],
                                'year': c['year'], 'type': c['label']})
            time.sleep(0.8)
        failed = still

    return {
        'journal': name, 'url': base,
        'source': 'BMC 저널 웹사이트 논문목록 크롤링 (volume별 페이지네이션)',
        'basis': ('목록 카드의 유형 라벨(span.c-meta__type)이 데이터 논문 유형인 것만 채택. '
                  "판별 유형: Data Note / Database Article / Database "
                  "('논문 유형 리스트_0805.xlsx' BMC 항목)"),
        'site_total': total,
        'pages_crawled': n_pages, 'items_seen': n_items,
        'pages_failed': len(failed),
        'labels_seen': dict(labels.most_common()),
        'fetched': n_items,
        'data_paper_count': len(dps),
        'data_papers': dps,
    }


def targets():
    df = pd.read_excel(SUMMARY_XLSX)
    t = df[(df['Djournal'] != 'No') & (df['DP>1'] == 'Yes')]
    bmc = t[t['publisher'].astype(str).str.contains('BioMed Central', na=False)]

    # URL 확보 (기존 통합 결과에서)
    urls = {}
    try:
        md = pd.read_excel(MERGED_XLSX, sheet_name='✅ Data Journal 목록')
        md = md[md.iloc[:, 0].notna()]
        for _, r in md.iterrows():
            u = str(r.iloc[3])
            if 'http' in u:
                from urllib.parse import urlparse
                pu = urlparse(u)
                urls[str(r.iloc[0]).strip()] = f'{pu.scheme}://{pu.netloc}/'
    except Exception as e:
        print('URL 소스 로드 실패:', e)

    out = []
    for _, r in bmc.iterrows():
        nm = str(r['journal']).strip()
        u = urls.get(nm)
        if not u:
            print(f'  ! URL 미확인, 건너뜀: {nm}')
            continue
        out.append((nm, u, int(r['total_all'])))
    return out


def main():
    results = {}
    try:
        with open(OUT, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}개 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    tg = targets()
    # 작은 저널 우선 (조기 검증 + 중단 시 손실 최소화)
    tg.sort(key=lambda x: x[2])
    todo = [(n, u) for n, u, _ in tg if n not in results or results[n].get('error')]
    print(f'대상 {len(tg)}개 저널, 남은 작업 {len(todo)}개\n')

    for i, (name, base) in enumerate(todo, 1):
        try:
            res = collect_journal(name, base)
        except Exception as e:
            res = {'journal': name, 'url': base, 'error': str(e),
                   'data_papers': [], 'data_paper_count': 0, 'fetched': 0}
        results[name] = res
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f'>>> [{i}/{len(todo)}] {name}: DP {res.get("data_paper_count",0)} '
              f'/ 항목 {res.get("items_seen",0)} (실패 {res.get("pages_failed",0)}p)',
              flush=True)
        dl = {k: v for k, v in (res.get('labels_seen') or {}).items() if is_data_type(k)}
        if dl:
            print(f'    데이터 유형 라벨: {dl}', flush=True)

    tot = sum(v.get('data_paper_count', 0) for v in results.values())
    print(f'\n저장: {OUT}')
    print(f'저널 {len(results)}개 / 데이터 논문 DOI {tot:,}건')


if __name__ == '__main__':
    main()
