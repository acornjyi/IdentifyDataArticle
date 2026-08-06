"""
'기존 비데이터저널' 대상 중 비BMC 42종의 데이터 논문 DOI 수집.

대상: journals_summary_0730.xlsx 에서 Djournal=='No' OR DP>1=='No' 인 저널 중 비BMC.

플랫폼별 핸들러(이미 검증된 방식 재사용) + 선행 검증으로 '유형 미발행'이 확정된
저널은 근거를 기록만 한다.

판별 유형: '논문 유형 리스트_0805.xlsx' 의 데이터 논문 이명 전체.
"""
import re, sys, json, time, random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests, warnings
from curl_cffi import requests as cr
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'nondj_others_dp_dois.json'
MAIL = 'acorn@kisti.re.kr'
ELS_KEY = open(D + '.elsevier_key').read().strip()
SPR_MK = open(D + '.springer_meta_key').read().strip()
SPR_OA = open(D + '.springer_oa_key').read().strip()

DA_KEYWORDS = [
    'data paper', 'data papers', 'data article', 'data articles',
    'data descriptor', 'data descriptors', 'data note', 'data notes',
    'database article', 'dataset paper', 'data report', 'data reports',
    'data compilation', 'data release', 'metadata paper', 'dataset description',
    'data description paper', 'data services paper', 'dataset article',
    'data analysis paper', 'data resource profile', 'crystal structure report',
]


def is_data_type(t):
    t = (t or '').lower()
    if not t:
        return False
    if any(k in t for k in DA_KEYWORDS):
        return True
    toks = t.split()
    return bool(toks) and toks[0] == 'data' and any(
        n in toks for n in ('article', 'paper', 'report', 'note', 'descriptor'))


def sess():
    s = cr.Session(impersonate='chrome', timeout=40)
    s.headers.update({'Accept-Language': 'en-US,en;q=0.9'})
    return s


def cget(s, url, referer=None, retries=3, backoff=4):
    for i in range(retries):
        try:
            r = s.get(url, headers={'Referer': referer} if referer else None)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(backoff * (i + 1) + random.uniform(0, 1)); continue
            return None
        except Exception:
            time.sleep(2 * (i + 1))
    return None


# ── Pensoft OAI ─────────────────────────────────────────────────────────────
NS = {'oai': 'http://www.openarchives.org/OAI/2.0/',
      'dc': 'http://purl.org/dc/elements/1.1/'}

def h_pensoft(name, cfg):
    s = sess()
    base = f"https://{cfg['host']}/oai.php"
    url = f"{base}?verb=ListRecords&metadataPrefix=oai_dc&set={cfg['set']}"
    recs, types = [], Counter()
    while url:
        xml = cget(s, url)
        if not xml:
            break
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            break
        for rec in root.findall('.//oai:record', NS):
            te = rec.find('.//dc:type', NS)
            typ = te.text if te is not None and te.text else ''
            types[typ] += 1
            ti = rec.find('.//dc:title', NS); de = rec.find('.//dc:date', NS)
            doi = ''
            for idt in rec.findall('.//dc:identifier', NS):
                if idt.text and idt.text.startswith('info:doi:'):
                    doi = idt.text.replace('info:doi:', '').strip(); break
            recs.append({'doi': doi, 'type': typ,
                         'title': ' '.join(ti.text.split()) if ti is not None and ti.text else '',
                         'year': de.text.strip() if de is not None and de.text else ''})
        tk = root.find('.//oai:resumptionToken', NS)
        tok = tk.text if tk is not None and tk.text else None
        url = f'{base}?verb=ListRecords&resumptionToken={tok}' if tok else None
        if url:
            time.sleep(0.4)
    dps = [r for r in recs if is_data_type(r['type']) and r['doi']]
    return dict(source=f"Pensoft OAI-PMH set={cfg['set']}",
                basis='OAI dc:type 필드의 실제 논문 유형',
                types_seen=dict(types), fetched=len(recs),
                data_paper_count=len(dps), data_papers=dps)


# ── Elsevier pubType ────────────────────────────────────────────────────────
def h_elsevier(name, cfg):
    H = {'X-ELS-APIKey': ELS_KEY, 'Accept': 'application/json'}
    arts, start = [], 0
    while True:
        try:
            r = requests.get('https://api.elsevier.com/content/search/scopus',
                             params={'query': f"ISSN({cfg['issn']})", 'count': 25,
                                     'start': start,
                                     'field': 'pii,prism:doi,prism:coverDate,dc:title'},
                             headers=H, timeout=60, verify=False)
        except Exception:
            time.sleep(3); continue
        if r.status_code != 200:
            break
        j = r.json().get('search-results', {})
        ents = j.get('entry', [])
        if not ents or 'error' in ents[0]:
            break
        for e in ents:
            y = (e.get('prism:coverDate') or '')[:4]
            arts.append({'pii': e.get('pii'), 'doi': e.get('prism:doi'),
                         'year': y if y.isdigit() else '',
                         'title': e.get('dc:title', '')})
        tot = int(j.get('opensearch:totalResults', '0')); start += 25
        if start >= min(tot, 5000):
            break
        time.sleep(0.15)

    def pt(a):
        url = (f"https://api.elsevier.com/content/article/pii/{a['pii']}" if a.get('pii')
               else f"https://api.elsevier.com/content/article/doi/{a['doi']}")
        for _ in range(3):
            try:
                rr = requests.get(url, params={'httpAccept': 'application/json',
                                               'view': 'META'},
                                  headers=H, timeout=40, verify=False)
                if rr.status_code == 200:
                    return a, (rr.json().get('full-text-retrieval-response', {})
                                 .get('coredata', {}).get('pubType') or '')
                if rr.status_code == 429:
                    time.sleep(3); continue
                return a, ''
            except Exception:
                time.sleep(2)
        return a, ''

    dist, dps = Counter(), []
    with ThreadPoolExecutor(max_workers=5) as ex:
        for f in as_completed([ex.submit(pt, a) for a in arts]):
            a, p = f.result()
            dist[p or '(없음)'] += 1
            if p == 'dat' and a['doi']:
                dps.append({'doi': a['doi'], 'title': a['title'],
                            'year': a['year'], 'type': 'Data article (pubType=dat)'})
    return dict(source='ScienceDirect Article Retrieval API (coredata.pubType)',
                basis="pubType='dat' = 데이터 논문",
                pubtype_dist=dict(dist.most_common()), fetched=len(arts),
                data_paper_count=len(dps), data_papers=dps)


# ── Ubiquity OJS API ────────────────────────────────────────────────────────
def h_ubiquity(name, cfg):
    s = sess()
    base = f"https://api.account.{cfg['code']}.ubiquityjournal.website/api/journal/1/article"
    recs, page, secs = [], 1, Counter()
    while True:
        t = cget(s, f'{base}?page={page}')
        if not t:
            break
        try:
            j = json.loads(t)
        except Exception:
            break
        for a in j.get('results', []):
            sec = a.get('section') or ''
            if isinstance(sec, dict):
                sec = sec.get('title') or ''
            secs[str(sec)] += 1
            if a.get('doi'):
                recs.append({'doi': a['doi'], 'title': a.get('title', ''),
                             'year': (a.get('date_published') or '')[:4],
                             'type': str(sec)})
        if page >= (j.get('last_page') or 1):
            break
        page += 1
        time.sleep(0.25)
    dps = [r for r in recs if is_data_type(r['type'])]
    return dict(source='Ubiquity Press OJS API',
                basis='OJS section 라벨이 데이터 논문 유형인 것만 채택',
                sections_seen=dict(secs), fetched=len(recs),
                data_paper_count=len(dps), data_papers=dps)


# ── Ubiquity(웹페이지 section) — Data Science Journal 계열 ───────────────────
def h_ubiquity_web(name, cfg):
    """Ubiquity OJS API가 section을 빈 값으로 반환하는 저널용.

    API로 DOI 목록만 확보한 뒤, 각 논문 웹페이지의 "section":"..." 값에서
    유형 라벨을 읽는다 (API 필드는 비어 있으나 페이지에는 존재).
    """
    s = sess()
    base = f"https://api.account.{cfg['code']}.ubiquityjournal.website/api/journal/1/article"
    arts, page = [], 1
    while True:
        t = cget(s, f'{base}?page={page}')
        if not t:
            break
        try:
            j = json.loads(t)
        except Exception:
            break
        for a in j.get('results', []):
            if a.get('doi'):
                arts.append({'doi': a['doi'], 'title': a.get('title', ''),
                             'year': (a.get('date_published') or '')[:4]})
        if page >= (j.get('last_page') or 1):
            break
        page += 1
        time.sleep(0.25)

    host = cfg['web']
    secs, dps = Counter(), []

    def one(a):
        html = cget(s, f"https://{host}/articles/{a['doi']}",
                    referer=f'https://{host}/')
        if not html:
            return a, ''
        m = re.search(r'"section\\?":\\?"([^"\\]{2,60})\\?"', html)
        if not m:
            m = re.search(r'<h2[^>]*>([^<]{2,60})</h2>', html)
        return a, (m.group(1).strip() if m else '')

    with ThreadPoolExecutor(max_workers=4) as ex:
        for f in as_completed([ex.submit(one, a) for a in arts]):
            a, sec = f.result()
            secs[sec or '(없음)'] += 1
            if is_data_type(sec):
                dps.append({**a, 'type': sec})
    return dict(source=f'Ubiquity API(DOI) + {host} 논문페이지 section 라벨',
                basis='API는 section이 빈 값 → 논문 웹페이지의 section 라벨로 유형 판별',
                sections_seen=dict(secs.most_common()), fetched=len(arts),
                data_paper_count=len(dps), data_papers=dps)


# ── Springer API (genre) ────────────────────────────────────────────────────
def h_springer(name, cfg):
    ep, key = 'meta/v2/json', SPR_MK
    probe = requests.get(f'https://api.springernature.com/{ep}',
                         params={'q': f"issn:{cfg['issn']}", 's': 1, 'p': 1,
                                 'api_key': key}, timeout=30, verify=False)
    if probe.status_code != 200:
        ep, key = 'openaccess/json', SPR_OA
    recs, start, total, genres = [], 1, None, Counter()
    while True:
        try:
            r = requests.get(f'https://api.springernature.com/{ep}',
                             params={'q': f"issn:{cfg['issn']}", 's': start,
                                     'p': 25, 'api_key': key},
                             timeout=40, verify=False)
        except Exception:
            time.sleep(4); continue
        if r.status_code == 429:
            time.sleep(60); continue
        if r.status_code != 200:
            break
        d = r.json()
        if total is None:
            try:
                total = int(d['result'][0]['total'])
            except Exception:
                total = 0
        got = d.get('records', [])
        if not got:
            break
        for rec in got:
            g = rec.get('genre') or []
            if isinstance(g, str):
                g = [g]
            for x in g:
                genres[str(x)] += 1
            if rec.get('doi'):
                recs.append({'doi': rec['doi'], 'title': rec.get('title', ''),
                             'year': (rec.get('publicationDate') or '')[:4],
                             'genre': g})
        start += 25
        if start > total:
            break
        time.sleep(0.4)
    dps = [r for r in recs if any(is_data_type(g) for g in r['genre'])]
    return dict(source=f'Springer API {ep} (genre 필드)',
                basis='genre 필드의 실제 논문 유형',
                genres_seen=dict(genres.most_common()), fetched=len(recs),
                data_paper_count=len(dps), data_papers=dps,
                partial=(ep == 'openaccess/json'))


# ── Wiley 이슈 TOC ──────────────────────────────────────────────────────────
def h_wiley(name, cfg):
    sys.path.insert(0, D)
    from collect_wiley_dois import collect_journal as wcol
    r = wcol(name, cfg['issn'])
    return dict(source=r.get('source', 'Wiley TOC 크롤링'),
                basis=r.get('basis', ''), fetched=r.get('toc_total', 0),
                labels_seen=r.get('data_heading_labels', {}),
                data_paper_count=r.get('data_paper_count', 0),
                data_papers=r.get('data_papers', []))


# ── OUP (Silverchair) 이슈 TOC — GigaScience ────────────────────────────────
def h_oup_toc(name, cfg):
    s = sess()
    cget(s, f"https://academic.oup.com/{cfg['slug']}")
    time.sleep(0.8)
    html = cget(s, f"https://academic.oup.com/{cfg['slug']}/issue")
    if not html:
        return dict(source='OUP 이슈 TOC 크롤링', basis='', fetched=0,
                    data_paper_count=0, data_papers=[],
                    error='이슈 목록 접근 실패(봇 차단)')
    issues = sorted(set(re.findall(rf"/{cfg['slug']}/issue/(\d+)/(\d+)", html)))
    dps, labels, seen = [], Counter(), set()
    n = 0
    for vol, iss in issues:
        t = cget(s, f"https://academic.oup.com/{cfg['slug']}/issue/{vol}/{iss}",
                 referer=f"https://academic.oup.com/{cfg['slug']}/issue")
        if not t:
            continue
        soup = BeautifulSoup(t, 'lxml')
        for it in soup.select('div.al-article-item-wrap, div.issue-item'):
            lab = it.select_one('.item-type, .article-type, .sri-title')
            label = lab.get_text(strip=True) if lab else ''
            labels[label or '(없음)'] += 1
            n += 1
            if is_data_type(label):
                a = it.select_one('a[href*="/article/"]')
                doi = ''
                if a and a.get('href'):
                    m = re.search(r'(10\.\d{4,9}/[^\s?#"]+)', a['href'])
                    doi = m.group(1) if m else ''
                if doi and doi not in seen:
                    seen.add(doi)
                    dps.append({'doi': doi, 'title': a.get_text(strip=True),
                                'year': '', 'type': label})
        time.sleep(0.5)
    return dict(source='OUP(Silverchair) 이슈 TOC 크롤링',
                basis='TOC 항목 유형 라벨이 데이터 논문 유형인 것만 채택',
                labels_seen=dict(labels.most_common(20)), fetched=n,
                data_paper_count=len(dps), data_papers=dps)


# ── Crossref 전수 (순수 데이터지) ───────────────────────────────────────────
def h_pure_cr(name, cfg):
    dps, cursor = [], '*'
    while True:
        try:
            r = requests.get(f"https://api.crossref.org/journals/{cfg['issn']}/works",
                             params={'rows': 1000, 'cursor': cursor, 'mailto': MAIL,
                                     'select': 'DOI,title,issued,type'},
                             timeout=90, verify=False)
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
            p = (it.get('issued', {}).get('date-parts') or [[None]])[0]
            dps.append({'doi': it.get('DOI', ''),
                        'title': re.sub(r'<[^>]+>', '', t[0] if t else ''),
                        'year': str(p[0]) if p and p[0] else '',
                        'type': '(순수 데이터지 전수 — 개별 유형 라벨 없음)'})
        nxt = msg.get('next-cursor')
        if not nxt or len(items) < 1000:
            break
        cursor = nxt
        time.sleep(0.2)
    return dict(source='Crossref API (ISSN 전수)',
                basis='순수 데이터지: 전 게재물이 데이터 논문',
                fetched=len(dps), data_paper_count=len(dps), data_papers=dps)


# ── 선행 검증으로 확정: 데이터 논문 유형 미발행 / 수집 불가 ─────────────────
def h_verified_none(name, cfg):
    return dict(source='선행 검증 결과 (재수집 대상 아님)',
                basis=cfg.get('why', ''), fetched=0,
                data_paper_count=0, data_papers=[],
                no_data_article_type=not cfg.get('blocked'),
                needs_publisher_request=bool(cfg.get('blocked')))


# ── 저널 설정 ───────────────────────────────────────────────────────────────
J = {
 # Pensoft OAI
 'Deutsche Entomologische Zeitschrift': dict(h=h_pensoft, host='dez.pensoft.net', set='dez', pub='Pensoft'),
 'Italian Botanist':                    dict(h=h_pensoft, host='italianbotanist.pensoft.net', set='italianbotanist', pub='Pensoft'),
 'Research Ideas and Outcomes (RIO)':   dict(h=h_pensoft, host='riojournal.com', set='rio', pub='Pensoft'),

 # Elsevier pubType
 'HardwareX':              dict(h=h_elsevier, issn='2468-0672', pub='Elsevier'),
 'International Economics':dict(h=h_elsevier, issn='2110-7017', pub='Elsevier'),
 'Forest Ecosystems':      dict(h=h_elsevier, issn='2197-5620', pub='Elsevier'),

 # Ubiquity
 'Codata data science journal': dict(h=h_ubiquity_web, code='up-j-dsj', web='datascience.codata.org', pub='Ubiquity Press'),
 'Data Science Journal':        dict(h=h_ubiquity_web, code='up-j-dsj', web='datascience.codata.org', pub='Ubiquity Press'),

 # Springer
 'Botanical Studies': dict(h=h_springer, issn='1999-3110', pub='Springer Open'),
 'Open Geospatial Data Software and Standards': dict(h=h_springer, issn='2363-7501', pub='Springer Open'),

 # Wiley TOC
 'Ecology':                  dict(h=h_wiley, issn='19399170', pub='Wiley'),
 'The Plant Journal':        dict(h=h_wiley, issn='1365313X', pub='Wiley'),
 'The Plant Phenome Journal':dict(h=h_wiley, issn='25782703', pub='Wiley'),

 # OUP TOC
 'GigaScience': dict(h=h_oup_toc, slug='gigascience', pub='Oxford University Press'),

 # 순수 데이터지 (Crossref 전수)
 'Acta Crystallographica E: Structure Reports Online':
     dict(h=h_pure_cr, issn='2056-9890', pub='International Union of Crystallography'),

 # ── 선행 검증 확정: 데이터 논문 유형 미발행 ───────────────────────────────
 'PLoS ONE': dict(h=h_verified_none, pub='PLoS',
   why='PLOS Solr API(article_type facet) 확인: "data report"/"database" 유형 실재하지 않음 → 데이터 논문 유형 미발행'),
 'PLOS Pathogens': dict(h=h_verified_none, pub='PLOS',
   why='PLOS Solr API(article_type facet) 확인: 데이터 논문 유형 실재하지 않음 → 미발행'),
 'Phytopathology': dict(h=h_verified_none, pub='APS Publications',
   why='APS/Atypon 검색 차단 + 최근 216개 이슈 TOC에 Data Note 섹션 없음 → 데이터 논문 유형 미발행'),
 'Plant Disease': dict(h=h_verified_none, pub='APS Publications',
   why='APS/Atypon 검색 차단 + 이슈 TOC에 Data Note 섹션 없음 → 미발행'),
 'Phytobiomes Journal': dict(h=h_verified_none, pub='APS Publications',
   why='APS 이슈 TOC에 Data Note 섹션 없음 → 미발행'),
 'Molecular Plant - Microbe Interactions': dict(h=h_verified_none, pub='APS Publications',
   why='APS 이슈 TOC에 Data Note 섹션 없음, 제목 접두어에도 데이터 유형 없음 → 미발행'),
 'Journal of Statistical Software': dict(h=h_verified_none, pub='Foundation for Open Access Statistics',
   why='소프트웨어 논문지(통계 SW/코드)로 데이터셋 논문지 아님 → 유형 재분류'),
 'NCHS Data Briefs': dict(h=h_verified_none, pub='CDC',
   why='【유형 재분류】 학술 데이터 논문지 아니라 CDC/NCHS 정부 통계 보고 시리즈'),
 'RIDE - A review journal for digital editions and resources':
   dict(h=h_verified_none, pub='Institut für Dokumentologie und Editorik',
   why='【유형 재분류】 데이터 논문지 아니라 학술 디지털 에디션/자원 "리뷰" 저널'),
 'Plant and Cell Physiology': dict(h=h_verified_none, pub='Oxford University Press',
   why='제목/유형에 데이터 논문 유형 없음(연구논문지) → 미발행'),
 'Ecological Archives': dict(h=h_verified_none, pub='ESA/Wiley',
   why='2016년 폐간. ESA 데이터페이퍼는 Ecosphere·Ecology 등으로 이관 → 독립 수집 대상 아님'),
 'Journal of Chemical & Engineering Data': dict(h=h_verified_none, pub='American Chemical Society',
   why='Crossref 제목 스캔에서 반복 데이터 유형 라벨 없음(오탐만) → 미발행'),
 'Journal of the International Society of Sports Nutrition': dict(h=h_verified_none, pub='Taylor & Francis',
   why='Crossref 제목 스캔에서 반복 데이터 유형 라벨 없음 → 미발행'),
 'International Journal of data science': dict(h=h_verified_none, pub='Inderscience',
   why='Crossref 제목 스캔에서 반복 데이터 유형 라벨 없음 → 미발행'),
 'International Journal of Robotic Research': dict(h=h_verified_none, pub='Sage Publications', blocked=True,
   why='SAGE 봇 차단. 데이터 논문 유형 미표기/제목 미접두 → 출판사 데이터 요청 대상'),
 'The International Journal of Robotics Research': dict(h=h_verified_none, pub='SAGE Publishing', blocked=True,
   why='SAGE 봇 차단. 혼합지이며 데이터 논문 유형 미표기 → 출판사 데이터 요청 대상'),
 'Frontiers in Marine Science': dict(h=h_verified_none, pub='Frontiers', blocked=True,
   why="'Data Report' 유형은 존재하나 frontiersin.org 접속 불가(네트워크 차단) → 출판사 데이터 요청 대상"),
 'Geoscientific Model Development': dict(h=h_verified_none, pub='Copernicus', blocked=True,
   why="Copernicus는 OAI 미제공. GMD에 'data note' 유형 존재하나 유형별 목록 API 없음 → 출판사 데이터 요청 대상"),
 'Internet Archaeology': dict(h=h_verified_none, pub='Council for British Archaeology', blocked=True,
   why='데이터페이퍼 실재하나 이슈별 산재 + 커스텀 사이트 구조로 자동 수집 불가 → 수동/요청 대상'),
 'ing.grid': dict(h=h_verified_none, pub='TU Darmstadt', blocked=True,
   why="OJS 데이터지. DataCite에 'data note' 있으나 저널 API 미제공 → 수동 확인 대상"),
 'Journal of Astronomical Data': dict(h=h_verified_none, pub='Vrije Universiteit Brussel', blocked=True,
   why='순수 리퍼리드 데이터저널(전 게재물 data paper)이나 Crossref 미등록·연 1~2편 극소량 → 수동 확인 대상'),
 'eLife': dict(h=h_verified_none, pub='eLife Sciences Publications',
   why="OpenAlex 제목검색 추정 0건. eLife는 'data note' 유형을 별도 운영하지 않음 → 미발행"),
 'Cybergeo': dict(h=h_verified_none, pub='OpenEdition',
   why='OpenAlex 제목검색 추정 0건, OpenEdition에 데이터 논문 유형 미표기 → 미발행'),
 'BioInvasions Records': dict(h=h_verified_none, pub='REABIC',
   why='OpenAlex 제목검색 추정 0건. 유형 라벨 미제공 → 미발행/미확인'),
 'Biomedical Data Journal (BMDJ)': dict(h=h_verified_none, pub='Procon Ltd.', blocked=True,
   why='총 26건 소규모, 저널 사이트 접근 제한 → 수동 확인 대상'),
 'Big Earth Data': dict(h=h_verified_none, pub='Taylor & Francis', blocked=True,
   why='T&F 봇 차단, 유형별 목록 미제공 → 출판사 데이터 요청 대상'),
 'Ecosystems and People': dict(h=h_verified_none, pub='Taylor & Francis', blocked=True,
   why='T&F 봇 차단, 유형별 목록 미제공 → 출판사 데이터 요청 대상'),
}


def main():
    results = {}
    try:
        with open(OUT, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}종 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    todo = [(n, c) for n, c in J.items()
            if n not in results or results[n].get('error')]
    print(f'비BMC 대상 {len(J)}종, 남은 작업 {len(todo)}종\n')

    for i, (name, cfg) in enumerate(todo, 1):
        try:
            res = cfg['h'](name, cfg)
        except Exception as e:
            res = dict(source='', basis='', fetched=0, data_paper_count=0,
                       data_papers=[], error=str(e))
        res['publisher'] = cfg.get('pub', '')
        results[name] = res
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        tag = ''
        if res.get('needs_publisher_request'):
            tag = ' [요청대상]'
        elif res.get('no_data_article_type'):
            tag = ' [유형 미발행]'
        err = f" ERR: {res['error'][:50]}" if res.get('error') else ''
        print(f'  [{i}/{len(todo)}] {name[:48]:<48} DP {res.get("data_paper_count",0):>5} '
              f'/ {res.get("fetched",0):>6}{tag}{err}', flush=True)

    tot = sum(v.get('data_paper_count', 0) for v in results.values())
    print(f'\n저장: {OUT}\n저널 {len(results)}종 / DOI {tot:,}건')


if __name__ == '__main__':
    main()
