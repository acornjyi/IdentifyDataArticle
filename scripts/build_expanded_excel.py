"""
분야별 특화 데이터 논문 유형 재탐색 결과 → Expnd_DataPaper_DOI_YYYYMMDD.xlsx

기존 통합 목록(표준 유형 기준)에 이번 재탐색으로 추가 확인된
분야특화 유형을 합쳐 '확장판'을 만든다.

시트
 1. 개요            : 재탐색 방법·기준·결과 요약
 2. 추가 유형 현황   : 이번에 추가된 유형별 내역 (분류·신뢰도·판정 근거)
 3. 검토 제외 유형   : 후보였으나 데이터 논문이 아니라고 판정한 유형과 근거
 4. DOI 목록(확장)  : 기존 + 추가분 전체 DOI
 5. 전체 유형 분포   : 전 저널에서 관측된 유형 라벨 전수 (재현·검증용)
"""
import json, sys, os, re
from datetime import date
from collections import Counter
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
STAMP = os.environ.get('DOI_STAMP') or date.today().strftime('%Y%m%d')
OUT = D + f'Expnd_DataPaper_DOI_{STAMP}.xlsx'
BASE_XLSX = D + 'DataPaper_DOI_목록_20260819.xlsx'

exp = json.load(open(D + 'expanded_types_dp_dois.json', encoding='utf-8'))
base_rows = pd.read_excel(BASE_XLSX, sheet_name='DOI 목록')

# ── 추가분 → 행 ─────────────────────────────────────────────────────────────
add_rows, add_sum = [], []
for key, v in exp.items():
    j = v['journal']
    for d in v.get('data_papers', []):
        y = str(d.get('year', '') or '')[:4]
        add_rows.append({
            '저널명': j, '출판사': v.get('publisher', ''),
            'DOI': d.get('doi', ''), '출판연도': y,
            '연도 구분': ('2000-2026' if y.isdigit() and 2000 <= int(y) <= 2026
                        else ('2000년 이전' if y.isdigit() and int(y) < 2000 else '연도 미상')),
            '논문 유형': d.get('type', ''),
            '제목': (d.get('title', '') or '')[:300],
            '수집 배치': f'{STAMP[:4]}-{STAMP[4:6]}-{STAMP[6:]} 확장',
            '유형 분류': v.get('category', ''),
            '판정 신뢰도': v.get('confidence', ''),
        })
    add_sum.append({
        '저널명': j, '출판사': v.get('publisher', ''),
        '유형 분류': v.get('category', ''),
        '수집 유형': ', '.join(f'{k}({n})' for k, n in (v.get('types_collected') or {}).items()),
        'DOI 건수': v.get('data_paper_count', 0),
        '판정 신뢰도': v.get('confidence', ''),
        '판정 근거': v.get('note', ''),
    })

df_add = pd.DataFrame(add_rows)
df_sum = pd.DataFrame(add_sum).sort_values(['판정 신뢰도', 'DOI 건수'],
                                           ascending=[True, False])

# ── 기존 + 추가 병합 ────────────────────────────────────────────────────────
for c in ('유형 분류', '판정 신뢰도'):
    if c not in base_rows.columns:
        base_rows[c] = '표준 유형'
base_rows['유형 분류'] = base_rows['유형 분류'].fillna('표준 유형')
base_rows['판정 신뢰도'] = base_rows['판정 신뢰도'].fillna('높음')

cols = ['저널명', '출판사', 'DOI', '출판연도', '연도 구분', '논문 유형',
        '제목', '수집 배치', '유형 분류', '판정 신뢰도']
allr = pd.concat([base_rows.reindex(columns=cols), df_add.reindex(columns=cols)],
                 ignore_index=True)
before = len(allr)
allr = allr.drop_duplicates(subset=['DOI'], keep='first')
dedup = before - len(allr)

# ── 검토 제외 유형 (근거 기록) ──────────────────────────────────────────────
excluded = [
    ['Announcement', 239, 'Discover Life·Space·Metals·Developmental Biology, Annals of Forest Science',
     '학회·저널 공지. 제목 실측: "GOLD2012—6th International Conference", '
     '"Announcement — a new era for Gold Bulletin", "Highlights from recent literature"'],
    ['Genome update', 24, 'Human Genomics',
     '유전자군 주석·해설. 제목 실측: "Analysis of the glutathione S-transferase (GST) gene family", '
     '"Cyclophilin nomenclature problems" → 데이터셋 기술이 아님'],
    ['Data Management Plan (변형 포함)', 17, 'Research Ideas and Outcomes',
     '데이터 관리 "계획서"이며 데이터셋 자체를 기술하는 논문이 아님'],
    ['Genome review', 2, 'Human Genomics',
     '리뷰 논문. 제목 실측: "Aldo-keto reductase (AKR) superfamily: Genomics and annotation"'],
    ['Sequence Corner', 68, 'Discover Developmental Biology',
     '★ 경계 판정 — 데이터 성격이나 표준 데이터논문 명칭 아님. 확장판에는 포함하되 '
     '"경계"로 표기했으니 채택 여부는 확인 필요'],
    ['Technical Release', 48, 'Gigabyte',
     '★ 경계 판정 — Data Release 와 병렬 운영. 소프트웨어·기술 산출물 성격이 섞임'],
]

# ── 전체 유형 분포 (재현·검증용) ────────────────────────────────────────────
FIELDS = ('labels_seen', 'types_seen', 'sections_seen', 'genres_seen',
          'pubtype_dist', 'issue_labels_of_D_pages', 'counts_by_type')
SRC = ['pensoft_dp_dois.json', 'publisher_dp_dois.json', 'wiley_dp_dois.json',
       'remaining_dp_dois.json', 'elsevier_fla_dois.json', 'bmc_dp_dois.json',
       'nar_d1_dp_dois.json', 'discover_dp_dois.json', 'epjds_dp_dois.json',
       'f1000_family_dp_dois.json', 'nondj_bmc_dp_dois.json',
       'nondj_others_dp_dois.json']
lab = Counter(); lab_j = {}
for fn in SRC:
    if not os.path.exists(D + fn):
        continue
    for j, v in json.load(open(D + fn, encoding='utf-8')).items():
        if not isinstance(v, dict):
            continue
        for f in FIELDS:
            dd = v.get(f)
            if isinstance(dd, dict):
                for k, n in dd.items():
                    if isinstance(n, int) and n > 0:
                        kk = ' '.join(str(k).split()).strip()
                        lab[kk] += n
                        lab_j.setdefault(kk, set()).add(j)
KW = re.compile(r'data|genome|genomic|sequence|crystal|biodivers|occurrence|specimen|'
                r'survey|poll|corpus|corpora|textual|observ|monitor|benchmark|image|'
                r'imaging|cohort|registry|checklist|distribution|resource|announce|'
                r'descriptor|metadata|record|species|flora|funga', re.I)
adopted_types = set(allr['논문 유형'].dropna().astype(str).str.strip().str.lower())
dist_rows = []
for k, n in lab.most_common():
    if not KW.search(k):
        continue
    dist_rows.append({'유형 라벨': k, '관측 건수': n,
                      '저널 수': len(lab_j.get(k, [])),
                      '저널 예시': ', '.join(sorted(lab_j.get(k, []))[:3]),
                      '채택 여부': ('채택' if k.strip().lower() in adopted_types else '미채택')})
df_dist = pd.DataFrame(dist_rows)

# ── 스타일 ──────────────────────────────────────────────────────────────────
def hf(): return Font(name='Arial', bold=True, size=10, color='FFFFFF')
def bf(sz=9): return Font(name='Arial', size=sz)
def fl(c): return PatternFill('solid', fgColor=c)
def bd():
    s = Side(style='thin', color='DDDDDD')
    return Border(left=s, right=s, top=s, bottom=s)
def la(): return Alignment(horizontal='left', vertical='center', wrap_text=True)
def ca(): return Alignment(horizontal='center', vertical='center', wrap_text=True)


def sheet(wb, title, cols, df, head='1A3A5C', center_idx=(), fill_rules=None):
    ws = wb.create_sheet(title)
    for ci, (h, w) in enumerate(cols, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.font = hf(); c.fill = fl(head); c.alignment = ca(); c.border = bd()
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.row_dimensions[1].height = 26
    if df is not None and not df.empty:
        for ri, row in enumerate(df.reindex(columns=[h for h, _ in cols])
                                 .itertuples(index=False), 2):
            for ci, v in enumerate(row, 1):
                c = ws.cell(row=ri, column=ci, value=v)
                c.font = bf(); c.border = bd()
                c.alignment = ca() if ci in center_idx else la()
                if fill_rules:
                    fill_rules(c, ci, v, cols)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}1'
    return ws


wb = Workbook(); wb.remove(wb.active)

# 1. 개요
ws0 = wb.create_sheet('개요')
n_hi = int(df_sum[df_sum['판정 신뢰도'] == '높음']['DOI 건수'].sum())
n_bd = int(df_sum[df_sum['판정 신뢰도'] == '경계']['DOI 건수'].sum())
info = [
    ['항목', '내용'],
    ['목적', '분야별 특화 데이터 논문 유형(Genome Note, Clinical Data Paper, '
             'Biodiversity Data Paper 등)의 누락 여부를 전 저널 기준으로 재탐색'],
    ['재탐색 방법', '수집 당시 각 저널의 전체 유형 라벨 분포를 함께 기록해 두었으므로, '
                 '이를 전수 재검토(180종 / 고유 라벨 625종)해 미채택 데이터 유형 후보를 추출'],
    ['', '후보는 실제 논문 제목을 표본 확인해 데이터 논문 여부를 판정'],
    ['기존 목록', f'{BASE_XLSX.split("/")[-1]} — {len(base_rows):,}건'],
    ['추가 확인', f'{len(df_add):,}건 (신뢰도 높음 {n_hi}건 / 경계 {n_bd}건)'],
    ['확장판 합계', f'{len(allr):,}건' + (f' (중복 {dedup}건 제거)' if dedup else '')],
    ['', ''],
    ['추가된 유형', 'Flora and Funga records / Red List assessments / Karyological records / '
                'Checklist (Italian Botanist, 생물다양성 데이터 기록)'],
    ['', 'Genome databases / Genome database (Human Genomics, 데이터베이스 논문)'],
    ['', 'Database Article (Botanical Studies)'],
    ['', 'ERGA Genome Report / Monitoring Schema (Research Ideas and Outcomes)'],
    ['', 'Sequence Corner (Discover Developmental Biology) — 경계'],
    ['', 'Technical Release (Gigabyte) — 경계'],
    ['', ''],
    ['검토 후 제외', 'Announcement(239) / Genome update(24) / Data Management Plan(17) / '
                 'Genome review(2) — 제목 실측 결과 데이터 논문 아님. 3번 시트에 근거 기록'],
    ['확인 필요', '"경계"로 표기한 Sequence Corner(68)·Technical Release(48)는 데이터 성격이 '
               '있으나 표준 데이터논문 명칭이 아님. 채택 여부 판단 필요'],
    ['', 'Italian Botanist의 생물다양성 기록 유형은 Check List 저널의 동일 성격 유형이 '
         '이미 채택돼 있어 일관성 차원에서 포함했음'],
]
for ri, r in enumerate(info, 1):
    for ci, v in enumerate(r, 1):
        c = ws0.cell(row=ri, column=ci, value=v)
        c.font = Font(name='Arial', bold=(ri == 1), size=11 if ri == 1 else 10)
        c.alignment = la(); c.border = bd()
ws0.column_dimensions['A'].width = 20
ws0.column_dimensions['B'].width = 108

# 2. 추가 유형 현황
def sum_fill(c, ci, v, cols):
    if cols[ci - 1][0] == '판정 신뢰도':
        c.fill = fl('C6EFCE' if v == '높음' else 'FFF2CC')
sheet(wb, '추가 유형 현황',
      [('저널명', 34), ('출판사', 26), ('유형 분류', 20), ('수집 유형', 40),
       ('DOI 건수', 10), ('판정 신뢰도', 11), ('판정 근거', 62)],
      df_sum, head='276221', center_idx=(5, 6), fill_rules=sum_fill)

# 3. 검토 제외 유형
df_ex = pd.DataFrame(excluded, columns=['유형 라벨', '관측 건수', '저널', '제외 근거'])
sheet(wb, '검토 제외 유형',
      [('유형 라벨', 30), ('관측 건수', 10), ('저널', 40), ('제외 근거', 80)],
      df_ex, head='7B2A2A', center_idx=(2,))

# 4. DOI 목록(확장)
def doi_fill(c, ci, v, cols):
    if cols[ci - 1][0] == '판정 신뢰도' and v == '경계':
        c.fill = fl('FFF2CC')
sheet(wb, 'DOI 목록(확장)',
      [('저널명', 36), ('출판사', 22), ('DOI', 32), ('출판연도', 9),
       ('연도 구분', 11), ('논문 유형', 26), ('제목', 62),
       ('수집 배치', 16), ('유형 분류', 18), ('판정 신뢰도', 10)],
      allr, head='1A3A5C', center_idx=(4, 5, 10), fill_rules=doi_fill)

# 5. 전체 유형 분포
def dist_fill(c, ci, v, cols):
    if cols[ci - 1][0] == '채택 여부':
        c.fill = fl('C6EFCE' if v == '채택' else 'F2F2F2')
sheet(wb, '전체 유형 분포',
      [('유형 라벨', 44), ('관측 건수', 11), ('저널 수', 9),
       ('저널 예시', 56), ('채택 여부', 11)],
      df_dist, head='444444', center_idx=(2, 3, 5), fill_rules=dist_fill)

wb.save(OUT)
allr.to_csv(OUT.replace('.xlsx', '.csv'), index=False, encoding='utf-8-sig')

print(f'저장: {OUT}')
print(f'기존 {len(base_rows):,} + 추가 {len(df_add):,} = 확장 {len(allr):,}건'
      + (f' (중복 {dedup} 제거)' if dedup else ''))
print(f'  신뢰도 높음 {n_hi}건 / 경계 {n_bd}건')
print(f'  전체 유형 분포 시트: {len(df_dist)}행')
