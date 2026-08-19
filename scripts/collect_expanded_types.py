"""
분야별 특화 데이터 논문 유형 추가 수집.

배경: 표준 유형(Data Note/Data Paper/Database 등)만 채택해, 분야별로
특화된 데이터 논문 유형을 놓친 사례가 있었다. 전 저널의 유형 라벨
분포(수집 시 기록)를 전수 재검토해 아래 유형을 추가로 확인했다.

추가 채택 유형 (분류 포함):
  [생물다양성 데이터 기록] Italian Botanist — Flora and Funga records,
        Red List assessments, Karyological records, Checklist
        ※ Check List 저널의 List of Species / Notes on Geographic
          Distribution 과 동일 성격이며 그쪽은 이미 채택돼 있었다
  [데이터베이스 논문]  Human Genomics — Genome databases / Genome database
                      Botanical Studies — Database Article
  [게놈 데이터 보고]   RIO — ERGA Genome Report
  [모니터링 데이터]    RIO — Monitoring Schema
  [서열 데이터 보고]   Discover Developmental Biology — Sequence Corner (경계)
  [기술 릴리스]        Gigabyte — Technical Release (경계)

제외한 후보 (검증 결과 데이터 논문 아님):
  Announcement(239) — 학회·저널 공지 (Discover 계열, Annals of Forest Science)
  Genome update(24) / Genome review(2) — 유전자군 주석·리뷰 (Human Genomics)
  Data Management Plan(17) — 데이터 관리 '계획서' (RIO)

출력: expanded_types_dp_dois.json
"""
import re, sys, json, time, random
from collections import Counter
import requests, warnings
from curl_cffi import requests as cr
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'expanded_types_dp_dois.json'
NS = {'oai': 'http://www.openarchives.org/OAI/2.0/',
      'dc': 'http://purl.org/dc/elements/1.1/'}


def sess():
    s = cr.Session(impersonate='chrome', timeout=45)
    s.headers.update({'Accept-Language': 'en-US,en;q=0.9'})
    return s


def get(s, url, params=None, referer=None, retries=3, backoff=4):
    for i in range(retries):
        try:
            r = s.get(url, params=params,
                      headers={'Referer': referer} if referer else None)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(backoff * (i + 1) + random.uniform(0, 1)); continue
            return None
        except Exception:
            time.sleep(2 * (i + 1))
    return None


# ── Pensoft OAI: 지정 유형만 채택 ───────────────────────────────────────────
def pensoft(host, setspec, want_types):
    s = sess()
    base = f'https://{host}/oai.php'
    url = f'{base}?verb=ListRecords&metadataPrefix=oai_dc&set={setspec}'
    want = {w.lower() for w in want_types}
    out, seen = [], set()
    while url:
        xml = get(s, url)
        if not xml:
            break
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            break
        for rec in root.findall('.//oai:record', NS):
            te = rec.find('.//dc:type', NS)
            typ = (te.text or '').strip() if te is not None else ''
            if typ.lower() not in want:
                continue
            doi = ''
            for idt in rec.findall('.//dc:identifier', NS):
                if idt.text and idt.text.startswith('info:doi:'):
                    doi = idt.text.replace('info:doi:', '').strip(); break
            if not doi or doi in seen:
                continue
            seen.add(doi)
            ti = rec.find('.//dc:title', NS); de = rec.find('.//dc:date', NS)
            out.append({'doi': doi, 'type': typ,
                        'title': ' '.join(ti.text.split()) if ti is not None and ti.text else '',
                        'year': (de.text or '').strip()[:4] if de is not None else ''})
        tk = root.find('.//oai:resumptionToken', NS)
        tok = tk.text if tk is not None and tk.text else None
        url = f'{base}?verb=ListRecords&resumptionToken={tok}' if tok else None
        if url:
            time.sleep(0.4)
    return out


# ── BMC 계열: volume 순회, 지정 유형만 ──────────────────────────────────────
def bmc(base_url, want_types):
    s = sess()
    get(s, base_url.rstrip('/') + '/')
    time.sleep(0.6)
    html = get(s, base_url.rstrip('/') + '/articles')
    if not html:
        return []
    soup = BeautifulSoup(html, 'lxml')
    vols = [o.get('value') for o in
            soup.select('select#filter-by-volume option[data-test=volume-option]')]
    want = {w.lower() for w in want_types}
    out, seen = [], set()
    arts = base_url.rstrip('/') + '/articles'
    for vol in vols:
        p = 1
        while p <= 40:
            t = get(s, arts, {'filter-by-volume': vol, 'page': p}, referer=arts)
            if not t:
                break
            sp = BeautifulSoup(t, 'lxml')
            cards = sp.select('article')
            if not cards:
                break
            for a in cards:
                ty = a.select_one('span.c-meta__item.c-meta__type')
                lab = ty.get_text(strip=True) if ty else ''
                if lab.lower() not in want:
                    continue
                ln = a.select_one('a[href*="/article/"]')
                if not ln:
                    continue
                m = re.search(r'/article/(10\.\d{4,9}/[^\s?#"]+)', ln['href'])
                if not m or m.group(1) in seen:
                    continue
                seen.add(m.group(1))
                yr = ''
                for spn in a.select('span.c-meta__item'):
                    mm = re.match(r'^\d{1,2}\s+\w+\s+(\d{4})$', spn.get_text(strip=True))
                    if mm:
                        yr = mm.group(1)
                out.append({'doi': m.group(1), 'type': lab,
                            'title': ln.get_text(strip=True), 'year': yr})
            if len(cards) < 50:
                break
            p += 1
            time.sleep(0.3)
        time.sleep(0.2)
    return out


# ── link.springer 계열 (Discover): 전체 목록 순회 ───────────────────────────
def springer_list(jid, want_types):
    s = sess()
    base = f'https://link.springer.com/journal/{jid}/articles'
    get(s, f'https://link.springer.com/journal/{jid}')
    time.sleep(0.6)
    html = get(s, base)
    if not html:
        return []
    m = re.search(r'Showing\s+[\d,]+[-–][\d,]+\s+of\s+([\d,]+)\s+articles', html)
    total = int(m.group(1).replace(',', '')) if m else 0
    want = {w.lower() for w in want_types}
    out, seen = [], set()
    for p in range(1, max(1, (total + 49) // 50) + 1):
        t = html if p == 1 else get(s, base, {'page': p}, referer=base)
        if not t:
            continue
        sp = BeautifulSoup(t, 'lxml')
        scope = sp.select_one('[data-test="article-listing"]') or sp
        for a in scope.select('article'):
            ty = a.select_one('span.c-meta__item.c-meta__type')
            lab = ty.get_text(strip=True) if ty else ''
            if lab.lower() not in want:
                continue
            ln = a.select_one('a[href*="/article/"]')
            if not ln:
                continue
            mm = re.search(r'/article/(10\.\d{4,9}/[^\s?#"]+)', ln['href'])
            if not mm or mm.group(1) in seen:
                continue
            seen.add(mm.group(1))
            yr = ''
            for spn in a.select('span.c-meta__item'):
                y = re.match(r'^\d{1,2}\s+\w+\s+(\d{4})$', spn.get_text(strip=True))
                if y:
                    yr = y.group(1)
            out.append({'doi': mm.group(1), 'type': lab,
                        'title': ln.get_text(strip=True), 'year': yr})
        time.sleep(0.3)
    return out


# ── Springer API genre (Botanical Studies) ──────────────────────────────────
def springer_genre(issn, want_types):
    MK = open(D + '.springer_meta_key').read().strip()
    OA = open(D + '.springer_oa_key').read().strip()
    ep, key = 'meta/v2/json', MK
    pr = requests.get(f'https://api.springernature.com/{ep}',
                      params={'q': f'issn:{issn}', 's': 1, 'p': 1, 'api_key': key},
                      timeout=30, verify=False)
    if pr.status_code != 200:
        ep, key = 'openaccess/json', OA
    want = {w.lower() for w in want_types}
    out, start, total = [], 1, None
    while True:
        try:
            r = requests.get(f'https://api.springernature.com/{ep}',
                             params={'q': f'issn:{issn}', 's': start, 'p': 25,
                                     'api_key': key}, timeout=40, verify=False)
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
        recs = d.get('records', [])
        if not recs:
            break
        for rec in recs:
            g = rec.get('genre') or []
            if isinstance(g, str):
                g = [g]
            hit = [x for x in g if str(x).strip().lower() in want]
            if hit and rec.get('doi'):
                out.append({'doi': rec['doi'], 'type': hit[0],
                            'title': rec.get('title', ''),
                            'year': (rec.get('publicationDate') or '')[:4]})
        start += 25
        if start > total:
            break
        time.sleep(0.4)
    return out


# ── Gigabyte press API ──────────────────────────────────────────────────────
def gigabyte(want_types):
    s = sess()
    api = 'https://gigabytejournal.com/admin/apis/public/api/gs/website/getArticles'
    base = {'keywords_filter': '[]', 'subject_filter': '[]', 'series_filter': 'all',
            'article_type': 'none', 'volume': 'none', 'order': 'false', 'search_key': ''}

    def fetch(st, ln):
        p = dict(base); p['start'] = st; p['length'] = ln
        t = get(s, api, p)
        return json.loads(t) if t else {}

    total = fetch(0, 1).get('articles_total_count', 0)
    arts = []
    for st in range(0, total, 100):
        arts += fetch(st, 100).get('article_data', [])
        time.sleep(0.2)
    want = {w.lower() for w in want_types}
    TYPES = ['Data Release', 'Technical Release', 'Data Paper', 'Data Note',
             'Research', 'Review Article', 'Review', 'Editorial', 'Protocol',
             'Commentary', 'Erratum', 'Correction', 'Retraction', 'Software']
    out, seen = [], set()
    for a in arts:
        xml = a.get('art_xml_data', '')
        if not isinstance(xml, str):
            xml = json.dumps(xml, ensure_ascii=False)
        best, bi = None, 1 << 30
        for t in TYPES:
            i = xml.find(t)
            if i != -1 and i < bi:
                bi, best = i, t
        if not best or best.lower() not in want:
            continue
        doi = a.get('art_doi') or a.get('doi') or ''
        if not doi:
            m = re.search(r'10\.\d{4,9}/[^\s"<]+', xml)
            doi = m.group(0) if m else ''
        if not doi or doi in seen:
            continue
        seen.add(doi)
        ym = re.search(r'/(20\d\d)/', a.get('art_file_path', '') or '')
        out.append({'doi': doi, 'type': best, 'title': a.get('art_title', ''),
                    'year': ym.group(1) if ym else ''})
    return out


# ── 대상 정의 ───────────────────────────────────────────────────────────────
TARGETS = [
    dict(journal='Italian Botanist', publisher='Pensoft',
         category='생물다양성 데이터 기록', confidence='높음',
         note='Check List 저널의 List of Species·Notes on Geographic Distribution 과 동일 성격 '
              '(해당 유형은 이미 채택돼 있었음)',
         fn=lambda: pensoft('italianbotanist.pensoft.net', 'italianbotanist',
                            ['Flora and Funga records', 'Red List assessments',
                             'Karyological records', 'Checklist'])),
    dict(journal='Human Genomics', publisher='BioMed Central (Springer Nature)',
         category='데이터베이스 논문', confidence='높음',
         note='제목 실측: ArrayTrack, ETHNOS, CYP Allele Nomenclature website 등 DB 기술 논문',
         fn=lambda: bmc('https://humgenomics.biomedcentral.com/',
                        ['Genome databases', 'Genome database', 'Genome Database'])),
    dict(journal='Botanical Studies', publisher='Springer Open',
         category='데이터베이스 논문', confidence='높음',
         note='genre=Database Article',
         fn=lambda: springer_genre('1999-3110', ['Database Article'])),
    dict(journal='Research Ideas and Outcomes', publisher='Pensoft',
         category='게놈·모니터링 데이터', confidence='높음',
         note='ERGA(European Reference Genome Atlas) 게놈 보고 / 모니터링 스키마',
         fn=lambda: pensoft('riojournal.com', 'rio',
                            ['ERGA Genome Report', 'Monitoring Schema'])),
    dict(journal='Discover Developmental Biology', publisher='Springer Nature (Discover)',
         category='서열 데이터 보고', confidence='경계',
         note='제목 실측: 유전자 발현 패턴·서열 분석 단보. 데이터 성격이나 표준 데이터논문 '
              '유형 명칭은 아님 → 판단 필요',
         fn=lambda: springer_list('427', ['Sequence Corner'])),
    dict(journal='Gigabyte', publisher='BGI / Oxford University Press',
         category='기술 릴리스', confidence='경계',
         note='Data Release 와 병렬 운영되는 유형. 소프트웨어·기술 산출물 성격이 섞임 → 판단 필요',
         fn=lambda: gigabyte(['Technical Release'])),
]


def main():
    try:
        results = json.load(open(OUT, encoding='utf-8'))
        print(f'기존 결과 {len(results)}종 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        results = {}

    for t in TARGETS:
        key = f"{t['journal']} | {t['category']}"
        if key in results and not results[key].get('error'):
            print(f'[skip] {key}'); continue
        print(f"\n=== {t['journal']} — {t['category']} ===", flush=True)
        try:
            dps = t['fn']()
        except Exception as e:
            results[key] = {**{k: v for k, v in t.items() if k != 'fn'},
                            'error': str(e), 'data_papers': [], 'data_paper_count': 0}
            print('  ERROR:', str(e)[:80], flush=True)
            json.dump(results, open(OUT, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            continue
        cnt = Counter(d['type'] for d in dps)
        results[key] = {**{k: v for k, v in t.items() if k != 'fn'},
                        'data_papers': dps, 'data_paper_count': len(dps),
                        'types_collected': dict(cnt)}
        json.dump(results, open(OUT, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print(f'  → {len(dps)}건  {dict(cnt)}', flush=True)

    tot = sum(v.get('data_paper_count', 0) for v in results.values())
    print(f'\n저장: {OUT}')
    print(f'추가 수집 합계: {tot}건')
    for k, v in results.items():
        print(f'  [{v.get("confidence","")}] {k:<52} {v.get("data_paper_count",0):>4}')


if __name__ == '__main__':
    main()
