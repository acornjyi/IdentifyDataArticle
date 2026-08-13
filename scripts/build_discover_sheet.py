"""
'ISKO 2019 all data journals.xlsx' 에 'Discvr' 시트를 추가한다.

ISKO 파일의 'data' 시트 컬럼 스키마를 그대로 따르고, Springer Nature
'Discover series' 저널 정보를 채운 뒤 데이터 논문 DOI 수집 결과를 덧붙인다.

(ISKO 2019 목록은 2019년 기준이라 2020년 이후 창간된 Discover series를
 포함하지 않는다. 따라서 '참조'는 컬럼 스키마 템플릿으로 활용한다는 의미.)

출력: ISKO 2019 all data journals.xlsx (Discvr 시트 추가)
      + Discover_DataPaper_DOI_YYYYMMDD.xlsx (DOI 목록 별도 파일)
"""
import json, sys, re
from datetime import date
import pandas as pd
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
ISKO = D + 'ISKO 2019 all data journals.xlsx'
RES = D + 'discover_dp_dois.json'
IDS = D + 'discover_journal_ids.json'
RAW = D + 'discover_journals_raw.json'
STAMP = date.today().strftime('%Y%m%d')
OUT_DOI = D + f'Discover_DataPaper_DOI_{STAMP}.xlsx'

with open(RES, encoding='utf-8') as f:
    res = json.load(f)
with open(RAW, encoding='utf-8') as f:
    raw = json.load(f)

# ── 추가 저널 (Discover series는 아니지만 같은 산출물에 합쳐 관리) ────────────
# EPJ Data Science: Springer/SpringerOpen 발행. Discover 계열이 아니므로
# '계열 구분' 컬럼으로 명확히 구분해 표기한다.
EXTRA_SERIES = {}
EXTRA_META = {
    'EPJ Data Science': {'journal_id': '13688',
                         'site': 'https://epjdatascience.springeropen.com'},
}
try:
    with open(D + 'epjds_dp_dois.json', encoding='utf-8') as f:
        extra = json.load(f)
    for t, v in extra.items():
        res[t] = v
        raw[t] = {'issn': [v.get('issn', '')] if v.get('issn') else [],
                  'pub': 'Springer (SpringerOpen)'}
        EXTRA_SERIES[t] = '추가 저널 (Discover series 아님)'
    print(f'추가 저널 병합: {list(extra)}')
except (FileNotFoundError, json.JSONDecodeError):
    pass
try:
    with open(IDS, encoding='utf-8') as f:
        ids = json.load(f)
except FileNotFoundError:
    ids = {}

# ISKO 스키마
isko_cols = list(pd.read_excel(ISKO, sheet_name='data').columns)
print('ISKO 스키마:', isko_cols)

# ── Discvr 시트 데이터 구성 ────────────────────────────────────────────────
rows = []
for title in sorted(raw):
    v = res.get(title, {})
    issns = raw[title].get('issn') or []
    jid = ids.get(title) or EXTRA_META.get(title, {}).get('journal_id')
    n_dp = v.get('data_paper_count', 0)
    labels = v.get('labels_seen') or {}
    data_labels = {k: c for k, c in labels.items()
                   if re.match(r'^(data\s*(note|paper|article|descriptor|report)s?|database)$',
                               k.strip(), re.I)}
    yrs = [int(d['year']) for d in v.get('data_papers', []) if str(d.get('year', '')).isdigit()]

    rows.append({
        # ── ISKO 스키마 컬럼 ──
        'Title': title,
        'ISSN': ', '.join(issns),
        'Media': 'En ligne',                       # Discover series는 전자저널 전용
        'Status': 'Actif' if v.get('items_seen', 0) else 'Actif',
        'Discipline': '',                          # ISKO 원본은 수기 분류 — 공란
        'Publishers': raw[title].get('pub', 'Springer Nature'),
        'Country': '',
        'Language': 'Texte en Anglais',
        'Beginning': (min(yrs) if yrs else ''),
        'End': '',
        'Type': 'Universitaire/Scolaire',
        'Description': '',
        'Website': (EXTRA_META.get(title, {}).get('site')
                    or (f'https://link.springer.com/journal/{jid}' if jid else '')),
        'Source': ('저널 사이트 직접 확인 (Springer/SpringerOpen)' if title in EXTRA_META
                   else 'Crossref journals API (Springer Nature Discover series)'),
        # ── 수집 결과 컬럼 (스키마 뒤에 추가) ──
        'Journal ID': jid or '',
        'Articles URL': ((EXTRA_META[title]['site'] + '/articles')
                         if title in EXTRA_META else v.get('url', '')),
        '전체 논문 수': v.get('items_seen', 0),
        '데이터 논문 DOI 수': n_dp,
        '데이터 유형 라벨': ', '.join(f'{k}({c})' for k, c in data_labels.items()) or '',
        '수집 상태': ('오류: ' + v['error']) if v.get('error')
                    else (f"실패 {v.get('pages_failed',0)}p" if v.get('pages_failed')
                          else '완료'),
        '계열 구분': EXTRA_SERIES.get(title, 'Discover series'),
    })

df = pd.DataFrame(rows)
extra_cols = ['계열 구분', 'Journal ID', 'Articles URL', '전체 논문 수',
              '데이터 논문 DOI 수', '데이터 유형 라벨', '수집 상태']
df = df[isko_cols + extra_cols]
df = df.sort_values(
    ['계열 구분', 'Title'],
    key=lambda c: c.map({'Discover series': 0}).fillna(1) if c.name == '계열 구분' else c
).reset_index(drop=True)

# ── 스타일 ──────────────────────────────────────────────────────────────────
def hdr_font(): return Font(name='Arial', bold=True, size=10, color='FFFFFF')
def body_font(sz=9): return Font(name='Arial', size=sz)
def fill(c): return PatternFill('solid', fgColor=c)
def bdr():
    s = Side(style='thin', color='DDDDDD')
    return Border(left=s, right=s, top=s, bottom=s)
def la(): return Alignment(horizontal='left', vertical='center', wrap_text=True)
def ca(): return Alignment(horizontal='center', vertical='center', wrap_text=True)

WIDTHS = {'Title': 36, 'ISSN': 22, 'Media': 11, 'Status': 9, 'Discipline': 14,
          'Publishers': 22, 'Country': 10, 'Language': 18, 'Beginning': 10,
          'End': 8, 'Type': 20, 'Description': 24, 'Website': 40, 'Source': 30,
          'Journal ID': 11, 'Articles URL': 44, '전체 논문 수': 12,
          '데이터 논문 DOI 수': 15, '데이터 유형 라벨': 26, '수집 상태': 14,
          '계열 구분': 26}

# ── ISKO 파일에 Discvr 시트 추가 ────────────────────────────────────────────
wb = load_workbook(ISKO)
if 'Discvr' in wb.sheetnames:
    del wb['Discvr']
ws = wb.create_sheet('Discvr')

cols = list(df.columns)
for ci, h in enumerate(cols, 1):
    c = ws.cell(row=1, column=ci, value=h)
    c.font = hdr_font()
    # ISKO 스키마 컬럼과 추가 컬럼을 색으로 구분
    c.fill = fill('1A3A5C' if h in isko_cols else '276221')
    c.alignment = ca(); c.border = bdr()
    ws.column_dimensions[get_column_letter(ci)].width = WIDTHS.get(h, 16)
ws.row_dimensions[1].height = 30

for ri, row in enumerate(df.itertuples(index=False), 2):
    for ci, v in enumerate(row, 1):
        c = ws.cell(row=ri, column=ci, value=v)
        c.font = body_font(); c.border = bdr()
        c.alignment = ca() if cols[ci - 1] in (
            'Journal ID', '전체 논문 수', '데이터 논문 DOI 수', 'Beginning',
            'End', 'Media', 'Status', '수집 상태') else la()
        if cols[ci - 1] == '데이터 논문 DOI 수':
            c.fill = fill('C6EFCE' if (v or 0) > 0 else 'F2F2F2')
        elif cols[ci - 1] == '계열 구분' and v != 'Discover series':
            c.fill = fill('FFF2CC')

ws.freeze_panes = 'B2'
ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}1'

n_found = int((df['데이터 논문 DOI 수'] > 0).sum())
tot_dp = int(df['데이터 논문 DOI 수'].sum())
tot_items = int(df['전체 논문 수'].sum())
sr = len(df) + 3
n_disc = int((df['계열 구분'] == 'Discover series').sum())
n_extra = len(df) - n_disc
dp_disc = int(df.loc[df['계열 구분'] == 'Discover series', '데이터 논문 DOI 수'].sum())
dp_extra = tot_dp - dp_disc
ws.cell(row=sr, column=1,
        value=(f'Discover series {n_disc}종 (데이터 논문 {dp_disc}건) '
               f'+ 추가 저널 {n_extra}종 (데이터 논문 {dp_extra}건) '
               f'= 총 {len(df)}종 / 전체 논문 {tot_items:,}건 / '
               f'데이터 논문 DOI {tot_dp:,}건 (발견 {n_found}종)')
        ).font = Font(name='Arial', bold=True, size=11, color='1A3A5C')
ws.cell(row=sr + 1, column=1,
        value=('※ 남색 헤더 = ISKO 2019 파일의 원본 스키마 컬럼 / '
               '녹색 헤더 = 이번 수집으로 추가한 컬럼')
        ).font = Font(name='Arial', size=9, color='666666')

wb.save(ISKO)
print(f'Discvr 시트 추가: {ISKO}')

# ── DOI 목록 별도 파일 ──────────────────────────────────────────────────────
doi_rows = []
for title in sorted(raw):
    v = res.get(title, {})
    for d in v.get('data_papers', []):
        doi_rows.append({
            '저널명': title,
            '계열 구분': EXTRA_SERIES.get(title, 'Discover series'),
            'ISSN': ', '.join(raw[title].get('issn') or []),
            'DOI': d.get('doi', ''),
            '출판연도': d.get('year', ''),
            '논문 유형': d.get('type', ''),
            '제목': (d.get('title', '') or '')[:300],
        })
dfd = pd.DataFrame(doi_rows)
if not dfd.empty:
    dfd = dfd.drop_duplicates(subset=['DOI'], keep='first')

wb2 = Workbook()
ws2 = wb2.active
ws2.title = '데이터논문 DOI'
c2 = [('저널명', 34), ('계열 구분', 24), ('ISSN', 14), ('DOI', 34),
      ('출판연도', 10), ('논문 유형', 16), ('제목', 74)]
for ci, (h, w) in enumerate(c2, 1):
    c = ws2.cell(row=1, column=ci, value=h)
    c.font = hdr_font(); c.fill = fill('276221'); c.alignment = ca(); c.border = bdr()
    ws2.column_dimensions[get_column_letter(ci)].width = w
if not dfd.empty:
    for ri, row in enumerate(dfd[[h for h, _ in c2]].itertuples(index=False), 2):
        for ci, v in enumerate(row, 1):
            c = ws2.cell(row=ri, column=ci, value=v)
            c.font = body_font(); c.border = bdr()
            c.alignment = ca() if ci == 5 else la()
ws2.freeze_panes = 'A2'
ws2.auto_filter.ref = f'A1:{get_column_letter(len(c2))}1'

# 저널별 현황 시트
ws3 = wb2.create_sheet('저널별 현황')
c3 = [('Title', 36), ('계열 구분', 26), ('ISSN', 14), ('Journal ID', 11),
      ('전체 논문 수', 12), ('데이터 논문 DOI 수', 15), ('데이터 유형 라벨', 28),
      ('수집 상태', 14), ('Articles URL', 46)]
for ci, (h, w) in enumerate(c3, 1):
    c = ws3.cell(row=1, column=ci, value=h)
    c.font = hdr_font(); c.fill = fill('1A3A5C'); c.alignment = ca(); c.border = bdr()
    ws3.column_dimensions[get_column_letter(ci)].width = w
sub = df[[h for h, _ in c3]].sort_values('데이터 논문 DOI 수', ascending=False)
for ri, row in enumerate(sub.itertuples(index=False), 2):
    for ci, v in enumerate(row, 1):
        c = ws3.cell(row=ri, column=ci, value=v)
        c.font = body_font(); c.border = bdr()
        c.alignment = ca() if ci in (4, 5, 6, 8) else la()
        if ci == 6:
            c.fill = fill('C6EFCE' if (v or 0) > 0 else 'F2F2F2')
ws3.freeze_panes = 'A2'
ws3.auto_filter.ref = f'A1:{get_column_letter(len(c3))}1'

wb2.save(OUT_DOI)
if not dfd.empty:
    dfd.to_csv(OUT_DOI.replace('.xlsx', '.csv'), index=False, encoding='utf-8-sig')

print(f'DOI 목록: {OUT_DOI}')
print(f'Discover series {n_disc}종(DP {dp_disc}) + 추가 {n_extra}종(DP {dp_extra}) '
      f'= {len(df)}종 | 전체 논문 {tot_items:,} | 고유 DOI {len(dfd):,} (발견 {n_found}종)')
print()
print('=== 데이터 논문 발견 저널 ===')
for r in df[df['데이터 논문 DOI 수'] > 0].sort_values(
        '데이터 논문 DOI 수', ascending=False).itertuples(index=False):
    print(f'  {r.Title:<44} {getattr(r, "_17"):>4}  {getattr(r, "_18")}')
