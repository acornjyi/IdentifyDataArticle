"""
'기존 비데이터저널' 데이터 논문 DOI 결과 → 별도 엑셀 생성.

대상: journals_summary_0730.xlsx 에서 Djournal=='No' OR DP>1=='No'
      (= 이전 수행에서 제외된 저널 92종)

입력:
 - nondj_bmc_dp_dois.json    : BMC 계열 50종 (웹 크롤링)
 - nondj_others_dp_dois.json : 비BMC 42종 (플랫폼별 핸들러 / 선행 검증 기록)

출력: 기존비데이터저널_DataPaper_DOI_YYYYMMDD.xlsx (+ .csv)
"""
import json, sys, re
from datetime import date
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
STAMP = date.today().strftime('%Y%m%d')
OUT = D + f'기존비데이터저널_DataPaper_DOI_{STAMP}.xlsx'
CSV = D + f'기존비데이터저널_DataPaper_DOI_{STAMP}.csv'


def load(fn):
    try:
        with open(D + fn, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        print(f'  (없음: {fn})')
        return {}


bmc = load('nondj_bmc_dp_dois.json')
oth = load('nondj_others_dp_dois.json')

# 원본 요약에서 출판사/유형 정보 보강
meta = {}
try:
    sm = pd.read_excel(D + 'journals_summary_0730.xlsx')
    for _, r in sm.iterrows():
        meta[str(r['journal']).strip()] = {
            'pub': str(r['publisher']) if pd.notna(r['publisher']) else '',
            'declared_type': str(r['data_article_type']) if pd.notna(r['data_article_type']) else '',
            'total_all': int(r['total_all']) if pd.notna(r['total_all']) else 0,
        }
except Exception as e:
    print('요약 로드 실패:', e)

rows, summary = [], []

# 동일 저널 별칭 (중복 계상 방지)
ALIASES = {
    'Codata data science journal': 'Data Science Journal',
    'Research Ideas and Outcomes (RIO)': 'Research Ideas and Outcomes',
}


def band_of(y):
    y = str(y or '').strip()[:4]
    if y.isdigit():
        yi = int(y)
        if 2000 <= yi <= 2026:
            return y, '2000-2026'
        if yi < 2000:
            return y, '2000년 이전'
        return y, '범위 외'
    return '', '연도 미상'


def add(journal, v, source, basis, note, publisher=None):
    dps = v.get('data_papers', [])
    pub = publisher or v.get('publisher') or meta.get(journal, {}).get('pub', '')
    n_in = n_pre = n_etc = 0
    for d in dps:
        y, b = band_of(d.get('year'))
        if b == '2000-2026':
            n_in += 1
        elif b == '2000년 이전':
            n_pre += 1
        else:
            n_etc += 1
        rows.append({
            '저널명': journal, '출판사': pub,
            'DOI': d.get('doi', ''), '출판연도': y, '연도 구분': b,
            '논문 유형': d.get('type', ''),
            '제목': (d.get('title', '') or '')[:300],
        })
    summary.append({
        '저널명': journal, '출판사': pub,
        '원본 표기 유형': meta.get(journal, {}).get('declared_type', ''),
        '전체 논문(원본)': meta.get(journal, {}).get('total_all', 0),
        'DOI 수집 건수': len(dps),
        '2000-2026': n_in, '2000년 이전': n_pre, '연도 미상·범위외': n_etc,
        '수집 경로': source, '판별 근거': basis, '비고': note,
        '별칭 여부': (f'※ "{ALIASES[journal]}"와 동일 저널 (합계 중복 제외)'
                    if journal in ALIASES else ''),
    })


# ── BMC 50종 ────────────────────────────────────────────────────────────────
for j, v in sorted(bmc.items()):
    if v.get('error'):
        add(j, {'data_papers': []}, 'BMC 웹사이트 크롤링', '',
            f'실패: {v["error"]}', 'BioMed Central (Springer Nature)')
        continue
    labels = {k: n for k, n in (v.get('labels_seen') or {}).items()
              if k.lower().replace(' ', '') in
              ('datanote', 'datanotes', 'database', 'databasearticle',
               'databasearticles', 'dataarticle', 'dataarticles',
               'datapaper', 'datapapers', 'datadescriptor')}
    note = (f'목록 {v.get("pages_crawled",0)}페이지 / 항목 {v.get("items_seen",0)}건 중 '
            f'| 채택 유형={labels or "없음"} | 실패 {v.get("pages_failed",0)}p')
    add(j, v, v.get('source', 'BMC 웹사이트 크롤링'), v.get('basis', ''),
        note[:300], 'BioMed Central (Springer Nature)')

# ── 비BMC 42종 ──────────────────────────────────────────────────────────────
for j, v in sorted(oth.items()):
    if v.get('error'):
        add(j, {'data_papers': []}, v.get('source', ''), v.get('basis', ''),
            f'실패: {v["error"]}')
        continue
    if v.get('needs_publisher_request'):
        note = '★ 출판사 데이터 요청 / 수동 확인 대상'
    elif v.get('no_data_article_type'):
        note = '데이터 논문 유형 미발행 (검증 완료)'
    else:
        note = f'조회 {v.get("fetched",0)}건'
        for k in ('types_seen', 'sections_seen', 'pubtype_dist',
                  'genres_seen', 'labels_seen'):
            if v.get(k):
                note += f' | {k}={v[k]}'
                break
    add(j, v, v.get('source', ''), v.get('basis', ''), note[:300])

df_rows = pd.DataFrame(rows)
df_sum = pd.DataFrame(summary)

before = len(df_rows)
if not df_rows.empty:
    df_rows = df_rows.drop_duplicates(subset=['DOI'], keep='first')
dedup = before - len(df_rows)

n_uniq = int(df_sum['저널명'].map(lambda n: n not in ALIASES).sum())
n_found = int((df_sum['DOI 수집 건수'] > 0).sum())
n_zero = int((df_sum['DOI 수집 건수'] == 0).sum())
n_req = int(df_sum['비고'].astype(str).str.contains('★').sum())
n_none = int(df_sum['비고'].astype(str).str.contains('미발행').sum())

df_sum = df_sum.sort_values(['DOI 수집 건수', '저널명'], ascending=[False, True])

# ── 엑셀 ────────────────────────────────────────────────────────────────────
def hdr(): return Font(name='Arial', bold=True, size=10, color='FFFFFF')
def body(sz=9): return Font(name='Arial', size=sz)
def fill(c): return PatternFill('solid', fgColor=c)
def bdr():
    s = Side(style='thin', color='DDDDDD')
    return Border(left=s, right=s, top=s, bottom=s)
def la(): return Alignment(horizontal='left', vertical='center', wrap_text=True)
def ca(): return Alignment(horizontal='center', vertical='center', wrap_text=True)

wb = Workbook()

# 시트1: 개요
ws0 = wb.active
ws0.title = '개요'
info = [
    ['항목', '값'],
    ['대상', "journals_summary_0730.xlsx 에서 Djournal='No' 이거나 DP>1='No' 인 저널"],
    ['', '(= 이전 수행에서 제외된 저널)'],
    ['대상 저널 수', f'{len(df_sum)}종 (고유 {n_uniq}종, 별칭 {len(df_sum)-n_uniq}종)'],
    ['데이터 논문 발견', f'{n_found}종'],
    ['0건', f'{n_zero}종 (유형 미발행 확정 {n_none}종 / 요청·수동 대상 {n_req}종 포함)'],
    ['수집 DOI', f'{len(df_rows):,}건 (중복 {dedup}건 제거)'],
    ['2000-2026', f'{int((df_rows["연도 구분"]=="2000-2026").sum()):,}건'],
    ['판별 기준', "'논문 유형 리스트_0805.xlsx' 의 데이터 논문 이명"],
    ['BMC 수집 방법', 'Springer Meta API는 일일 쿼터(~500요청) 제약 → 저널 웹사이트 크롤링'],
    ['봇 차단 우회', 'curl_cffi impersonate="chrome"(TLS 지문) + 세션 워밍업 + Referer '
                  '+ 랜덤 지연 + 백오프 + 실패 페이지 재시도'],
]
for ri, r in enumerate(info, 1):
    for ci, v in enumerate(r, 1):
        c = ws0.cell(row=ri, column=ci, value=v)
        c.font = Font(name='Arial', bold=(ri == 1), size=11)
        c.alignment = la(); c.border = bdr()
ws0.column_dimensions['A'].width = 22
ws0.column_dimensions['B'].width = 96

# 시트2: 수집 현황
ws = wb.create_sheet('수집 현황')
cols1 = [('저널명', 42), ('출판사', 20), ('원본 표기 유형', 22), ('전체 논문(원본)', 13),
         ('DOI 수집 건수', 13), ('2000-2026', 11), ('2000년 이전', 11),
         ('연도 미상·범위외', 13), ('수집 경로', 36), ('판별 근거', 44),
         ('비고', 44), ('별칭 여부', 32)]
for ci, (h, w) in enumerate(cols1, 1):
    c = ws.cell(row=1, column=ci, value=h)
    c.font = hdr(); c.fill = fill('7B2A2A'); c.alignment = ca(); c.border = bdr()
    ws.column_dimensions[get_column_letter(ci)].width = w
ws.row_dimensions[1].height = 28

order = [h for h, _ in cols1]
for ri, r in enumerate(df_sum[order].itertuples(index=False), 2):
    for ci, v in enumerate(r, 1):
        c = ws.cell(row=ri, column=ci, value=v)
        c.font = body(10); c.border = bdr()
        c.alignment = ca() if ci in (4, 5, 6, 7, 8) else la()
        if ci == 5:
            c.fill = fill('C6EFCE' if (v or 0) > 0 else 'F2F2F2')
ws.freeze_panes = 'A2'
ws.auto_filter.ref = f'A1:{get_column_letter(len(cols1))}1'

# 시트3: DOI 목록
ws2 = wb.create_sheet('DOI 목록')
cols2 = [('저널명', 40), ('출판사', 20), ('DOI', 34), ('출판연도', 10),
         ('연도 구분', 12), ('논문 유형', 26), ('제목', 76)]
for ci, (h, w) in enumerate(cols2, 1):
    c = ws2.cell(row=1, column=ci, value=h)
    c.font = hdr(); c.fill = fill('276221'); c.alignment = ca(); c.border = bdr()
    ws2.column_dimensions[get_column_letter(ci)].width = w
if not df_rows.empty:
    for ri, r in enumerate(df_rows[[h for h, _ in cols2]].itertuples(index=False), 2):
        for ci, v in enumerate(r, 1):
            c = ws2.cell(row=ri, column=ci, value=v)
            c.font = body(); c.border = bdr()
            c.alignment = ca() if ci in (4, 5) else la()
ws2.freeze_panes = 'A2'
ws2.auto_filter.ref = f'A1:{get_column_letter(len(cols2))}1'

wb.save(OUT)
df_rows.to_csv(CSV, index=False, encoding='utf-8-sig')

print(f'저장: {OUT}')
print(f'저널 {len(df_sum)}종 (고유 {n_uniq}) / DOI {len(df_rows):,}건 (중복 {dedup} 제거)')
print(f'  발견 {n_found}종 | 0건 {n_zero}종 (미발행확정 {n_none} / 요청·수동 {n_req})')
print(f'CSV: {CSV}')
print()
print('=== 데이터 논문 발견 저널 ===')
for r in df_sum[df_sum['DOI 수집 건수'] > 0].itertuples(index=False):
    print(f'  {r.저널명[:46]:<46} {getattr(r,"_4",""):>6}')
