"""
NAR Database Issue 데이터 논문 DOI → 엑셀 생성.

출력: NAR_DatabaseIssue_DOI_YYYYMMDD.xlsx (+ .csv)
"""
import json, sys
from datetime import date
from collections import Counter
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
STAMP = date.today().strftime('%Y%m%d')
OUT = D + f'NAR_DatabaseIssue_DOI_{STAMP}.xlsx'

with open(D + 'nar_d1_dp_dois.json', encoding='utf-8') as f:
    v = json.load(f)['Nucleic Acids Research']

dps = v['data_papers']
df = pd.DataFrame([{
    '저널명': v['journal'],
    'DOI': d['doi'],
    'Volume': d.get('volume', ''),
    'Issue': d.get('issue', ''),
    'Pages': d.get('page', ''),
    '출판연도': d.get('year', ''),
    'Database Issue 연도': (int(d['volume']) + 1972) if str(d.get('volume', '')).isdigit() else '',
    '논문 유형': d.get('type', ''),
    '보완 출처': d.get('source_note', ''),
    '제목': (d.get('title', '') or '')[:300],
} for d in dps])
df = df.drop_duplicates(subset=['DOI'], keep='first')
df = df.sort_values(['Volume', 'Pages'],
                    key=lambda c: (c.map(lambda x: int(x) if str(x).isdigit() else 0)
                                   if c.name == 'Volume' else c))

# ── 스타일 ──────────────────────────────────────────────────────────────────
def hf(): return Font(name='Arial', bold=True, size=10, color='FFFFFF')
def bf(sz=9): return Font(name='Arial', size=sz)
def fl(c): return PatternFill('solid', fgColor=c)
def bd():
    s = Side(style='thin', color='DDDDDD')
    return Border(left=s, right=s, top=s, bottom=s)
def la(): return Alignment(horizontal='left', vertical='center', wrap_text=True)
def ca(): return Alignment(horizontal='center', vertical='center', wrap_text=True)

wb = Workbook()

# 시트1: 개요
ws0 = wb.active
ws0.title = '개요'
info = [
    ['항목', '내용'],
    ['저널', f"{v['journal']} ({v['publisher']})"],
    ['ISSN', v['issn']],
    ['가설', "data article은 'Database' 섹션에서 발간되는 journal article "
             "(= 매년 1월 D1 issue, Database Issue)"],
    ['검증 결과', '가설 확인됨. 단 issue 라벨이 연도별로 6종으로 제각각'],
    ['판별 기준', 'type=journal-article AND 페이지가 D 접두어(^D+숫자, 예: D1243-D1249). '
                'NAR은 Database Issue 게재물에만 D 접두어 페이지를 부여'],
    ['issue 라벨 실측', ' / '.join(f'{k}: {n}' for k, n in v['issue_labels_of_D_pages'].items())],
    ['', "→ 'D1'만 채택하면 2012년 이전 Database Issue 1,159건이 누락됨"],
    ['수집 경로', 'Crossref works API (academic.oup.com은 봇 차단 403으로 크롤링 불가)'],
    ['Crossref 전체 조회', f"{v['crossref_total']:,}건"],
    ['제외', f"편집자료(Editorial/Correction 등) {v['excluded_editorial_count']}건"],
    ['Europe PMC 보완', f"{v['epmc_supplemented']}건 (volume 48은 Crossref 등록 누락)"],
    ['최종 수집 DOI', f'{len(df):,}건'],
    ['Volume 범위', f"{min(v['volumes'], key=lambda x: int(x))} ~ "
                   f"{max(v['volumes'], key=lambda x: int(x))} "
                   f"(Database Issue {2005}~{2026}년, {len(v['volumes'])}개 volume)"],
    ['한계', v['caveat']],
]
for ri, r in enumerate(info, 1):
    for ci, val in enumerate(r, 1):
        c = ws0.cell(row=ri, column=ci, value=val)
        c.font = Font(name='Arial', bold=(ri == 1), size=11 if ri == 1 else 10)
        c.alignment = la(); c.border = bd()
ws0.column_dimensions['A'].width = 22
ws0.column_dimensions['B'].width = 104

# 시트2: DOI 목록
ws = wb.create_sheet('DOI 목록')
cols = [('저널명', 24), ('DOI', 30), ('Volume', 9), ('Issue', 14), ('Pages', 14),
        ('출판연도', 10), ('Database Issue 연도', 16), ('논문 유형', 30),
        ('보완 출처', 22), ('제목', 70)]
for ci, (h, w) in enumerate(cols, 1):
    c = ws.cell(row=1, column=ci, value=h)
    c.font = hf(); c.fill = fl('1A3A5C'); c.alignment = ca(); c.border = bd()
    ws.column_dimensions[get_column_letter(ci)].width = w
ws.row_dimensions[1].height = 26
for ri, row in enumerate(df[[h for h, _ in cols]].itertuples(index=False), 2):
    for ci, val in enumerate(row, 1):
        c = ws.cell(row=ri, column=ci, value=val)
        c.font = bf(); c.border = bd()
        c.alignment = ca() if ci in (3, 4, 5, 6, 7) else la()
ws.freeze_panes = 'A2'
ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}1'

# 시트3: Volume별 집계
ws2 = wb.create_sheet('Volume별 집계')
vc = Counter(df['Volume'])
c3 = [('Volume', 10), ('Database Issue 연도', 18), ('DOI 건수', 12), ('비고', 46)]
for ci, (h, w) in enumerate(c3, 1):
    c = ws2.cell(row=1, column=ci, value=h)
    c.font = hf(); c.fill = fl('276221'); c.alignment = ca(); c.border = bd()
    ws2.column_dimensions[get_column_letter(ci)].width = w
med = sorted(vc.values())[len(vc) // 2]
for ri, vol in enumerate(sorted(vc, key=lambda x: int(x) if str(x).isdigit() else 0), 2):
    n = vc[vol]
    note = ('Crossref 등록 누락 → Europe PMC로 보완'
            if str(vol) == '48' else ('평균 대비 적음' if n < med * 0.8 else ''))
    for ci, val in enumerate([vol, int(vol) + 1972 if str(vol).isdigit() else '',
                              n, note], 1):
        c = ws2.cell(row=ri, column=ci, value=val)
        c.font = bf(); c.border = bd()
        c.alignment = ca() if ci in (1, 2, 3) else la()
        if ci == 3:
            c.fill = fl('C6EFCE' if n >= med * 0.8 else 'FFF2CC')
ws2.freeze_panes = 'A2'
sr = len(vc) + 3
ws2.cell(row=sr, column=1,
         value=f'총 {len(df):,}건 / {len(vc)}개 volume (Database Issue 2005~2026년)'
         ).font = Font(name='Arial', bold=True, size=11, color='1A3A5C')

wb.save(OUT)
df.to_csv(OUT.replace('.xlsx', '.csv'), index=False, encoding='utf-8-sig')

print(f'저장: {OUT}')
print(f'DOI {len(df):,}건 / volume {len(vc)}개')
