"""
데이터 논문 DOI 수집 수행 결과 보고서 (MS Word) 생성.

출력: 데이터논문_DOI수집_결과보고서_YYYYMMDD.docx
"""
import sys
from datetime import date
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
STAMP = date.today().strftime('%Y%m%d')
OUT = D + f'데이터논문_DOI수집_결과보고서_{STAMP}.docx'

FONT = 'Malgun Gothic'
NAVY = RGBColor(0x1A, 0x3A, 0x5C)
GREEN = RGBColor(0x27, 0x62, 0x21)
MAROON = RGBColor(0x7B, 0x2A, 0x2A)
GREY = RGBColor(0x55, 0x55, 0x55)

doc = Document()

# ── 기본 스타일 / 페이지 ────────────────────────────────────────────────────
st = doc.styles['Normal']
st.font.name = FONT
st.font.size = Pt(10)
st._element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.35

sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)     # A4
for m in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
    setattr(sec, m, Cm(2.0))


def _set_font(run, size=10, bold=False, color=None, italic=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rpr.rFonts.set(qn('w:eastAsia'), FONT)


def para(text='', size=10, bold=False, color=None, italic=False,
         align=None, space_before=0, space_after=6, indent=None):
    pg = doc.add_paragraph()
    if align is not None:
        pg.alignment = align
    pg.paragraph_format.space_before = Pt(space_before)
    pg.paragraph_format.space_after = Pt(space_after)
    if indent:
        pg.paragraph_format.left_indent = Cm(indent)
    if text:
        _set_font(pg.add_run(text), size, bold, color, italic)
    return pg


def rich(parts, size=10, space_after=6, indent=None):
    """[(텍스트, bold), ...] 형태의 혼합 서식 단락."""
    pg = doc.add_paragraph()
    pg.paragraph_format.space_after = Pt(space_after)
    if indent:
        pg.paragraph_format.left_indent = Cm(indent)
    for txt, bold in parts:
        _set_font(pg.add_run(txt), size, bold)
    return pg


def heading(text, level=1):
    conf = {1: (16, NAVY, 14, 7), 2: (12.5, NAVY, 11, 5), 3: (11, RGBColor(0x33, 0x33, 0x33), 8, 4)}
    size, color, sb, sa = conf[level]
    pg = doc.add_paragraph()
    pg.paragraph_format.space_before = Pt(sb)
    pg.paragraph_format.space_after = Pt(sa)
    pg.paragraph_format.keep_with_next = True
    _set_font(pg.add_run(text), size, True, color)
    # 목차 인식용 outline level
    ppr = pg._element.get_or_add_pPr()
    ol = OxmlElement('w:outlineLvl')
    ol.set(qn('w:val'), str(level - 1))
    ppr.append(ol)
    if level == 1:   # 아래 밑줄
        pbdr = OxmlElement('w:pBdr')
        bt = OxmlElement('w:bottom')
        bt.set(qn('w:val'), 'single'); bt.set(qn('w:sz'), '8')
        bt.set(qn('w:space'), '4'); bt.set(qn('w:color'), '1A3A5C')
        pbdr.append(bt); ppr.append(pbdr)
    return pg


def bullet(text, size=10, level=0):
    pg = doc.add_paragraph(style='List Bullet' if level == 0 else 'List Bullet 2')
    pg.paragraph_format.space_after = Pt(4)
    pg.paragraph_format.line_spacing = 1.3
    _set_font(pg.add_run(text), size)
    return pg


def shade(cell, hexcolor):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto')
    sh.set(qn('w:fill'), hexcolor)
    tcpr.append(sh)


def table(headers, rows, widths, head_fill='1A3A5C', size=8.5,
          numeric_cols=(), bold_rows=()):
    tb = doc.add_table(rows=1, cols=len(headers))
    tb.style = 'Table Grid'
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False

    usable = 17.0   # A4 - 좌우여백 4cm
    total = sum(widths)
    cms = [usable * w / total for w in widths]

    hdr = tb.rows[0]
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(cms[i])
        shade(c, head_fill)
        pg = c.paragraphs[0]
        pg.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pg.paragraph_format.space_after = Pt(2)
        pg.paragraph_format.space_before = Pt(2)
        _set_font(pg.add_run(str(h)), size, True, RGBColor(0xFF, 0xFF, 0xFF))

    for ri, row in enumerate(rows):
        cells = tb.add_row().cells
        for ci, val in enumerate(row):
            c = cells[ci]
            c.width = Cm(cms[ci])
            if ri % 2:
                shade(c, 'F4F4F4')
            pg = c.paragraphs[0]
            pg.paragraph_format.space_after = Pt(2)
            pg.paragraph_format.space_before = Pt(2)
            pg.paragraph_format.line_spacing = 1.2
            if ci in numeric_cols:
                pg.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            _set_font(pg.add_run(str(val)), size, ri in bold_rows)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return tb


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ══════════════════════════════════════════════════════════════════════════
# 표지
# ══════════════════════════════════════════════════════════════════════════
for _ in range(6):
    para(space_after=0)
para('데이터 저널의 데이터 논문 DOI 수집', size=24, bold=True, color=NAVY,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)
para('수행 결과 보고서', size=15, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=36)
para('전 세계 데이터 저널 173종 · 데이터 논문 DOI 46,367건', size=11,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
para('수집 기간: 2026-08-03 ~ 2026-08-06', size=10, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=90)
para('한국과학기술정보연구원(KISTI)', size=11, bold=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para(f'작성일: {date.today().isoformat()}', size=10, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER)
page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('1. 개요', 1)

heading('1.1 목적', 2)
para('선행 연구(DataPubStats)가 데이터 저널별·연도별 데이터 논문 "건수"를 집계한 데 이어, '
     '이 작업은 개별 논문의 "DOI 식별자"를 확보하는 것을 목적으로 한다. DOI를 확보하면 '
     '인용·재사용 분석, 데이터 저장소 연계 분석 등 후속 연구가 가능해진다.')

heading('1.2 핵심 결과', 2)
table(['구분', '대상 조건', '저널', '고유 DOI'],
      [['데이터저널', 'Djournal ≠ No 이고 DP>1 = Yes', '81행 (고유 77종)', '41,148'],
       ['기존 비데이터저널', 'Djournal = No 또는 DP>1 = No', '92행 (고유 90종)', '5,226'],
       ['합계', '전체 173종', '173행', '46,367']],
      [16, 34, 24, 16], numeric_cols=(3,), bold_rows=(2,))
rich([('연도 분포: ', True),
      ('2000–2026년 40,297건, 2000년 이전 847건. 2015년 이후 급증해 2025년 5,442건으로 '
       '최고치를 기록했다.', False)])

heading('1.3 대상 선정 기준', 2)
para('입력 파일 journals_summary_0730.xlsx(선행 연구의 저널 173종 집계)를 기준으로 세 차례에 '
     '걸쳐 수집했다. 판별 유형은 논문 유형 리스트_0805.xlsx의 "Data Article 이명" 38종을 적용했다.')
table(['배치', '조건', '저널 수', '수집 DOI'],
      [['A. 데이터저널', 'Djournal≠No, DP>1=Yes, Hold=No', '55', '약 39,000'],
       ['B. 데이터저널(BMC)', 'Djournal≠No, DP>1=Yes, 출판사=BMC', '26', '1,089'],
       ['C. 기존 비데이터저널', 'Djournal=No 또는 DP>1=No', '92', '5,226']],
      [20, 42, 14, 14], numeric_cols=(2, 3))

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('2. 수집 방법론', 1)

heading('2.1 문제 정의', 2)
para('표준 서지 데이터베이스는 데이터 논문을 별도 article type으로 세분화하지 않는다. '
     '이것이 이 작업의 근본적인 난점이었다.')
bullet('Crossref: 모든 논문이 type=journal-article이며 subtype은 대부분 null')
bullet('Scopus: subtypeDescription이 "Article"까지만 제공 (데이터 논문 하위유형 없음)')
bullet('OpenAlex: type_crossref 그룹핑이 빈 값 반환')
para('따라서 출판사·플랫폼이 자체적으로 노출하는 유형 라벨을 근거로 삼아야 했다. 아래는 '
     '플랫폼별로 어떤 필드를 판별 근거로 사용했는지 정리한 것이다.', space_before=4)

heading('2.2 플랫폼별 수집 경로', 2)
para('정확도 순으로 배치했다. 상단이 실제 유형 라벨을 직접 제공하는 경로다.',
     size=9, color=GREY, italic=True)
table(['플랫폼', '경로', '판별 근거', '수집 결과'],
      [['Pensoft', 'OAI-PMH (oai_dc)', 'dc:type 필드', '17종 4,376건'],
       ['Springer Nature', 'Meta API v2', 'genre 필드', '3종 7,498건'],
       ['Elsevier', 'Article Retrieval API', 'coredata.pubType', '5종 15,659건'],
       ['F1000 계열', 'extapi 유형 필터', 'type:DATA_NOTE', '5종 2,257건'],
       ['Ubiquity Press', 'OJS API', 'section 라벨', '6종 1,058건'],
       ['Wiley', '이슈 TOC 크롤링', '.toc__heading 섹션 라벨', '4종 434건'],
       ['BMC', '논문목록 크롤링', 'span.c-meta__type 라벨', '76종 1,523건'],
       ['OUP·IUCr 등', 'Crossref 전수', '순수 데이터지 = 전 게재물', '11종 12,000여건'],
       ['일부 혼합지', 'Crossref 제목 접두어', '반복 3회 이상 유형 라벨', '2종 214건']],
      [18, 24, 32, 20], size=8)

heading('2.2.1 가장 정확한 경로 — 유형 필드 직접 제공', 3)
rich([('Pensoft OAI-PMH', True),
      ('는 레코드마다 <dc:type>Data Paper</dc:type> 형태로 실제 유형을 제공하고 '
       '<dc:identifier>info:doi:...</dc:identifier>로 DOI를 준다. resumptionToken으로 '
       '전수 순회가 가능해 가장 신뢰도가 높다.', False)])
rich([('Springer Meta API', True),
      ('는 records[].genre에 ["OriginalPaper", "Data Descriptor"]처럼 실제 유형이 온다. '
       'Scientific Data 7,219건이 이 경로로 확보됐다.', False)])
rich([('Elsevier Article Retrieval API', True),
      ('는 coredata.pubType 코드로 유형을 준다(dat=Data article, fla=Full-length article, '
       'rev=Review, mis=Miscellaneous 등).', False)])

heading('2.2.2 크롤링이 필요했던 경로', 3)
rich([('Wiley', True),
      ('는 TDM API가 PDF 전문만 반환해 유형 식별이 불가하고 Crossref에도 유형 정보가 없다. '
       '따라서 연도별 이슈 TOC의 .toc__heading 섹션 라벨로 판별했다. 오탐 방지를 위해 25자 이하 '
       '짧은 라벨만 인정했다(긴 헤딩은 주제 섹션).', False)])
rich([('BMC', True),
      ('는 Springer Meta API의 일일 쿼터(약 500요청) 제약으로 30만 건 규모 순회가 불가능했다. '
       '대신 BMC 저널 사이트의 논문 목록이 카드마다 유형 라벨과 DOI를 함께 노출하는 점을 활용했다.', False)])

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('3. 봇 차단 대응', 1)
para('정적 requests로 403을 반환하는 플랫폼(Wiley·ScienceDirect·MDPI·OUP·APS·SAGE)에 대해 '
     '선행 연구 DataPubStats의 방법론 문서 5절 방식을 준용했다.')

heading('3.1 적용한 기법', 2)
table(['기법', '내용', '효과'],
      [['브라우저 임퍼소네이션', 'curl_cffi의 Session(impersonate="chrome")으로 TLS 지문을 '
        'Chrome과 일치시킴', 'Wiley·ScienceDirect는 이것만으로 200 응답 확보'],
       ['세션 워밍업', '홈페이지 방문으로 쿠키 획득 후 지연', '첫 요청 차단 방지'],
       ['Referer 연결', '목록 → 이슈 → 논문 순으로 실제 탐색 경로처럼 Referer 설정',
        '자연스러운 접근 패턴 유지'],
       ['부하 억제', '요청 간 0.25~0.7초 랜덤 지연, 저널 동시 처리 2~3개 제한', '서버 부담 최소화'],
       ['백오프 + 재시도 라운드', '인라인 재시도는 짧게(2회·3초), 실패 목록은 말미에 새 세션으로 재시도',
        '긴 백오프를 인라인에 두면 전체가 수십 배 느려짐'],
       ['순차 처리', 'curl_cffi Session은 스레드 안전하지 않음 — 저널 내부는 순차, 병렬은 저널 단위만',
        '스레드 공유 시 이슈 파싱 성공률 23%로 급락']],
      [20, 46, 34], head_fill='7B2A2A', size=8)

heading('3.2 성과', 2)
para('BMC 76종(데이터저널 26종 + 비데이터저널 50종)에 대해 약 30만 건 항목을 순회하며 '
     '실패 0페이지로 완주했다. BMC Public Health 34,861건, BMC Cancer 20,767건 등 '
     '최대 규모 저널이 포함된 결과다.')

heading('3.3 우회하지 않은 사례', 2)
rich([('MDPI', True),
      ('는 Akamai 봇 검증 인터스티셜(JavaScript 챌린지)을 반환한다. 이런 능동적 챌린지는 '
       '우회하지 않고 "출판사 데이터 요청 대상"으로 분류했다. 선행 연구 ProjectDescription.txt의 '
       '"대형 출판사는 데이터 요청" 방침과 이용약관 준수를 따른 판단이다.', False)])
rich([('ScienceDirect', True),
      (' 이슈 TOC 크롤링도 946개 이슈 시도 시 실패율 76%로 차단이 심해, 동일 정보를 제공하는 '
       'Article Retrieval API 경로로 전환했다. 크롤링으로 구조 파악(documentSubtype 필드)까지는 '
       '성공했으나 대량 수집은 API가 적절했다.', False)])

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('4. 수집 결과', 1)

heading('4.1 데이터저널 상위 저널', 2)
table(['저널명', '출판사', 'DOI'],
      [['Data in Brief', 'Elsevier', '12,120'],
       ['Scientific Data', 'Springer Nature', '7,219'],
       ['Check List', 'Pensoft Publishers', '3,553'],
       ['Earth System Science Data', 'Copernicus', '2,327'],
       ['IUCrData', 'International Union of Crystallography', '2,077'],
       ['Wellcome Open Research', 'F1000Research', '1,973'],
       ['microPublication Biology', 'Caltech Library', '1,845'],
       ['Database (Journal of Biological Databases)', 'Oxford University Press', '1,805'],
       ['Nuclear Data Sheets', 'Elsevier', '1,295'],
       ['Chemical Data Collections', 'Elsevier', '1,221'],
       ['Atomic Data and Nuclear Data Tables', 'Elsevier', '797']],
      [42, 40, 18], head_fill='276221', numeric_cols=(2,), size=8.5)

heading('4.2 기존 비데이터저널 상위 저널', 2)
para('이전 수행에서 0건으로 제외됐던 92종을 재조사해 35종에서 5,226건을 새로 발견했다.')
table(['저널명', '출판사', 'DOI'],
      [['Acta Crystallographica E', 'International Union of Crystallography', '4,712'],
       ['BMC Genomics', 'BioMed Central', '236'],
       ['Ecology', 'Wiley', '67'],
       ['Annals of Forest Science', 'BioMed Central', '52'],
       ['Journal of Biomedical Semantics', 'BioMed Central', '27'],
       ['BMC Cancer', 'BioMed Central', '17'],
       ['Genome Medicine / Plant Methods', 'BioMed Central', '각 13']],
      [42, 40, 18], head_fill='7B2A2A', numeric_cols=(2,), size=8.5)

heading('4.3 출판사별 집계', 2)
table(['출판사', '저널 수', 'DOI'],
      [['Elsevier', '5', '15,659'],
       ['Springer Nature', '3', '7,498'],
       ['International Union of Crystallography', '2', '6,789'],
       ['Pensoft (Publishers 포함)', '17', '4,376'],
       ['Copernicus', '2', '2,327'],
       ['F1000Research 계열', '5', '2,454'],
       ['Oxford University Press', '3', '1,947'],
       ['Caltech Library', '1', '1,845'],
       ['BioMed Central (Springer Nature)', '76', '1,523'],
       ['Ubiquity Press', '6', '1,058']],
      [52, 20, 28], numeric_cols=(1, 2), size=8.5)

heading('4.4 논문 유형별 분포', 2)
table(['논문 유형', 'DOI'],
      [['(순수 데이터지 전수 — 개별 유형 라벨 없음)', '26,485'],
       ['OriginalPaper, Data Descriptor', '7,219'],
       ['Notes on Geographic Distribution', '2,642'],
       ['Data Note', '2,581'],
       ['Full-length article (= Research article)', '2,092'],
       ['(단일섹션 데이터지 전수)', '1,058'],
       ['Database', '927'],
       ['Data Paper', '884'],
       ['List of Species', '687'],
       ['Data article (pubType=dat)', '231']],
      [72, 28], numeric_cols=(1,), size=8.5)

heading('4.5 연도별 추이', 2)
para('2015년을 기점으로 급증했다. 데이터 논문 출판이 본격화된 시점으로 해석된다.')
table(['연도', '데이터저널', '비데이터저널', '합계'],
      [['2010', '331', '18', '349'],
       ['2015', '1,043', '1,185', '2,228'],
       ['2018', '2,570', '431', '3,001'],
       ['2020', '3,455', '392', '3,847'],
       ['2022', '3,185', '289', '3,474'],
       ['2023', '3,528', '274', '3,802'],
       ['2024', '4,570', '298', '4,868'],
       ['2025', '5,442', '271', '5,713'],
       ['2026 (진행 중)', '3,706', '230', '3,936']],
      [25, 25, 25, 25], numeric_cols=(1, 2, 3), size=8.5)

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('5. 선행 집계 교정 사항', 1)
para('DOI 단위로 실제 유형 라벨을 확인하는 과정에서 선행 집계(건수 기반)의 오류를 다수 '
     '발견했다. 이는 이 작업의 부수적이지만 중요한 성과다.')

heading('5.1 과대계상 교정', 2)
table(['저널', '이전', '교정', '판정 근거'],
      [['Nucleic Acids Research', '208', '0',
        '반복 접두어가 유형 라벨이 아니라 데이터베이스 이름이었음("The UCSC genome browser '
        'database" 19회 = 연간 갱신판). 데이터베이스를 소개하는 일반 연구논문'],
       ['Geoscience Data Journal', '402', '282',
        '"순수 데이터지" 가정 오류. 실제 311개 항목 중 282건만 데이터 유형(나머지는 '
        'editorial·correction)'],
       ['International Journal of Epidemiology', '159', '142',
        '제목 접두어 반복 3회 임계값 적용. "DataSHIELD" 등 1회성 접두어는 오탐'],
       ['Atomic Data and Nuclear Data Tables', '1,363', '797',
        'full-length article 기준 적용. Review 496, Miscellaneous 185 등 제외'],
       ['Nuclear Data Sheets', '2,818', '1,295',
        '동일 기준. Miscellaneous 735, Abstract 262, Index 261 등 제외'],
       ['Check List', '3,562', '3,553', 'Editorial·Book Review·Corrigenda 9건 제외']],
      [24, 9, 9, 58], head_fill='7B2A2A', numeric_cols=(1, 2), size=8)

heading('5.2 과소계상 교정 (누락 발견)', 2)
heading('5.2.1 BMC 표기 변형 누락', 3)
para('BMC는 같은 유형을 대소문자·단복수로 혼용한다. 단일 표기만 검색하면 누락된다.')
table(['저널', '이전', '교정', '발견된 변형'],
      [['BMC Research Notes', '340', '373', 'Data note 192 + Data Note 181'],
       ['BMC Bioinformatics', '182', '281', 'Database 278 + DATABASE 3'],
       ['BMC Genomic Data', '155', '177', 'Data Note 141 + Data note 20 + Database 16'],
       ['BMC Genomics', '0', '236', 'Database 232 + Database Article 2 + DATABASE 2']],
      [26, 11, 11, 52], head_fill='276221', numeric_cols=(1, 2), size=8.5)

heading('5.2.2 기타 누락 교정', 3)
table(['저널', '이전', '교정', '원인'],
      [['Ecological Research', '0', '68', 'Wiley TOC에 Data Paper/DATA PAPERS 헤딩 실재'],
       ['Neuroinformatics', '5 (부분)', '10', 'OA 전용 220건 → meta/v2 전수 925건 재수집'],
       ['Data Science Journal', '0', '5',
        'Ubiquity API section이 빈 값 → 논문 웹페이지 라벨로 판별'],
       ['BMC Plant Biology', '0', '61', 'API 쿼터 소진으로 미수집 → 크롤링으로 확보'],
       ['Journal of Cheminformatics', '2', '49', '동일 (Database 47 + Data Note 2)']],
      [26, 11, 11, 52], head_fill='276221', numeric_cols=(2,), size=8.5)
para('또한 Springer의 genre 판별에서 "Data Original Article"이 "data article" 부분문자열과 '
     '불일치해 누락되던 문제를 발견하고, "첫 토큰이 data + 문헌유형 명사" 규칙을 추가해 교정했다.',
     space_before=4)

heading('5.3 동일 저널 별칭 6건', 2)
para('원본 목록에 같은 저널이 이름만 달리해 이중 등재된 건들을 확인해 합계 중복을 제거했다.')
table(['별칭', '실체', '판정 근거'],
      [['BMC Cell Biology', 'BMC Molecular and Cell Biology',
        '동일 URL(bmcmolcellbiol), DOI 집합 완전 일치'],
       ['BMC Genetics', 'BMC Genomic Data',
        '2021년 개칭. bmcgenet → journal/12863 리다이렉트'],
       ['Earth System Science Data (ESSD)', 'Earth System Science Data', '동일 ISSN'],
       ['F1000Research', 'F1000 Research', '동일 ISSN'],
       ['Codata data science journal', 'Data Science Journal', '동일 Ubiquity 코드(up-j-dsj)'],
       ['Research Ideas and Outcomes (RIO)', 'Research Ideas and Outcomes',
        '동일 Pensoft set(rio)']],
      [30, 30, 40], size=8)

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('6. 한계 및 후속 과제', 1)

heading('6.1 데이터 논문 유형 미발행 확정', 2)
para('선행 검증과 이번 실측이 일치해 "해당 유형을 발행하지 않음"으로 확정한 저널들이다. '
     '원본 목록의 유형 표기가 실제와 달랐던 사례다.')
table(['저널', '근거'],
      [['PLoS ONE · PLOS Pathogens',
        'PLOS Solr API article_type facet에 data report/database 유형 부재'],
       ['APS 4종 (Phytopathology 등)', '이슈 TOC에 Data Note 섹션 없음'],
       ['Deutsche Entomologische Zeitschrift',
        'OAI 실측: Research Article 200, Editorial 4 등 — Data Paper 없음'],
       ['HardwareX',
        'pubType 분포에 dat 없음 (원본의 "data in brief"는 파트너 저널 링크 오독)'],
       ['Journal of Statistical Software', '유형 재분류: 소프트웨어 논문지'],
       ['NCHS Data Briefs', '유형 재분류: CDC/NCHS 정부 통계 보고 시리즈'],
       ['RIDE', '유형 재분류: 디지털 에디션 리뷰 저널']],
      [34, 66], size=8.5)

heading('6.2 수집 불가 — 출판사 데이터 요청 대상', 2)
table(['저널', '사유'],
      [['Data (MDPI)',
        'Akamai 봇 검증 인터스티셜. Crossref·Europe PMC에 MDPI 유형 정보 없음'],
       ['Big Earth Data · Ecosystems and People',
        'Taylor & Francis 봇 차단 + 유형별 목록 미제공'],
       ['International Journal of Robotic Research 외 1종', 'SAGE 봇 차단, 유형 미표기'],
       ['Frontiers in Marine Science',
        'Data Report 유형은 존재하나 frontiersin.org 접속 불가'],
       ['Geoscientific Model Development', 'Copernicus OAI 미제공, 유형별 목록 API 없음'],
       ['Internet Archaeology · ing.grid 등',
        '커스텀 사이트 구조 또는 API 미제공 → 수동 확인']],
      [34, 66], head_fill='7B2A2A', size=8.5)

heading('6.3 부분 수집', 2)
bullet('Forest Ecosystems: 802건 중 341건 pubType 미확인 (Springer→Elsevier 이관으로 '
       '구논문이 ScienceDirect 미등록). 조회된 461건에는 dat 유형 없음')

heading('6.4 판단이 필요한 사항', 2)
rich([('Italian Botanist', True),
      ('는 0건으로 처리했으나 재검토가 필요할 수 있다. OAI 실측 유형에 Data Paper는 없지만, '
       'Flora and Funga records 51건, Red List assessments 17건, Karyological records 16건, '
       'Checklist 2건 등 데이터 기록형 유형이 다수 있다.', False)])
para('이는 Check List 저널의 List of Species·Notes on Geographic Distribution과 성격이 같다. '
     '그쪽은 논문 유형 리스트_0805.xlsx에 등재돼 3,553건으로 집계했으나, Italian Botanist의 '
     '유형들은 리스트에 없어 기준대로 제외했다. 포함 여부는 유형 리스트 갱신으로 결정할 사안이다.')

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('7. 산출물', 1)

heading('7.1 결과 파일', 2)
table(['파일명', '내용'],
      [['DataPaper_DOI_목록_20260805.xlsx',
        '데이터저널 81행 / DOI 41,148건 (시트: 수집 현황, DOI 목록)'],
       ['기존비데이터저널_DataPaper_DOI_20260805.xlsx',
        '비데이터저널 92행 / DOI 5,226건 (시트: 개요, 수집 현황, DOI 목록)'],
       ['동일 내용 CSV 각 1개', '대용량 처리용']],
      [42, 58], size=8.5)
para('각 엑셀의 "수집 현황" 시트에는 저널별 수집 경로, 판별 근거, 실측된 전체 유형 라벨 분포를 '
     '기록해 무엇을 채택하고 무엇을 배제했는지 추적할 수 있게 했다.')

heading('7.2 Git 저장소', 2)
para('D:\\DataPaperStats_260803 에 Git 저장소를 구성하고 문서화했다.')
bullet('README.md — 개요, 재현 방법, 데이터 사전')
bullet('docs/METHODOLOGY.md — 플랫폼별 수집 방법, 봇 차단 대응, 판별 근거')
bullet('docs/FINDINGS.md — 교정 사항, 별칭 정리, 미해결 항목')
bullet('data/ — 집계 CSV 7종 (DOI 목록, 저널별 현황, 출판사·연도·유형별 집계)')
bullet('scripts/ — 수집 파이프라인 14종 (모두 증분 저장으로 재개 가능)')
rich([('보안: ', True),
      ('API 키 4종은 .gitignore로 제외했고 스크립트는 외부 파일에서 읽는다. 커밋 전 키 유출 '
       '검사를 수행해 하드코딩이 없음을 확인했다.', False)])
rich([('미완: ', True),
      ('GitHub 원격 저장소는 아직 연결하지 않았다. gh CLI가 설치되지 않았고, 외부 공개는 '
       '확인이 필요한 사안이라 로컬 커밋까지만 진행했다.', False)])

heading('7.3 검증', 2)
para('수집값을 선행 연구의 건수 집계와 교차 검증했다. 주요 일치 사례:')
table(['저널', '이번 수집', '선행 집계'],
      [['Global Ecology and Biogeography', '81', '80'],
       ['Journal of Environmental Quality', '3', '3'],
       ['Human Genome Variation', '269', '269'],
       ['Neuroinformatics', '10', '10'],
       ['Nuclear Data Sheets (2000–2026)', '1,189', '1,189']],
      [50, 25, 25], head_fill='276221', numeric_cols=(1, 2), size=8.5)

# ── 문서 속성 ───────────────────────────────────────────────────────────────
cp = doc.core_properties
cp.title = '데이터 저널의 데이터 논문 DOI 수집 — 수행 결과 보고서'
cp.author = 'KISTI'
cp.subject = '데이터 논문 DOI 수집'
cp.comments = '데이터 저널 173종에서 데이터 논문 DOI 46,367건을 수집한 결과 보고서'

doc.save(OUT)
print(f'생성 완료: {OUT}')
