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
    jid = ids.get(title)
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
        'Website': f'https://link.springer.com/journal/{jid}' if jid else '',
        'Source': 'Crossref journals API (Springer Nature Discover series)',
        # ── 수집 결과 컬럼 (스키마 뒤에 추가) ──
        'Journal ID': jid or '',
        'Articles URL': v.get('url', ''),
        '전체 논문 수': v.get('items_seen', 0),
        '데이터 논문 DOI 수': n_dp,
        '데이터 유형 라벨': ', '.join(f'{k}({c})' for k, c in data_labels.items()) or '',
        '수집 상태': ('오류: ' + v['error']) if v.get('error')
                    else (f"실패 {v.get('pages_failed',0)}p" if v.get('pages_failed')
                          else '완료'),
    })

df = pd.DataFrame(rows)
extra_cols = ['Journal ID', 'Articles URL', '전체 논문 수', '데이터 논문 DOI 수',
              '데이터 유형 라벨', '수집 상태']
df = df[isko_cols + extra_cols]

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
          '데이터 논문 DOI 수': 15, '데이터 유형 라벨': 26, '수집 상태': 14}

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

ws.freeze_panes = 'B2'
ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}1'

n_found = int((df['데이터 논문 DOI 수'] > 0).sum())
tot_dp = int(df['데이터 논문 DOI 수'].sum())
tot_items = int(df['전체 논문 수'].sum())
sr = len(df) + 3
ws.cell(row=sr, column=1,
        value=(f'Discover series {len(df)}종 | 전체 논문 {tot_items:,}건 | '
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
ws2.title = 'Discover 데이터논문 DOI'
c2 = [('저널명', 34), ('ISSN', 14), ('DOI', 34), ('출판연도', 10),
      ('논문 유형', 16), ('제목', 78)]
for ci, (h, w) in enumerate(c2, 1):
    c = ws2.cell(row=1, column=ci, value=h)
    c.font = hdr_font(); c.fill = fill('276221'); c.alignment = ca(); c.border = bdr()
    ws2.column_dimensions[get_column_letter(ci)].width = w
if not dfd.empty:
    for ri, row in enumerate(dfd[[h for h, _ in c2]].itertuples(index=False), 2):
        for ci, v in enumerate(row, 1):
            c = ws2.cell(row=ri, column=ci, value=v)
            c.font = body_font(); c.border = bdr()
            c.alignment = ca() if ci == 4 else la()
ws2.freeze_panes = 'A2'
ws2.auto_filter.ref = f'A1:{get_column_letter(len(c2))}1'

# 저널별 현황 시트
ws3 = wb2.create_sheet('저널별 현황')
c3 = [('Title', 36), ('ISSN', 14), ('Journal ID', 11), ('전체 논문 수', 12),
      ('데이터 논문 DOI 수', 15), ('데이터 유형 라벨', 28), ('수집 상태', 14),
      ('Articles URL', 46)]
for ci, (h, w) in enumerate(c3, 1):
    c = ws3.cell(row=1, column=ci, value=h)
    c.font = hdr_font(); c.fill = fill('1A3A5C'); c.alignment = ca(); c.border = bdr()
    ws3.column_dimensions[get_column_letter(ci)].width = w
sub = df[[h for h, _ in c3]].sort_values('데이터 논문 DOI 수', ascending=False)
for ri, row in enumerate(sub.itertuples(index=False), 2):
    for ci, v in enumerate(row, 1):
        c = ws3.cell(row=ri, column=ci, value=v)
        c.font = body_font(); c.border = bdr()
        c.alignment = ca() if ci in (3, 4, 5, 7) else la()
        if ci == 5:
            c.fill = fill('C6EFCE' if (v or 0) > 0 else 'F2F2F2')
ws3.freeze_panes = 'A2'
ws3.auto_filter.ref = f'A1:{get_column_letter(len(c3))}1'

wb2.save(OUT_DOI)
if not dfd.empty:
    dfd.to_csv(OUT_DOI.replace('.xlsx', '.csv'), index=False, encoding='utf-8-sig')

print(f'DOI 목록: {OUT_DOI}')
print(f'Discover {len(df)}종 | 전체 논문 {tot_items:,} | 데이터 논문 DOI {len(dfd):,} '
      f'(발견 {n_found}종)')
print()
print('=== 데이터 논문 발견 저널 ===')
for r in df[df['데이터 논문 DOI 수'] > 0].sort_values(
        '데이터 논문 DOI 수', ascending=False).itertuples(index=False):
    print(f'  {r.Title:<44} {getattr(r, "_17"):>4}  {getattr(r, "_18")}')
