"""
남은 28개 데이터 저널의 데이터 논문 DOI 수집 (플랫폼별 핸들러).

핸들러별 판별 근거:
 - f1000     : F1000 extapi `type:DATA_NOTE` → DOI 직접 반환 (유형 기반, 정확)
 - ubiquity  : Ubiquity OJS API → doi + section. 단일섹션 데이터지이므로 전수 = 데이터논문
 - pure_cr   : 순수 데이터지 → Crossref ISSN 전수 DOI (전 게재물이 데이터 논문)
 - pensoft   : OAI-PMH dc:type
 - gigabyte  : Gigabyte press API의 art_xml_data 내 유형 라벨
 - cr_title  : Crossref 제목 접두어가 데이터 유형인 논문 (예: 'Data Resource Profile:')
 - epmc_pure : Europe PMC ISSN 전수 (순수지)
 - blocked   : 봇 챌린지로 접근 불가 → 출판사 데이터 요청 대상

재개 가능(증분 저장).
"""
import re, sys, json, time
import requests, warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from curl_cffi import requests as cr

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'remaining_dp_dois.json'
MAIL = 'acorn@kisti.re.kr'
EPMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'

DA_KEYWORDS = [
    'data paper', 'data papers', 'data article', 'data articles',
    'data descriptor', 'data descriptors', 'data note', 'data notes',
    'database article', 'dataset paper', 'data report', 'data compilation',
    'data release', 'metadata paper', 'dataset description',
    'data description paper', 'data services paper', 'data resource profile',
]


def is_data_type(t):
    t = (t or '').lower()
    return ('data' in t) or ('crystal structure report' in t)


def sess():
    return cr.Session(impersonate='chrome', timeout=45)


def get(s, url, **kw):
    for i in range(4):
        try:
            r = s.get(url, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (403, 429, 503):
                time.sleep(5 * (i + 1)); continue
            return None
        except Exception:
            time.sleep(3 * (i + 1))
    return None


# ── 1. Crossref 전수 DOI (순수 데이터지) ─────────────────────────────────────
def crossref_all_dois(issn):
    dois, cursor = [], '*'
    while True:
        url = (f'https://api.crossref.org/journals/{issn}/works'
               f'?rows=1000&cursor={cursor}&mailto={MAIL}'
               f'&select=DOI,title,issued,type')
        try:
            r = requests.get(url, timeout=90, verify=False)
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
            t = (it.get('title') or [''])
            parts = (it.get('issued', {}).get('date-parts') or [[None]])[0]
            dois.append({
                'doi': it.get('DOI', ''),
                'title': re.sub(r'<[^>]+>', '', t[0] if t else ''),
                'year': str(parts[0]) if parts and parts[0] else '',
            })
        nxt = msg.get('next-cursor')
        if not nxt or len(items) < 1000:
            break
        cursor = nxt
        time.sleep(0.2)
    return dois


def h_pure_cr(name, cfg):
    dps = crossref_all_dois(cfg['issn'])
    for d in dps:
        d['type'] = '(순수 데이터지 전수 — 개별 유형 라벨 없음)'
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': 'Crossref API (ISSN 전수)',
            'basis': '순수 데이터지: 전 게재물이 데이터 논문',
            'fetched': len(dps), 'data_paper_count': len(dps),
            'data_papers': dps}


# ── 2. F1000 계열 (extapi 유형 검색) ────────────────────────────────────────
F1000_HOST = {
    'F1000 Research':        'f1000research.com',
    'F1000Research':         'f1000research.com',
    'Gates Open Research':   'gatesopenresearch.org',
    'Wellcome Open Research':'wellcomeopenresearch.org',
    'Open Research Europe':  'open-research-europe.ec.europa.eu',
}

def h_f1000(name, cfg):
    s = sess()
    host = F1000_HOST[name]
    dois, page = [], 1
    while True:
        r = get(s, f'https://{host}/extapi/search',
                params={'q': 'type:DATA_NOTE', 'page': page})
        if r is None:
            break
        found = re.findall(r'<doi>([^<]+)</doi>', r.text)
        titles = re.findall(r'<title>([^<]*)</title>', r.text)
        if not found:
            break
        for i, d in enumerate(found):
            dois.append({'doi': d, 'title': titles[i] if i < len(titles) else '',
                         'year': '', 'type': 'Data Note'})
        tp = re.search(r'totalNumberOfPages="(\d+)"', r.text)
        if not tp or page >= int(tp.group(1)):
            break
        page += 1
        time.sleep(0.3)

    # 연도 보강 (Europe PMC 배치 조회)
    fill_years_epmc(dois)
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': f'F1000 extapi (type:DATA_NOTE) host={host}',
            'basis': 'extapi 유형 필터 = Data Note (유형 기반, 정확)',
            'fetched': len(dois), 'data_paper_count': len(dois),
            'data_papers': dois}


def fill_years_epmc(recs, batch=40):
    """DOI → 출판연도 (Europe PMC 배치)."""
    todo = [r for r in recs if not r.get('year')]
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        q = ' OR '.join(f'DOI:"{r["doi"]}"' for r in chunk)
        try:
            rr = requests.get(EPMC, params={'query': q, 'format': 'json',
                                            'pageSize': 100, 'resultType': 'lite'},
                              timeout=60, verify=False)
            ymap = {}
            for res in rr.json().get('resultList', {}).get('result', []):
                doi = (res.get('doi') or '').lower()
                y = str(res.get('pubYear') or '')[:4]
                if doi and y.isdigit():
                    ymap[doi] = y
            for r in chunk:
                r['year'] = ymap.get(r['doi'].lower(), '')
        except Exception:
            pass
        time.sleep(0.2)


# ── 3. Ubiquity Press (OJS API) ─────────────────────────────────────────────
UBIQ_CODE = {
    'Journal of Open Archaeology Data': 'up-j-joad',
    'Journal of Open Humanities Data':  'up-j-johd',
    'Journal of Open Psychology Data':  'up-j-jopd',
    'Journal of Open Research Software':'up-j-jors',
    'Open Health Data':                 'up-j-ohd',
    'Open Journal of Bioresources':     'up-j-ojb',
}

def h_ubiquity(name, cfg):
    s = sess()
    code = UBIQ_CODE[name]
    base = f'https://api.account.{code}.ubiquityjournal.website/api/journal/1/article'
    recs, page = [], 1
    secs = Counter()
    while True:
        r = get(s, base, params={'page': page})
        if r is None:
            break
        try:
            j = r.json()
        except Exception:
            break
        for a in j.get('results', []):
            doi = a.get('doi') or ''
            sec = a.get('section') or ''
            if isinstance(sec, dict):
                sec = sec.get('title') or ''
            secs[str(sec)] += 1
            if doi:
                recs.append({'doi': doi, 'title': a.get('title', ''),
                             'year': (a.get('date_published') or '')[:4],
                             'type': str(sec) or '(단일섹션 데이터지 전수)'})
        last = j.get('last_page') or 1
        if page >= last:
            break
        page += 1
        time.sleep(0.25)
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': 'Ubiquity Press OJS API',
            'basis': '단일섹션 데이터지: 전 게재물이 데이터/소프트웨어 논문',
            'sections_seen': dict(secs),
            'fetched': len(recs), 'data_paper_count': len(recs),
            'data_papers': recs}


# ── 4. Pensoft OAI (Check List) ─────────────────────────────────────────────
def h_pensoft(name, cfg):
    import xml.etree.ElementTree as ET
    NS = {'oai': 'http://www.openarchives.org/OAI/2.0/',
          'dc': 'http://purl.org/dc/elements/1.1/'}
    s = sess()
    host, setspec = cfg['host'], cfg['set']
    base = f'https://{host}/oai.php'
    url = f'{base}?verb=ListRecords&metadataPrefix=oai_dc&set={setspec}'
    recs, types = [], Counter()
    while url:
        r = get(s, url)
        if r is None:
            break
        try:
            root = ET.fromstring(r.text)
        except ET.ParseError:
            break
        for rec in root.findall('.//oai:record', NS):
            te = rec.find('.//dc:type', NS)
            typ = te.text if te is not None and te.text else ''
            types[typ] += 1
            ti = rec.find('.//dc:title', NS)
            de = rec.find('.//dc:date', NS)
            doi = ''
            for idt in rec.findall('.//dc:identifier', NS):
                if idt.text and idt.text.startswith('info:doi:'):
                    doi = idt.text.replace('info:doi:', '').strip(); break
            if not doi:
                hd = rec.find('.//oai:identifier', NS)
                doi = hd.text.strip() if hd is not None and hd.text else ''
            recs.append({'doi': doi, 'type': typ,
                         'title': ' '.join(ti.text.split()) if ti is not None and ti.text else '',
                         'year': de.text.strip() if de is not None and de.text else ''})
        tk = root.find('.//oai:resumptionToken', NS)
        tok = tk.text if tk is not None and tk.text else None
        url = f'{base}?verb=ListRecords&resumptionToken={tok}' if tok else None
        if url:
            time.sleep(0.4)

    if cfg.get('pure'):
        # 순수 데이터지라도 Editorial/Book Review/Corrigenda 등 비논문은 제외
        NON_DATA = ('editorial', 'book review', 'corrigenda', 'corrigendum',
                    'erratum', 'correction', 'preface', 'obituary', 'retraction')
        excl = {t for t in types if any(k in t.lower() for k in NON_DATA)}
        dps = [r for r in recs if r['doi'] and r['type'] not in excl]
        kept = sorted({r['type'] for r in dps})
        basis = (f'순수 데이터지: 게재물이 모두 데이터 성격 유형 '
                 f'(채택={kept}, 제외={sorted(excl) or "없음"})')
    else:
        dps = [r for r in recs if is_data_type(r['type']) and r['doi']]
        basis = 'OAI-PMH dc:type 필드의 실제 논문 유형'
    return {'publisher': cfg['pub'], 'issn': cfg.get('issn', ''),
            'source': f'Pensoft OAI-PMH set={setspec}',
            'basis': basis, 'types_seen': dict(types),
            'fetched': len(recs), 'data_paper_count': len(dps),
            'data_papers': dps}


# ── 5. Gigabyte (press API) ─────────────────────────────────────────────────
GIGABYTE_TYPES = ['Data Release', 'Technical Release', 'Data Paper', 'Data Note',
                  'Research', 'Review Article', 'Review', 'Editorial', 'Protocol',
                  'Commentary', 'Erratum', 'Correction', 'Retraction', 'Software']

def h_gigabyte(name, cfg):
    s = sess()
    api = 'https://gigabytejournal.com/admin/apis/public/api/gs/website/getArticles'
    base = {'keywords_filter': '[]', 'subject_filter': '[]', 'series_filter': 'all',
            'article_type': 'none', 'volume': 'none', 'order': 'false', 'search_key': ''}

    def fetch(start, length):
        p = dict(base); p['start'] = start; p['length'] = length
        r = get(s, api, params=p)
        return r.json() if r else {}

    first = fetch(0, 1)
    total = first.get('articles_total_count', 0)
    arts = []
    for st in range(0, total, 100):
        arts += fetch(st, 100).get('article_data', [])
        time.sleep(0.2)

    dps, tc = [], Counter()
    for a in arts:
        xml = a.get('art_xml_data', '')
        if not isinstance(xml, str):
            xml = json.dumps(xml, ensure_ascii=False)
        best, bi = None, 1 << 30
        for t in GIGABYTE_TYPES:
            i = xml.find(t)
            if i != -1 and i < bi:
                bi, best = i, t
        tc[best or '(미확인)'] += 1
        if best and is_data_type(best):
            doi = a.get('art_doi') or a.get('doi') or ''
            if not doi:
                m = re.search(r'10\.\d{4,9}/[^\s"<]+', xml)
                doi = m.group(0) if m else ''
            ym = re.search(r'/(20\d\d)/', a.get('art_file_path', '') or '')
            dps.append({'doi': doi, 'title': a.get('art_title', ''),
                        'year': ym.group(1) if ym else '', 'type': best})
    dps = [d for d in dps if d['doi']]
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': 'Gigabyte press API (art_xml_data 유형 라벨)',
            'basis': 'XML 내 유형 라벨 중 최선두 매칭 (Data Release 등)',
            'types_seen': dict(tc),
            'fetched': len(arts), 'data_paper_count': len(dps),
            'data_papers': dps}


# ── 6. Crossref 제목 접두어 스캔 ────────────────────────────────────────────
def h_cr_title(name, cfg):
    """제목 접두어 스캔.

    접두어가 '반복되는 유형 라벨'인 경우만 데이터 논문으로 인정한다.
    (min_repeat 미만은 개별 논문 제목의 우연한 일치 — 예: NAR의
     'The CATH database'처럼 데이터베이스 소개 연구논문 → 오탐)
    """
    min_repeat = cfg.get('min_repeat', 3)
    cand, cursor = [], '*'
    prefixes = Counter()
    while True:
        url = (f'https://api.crossref.org/journals/{cfg["issn"]}/works'
               f'?rows=1000&cursor={cursor}&mailto={MAIL}'
               f'&select=DOI,title,issued')
        try:
            r = requests.get(url, timeout=90, verify=False)
            if r.status_code != 200:
                break
            msg = r.json()['message']
        except Exception:
            break
        items = msg.get('items', [])
        if not items:
            break
        for it in items:
            t = re.sub(r'<[^>]+>', '', (it.get('title') or [''])[0])
            m = re.match(r'\s*([A-Za-z][A-Za-z /&-]{3,35}?)\s*[:.–]', t)
            pref = m.group(1).strip() if m else ''
            if pref and is_data_type(pref):
                key = pref.lower()
                prefixes[key] += 1
                parts = (it.get('issued', {}).get('date-parts') or [[None]])[0]
                cand.append({'doi': it.get('DOI', ''), 'title': t,
                             'year': str(parts[0]) if parts and parts[0] else '',
                             'type': pref, '_key': key})
        nxt = msg.get('next-cursor')
        if not nxt or len(items) < 1000:
            break
        cursor = nxt
        time.sleep(0.2)

    accepted = {k for k, n in prefixes.items() if n >= min_repeat}
    dps = [{k: v for k, v in d.items() if k != '_key'}
           for d in cand if d['_key'] in accepted]
    rejected = {k: n for k, n in prefixes.items() if k not in accepted}

    if accepted:
        basis = (f'제목 접두어가 반복되는 데이터 유형 라벨인 논문 '
                 f'(채택 라벨={ {k: prefixes[k] for k in accepted} }, '
                 f'{min_repeat}회 미만 1회성 접두어 {len(rejected)}종은 오탐으로 제외)')
    else:
        basis = (f'반복되는 데이터 유형 라벨 없음 → 데이터 논문 유형 미발행으로 판단. '
                 f'검출된 접두어는 모두 개별 논문 제목의 우연 일치(오탐) '
                 f'{len(rejected)}종 / {sum(rejected.values())}건')
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': 'Crossref 제목 접두어 스캔',
            'basis': basis,
            'prefixes_seen': dict(prefixes),
            'prefixes_accepted': {k: prefixes[k] for k in accepted},
            'prefixes_rejected': rejected,
            'fetched': len(cand), 'data_paper_count': len(dps),
            'data_papers': dps}


# ── 7. Europe PMC 전수 (순수지) ─────────────────────────────────────────────
def h_epmc_pure(name, cfg):
    recs, cursor = [], '*'
    while True:
        try:
            r = requests.get(EPMC, params={'query': f'ISSN:"{cfg["issn"]}"',
                                           'format': 'json', 'pageSize': 1000,
                                           'cursorMark': cursor,
                                           'resultType': 'lite'},
                             timeout=90, verify=False)
            j = r.json()
        except Exception:
            break
        res = j.get('resultList', {}).get('result', [])
        if not res:
            break
        for x in res:
            doi = x.get('doi') or ''
            if doi:
                recs.append({'doi': doi, 'title': x.get('title', ''),
                             'year': str(x.get('pubYear') or ''),
                             'type': '(순수 데이터지 전수 — 개별 유형 라벨 없음)'})
        nxt = j.get('nextCursorMark')
        if not nxt or nxt == cursor:
            break
        cursor = nxt
        time.sleep(0.2)
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': 'Europe PMC (ISSN 전수)',
            'basis': '순수 데이터지: 전 게재물이 데이터 논문',
            'fetched': len(recs), 'data_paper_count': len(recs),
            'data_papers': recs}


# ── 8b. 데이터 논문 유형 미발행 (선행 검증으로 확정) ────────────────────────
def h_no_data_type(name, cfg):
    """제목 접두어가 반복되더라도 그것이 '유형 라벨'이 아닌 경우.

    NAR: 반복 접두어는 매년 갱신되는 데이터베이스 '이름'
         (예: 'The UCSC genome browser database' 19회)이며,
         이는 데이터베이스를 소개하는 일반 연구논문이다.
         저널 자체에 Data paper/Data note 유형이 존재하지 않음
         (D:/DataPubStats METHODOLOGY NO_DATA_TYPE 판정과 일치).
    """
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': '검증 결과 해당 없음',
            'basis': cfg.get('why', ''),
            'fetched': 0, 'data_paper_count': 0, 'data_papers': [],
            'no_data_article_type': True}


# ── 8. 차단 (출판사 데이터 요청 대상) ───────────────────────────────────────
def h_blocked(name, cfg):
    return {'publisher': cfg['pub'], 'issn': cfg['issn'],
            'source': '수집 불가',
            'basis': cfg.get('why', ''),
            'fetched': 0, 'data_paper_count': 0, 'data_papers': [],
            'needs_publisher_request': True}


# ── 저널 설정 ───────────────────────────────────────────────────────────────
JOURNALS = {
 # 순수 데이터지 (Crossref 전수)
 'Arxius de Miscel·lània Zoològica': dict(h=h_pure_cr, issn='1698-0476', pub='Museu de Ciències Naturals de Barcelona'),
 'Database: The Journal of Biological Databases and Curation': dict(h=h_pure_cr, issn='1758-0463', pub='Oxford University Press'),
 'Earth System Science Data':        dict(h=h_pure_cr, issn='1866-3516', pub='Copernicus'),
 'Earth System Science Data (ESSD)': dict(h=h_pure_cr, issn='1866-3516', pub='Copernicus Publications'),
 'Freshwater Metadata Journal':      dict(h=h_pure_cr, issn='2312-6604', pub='Univ. of Natural Resources and Life Sciences Vienna'),
 'IUCrData':                         dict(h=h_pure_cr, issn='2414-3146', pub='International Union of Crystallography'),
 'JMIR Data':                        dict(h=h_pure_cr, issn='2819-4497', pub='JMIR Publications'),
 'Nuclear Data Sheets':              dict(h=h_pure_cr, issn='0090-3752', pub='Elsevier'),
 'Open Data Journal for Agricultural Research': dict(h=h_pure_cr, issn='2352-6378', pub='Wageningen University & Research Library'),
 'Research Data Journal for the Humanities and Social Sciences': dict(h=h_pure_cr, issn='2452-3666', pub='Brill'),

 # Pensoft OAI
 'Check List': dict(h=h_pensoft, host='checklist.pensoft.net', set='checklist',
                    issn='1809-127X', pub='Pensoft Publishers', pure=True),

 # F1000 계열
 'F1000 Research':         dict(h=h_f1000, issn='2046-1402', pub='F1000 Research Ltd'),
 'F1000Research':          dict(h=h_f1000, issn='2046-1402', pub='F1000Research'),
 'Gates Open Research':    dict(h=h_f1000, issn='2572-4754', pub='F1000Research'),
 'Wellcome Open Research': dict(h=h_f1000, issn='2398-502X', pub='F1000Research'),
 'Open Research Europe':   dict(h=h_f1000, issn='2732-5121', pub='F1000Research'),

 # Ubiquity Press
 'Journal of Open Archaeology Data':  dict(h=h_ubiquity, issn='2049-1565', pub='Ubiquity Press'),
 'Journal of Open Humanities Data':   dict(h=h_ubiquity, issn='2059-481X', pub='Ubiquity Press'),
 'Journal of Open Psychology Data':   dict(h=h_ubiquity, issn='2050-9863', pub='Ubiquity Press'),
 'Journal of Open Research Software': dict(h=h_ubiquity, issn='2049-9647', pub='Ubiquity Press'),
 'Open Health Data':                  dict(h=h_ubiquity, issn='2054-7102', pub='Ubiquity Press'),
 'Open Journal of Bioresources':      dict(h=h_ubiquity, issn='2056-5542', pub='Ubiquity Press'),

 # Gigabyte
 'Gigabyte': dict(h=h_gigabyte, issn='2709-4715', pub='BGI and Oxford University Press'),

 # Crossref 제목 접두어
 'International Journal of Epidemiology':           dict(h=h_cr_title, issn='1464-3685', pub='Oxford University Press'),
 'Journal of Physical and Chemical Reference Data': dict(h=h_cr_title, issn='1529-7845', pub='AIP Publishing'),
 'Nucleic Acids Research': dict(h=h_no_data_type, issn='1362-4962', pub='Oxford University Press',
     why='제목 접두어 스캔 결과 반복 라벨은 모두 데이터베이스 "이름"'
         '(예: "The UCSC genome browser database" 19회 = 연간 갱신판)이며 '
         '논문 유형 라벨이 아님. NAR에는 Data paper/Data note 유형이 부재하고 '
         'Database Issue는 특별호 개념 → 데이터 논문 유형 미발행으로 판정'),

 # Europe PMC 전수
 'microPublication Biology': dict(h=h_epmc_pure, issn='2578-9430', pub='Caltech Library'),

 # 차단
 'Data': dict(h=h_blocked, issn='2306-5729', pub='MDPI',
              why='MDPI 웹사이트가 Akamai 봇 검증 인터스티셜(JS 챌린지) 반환. '
                  'Crossref/EuropePMC에는 MDPI 논문 유형 정보 없음 → 출판사 데이터 요청 필요'),
}


def main():
    results = {}
    try:
        with open(OUT, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}개 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    todo = [(n, c) for n, c in JOURNALS.items() if n not in results]
    print(f'대상 {len(todo)}개 저널\n')

    def run(name, cfg):
        try:
            return cfg['h'](name, cfg)
        except Exception as e:
            return {'publisher': cfg.get('pub', ''), 'error': str(e),
                    'data_papers': [], 'data_paper_count': 0, 'fetched': 0}

    import threading
    lock = threading.Lock()

    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(run, n, c): n for n, c in todo}
        for f in as_completed(futs):
            n = futs[f]
            res = f.result()
            with lock:
                results[n] = res
                with open(OUT, 'w', encoding='utf-8') as fp:
                    json.dump(results, fp, ensure_ascii=False, indent=1)
            flag = ' [차단]' if res.get('needs_publisher_request') else ''
            err = f' ERROR: {res["error"]}' if res.get('error') else ''
            print(f'  {n[:50]:<50} DP {res.get("data_paper_count",0):>6} '
                  f'/ {res.get("fetched",0):>6}{flag}{err}', flush=True)

    print(f'\n저장: {OUT}')
    tot = sum(v.get('data_paper_count', 0) for v in results.values())
    print(f'저널 {len(results)}개 / DOI {tot:,}건')


if __name__ == '__main__':
    main()
