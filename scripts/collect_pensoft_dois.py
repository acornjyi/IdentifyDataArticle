"""
Pensoft 계열 저널: OAI-PMH로 전체 레코드를 순회하며 dc:type이
데이터 논문 유형(Data Paper 등)인 레코드의 DOI를 수집.
"""
import requests, warnings, sys, re, json, time
import xml.etree.ElementTree as ET

warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8')

NS = {
    'oai': 'http://www.openarchives.org/OAI/2.0/',
    'dc':  'http://purl.org/dc/elements/1.1/',
}

# DA Types 시트 기반 데이터 논문 유형 키워드
DA_KEYWORDS = [
    'data paper', 'data papers', 'data article', 'data articles',
    'data descriptor', 'data descriptors', 'data note', 'data notes',
    'database article', 'dataset paper', 'data report', 'data compilation',
    'data release', 'metadata paper', 'dataset description',
    'data description paper', 'data services paper',
]

# 저널명 → (OAI 호스트, set 이름)
PENSOFT_JOURNALS = {
    'Biodiversity Data Journal':      ('bdj.pensoft.net', 'bdj'),
    'BioRisk':                        ('biorisk.pensoft.net', 'biorisk'),
    'Comparative Cytogenetics':       ('compcytogen.pensoft.net', 'compcytogen'),
    'Journal of Hymenoptera Research':('jhr.pensoft.net', 'jhr'),
    'Metabarcoding and Metagenomics': ('mbmg.pensoft.net', 'mbmg'),
    'MycoKeys':                       ('mycokeys.pensoft.net', 'mycokeys'),
    'Nature Conservation':            ('natureconservation.pensoft.net', 'natureconservation'),
    'NeoBiota':                       ('neobiota.pensoft.net', 'neobiota'),
    'Nota Lepidopterologica':         ('nl.pensoft.net', 'nl'),
    'One Ecosystem':                  ('oneecosystem.pensoft.net', 'oneecosystem'),
    'PhytoKeys':                      ('phytokeys.pensoft.net', 'phytokeys'),
    'Research Ideas and Outcomes':    ('riojournal.com', 'rio'),
    'Subterranean Biology':           ('subtbiol.pensoft.net', 'subtbiol'),
    'Viticulture Data Journal':       ('vdj.pensoft.net', 'vdj'),
    'ZooKeys':                        ('zookeys.pensoft.net', 'zookeys'),
    'Zoosystematics and Evolution':   ('zse.pensoft.net', 'zse'),
}

OUT_JSON = 'D:/DataPaperStats_260803/pensoft_dp_dois.json'


def is_data_type(t):
    if not t:
        return False
    tl = t.strip().lower()
    return any(kw == tl or kw in tl for kw in DA_KEYWORDS)


def fetch(url, retries=3):
    for i in range(retries):
        try:
            r = requests.get(url, timeout=40, verify=False,
                             headers={'User-Agent': 'Mozilla/5.0'})
            if r.status_code == 200:
                return r.text
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    return None


def harvest(host, setspec):
    """OAI-PMH ListRecords 전체 순회 (resumptionToken 따라감)"""
    base = f'https://{host}/oai.php'
    url = f'{base}?verb=ListRecords&metadataPrefix=oai_dc&set={setspec}'
    records = []
    page = 0
    while url:
        xml = fetch(url)
        if not xml:
            break
        page += 1
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            break

        for rec in root.findall('.//oai:record', NS):
            dc = rec.find('.//dc:title/..', NS)
            if dc is None:
                continue
            typ_el = rec.find('.//dc:type', NS)
            typ = typ_el.text if typ_el is not None and typ_el.text else ''
            title_el = rec.find('.//dc:title', NS)
            title = ' '.join(title_el.text.split()) if title_el is not None and title_el.text else ''
            date_el = rec.find('.//dc:date', NS)
            year = date_el.text.strip() if date_el is not None and date_el.text else ''

            doi = ''
            for ident in rec.findall('.//dc:identifier', NS):
                if ident.text and ident.text.startswith('info:doi:'):
                    doi = ident.text.replace('info:doi:', '').strip()
                    break
            if not doi:
                hdr = rec.find('.//oai:identifier', NS)
                if hdr is not None and hdr.text:
                    doi = hdr.text.strip()

            records.append({'doi': doi, 'type': typ, 'title': title, 'year': year})

        token_el = root.find('.//oai:resumptionToken', NS)
        token = token_el.text if token_el is not None and token_el.text else None
        if token:
            url = f'{base}?verb=ListRecords&resumptionToken={token}'
            time.sleep(0.4)
        else:
            url = None
        if page % 10 == 0:
            print(f'      ...{page}페이지, 누적 {len(records)}건')
    return records


def main():
    results = {}
    try:
        with open(OUT_JSON, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}개 저널 로드')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    for jname, (host, setspec) in PENSOFT_JOURNALS.items():
        if jname in results:
            continue
        print(f'[{jname}] harvesting {host} set={setspec} ...')
        recs = harvest(host, setspec)
        dps = [r for r in recs if is_data_type(r['type'])]
        results[jname] = {
            'host': host, 'set': setspec,
            'total_records': len(recs),
            'data_paper_count': len(dps),
            'types_seen': sorted({r['type'] for r in recs if r['type']}),
            'data_papers': dps,
        }
        with open(OUT_JSON, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f'   → 전체 {len(recs)}건, 데이터논문 {len(dps)}건')

    print(f'\n저장: {OUT_JSON}')
    for j, v in results.items():
        print(f'  {j:<45} {v["data_paper_count"]:>5} / {v["total_records"]:>6}')


if __name__ == '__main__':
    main()
