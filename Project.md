프로젝트 시작일: 26.08.03
프로젝트 디렉토리 : D:\DataPaperStats_260803


1. Updated Data Journal List
 - 업데이트된 Global data journal list 를 기준으로 작업 수행 : journals_summary_0730.xlsx


2. 각 데이터 저널별 데이터 논문의 DOI 추출 
 - 각 저널에서 다르게 사용되는 데이터 논문의 유형 명칭을 기준으로 수행: 논문 유형 리스트_0805.xlsx
 - API key가 제공되는 출판사 저널은 해당 API key 통해 수집
   * Elsevier ScienceDirect API key, Wiley API key, SpringerNature OA API, Meta API key 확보
 - API key가 제공되더라도 일일 제공 한도가 너무 적은 출판사(Springer Nature, BMC)는 웹 크롤링으로 수집
 - 최근 출판사별 웹 페이지 크롤링 차단  ==> 봇 차단 우회하여 크롤링 
   * 크롤링은 많은 시간이 소요되므로 출판사별 병렬 수집 수행

3. 과거 수행한 내용(BMC 저널 제외 데이터 저널의 데이터 논문 DOI 수집)
"journals_summary_0730.xlsx" 파일을 검토하여 'Djournal' 값이 'No'가 아니고, 'DP>1' 값은 'Yes' 이고, 'Hold' 값은 'No'인 저널을 대상으로 Data paper를 탐색하여 저널별로 Data paper의 DOI를 수집하라. Data paper 와 같은 논문 유형은 "논문 유형 리스트_0730.xlsx" 를 참고하라.
"Atomic Data and Nuclear Data Tables"와 "Nuclear Data Sheets" 저널은 논문 유형이 'full-length article' 또는 'research article' 유형인 논문만 data paper로 간주하고 data paper DOI를 재수집해줘. Elsevier 저널 웹 페이지 Issue별 ToC에 논문 유형이 논문 제목 위에 기술되어 있으니 참고해.


4. 현재 수행할 내용(BMC 데이터 저널 대상 데이터 논문 DOI 수집)
"journals_summary_0730.xlsx" 파일을 검토하여 'Djournal' 값이 'No'가 아니고, 'DP>1' 값은 'Yes' 이며, BMC 저널을 대상으로 Data paper를 탐색하여 저널별로 Data paper의 DOI를 수집하라. Data paper 와 같은 논문 유형은 "논문 유형 리스트_0805.xlsx" 를 참고하라.
BMC 저널의 데이터 논문 DOI 수집은 대규모 API 기반 수집이 불가하므로 web crawling 으로 수집해.  "D:\DataPubStats" 파일 등을 검토해서 웹 크롤링봇 차단에 대한 우회 방법 등 참고하라.

"journals_summary_0730.xlsx" 파일을 검토하여 이전 수행에서 제외된 저널을 대상으로 데이터 논문 DOI를 수집하라. 즉,  'Djournal' 값이 'No'이거나  'DP>1' 값은 'No'인 저널을 대상으로 Data paper를 탐색하여 저널별로 Data paper의 DOI를 수집하라. Data paper 와 같은 논문 유형은 "논문 유형 리스트_0805.xlsx" 를 참고하라.  BMC 저널의 데이터 논문 DOI 수집은 대규모 API 기반 수집이 불가하므로 web crawling 으로 수집해.  "D:\DataPubStats" 파일 등을 검토해서 웹 크롤링봇 차단에 대한 우회 방법 등 참고하라.
결과값은 '기존 비데이터저널' 엑셀 파일을 별도로 생성하여 수집하라.

5. 데이터 저널 여부의 교차 검증 
- 이 엑셀 파일 내 리스트된 저널을 대상으로 해당 저널의 submission guideline 또는 author guideline 또는 for author 등의 웹 페이지를 탐색하여 투고 논문 유형에 데이터 논문이 존재하는지 파악해 줘. 
- 저자 가이드라인 또는 투고 가이드라인에 데이터 논문 유형이 존재하는 저널과 실제 데이터 논문이 출판된 저널을 교차 검증하라.


6. 데이터 저널별 APC를 수집해 줘.  논문 유형별 APC가 다를 때에는 논문 유형별 APC를 표기하라.
그리고 해당 저널의 Article processing charge (APC)를 파악해 줘. 그 결과는 'Journals_Summary_0730_APC.xlsx'로 생성하라


[추가 발견한 데이터 저널의 DOI 수집]
7. Springer Nature 출판사에서 출판하는 Discover series 저널 정보를 'ISKO 2019 all data journals.xlsx'를 참조하여 'Discvr' sheet를 생성하여 정리하고, 해당 저널의 'Articles' 웹 페이지를 검색하여 data paper(data note)를 탐색하여 저널별로 data paper의 DOI를 수집하라. 
EPJ DS 1종 추가

8. 각 선행연구의 리스트별 각 저널 포함 여부 표시 엑셀 만들기