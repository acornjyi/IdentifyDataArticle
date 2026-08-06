"""
저장소용 집계 CSV 생성 (원본 엑셀 대신 저장소에 담을 요약 데이터).

출력:
 data/journal_summary_datajournals.csv   : 데이터저널 55종 저널별 수집 현황
 data/journal_summary_nondatajournals.csv: 기존 비데이터저널 92종 저널별 수집 현황
 data/dois_datajournals.csv              : 데이터저널 DOI 목록
 data/dois_nondatajournals.csv           : 비데이터저널 DOI 목록
 data/by_publisher.csv                   : 출판사별 집계
 data/by_year.csv                        : 연도별 집계
"""
import os, sys
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')
D = 'D:/DataPaperStats_260803/'
OUTD = D + 'data/'
os.makedirs(OUTD, exist_ok=True)

STAMP = '20260805'
A_X = D + f'DataPaper_DOI_목록_{STAMP}.xlsx'
B_X = D + f'기존비데이터저널_DataPaper_DOI_{STAMP}.xlsx'


def dump(xlsx, sum_name, doi_name, label):
    s = pd.read_excel(xlsx, sheet_name='수집 현황')
    s = s[s['저널명'].notna()]
    # 합계 안내 행 제거
    s = s[~s['저널명'].astype(str).str.startswith(('총 ', '고유 '))]
    r = pd.read_excel(xlsx, sheet_name='DOI 목록')
    s.to_csv(OUTD + sum_name, index=False, encoding='utf-8-sig')
    r.to_csv(OUTD + doi_name, index=False, encoding='utf-8-sig')
    print(f'{label}: 저널 {len(s)}행 / DOI {len(r):,}건')
    return s, r


sa, ra = dump(A_X, 'journal_summary_datajournals.csv',
              'dois_datajournals.csv', '데이터저널')
sb, rb = dump(B_X, 'journal_summary_nondatajournals.csv',
              'dois_nondatajournals.csv', '기존 비데이터저널')

# 통합 집계
ra2 = ra.assign(구분='데이터저널')
rb2 = rb.assign(구분='기존 비데이터저널')
allr = pd.concat([ra2, rb2], ignore_index=True)

pub = (allr.groupby(['구분', '출판사'])
           .agg(DOI건수=('DOI', 'nunique'), 저널수=('저널명', 'nunique'))
           .reset_index().sort_values('DOI건수', ascending=False))
pub.to_csv(OUTD + 'by_publisher.csv', index=False, encoding='utf-8-sig')

y = pd.to_numeric(allr['출판연도'], errors='coerce')
yr = (allr.assign(연도=y).dropna(subset=['연도'])
          .assign(연도=lambda d: d['연도'].astype(int))
          .groupby(['구분', '연도']).agg(DOI건수=('DOI', 'nunique')).reset_index())
yr = yr[(yr['연도'] >= 2000) & (yr['연도'] <= 2026)].sort_values(['구분', '연도'])
yr.to_csv(OUTD + 'by_year.csv', index=False, encoding='utf-8-sig')

typ = (allr.groupby('논문 유형').agg(DOI건수=('DOI', 'nunique'))
          .reset_index().sort_values('DOI건수', ascending=False))
typ.to_csv(OUTD + 'by_article_type.csv', index=False, encoding='utf-8-sig')

print(f'\n출판사 {len(pub)}행 / 연도 {len(yr)}행 / 유형 {len(typ)}행')
print(f'전체 고유 DOI: {allr["DOI"].nunique():,}')
print(f'저장 위치: {OUTD}')
