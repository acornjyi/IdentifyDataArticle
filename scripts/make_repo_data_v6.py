"""
저장소용 CSV 생성 — 통합 목록 v6 기준.

기존 make_repo_data.py 는 배치별 엑셀(DataPaper_DOI_목록_*.xlsx 등)을 읽어
단계별 스냅샷을 만들었다. 이 스크립트는 v3~v6 통합을 거친 최종 목록 하나를
단일 출처로 삼아 저장소 CSV를 다시 만든다.

입력:
  Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx  ('AllDOIs' 시트)
  oa_status_cache.json  (lookup_oa_status.py 결과: OpenAlex → Unpaywall 폴백)

출력 (data/):
  dois_v6.csv                 전체 DOI 목록 + OA 상태
  journal_summary_v6.csv      저널별 집계
  by_publisher.csv            출판사별 집계
  by_publisher_type.csv       출판사 유형별 집계
  by_year.csv                 연도별 집계
  by_article_type.csv         논문 유형 라벨별 집계
  oa_summary.csv              OA 상태 집계

실행: python scripts/make_repo_data_v6.py  (프로젝트 루트에서)
"""
import os
import sys
import glob
import json
import re
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace(os.sep, '/') + '/'
OUTD = D + 'data/'
os.makedirs(OUTD, exist_ok=True)
ENC = 'utf-8-sig'


def latest_integrated():
    """가장 높은 _v<N> 통합 엑셀을 고른다 (_v4_summary.xlsx 등 파생 파일 제외)."""
    cand = []
    for f in glob.glob(D + 'Expnd_DataPaper_DOI_StandardType_*_v*.xlsx'):
        m = re.search(r'_v(\d+)\.xlsx$', f)
        if m:
            cand.append((int(m.group(1)), f))
    if not cand:
        raise FileNotFoundError('통합 엑셀을 찾지 못했습니다: ' + D)
    return max(cand)[1].replace(os.sep, '/')


SRC = latest_integrated()
print('입력:', SRC.split('/')[-1])

xl = pd.ExcelFile(SRC)
sheet = 'AllDOIs' if 'AllDOIs' in xl.sheet_names else '최종통합'
d = pd.read_excel(xl, sheet_name=sheet)
print(f'  시트 {sheet} — {len(d):,}행')

# 작업용 내부 컬럼(Unnamed, Appear in merged 등)은 저장소 CSV에서 제외한다
KEEP = ['저널명', '출판사', '출판사-통제', '출판사유형', 'DOI', '출판연도',
        '연도 구분', '논문 유형', '제목', '수집 배치', '유형 분류', '판정 신뢰도']
d = d[[c for c in KEEP if c in d.columns]].copy()

# ── OA 상태 결합 ────────────────────────────────────────────────────────────
oa_path = D + 'oa_status_cache.json'
if os.path.exists(oa_path):
    with open(oa_path, encoding='utf-8') as f:
        raw = json.load(f)
    oa = {k.lower(): v for k, v in raw.items()}
    key = d['DOI'].astype(str).str.lower()
    d['OA 여부'] = key.map(lambda x: (oa.get(x) or {}).get('is_oa'))
    d['OA 유형'] = key.map(lambda x: (oa.get(x) or {}).get('oa_status'))
    d['OA 출처'] = key.map(lambda x: (oa.get(x) or {}).get('source'))
    n = int(d['OA 여부'].notna().sum())
    print(f'  OA 판정 {n:,}/{len(d):,} ({n / len(d):.2%})')
else:
    print('  oa_status_cache.json 없음 — OA 컬럼 생략')

d.to_csv(OUTD + 'dois_v6.csv', index=False, encoding=ENC)

# ── 집계 ────────────────────────────────────────────────────────────────────
year = pd.to_numeric(d['출판연도'], errors='coerce')


def save(df, name):
    df.to_csv(OUTD + name, index=False, encoding=ENC)
    print(f'  {name}: {len(df)}행')


jr = (d.groupby('저널명')
       .agg(출판사=('출판사-통제', 'first'),
            출판사유형=('출판사유형', 'first'),
            DOI건수=('DOI', 'nunique'),
            유형라벨수=('논문 유형', 'nunique'),
            첫해=('출판연도', 'min'),
            마지막해=('출판연도', 'max'))
       .reset_index().sort_values('DOI건수', ascending=False))
save(jr, 'journal_summary_v6.csv')

pub = (d.groupby('출판사-통제')
        .agg(출판사유형=('출판사유형', 'first'),
             저널수=('저널명', 'nunique'),
             DOI건수=('DOI', 'nunique'))
        .reset_index().sort_values('DOI건수', ascending=False))
pub['점유율'] = (pub['DOI건수'] / len(d) * 100).round(2)
save(pub, 'by_publisher.csv')

pt = (d.groupby('출판사유형')
       .agg(출판사수=('출판사-통제', 'nunique'),
            저널수=('저널명', 'nunique'),
            DOI건수=('DOI', 'nunique'))
       .reset_index().sort_values('DOI건수', ascending=False))
pt['점유율'] = (pt['DOI건수'] / len(d) * 100).round(2)
save(pt, 'by_publisher_type.csv')

yr = (d.assign(연도=year).dropna(subset=['연도'])
       .assign(연도=lambda x: x['연도'].astype(int))
       .groupby('연도').agg(DOI건수=('DOI', 'nunique'),
                            저널수=('저널명', 'nunique')).reset_index())
yr = yr[(yr['연도'] >= 1960) & (yr['연도'] <= 2026)].sort_values('연도')
save(yr, 'by_year.csv')

typ = (d.groupby('논문 유형')
        .agg(유형분류=('유형 분류', 'first'),
             판정신뢰도=('판정 신뢰도', 'first'),
             저널수=('저널명', 'nunique'),
             DOI건수=('DOI', 'nunique'))
        .reset_index().sort_values('DOI건수', ascending=False))
save(typ, 'by_article_type.csv')

if 'OA 유형' in d.columns:
    oas = (d.groupby(d['OA 유형'].fillna('미확인'))
            .agg(DOI건수=('DOI', 'nunique')).reset_index()
            .rename(columns={'OA 유형': 'OA 유형'})
            .sort_values('DOI건수', ascending=False))
    oas['점유율'] = (oas['DOI건수'] / len(d) * 100).round(2)
    save(oas, 'oa_summary.csv')

print(f'\n전체 고유 DOI {d["DOI"].nunique():,} / 저널 {d["저널명"].nunique()} '
      f'/ 출판사 {d["출판사-통제"].nunique()}')
print('저장 위치:', OUTD)
