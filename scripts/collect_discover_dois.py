"""
Springer Nature 'Discover series' 저널의 데이터 논문(Data Note 등) DOI 수집.

대상: Crossref journals API로 확보한 Springer Nature 'Discover ...' 저널 74종

수집 방법:
 1) Springer API(openaccess/meta)로 ISSN → link.springer.com journalId 해결
 2) https://link.springer.com/journal/{id}/articles?page=N 순회 (50건/페이지)
 3) 카드의 span.c-meta__item.c-meta__type = 유형 라벨, a[href*="/article/"] = DOI
 4) 유형이 데이터 논문 유형인 것만 채택

봇 차단 대응 (D:/DataPubStats METHODOLOGY §5 준용):
 - curl_cffi impersonate="chrome" (TLS 지문 위장)
 - 세션 워밍업 + Referer 연결
 - 요청 간 랜덤 지연, 차단 시 백오프, 실패 페이지 말미 재시도
 - 저널 단위 증분 저장(재개 가능)

판별 유형: '논문 유형 리스트_0805.xlsx' 의 데이터 논문 이명
 (Data Note, Data Paper, Data Article, Data Descriptor, Database 등)
"""
import re, sys, json, time, random
from collections import Counter
import requests, warnings
from curl_cffi import requests as cr
from bs4 import BeautifulSoup

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'discover_dp_dois.json'
IDMAP = D + 'discover_journal_ids.json'
RAW = D + 'discover_journals_raw.json'
LS = 'https://link.springer.com'
MAIL = 'acorn@kisti.re.kr'
SPR_OA = open(D + '.springer_oa_key').read().strip()
SPR_MK = open(D + '.springer_meta_key').read().strip()

# ── 데이터 논문 유형 판별 ────────────────────────────────────────────────────
DATA_TYPE_PATTERNS = [
    r'^data\s*notes?$', r'^data\s*papers?$', r'^data\s*articles?$',
    r'^data\s*descriptors?$', r'^database\s*articles?$', r'^database$',
    r'^data\s*reports?$', r'^dataset\s*papers?$', r'^data\s*release$',
]
_DT = [re.compile(p, re.I) for p in DATA_TYPE_PATTERNS]


def is_data_type(label):
    if not label:
        return False
    return any(rx.match(' '.join(label.split()).strip()) for rx in _DT)


def make_session():
    s = cr.Session(impersonate='chrome', timeout=45)
    s.headers.update({'Accept-Language': 'en-US,en;q=0.9'})
    return s


def fetch(s, url, referer=None, retries=3, backoff=4):
    for i in range(retries):
        try:
            r = s.get(url, headers={'Referer': referer} if referer else None)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(backoff * (i + 1) + random.uniform(0, 1.5)); continue
            return None
        except Exception:
            time.sleep(2 * (i + 1))
    return None


# ── 1) ISSN → journalId ─────────────────────────────────────────────────────
def resolve_ids(journals):
    try:
        with open(IDMAP, encoding='utf-8') as f:
            ids = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        ids = {}

    for title, v in journals.items():
        if title in ids:
            continue
        issn = (v.get('issn') or [None])[0]
        if not issn:
            ids[title] = None; continue
        jid = None
        for ep, key in (('openaccess/json', SPR_OA), ('meta/v2/json', SPR_MK)):
            try:
                r = requests.get(f'https://api.springernature.com/{ep}',
                                 params={'q': f'issn:{issn}', 's': 1, 'p': 1,
                                         'api_key': key},
                                 timeout=30, verify=False)
                if r.status_code == 200:
                    recs = r.json().get('records', [])
                    if recs and recs[0].get('journalId'):
                        jid = str(recs[0]['journalId']).strip()
                        break
            except Exception:
                pass
            time.sleep(0.3)
        ids[title] = jid
        with open(IDMAP, 'w', encoding='utf-8') as f:
            json.dump(ids, f, ensure_ascii=False, indent=1)
        print(f'  id {title:<44} -> {jid}', flush=True)
        time.sleep(0.2)
    return ids


# ── 2) 목록 파싱 ────────────────────────────────────────────────────────────
def parse_total(html):
    m = re.search(r'Showing\s+[\d,]+[-–][\d,]+\s+of\s+([\d,]+)\s+articles', html)
    if m:
        return int(m.group(1).replace(',', ''))
    m = re.search(r'of\s+([\d,]+)\s+articles', html)
    return int(m.group(1).replace(',', '')) if m else 0


def parse_cards(html):
    """논문 목록 컨테이너 내부의 카드만 파싱.

    페이지에는 목록 외에 '추천 논문' 등 다른 저널의 링크가 섞인 영역이 있어,
    section[data-test=article-listing] 안으로 범위를 한정해야 타 저널 DOI가
    섞이지 않는다.
    """
    soup = BeautifulSoup(html, 'lxml')
    scope = (soup.select_one('[data-test="article-listing"]')
             or soup.select_one('section[data-ga="journal-articles"]')
             or soup.select_one('#journal-articles'))
    if scope is None:
        return []
    out = []
    for art in scope.select('article'):
        link = art.select_one('a[href*="/article/"]')
        if not link or not link.get('href'):
            continue
        m = re.search(r'/article/(10\.\d{4,9}/[^\s?#"]+)', link['href'])
        if not m:
            continue
        ty = art.select_one('span.c-meta__item.c-meta__type')
        year = ''
        for sp in art.select('span.c-meta__item'):
            txt = sp.get_text(strip=True)
            ym = re.match(r'^\d{1,2}\s+\w+\s+(\d{4})$', txt)
            if ym:
                year = ym.group(1)
        out.append({'doi': m.group(1),
                    'label': ty.get_text(strip=True) if ty else '',
                    'title': link.get_text(strip=True),
                    'year': year})
    return out


def collect_journal(title, jid, issn):
    s = make_session()
    base = f'{LS}/journal/{jid}/articles'
    fetch(s, f'{LS}/journal/{jid}')          # 세션 워밍업
    time.sleep(0.6)

    html = fetch(s, base)
    if not html:
        return {'journal': title, 'issn': issn, 'journal_id': jid,
                'error': 'articles 페이지 접근 실패',
                'data_papers': [], 'data_paper_count': 0, 'items_seen': 0}

    total = parse_total(html)
    dps, labels, seen, failed = [], Counter(), set(), []
    n_items, n_pages = 0, 0
    n_page_max = max(1, (total + 49) // 50)

    for p in range(1, n_page_max + 1):
        h = html if p == 1 else fetch(s, f'{base}?page={p}', referer=base)
        if not h:
            failed.append(p); continue
        cards = parse_cards(h)
        if not cards:
            break
        for c in cards:
            n_items += 1
            labels[c['label'] or '(없음)'] += 1
            if is_data_type(c['label']) and c['doi'] not in seen:
                seen.add(c['doi'])
                dps.append({'doi': c['doi'], 'title': c['title'],
                            'year': c['year'], 'type': c['label']})
        n_pages += 1
        if p < n_page_max:
            time.sleep(0.3 + random.uniform(0, 0.25))

    # 실패 페이지 재시도
    for rnd in range(2):
        if not failed:
            break
        s = make_session(); fetch(s, f'{LS}/journal/{jid}')
        still = []
        for p in failed:
            h = fetch(s, f'{base}?page={p}', referer=base, retries=4, backoff=8)
            if not h:
                still.append(p); continue
            for c in parse_cards(h):
                n_items += 1
                labels[c['label'] or '(없음)'] += 1
                if is_data_type(c['label']) and c['doi'] not in seen:
                    seen.add(c['doi'])
                    dps.append({'doi': c['doi'], 'title': c['title'],
                                'year': c['year'], 'type': c['label']})
            n_pages += 1
            time.sleep(0.7)
        failed = still

    return {
        'journal': title, 'issn': issn, 'journal_id': jid,
        'url': base,
        'source': 'link.springer.com 저널 Articles 목록 크롤링',
        'basis': ('목록 카드의 유형 라벨(span.c-meta__type)이 데이터 논문 유형인 것만 채택 '
                  "(Data Note / Data Paper / Data Article / Database 등)"),
        'site_total': total, 'pages_crawled': n_pages, 'pages_failed': len(failed),
        'items_seen': n_items,
        'labels_seen': dict(labels.most_common()),
        'data_paper_count': len(dps), 'data_papers': dps,
    }


def main():
    with open(RAW, encoding='utf-8') as f:
        journals = json.load(f)
    print(f'Discover series {len(journals)}종\n')

    print('[1] journalId 해결 ...', flush=True)
    ids = resolve_ids(journals)
    ok_ids = {t: i for t, i in ids.items() if i}
    print(f'  해결 {len(ok_ids)}/{len(ids)}\n', flush=True)

    try:
        with open(OUT, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}종 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        results = {}

    for t, i in ids.items():
        if not i:
            results.setdefault(t, {
                'journal': t, 'issn': (journals[t].get('issn') or [''])[0],
                'error': 'journalId 미해결 (수동 확인 필요)',
                'data_papers': [], 'data_paper_count': 0, 'items_seen': 0})

    todo = [(t, i, (journals[t].get('issn') or [''])[0])
            for t, i in ok_ids.items()
            if t not in results or results[t].get('error')]
    print(f'[2] 크롤링 대상 {len(todo)}종\n', flush=True)

    for n, (title, jid, issn) in enumerate(todo, 1):
        try:
            res = collect_journal(title, jid, issn)
        except Exception as e:
            res = {'journal': title, 'issn': issn, 'journal_id': jid,
                   'error': str(e), 'data_papers': [], 'data_paper_count': 0,
                   'items_seen': 0}
        results[title] = res
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        dl = {k: v for k, v in (res.get('labels_seen') or {}).items() if is_data_type(k)}
        print(f'[{n}/{len(todo)}] {title:<42} DP {res.get("data_paper_count",0):>4} '
              f'/ {res.get("items_seen",0):>6} (실패 {res.get("pages_failed",0)}p)'
              + (f' {dl}' if dl else ''), flush=True)

    tot = sum(v.get('data_paper_count', 0) for v in results.values())
    print(f'\n저장: {OUT}')
    print(f'저널 {len(results)}종 / 데이터 논문 DOI {tot:,}건')


if __name__ == '__main__':
    main()
