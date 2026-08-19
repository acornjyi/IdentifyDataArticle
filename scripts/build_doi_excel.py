"""
수집된 데이터 논문 DOI를 통합해 엑셀로 출력.

입력:
 - pensoft_dp_dois.json    : Pensoft 16종 (OAI-PMH dc:type)
 - publisher_dp_dois.json  : Elsevier(Scopus) / Springer(genre) / Wiley(Crossref)
 - wiley_dp_dois.json      : Wiley 이슈 TOC 크롤링 (유형 라벨 검증됨)

출력: DataPaper_DOI_목록.xlsx
 - 시트1 '수집 현황'  : 저널별 수집 건수/근거
 - 시트2 'DOI 목록'   : 저널 × DOI 전체 목록 (연도, 유형, 제목)
"""
import json, sys, os, re
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')

from datetime import date

D = 'D:/DataPaperStats_260803/'
STAMP = os.environ.get('DOI_STAMP') or date.today().strftime('%Y%m%d')
OUT = D + f'DataPaper_DOI_목록_{STAMP}.xlsx'


def load(fn):
    try:
        with open(D + fn, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        print(f'  (없음: {fn})')
        return {}


pensoft = load('pensoft_dp_dois.json')
pub     = load('publisher_dp_dois.json')
wiley   = load('wiley_dp_dois.json')
remain  = load('remaining_dp_dois.json')
els_fla = load('elsevier_fla_dois.json')   # ADNDT / Nuclear Data Sheets 재수집(fla 기준)
bmc     = load('bmc_dp_dois.json')         # BMC 26종 웹 크롤링
nar     = load('nar_d1_dp_dois.json')      # NAR Database Issue (기존 0건 → 정정)
disc    = load('discover_dp_dois.json')    # Springer Discover series 74종 (신규)
epjds   = load('epjds_dp_dois.json')       # EPJ Data Science (신규)
f1000   = load('f1000_family_dp_dois.json')  # F1000 계열 4종 재수집(GENOME_NOTE 포함)

# ── 통합 (Wiley는 TOC 크롤링 결과를 우선 — 실제 유형 라벨로 검증됨) ──────────
rows = []       # DOI 단위
summary = []    # 저널 단위

def add(journal, publisher, source, basis, dps, extra_note='', default_type='',
        batch='2026-08-05 수집'):
    """default_type: 개별 유형 라벨이 없는 경우(순수 데이터지 전수 포함 등) 표기값.
    batch: 수집 배치 표기 — 0805 기존분과 0818 신규/정정분을 구분한다."""
    n_in, n_pre, n_noyr = 0, 0, 0
    for d in dps:
        y = str(d.get('year', '') or '').strip()[:4]
        if y.isdigit():
            yi = int(y)
            if 2000 <= yi <= 2026:
                band = '2000-2026'; n_in += 1
            elif yi < 2000:
                band = '2000년 이전'; n_pre += 1
            else:
                band = '범위 외'; n_noyr += 1
        else:
            band = '연도 미상'; n_noyr += 1
        rows.append({
            '저널명': journal,
            '출판사': publisher,
            'DOI': d.get('doi', ''),
            '출판연도': y,
            '연도 구분': band,
            '논문 유형': (d.get('type') or d.get('section_heading')
                        or ', '.join(d.get('genre', [])) or default_type),
            '제목': (d.get('title', '') or '')[:300],
            '수집 배치': batch,
        })
    summary.append({
        '저널명': journal, '출판사': publisher,
        'DOI 수집 건수': len(dps),
        '2000-2026': n_in, '2000년 이전': n_pre, '연도 미상·범위외': n_noyr,
        '수집 경로': source, '판별 근거': basis, '비고': extra_note,
        '수집 배치': batch,
    })


# Pensoft
for j, v in pensoft.items():
    add(j, 'Pensoft', 'OAI-PMH (oai_dc)',
        'dc:type 필드의 실제 논문 유형', v.get('data_papers', []),
        f'전체 레코드 {v.get("total_records", 0)}건 중')

# Wiley (TOC 크롤링 우선)
for j, v in wiley.items():
    if v.get('error'):
        summary.append({'저널명': j, '출판사': 'Wiley', 'DOI 수집 건수': 0,
                        '2000-2026': 0, '2000년 이전': 0, '연도 미상·범위외': 0,
                        '수집 경로': 'Wiley TOC 크롤링', '판별 근거': '',
                        '비고': f'실패: {v["error"]}', '수집 배치': '2026-08-05 수집'})
        continue
    labels = ', '.join(sorted(v.get('data_heading_labels', {})))
    note = f'TOC {v.get("issues_crawled",0)}개 이슈 / 항목 {v.get("toc_total",0)}건 중'
    if j == 'Geoscience Data Journal':
        note += ' | Crossref 전수는 409건이나 TOC 유형 라벨 기준 282건이 실측치'
    add(j, 'Wiley', 'Wiley Online Library 이슈 TOC 크롤링',
        f'.toc__heading 유형 라벨 ({labels})', v.get('data_papers', []), note)

# BMC 26종 (웹 크롤링)
for j, v in bmc.items():
    if v.get('error'):
        summary.append({'저널명': j, '출판사': 'BioMed Central (Springer Nature)',
                        'DOI 수집 건수': 0, '2000-2026': 0, '2000년 이전': 0,
                        '연도 미상·범위외': 0,
                        '수집 경로': 'BMC 웹사이트 크롤링', '판별 근거': '',
                        '비고': f'실패: {v["error"]}', '수집 배치': '2026-08-05 수집'})
        continue
    if v.get('alias_of'):
        summary.append({'저널명': j, '출판사': 'BioMed Central (Springer Nature)',
                        'DOI 수집 건수': 0, '2000-2026': 0, '2000년 이전': 0,
                        '연도 미상·범위외': 0,
                        '수집 경로': v.get('source', ''), '판별 근거': v.get('basis', ''),
                        '비고': f'※ "{v["alias_of"]}"와 동일 저널 (중복 계상 제외)',
                        '수집 배치': '2026-08-05 수집'})
        continue
    dl = {k: n for k, n in (v.get('labels_seen') or {}).items()
          if k.lower().replace(' ', '') in
          ('datanote', 'datanotes', 'database', 'databasearticle',
           'databasearticles', 'dataarticle', 'dataarticles',
           'datapaper', 'datapapers', 'datadescriptor', 'datadescriptors')}
    add(j, 'BioMed Central (Springer Nature)', v.get('source', ''),
        v.get('basis', ''), v.get('data_papers', []),
        f'목록 {v.get("pages_crawled",0)}페이지 / 항목 {v.get("items_seen",0)}건 중 '
        f'| 채택 유형={dl} | 실패 {v.get("pages_failed",0)}p'[:300])

# ADNDT / Nuclear Data Sheets — 사용자 지정 기준(fla) 재수집 결과를 최우선 적용
for j, v in els_fla.items():
    if v.get('error'):
        continue
    add(j, v.get('publisher', ''), v.get('source', ''), v.get('basis', ''),
        v.get('data_papers', []),
        f'Crossref 전수 {v.get("crossref_total",0)}건 중 pubType=fla만 채택 '
        f'| 유형분포={v.get("pubtype_dist")} '
        f'| 조회실패 {v.get("lookup_failed",0)}건'[:300])

# 남은 28종 (플랫폼별 핸들러)
for j, v in remain.items():
    if j in els_fla or j in bmc or j in nar or j in f1000:  # 재수집/정정으로 대체
        continue
    if j == 'F1000 Research':      # 'F1000Research' 재수집분의 별칭
        continue
    if v.get('error'):
        summary.append({'저널명': j, '출판사': v.get('publisher',''), 'DOI 수집 건수': 0,
                        '2000-2026': 0, '2000년 이전': 0, '연도 미상·범위외': 0,
                        '수집 경로': v.get('source',''), '판별 근거': '',
                        '비고': f'실패: {v["error"]}', '수집 배치': '2026-08-05 수집'})
        continue
    if v.get('needs_publisher_request') or v.get('no_data_article_type'):
        note = ('★ 출판사 데이터 요청 대상' if v.get('needs_publisher_request')
                else '데이터 논문 유형 미발행 (검증 완료)')
        summary.append({'저널명': j, '출판사': v.get('publisher',''), 'DOI 수집 건수': 0,
                        '2000-2026': 0, '2000년 이전': 0, '연도 미상·범위외': 0,
                        '수집 경로': v.get('source',''), '판별 근거': v.get('basis',''),
                        '비고': note, '수집 배치': '2026-08-05 수집'})
        continue
    note = f'조회 {v.get("fetched",0)}건'
    for k in ('types_seen', 'sections_seen', 'prefixes_seen'):
        if v.get(k):
            note += f' | {k}={v[k]}'
            break
    add(j, v.get('publisher', ''), v.get('source', ''),
        v.get('basis', ''), v.get('data_papers', []), note[:300])

# Elsevier / Springer (Wiley 항목은 TOC 결과로 대체하므로 제외)
for j, v in pub.items():
    if v.get('publisher') == 'Wiley':
        continue
    if j in els_fla:          # 재수집 결과로 대체
        continue
    if v.get('error'):
        summary.append({'저널명': j, '출판사': v.get('publisher',''), 'DOI 수집 건수': 0,
                        '2000-2026': 0, '2000년 이전': 0, '연도 미상·범위외': 0,
                        '수집 경로': v.get('source',''), '판별 근거': '',
                        '비고': f'실패: {v["error"]}', '수집 배치': '2026-08-05 수집'})
        continue
    note = f'API 전수 {v.get("scopus_total") or v.get("api_total") or 0}건 중 ' \
           f'{v.get("fetched",0)}건 조회'
    # 순수 데이터지: 개별 유형 라벨이 없으므로 판정 근거를 유형 칸에 명시
    dflt = ('(순수 데이터지 전수 — 개별 유형 라벨 없음)'
            if '전체 논문 = 데이터 논문' in v.get('basis', '') else '')
    add(j, v.get('publisher', ''), v.get('source', ''),
        v.get('basis', ''), v.get('data_papers', []), note, default_type=dflt)

# ── 2026-08-18 신규·정정분 ────────────────────────────────────────────────
# NAR: 기존 '데이터 논문 유형 미발행' 판정을 Database Issue 실측으로 정정
for j, v in nar.items():
    add(j, v.get('publisher', 'Oxford University Press'), v.get('source', ''),
        v.get('basis', ''), v.get('data_papers', []),
        (f'Crossref {v.get("crossref_total",0):,}건 순회 | '
         f'issue 라벨={v.get("issue_labels_of_D_pages")} | '
         f'편집자료 {v.get("excluded_editorial_count",0)}건 제외 | '
         f'EPMC 보완 {v.get("epmc_supplemented",0)}건 | '
         f'★ 기존 "유형 미발행" 판정 정정')[:300],
        batch='2026-08-18 정정')

# F1000 계열 4종 — GENOME_NOTE 누락 정정
for j, v in f1000.items():
    add(j, v.get('publisher', 'F1000Research'), v.get('source', ''),
        v.get('basis', ''), v.get('data_papers', []),
        (f'유형별={v.get("counts_by_type")} | '
         f'EuropePMC 대조 {v.get("epmc_total",0)}건 → 보완 {v.get("epmc_supplemented",0)}건 | '
         f'★ 기존 DATA_NOTE 단독 조회로 GENOME_NOTE 누락분 정정')[:300],
        batch='2026-08-19 정정')

# Springer Discover series 74종 (신규 조사 대상)
for j, v in sorted(disc.items()):
    if v.get('error'):
        summary.append({'저널명': j, '출판사': 'Springer Nature', 'DOI 수집 건수': 0,
                        '2000-2026': 0, '2000년 이전': 0, '연도 미상·범위외': 0,
                        '수집 경로': v.get('source', ''), '판별 근거': '',
                        '비고': f'실패: {v["error"]}', '수집 배치': '2026-08-18 신규'})
        continue
    dl = {k: n for k, n in (v.get('labels_seen') or {}).items()
          if re.match(r'^(data\s*(note|paper|article|descriptor|report)s?|database)$',
                      k.strip(), re.I)}
    add(j, 'Springer Nature (Discover series)', v.get('source', ''),
        v.get('basis', ''), v.get('data_papers', []),
        f'목록 {v.get("pages_crawled",0)}p / 항목 {v.get("items_seen",0)}건 중 '
        f'| 채택 유형={dl or "없음"} | 실패 {v.get("pages_failed",0)}p'[:300],
        batch='2026-08-18 신규')

# EPJ Data Science (신규)
for j, v in epjds.items():
    dl = {k: n for k, n in (v.get('labels_seen') or {}).items()
          if re.match(r'^(data\s*(note|paper|article)s?|database)$', k.strip(), re.I)}
    add(j, 'Springer (SpringerOpen)', v.get('source', ''), v.get('basis', ''),
        v.get('data_papers', []),
        f'목록 {v.get("pages_crawled",0)}p / 항목 {v.get("items_seen",0)}건 중 '
        f'| 채택 유형={dl or "없음"} | 실패 {v.get("pages_failed",0)}p'[:300],
        batch='2026-08-18 신규')

df_rows = pd.DataFrame(rows)
df_sum  = pd.DataFrame(summary)

# ── 원본 목록의 동일 저널 이중 등재(별칭) 표시 ───────────────────────────────
# 'Earth System Science Data' / '(ESSD)', 'F1000 Research' / 'F1000Research' 는
# 같은 저널이 두 행으로 등재된 것 → 합계 이중계상 방지를 위해 별칭으로 명시
ALIASES = {
    'Earth System Science Data (ESSD)': 'Earth System Science Data',
    'F1000Research': 'F1000 Research',
    # BMC Genetics는 2021년 BMC Genomic Data로 개칭된 동일 저널
    'BMC Genetics': 'BMC Genomic Data',
    # BMC Cell Biology는 BMC Molecular and Cell Biology로 개칭된 동일 저널
    # (두 이름 모두 bmcmolcellbiol.biomedcentral.com 로 연결, DOI 집합 동일)
    'BMC Cell Biology': 'BMC Molecular and Cell Biology',
}
df_sum['별칭 여부'] = df_sum['저널명'].map(
    lambda n: f'※ "{ALIASES[n]}"와 동일 저널 (합계 중복 제외)' if n in ALIASES else '')

# 중복 DOI 제거 (별칭 저널 간 중복 + 동일 저널 내 API 페이징 중복)
before = len(df_rows)
if not df_rows.empty:
    df_rows = df_rows.drop_duplicates(subset=['DOI'], keep='first')
dedup = before - len(df_rows)

# 고유 저널 수 (별칭 제외)
n_unique_journals = df_sum['저널명'].map(lambda n: n not in ALIASES).sum()

df_sum = df_sum.sort_values(['출판사', 'DOI 수집 건수'], ascending=[True, False])

# ── 엑셀 작성 ────────────────────────────────────────────────────────────────
def hdr(): return Font(name='Arial', bold=True, size=10, color='FFFFFF')
def body(sz=9): return Font(name='Arial', size=sz)
def fill(c): return PatternFill('solid', fgColor=c)
def bdr():
    s = Side(style='thin', color='DDDDDD')
    return Border(left=s, right=s, top=s, bottom=s)
def la(): return Alignment(horizontal='left', vertical='center', wrap_text=True)
def ca(): return Alignment(horizontal='center', vertical='center', wrap_text=True)

wb = Workbook()

# 시트1: 수집 현황
ws = wb.active
ws.title = '수집 현황'
cols1 = [('저널명', 42), ('출판사', 20), ('DOI 수집 건수', 13),
         ('2000-2026', 11), ('2000년 이전', 11), ('연도 미상·범위외', 13),
         ('수집 경로', 38), ('판별 근거', 46), ('비고', 40), ('별칭 여부', 34),
         ('수집 배치', 17)]
for ci, (h, w) in enumerate(cols1, 1):
    c = ws.cell(row=1, column=ci, value=h)
    c.font = hdr(); c.fill = fill('1A3A5C'); c.alignment = ca(); c.border = bdr()
    ws.column_dimensions[get_column_letter(ci)].width = w
ws.row_dimensions[1].height = 26

# 헤더(cols1) 순서와 DataFrame 컬럼 순서를 일치시킨다.
# (일치시키지 않으면 나중에 추가한 컬럼이 밀려 다른 헤더 아래에 기록된다)
df_sum = df_sum.reindex(columns=[h for h, _ in cols1])

for ri, r in enumerate(df_sum.itertuples(index=False), 2):
    for ci, v in enumerate(r, 1):
        c = ws.cell(row=ri, column=ci, value=v)
        c.font = body(10); c.border = bdr()
        c.alignment = ca() if ci in (3, 4, 5, 6) else la()
        if ci == 3:
            c.fill = fill('C6EFCE' if (v or 0) > 0 else 'FFC7CE')
        elif ci == 4:
            c.fill = fill('EAF4EA')
ws.freeze_panes = 'A2'
ws.auto_filter.ref = f'A1:{get_column_letter(len(cols1))}1'

total_doi = len(df_rows)
sr = len(df_sum) + 3
c = ws.cell(row=sr, column=1,
            value=f'고유 저널 {n_unique_journals}개 (행 {len(df_sum)}개 = 별칭 중복 포함) '
                  f'/ 고유 DOI {total_doi:,}건'
                  + (f' — 중복 {dedup}건 제거(별칭 저널 간 + API 페이징 중복)' if dedup else '')
                  + f' | 2000-2026: {int((df_rows["연도 구분"]=="2000-2026").sum()):,}건')
c.font = Font(name='Arial', bold=True, size=11, color='1A3A5C')

# 시트2: DOI 목록
ws2 = wb.create_sheet('DOI 목록')
cols2 = [('저널명', 40), ('출판사', 18), ('DOI', 34),
         ('출판연도', 10), ('연도 구분', 12), ('논문 유형', 26), ('제목', 72),
         ('수집 배치', 17)]
for ci, (h, w) in enumerate(cols2, 1):
    c = ws2.cell(row=1, column=ci, value=h)
    c.font = hdr(); c.fill = fill('276221'); c.alignment = ca(); c.border = bdr()
    ws2.column_dimensions[get_column_letter(ci)].width = w
ws2.row_dimensions[1].height = 24

for ri, r in enumerate(df_rows.itertuples(index=False), 2):
    for ci, v in enumerate(r, 1):
        c = ws2.cell(row=ri, column=ci, value=v)
        c.font = body(); c.border = bdr()
        c.alignment = ca() if ci in (4, 5) else la()
ws2.freeze_panes = 'A2'
ws2.auto_filter.ref = f'A1:{get_column_letter(len(cols2))}1'

wb.save(OUT)

print(f'저장: {OUT}')
print(f'저널 {len(df_sum)}개 / DOI {total_doi:,}건'
      + (f' (중복 {dedup}건 제거)' if dedup else ''))
print()
print(f'{"출판사":<18} {"저널수":>6} {"DOI":>8}')
for p, g in df_sum.groupby('출판사'):
    n_doi = int(g['DOI 수집 건수'].sum())
    print(f'{p:<18} {len(g):>6} {n_doi:>8,}')

# CSV도 함께 저장 (대용량 처리 편의)
csv_path = D + f'DataPaper_DOI_목록_{STAMP}.csv'
df_rows.to_csv(csv_path, index=False, encoding='utf-8-sig')
print(f'\nCSV: {csv_path}')
