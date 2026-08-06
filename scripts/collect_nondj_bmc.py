"""
'기존 비데이터저널' 대상 중 BMC 계열 50종의 데이터 논문 DOI 수집 (웹 크롤링).

대상: journals_summary_0730.xlsx 에서
      Djournal == 'No' OR DP>1 == 'No'  (= 이전 수행에서 제외된 저널)
      중 출판사가 BioMed Central 인 저널

수집 방법·우회 기법은 collect_bmc_dois.py 와 동일 (해당 모듈 재사용).
  - Springer Meta API는 무료 일일 쿼터(~500 요청) 제약으로 대규모 순회 불가
  - curl_cffi impersonate="chrome" (TLS 지문 위장) + 세션 워밍업 + Referer
  - 요청 간 랜덤 지연, 차단 시 백오프, 실패 페이지 말미 재시도
  - 저널 단위 증분 저장(재개 가능)
"""
import json, sys
import pandas as pd
from urllib.parse import urlparse

sys.path.insert(0, 'D:/DataPaperStats_260803')
from collect_bmc_dois import collect_journal, is_data_type   # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
OUT = D + 'nondj_bmc_dp_dois.json'
SUMMARY_XLSX = D + 'journals_summary_0730.xlsx'
MERGED_XLSX = 'D:/DataPubStats/2026/DJ_merged_result.xlsx'


def targets():
    df = pd.read_excel(SUMMARY_XLSX)
    t = df[(df['Djournal'] == 'No') | (df['DP>1'] == 'No')]
    bmc = t[t['publisher'].astype(str).str.contains('BioMed Central', na=False)]

    urls = {}
    try:
        md = pd.read_excel(MERGED_XLSX, sheet_name='✅ Data Journal 목록')
        md = md[md.iloc[:, 0].notna()]
        for _, r in md.iterrows():
            u = str(r.iloc[3])
            if 'http' in u:
                pu = urlparse(u)
                urls[str(r.iloc[0]).strip()] = f'{pu.scheme}://{pu.netloc}/'
    except Exception as e:
        print('URL 소스 로드 실패:', e)

    out, missing = [], []
    for _, r in bmc.iterrows():
        nm = str(r['journal']).strip()
        u = urls.get(nm)
        if not u:
            missing.append(nm); continue
        out.append((nm, u, int(r['total_all'])))
    if missing:
        print(f'URL 미확인 {len(missing)}종: {missing}')
    return out, missing


def main():
    results = {}
    try:
        with open(OUT, encoding='utf-8') as f:
            results = json.load(f)
        print(f'기존 결과 {len(results)}개 로드, 재개합니다.')
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    tg, missing = targets()
    for nm in missing:
        results.setdefault(nm, {
            'journal': nm, 'error': '저널 URL 미확인 (수동 확인 필요)',
            'data_papers': [], 'data_paper_count': 0, 'fetched': 0})

    tg.sort(key=lambda x: x[2])          # 작은 저널 우선
    todo = [(n, u) for n, u, _ in tg if n not in results or results[n].get('error')]
    print(f'BMC 대상 {len(tg)}종, 남은 작업 {len(todo)}종\n')

    for i, (name, base) in enumerate(todo, 1):
        try:
            res = collect_journal(name, base)
        except Exception as e:
            res = {'journal': name, 'url': base, 'error': str(e),
                   'data_papers': [], 'data_paper_count': 0, 'fetched': 0}
        results[name] = res
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        print(f'>>> [{i}/{len(todo)}] {name}: DP {res.get("data_paper_count",0)} '
              f'/ 항목 {res.get("items_seen",0)} (실패 {res.get("pages_failed",0)}p)',
              flush=True)
        dl = {k: v for k, v in (res.get('labels_seen') or {}).items() if is_data_type(k)}
        if dl:
            print(f'    데이터 유형 라벨: {dl}', flush=True)

    tot = sum(v.get('data_paper_count', 0) for v in results.values())
    print(f'\n저장: {OUT}')
    print(f'저널 {len(results)}종 / 데이터 논문 DOI {tot:,}건')


if __name__ == '__main__':
    main()
