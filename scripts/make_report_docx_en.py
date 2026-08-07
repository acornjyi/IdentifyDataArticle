"""
Generate the English-language project report (MS Word).

Output: DataPaper_DOI_Collection_Report_YYYYMMDD.docx
"""
import sys
from datetime import date
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

sys.stdout.reconfigure(encoding='utf-8')

D = 'D:/DataPaperStats_260803/'
STAMP = date.today().strftime('%Y%m%d')
OUT = D + f'DataPaper_DOI_Collection_Report_{STAMP}.docx'

FONT = 'Calibri'
NAVY = RGBColor(0x1A, 0x3A, 0x5C)
GREEN = RGBColor(0x27, 0x62, 0x21)
GREY = RGBColor(0x55, 0x55, 0x55)

doc = Document()

# ── Base style / page setup ─────────────────────────────────────────────────
st = doc.styles['Normal']
st.font.name = FONT
st.font.size = Pt(10.5)
st._element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.3

sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)     # A4
for m in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
    setattr(sec, m, Cm(2.0))


def _set_font(run, size=10.5, bold=False, color=None, italic=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rpr.rFonts.set(qn('w:eastAsia'), FONT)


def para(text='', size=10.5, bold=False, color=None, italic=False,
         align=None, space_before=0, space_after=6):
    pg = doc.add_paragraph()
    if align is not None:
        pg.alignment = align
    pg.paragraph_format.space_before = Pt(space_before)
    pg.paragraph_format.space_after = Pt(space_after)
    if text:
        _set_font(pg.add_run(text), size, bold, color, italic)
    return pg


def rich(parts, size=10.5, space_after=6):
    """Mixed-formatting paragraph: [(text, bold), ...]"""
    pg = doc.add_paragraph()
    pg.paragraph_format.space_after = Pt(space_after)
    for txt, bold in parts:
        _set_font(pg.add_run(txt), size, bold)
    return pg


def heading(text, level=1):
    conf = {1: (16, NAVY, 14, 7), 2: (12.5, NAVY, 11, 5),
            3: (11, RGBColor(0x33, 0x33, 0x33), 8, 4)}
    size, color, sb, sa = conf[level]
    pg = doc.add_paragraph()
    pg.paragraph_format.space_before = Pt(sb)
    pg.paragraph_format.space_after = Pt(sa)
    pg.paragraph_format.keep_with_next = True
    _set_font(pg.add_run(text), size, True, color)
    ppr = pg._element.get_or_add_pPr()
    ol = OxmlElement('w:outlineLvl')
    ol.set(qn('w:val'), str(level - 1))
    ppr.append(ol)
    if level == 1:
        pbdr = OxmlElement('w:pBdr')
        bt = OxmlElement('w:bottom')
        bt.set(qn('w:val'), 'single'); bt.set(qn('w:sz'), '8')
        bt.set(qn('w:space'), '4'); bt.set(qn('w:color'), '1A3A5C')
        pbdr.append(bt); ppr.append(pbdr)
    return pg


def bullet(text, size=10.5, level=0):
    pg = doc.add_paragraph(style='List Bullet' if level == 0 else 'List Bullet 2')
    pg.paragraph_format.space_after = Pt(4)
    pg.paragraph_format.line_spacing = 1.25
    _set_font(pg.add_run(text), size)
    return pg


def shade(cell, hexcolor):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto')
    sh.set(qn('w:fill'), hexcolor)
    tcpr.append(sh)


def table(headers, rows, widths, head_fill='1A3A5C', size=9,
          numeric_cols=(), bold_rows=()):
    tb = doc.add_table(rows=1, cols=len(headers))
    tb.style = 'Table Grid'
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False

    usable = 17.0
    total = sum(widths)
    cms = [usable * w / total for w in widths]

    hdr = tb.rows[0]
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(cms[i])
        shade(c, head_fill)
        pg = c.paragraphs[0]
        pg.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pg.paragraph_format.space_before = Pt(2)
        pg.paragraph_format.space_after = Pt(2)
        _set_font(pg.add_run(str(h)), size, True, RGBColor(0xFF, 0xFF, 0xFF))

    for ri, row in enumerate(rows):
        cells = tb.add_row().cells
        for ci, val in enumerate(row):
            c = cells[ci]
            c.width = Cm(cms[ci])
            if ri % 2:
                shade(c, 'F4F4F4')
            pg = c.paragraphs[0]
            pg.paragraph_format.space_before = Pt(2)
            pg.paragraph_format.space_after = Pt(2)
            pg.paragraph_format.line_spacing = 1.15
            if ci in numeric_cols:
                pg.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            _set_font(pg.add_run(str(val)), size, ri in bold_rows)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return tb


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ══════════════════════════════════════════════════════════════════════════
# Cover
# ══════════════════════════════════════════════════════════════════════════
for _ in range(6):
    para(space_after=0)
para('DOI Collection of Data Papers in Data Journals', size=24, bold=True,
     color=NAVY, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)
para('Project Report', size=15, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=36)
para('173 data journals worldwide  ·  46,367 data-paper DOIs', size=11,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
para('Collection period: 3–6 August 2026', size=10, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER, space_after=90)
para('Korea Institute of Science and Technology Information (KISTI)',
     size=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
para(f'Date: {date.today().strftime("%d %B %Y")}', size=10, color=GREY,
     align=WD_ALIGN_PARAGRAPH.CENTER)
page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('1. Overview', 1)

heading('1.1 Purpose', 2)
para('A previous study (DataPubStats) counted data papers per journal and per year. '
     'This project goes one step further and collects the DOI of each individual data '
     'paper. Having the DOIs makes follow-up research possible — citation and reuse '
     'analysis, linkage to data repositories, and similar work.')

heading('1.2 Headline results', 2)
table(['Category', 'Selection criteria', 'Journals', 'Unique DOIs'],
      [['Data journals', 'Djournal ≠ No AND DP>1 = Yes', '81 rows (77 unique)', '41,148'],
       ['Previously excluded journals', 'Djournal = No OR DP>1 = No', '92 rows (90 unique)', '5,226'],
       ['Total', 'All 173 journals', '173 rows', '46,367']],
      [18, 32, 24, 16], numeric_cols=(3,), bold_rows=(2,))
rich([('Year distribution: ', True),
      ('40,297 DOIs fall in 2000–2026 and 847 predate 2000. Output rises sharply after '
       '2015 and peaks at 5,442 in 2025.', False)])

heading('1.3 Scope and selection', 2)
para('The input file journals_summary_0730.xlsx (the 173-journal tally from the previous '
     'study) drove selection. Collection ran in three batches. Article types were matched '
     'against the 38 "Data Article" synonyms listed in 논문 유형 리스트_0805.xlsx '
     '(Article Type List, 5 Aug).')
table(['Batch', 'Criteria', 'Journals', 'DOIs collected'],
      [['A. Data journals', 'Djournal≠No, DP>1=Yes, Hold=No', '55', 'approx. 39,000'],
       ['B. Data journals (BMC)', 'Djournal≠No, DP>1=Yes, publisher=BMC', '26', '1,089'],
       ['C. Previously excluded', 'Djournal=No OR DP>1=No', '92', '5,226']],
      [20, 42, 14, 16], numeric_cols=(2, 3))

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('2. Methodology', 1)

heading('2.1 The core problem', 2)
para('Standard bibliographic databases do not break data papers out as a distinct article '
     'type. This was the fundamental obstacle for the whole project.')
bullet('Crossref: every record is type=journal-article, and subtype is almost always null')
bullet('Scopus: subtypeDescription stops at "Article" — no data-paper subtype exists')
bullet('OpenAlex: grouping by type_crossref returns empty results')
para('Article types therefore had to be read from whatever label each publisher or platform '
     'exposes itself. The table below records which field served as the evidence for each '
     'platform.', space_before=4)

heading('2.2 Collection routes by platform', 2)
para('Ordered by reliability. Routes at the top expose the real article-type label directly.',
     size=9.5, color=GREY, italic=True)
table(['Platform', 'Route', 'Evidence field', 'Result'],
      [['Pensoft', 'OAI-PMH (oai_dc)', 'dc:type', '17 journals, 4,376'],
       ['Springer Nature', 'Meta API v2', 'genre', '3 journals, 7,498'],
       ['Elsevier', 'Article Retrieval API', 'coredata.pubType', '5 journals, 15,659'],
       ['F1000 family', 'extapi type filter', 'type:DATA_NOTE', '5 journals, 2,257'],
       ['Ubiquity Press', 'OJS API', 'section label', '6 journals, 1,058'],
       ['Wiley', 'Issue TOC crawl', '.toc__heading section label', '4 journals, 434'],
       ['BMC', 'Article listing crawl', 'span.c-meta__type label', '76 journals, 1,523'],
       ['OUP, IUCr, others', 'Crossref full listing', 'pure data journal = all content',
        '11 journals, ~12,000'],
       ['Selected mixed journals', 'Crossref title prefix', 'prefix repeated 3+ times',
        '2 journals, 214']],
      [18, 22, 32, 22], size=8.5)

heading('2.2.1 Most reliable — the platform states the type', 3)
rich([('Pensoft OAI-PMH', True),
      (' gives the real type in each record as <dc:type>Data Paper</dc:type>, alongside '
       '<dc:identifier>info:doi:...</dc:identifier> for the DOI. resumptionToken allows a '
       'complete harvest, which makes this the most trustworthy route.', False)])
rich([('The Springer Meta API', True),
      (' returns records[].genre such as ["OriginalPaper", "Data Descriptor"]. '
       'Scientific Data (7,219 DOIs) came through this route.', False)])
rich([('The Elsevier Article Retrieval API', True),
      (' exposes coredata.pubType codes: dat = data article, fla = full-length article, '
       'rev = review, mis = miscellaneous, and so on.', False)])

heading('2.2.2 Routes that required crawling', 3)
rich([('Wiley', True),
      (': the TDM API returns full-text PDFs only, so it cannot identify article types, and '
       'Crossref carries no type information either. Types were therefore read from the '
       '.toc__heading section labels in the year-by-year issue tables of contents. To avoid '
       'false positives, only short labels (25 characters or fewer) were accepted — longer '
       'headings are subject sections, not article types.', False)])
rich([('BMC', True),
      (': the Springer Meta API daily quota (roughly 500 requests) makes it impossible to '
       'walk a corpus of about 300,000 records. Instead, the project used the fact that BMC '
       'journal article listings expose the type label and the DOI together on each card.', False)])

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('3. Handling bot protection', 1)
para('Several platforms (Wiley, ScienceDirect, MDPI, OUP, APS, SAGE) return HTTP 403 to '
     'plain requests calls. The approach documented in section 5 of the previous '
     'DataPubStats methodology was reused.')

heading('3.1 Techniques applied', 2)
table(['Technique', 'What it does', 'Effect'],
      [['Browser impersonation',
        'curl_cffi Session(impersonate="chrome") matches the TLS fingerprint to Chrome',
        'Sufficient on its own for Wiley and ScienceDirect to return HTTP 200'],
       ['Session warm-up', 'Visit the homepage to obtain cookies, then pause',
        'Prevents the first request from being blocked'],
       ['Referer chaining',
        'Set Referer to follow a realistic path: listing → issue → article',
        'Maintains a natural browsing pattern'],
       ['Load control',
        'Random 0.25–0.7 s delay between requests; at most 2–3 journals in parallel',
        'Keeps server load low'],
       ['Backoff plus retry rounds',
        'Keep inline retries short (2 attempts, 3 s); retry the failure list at the end with '
        'a fresh session',
        'Long inline backoff slows the whole crawl by an order of magnitude'],
       ['Sequential processing',
        'curl_cffi Session is not thread-safe — journals are processed sequentially, with '
        'parallelism only across journals',
        'Sharing a session across threads dropped the issue parse rate to 23%']],
      [20, 44, 36], head_fill='7B2A2A', size=8.5)

heading('3.2 Outcome', 2)
para('Across 76 BMC journals (26 data journals plus 50 previously excluded ones) roughly '
     '300,000 listing entries were traversed with zero failed pages. That figure includes '
     'the largest titles in the set — BMC Public Health (34,861 records) and BMC Cancer '
     '(20,767 records).')

heading('3.3 Where circumvention was declined', 2)
rich([('MDPI', True),
      (' serves an Akamai bot-verification interstitial (a JavaScript challenge). That kind '
       'of active challenge was not circumvented; the journal was classified as "request data '
       'from the publisher" instead. This follows the "request data from large publishers" '
       'policy recorded in the previous study\'s ProjectDescription.txt, as well as the '
       'publisher\'s terms of use.', False)])
rich([('ScienceDirect', True),
      (' issue-TOC crawling was also abandoned: an attempt across 946 issues hit a 76% failure '
       'rate. The project switched to the Article Retrieval API, which exposes the same '
       'information. Crawling did succeed in identifying the underlying structure (the '
       'documentSubtype field), but the API was the appropriate route for bulk collection.', False)])

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('4. Results', 1)

heading('4.1 Leading data journals', 2)
table(['Journal', 'Publisher', 'DOIs'],
      [['Data in Brief', 'Elsevier', '12,120'],
       ['Scientific Data', 'Springer Nature', '7,219'],
       ['Check List', 'Pensoft Publishers', '3,553'],
       ['Earth System Science Data', 'Copernicus', '2,327'],
       ['IUCrData', 'International Union of Crystallography', '2,077'],
       ['Wellcome Open Research', 'F1000Research', '1,973'],
       ['microPublication Biology', 'Caltech Library', '1,845'],
       ['Database: The Journal of Biological Databases', 'Oxford University Press', '1,805'],
       ['Nuclear Data Sheets', 'Elsevier', '1,295'],
       ['Chemical Data Collections', 'Elsevier', '1,221'],
       ['Atomic Data and Nuclear Data Tables', 'Elsevier', '797']],
      [44, 38, 18], head_fill='276221', numeric_cols=(2,), size=9)

heading('4.2 Leading previously excluded journals', 2)
para('Re-examining the 92 journals that had returned zero in earlier work uncovered 5,226 '
     'DOIs across 35 of them.')
table(['Journal', 'Publisher', 'DOIs'],
      [['Acta Crystallographica E', 'International Union of Crystallography', '4,712'],
       ['BMC Genomics', 'BioMed Central', '236'],
       ['Ecology', 'Wiley', '67'],
       ['Annals of Forest Science', 'BioMed Central', '52'],
       ['Journal of Biomedical Semantics', 'BioMed Central', '27'],
       ['BMC Cancer', 'BioMed Central', '17'],
       ['Genome Medicine / Plant Methods', 'BioMed Central', '13 each']],
      [44, 38, 18], head_fill='7B2A2A', numeric_cols=(2,), size=9)

heading('4.3 By publisher', 2)
table(['Publisher', 'Journals', 'DOIs'],
      [['Elsevier', '5', '15,659'],
       ['Springer Nature', '3', '7,498'],
       ['International Union of Crystallography', '2', '6,789'],
       ['Pensoft (incl. Publishers)', '17', '4,376'],
       ['Copernicus', '2', '2,327'],
       ['F1000Research family', '5', '2,454'],
       ['Oxford University Press', '3', '1,947'],
       ['Caltech Library', '1', '1,845'],
       ['BioMed Central (Springer Nature)', '76', '1,523'],
       ['Ubiquity Press', '6', '1,058']],
      [52, 20, 28], numeric_cols=(1, 2), size=9)

heading('4.4 By article type', 2)
table(['Article type', 'DOIs'],
      [['(Pure data journal, full listing — no individual type label)', '26,485'],
       ['OriginalPaper, Data Descriptor', '7,219'],
       ['Notes on Geographic Distribution', '2,642'],
       ['Data Note', '2,581'],
       ['Full-length article (= Research article)', '2,092'],
       ['(Single-section data journal, full listing)', '1,058'],
       ['Database', '927'],
       ['Data Paper', '884'],
       ['List of Species', '687'],
       ['Data article (pubType=dat)', '231']],
      [72, 28], numeric_cols=(1,), size=9)

heading('4.5 Trend by year', 2)
para('Output climbs steeply from 2015 onward, which reads as the point at which data-paper '
     'publishing became established practice.')
table(['Year', 'Data journals', 'Previously excluded', 'Total'],
      [['2010', '331', '18', '349'],
       ['2015', '1,043', '1,185', '2,228'],
       ['2018', '2,570', '431', '3,001'],
       ['2020', '3,455', '392', '3,847'],
       ['2022', '3,185', '289', '3,474'],
       ['2023', '3,528', '274', '3,802'],
       ['2024', '4,570', '298', '4,868'],
       ['2025', '5,442', '271', '5,713'],
       ['2026 (in progress)', '3,706', '230', '3,936']],
      [25, 25, 27, 23], numeric_cols=(1, 2, 3), size=9)

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('5. Corrections to the earlier tallies', 1)
para('Verifying article-type labels at the level of individual DOIs exposed a number of '
     'errors in the earlier count-based figures. This was a secondary but substantial '
     'outcome of the project.')

heading('5.1 Over-counting corrected', 2)
table(['Journal', 'Before', 'After', 'Basis for the correction'],
      [['Nucleic Acids Research', '208', '0',
        'The repeated prefixes were database names, not type labels ("The UCSC genome '
        'browser database" appeared 19 times as annual updates). These are ordinary research '
        'articles describing databases.'],
       ['Geoscience Data Journal', '402', '282',
        'The "pure data journal" assumption was wrong: only 282 of 311 items carry a data '
        'type; the rest are editorials and corrections.'],
       ['International Journal of Epidemiology', '159', '142',
        'Applied a threshold of 3+ repetitions for title prefixes. One-off prefixes such as '
        '"DataSHIELD" were false positives.'],
       ['Atomic Data and Nuclear Data Tables', '1,363', '797',
        'Applied the full-length-article criterion, excluding 496 reviews, 185 miscellaneous '
        'items, and others.'],
       ['Nuclear Data Sheets', '2,818', '1,295',
        'Same criterion; excluded 735 miscellaneous, 262 abstracts, 261 index entries, and '
        'others.'],
       ['Check List', '3,562', '3,553',
        'Excluded 9 editorial, book review, and corrigenda items.']],
      [24, 9, 9, 58], head_fill='7B2A2A', numeric_cols=(1, 2), size=8.5)

heading('5.2 Under-counting corrected', 2)
heading('5.2.1 Label variants missed at BMC', 3)
para('BMC uses inconsistent capitalisation and pluralisation for the same article type. '
     'Searching for a single spelling misses records.')
table(['Journal', 'Before', 'After', 'Variants found'],
      [['BMC Research Notes', '340', '373', 'Data note 192 + Data Note 181'],
       ['BMC Bioinformatics', '182', '281', 'Database 278 + DATABASE 3'],
       ['BMC Genomic Data', '155', '177', 'Data Note 141 + Data note 20 + Database 16'],
       ['BMC Genomics', '0', '236', 'Database 232 + Database Article 2 + DATABASE 2']],
      [26, 11, 11, 52], head_fill='276221', numeric_cols=(1, 2), size=9)

heading('5.2.2 Other omissions corrected', 3)
table(['Journal', 'Before', 'After', 'Cause'],
      [['Ecological Research', '0', '68',
        'Data Paper / DATA PAPERS headings do exist in the Wiley TOC'],
       ['Neuroinformatics', '5 (partial)', '10',
        'Open-access subset of 220 records replaced by a full harvest of 925 via meta/v2'],
       ['Data Science Journal', '0', '5',
        'The Ubiquity API returns an empty section field; the label was read from the article '
        'web page instead'],
       ['BMC Plant Biology', '0', '61',
        'Previously unreachable because the API quota was exhausted; recovered by crawling'],
       ['Journal of Cheminformatics', '2', '49',
        'Same cause (Database 47 + Data Note 2)']],
      [24, 12, 10, 54], head_fill='276221', numeric_cols=(2,), size=9)
para('A related defect surfaced in the Springer genre matcher: "Data Original Article" does '
     'not contain the substring "data article" and was therefore being skipped. Adding a rule '
     'for "first token is data, plus a document-type noun" corrected it.', space_before=4)

heading('5.3 Six journal aliases', 2)
para('The source list contains the same journal under two names in several places. These were '
     'identified and excluded from the totals to prevent double counting.')
table(['Alias', 'Actual journal', 'Basis'],
      [['BMC Cell Biology', 'BMC Molecular and Cell Biology',
        'Same URL (bmcmolcellbiol); DOI sets are identical'],
       ['BMC Genetics', 'BMC Genomic Data',
        'Renamed in 2021; bmcgenet redirects to journal/12863'],
       ['Earth System Science Data (ESSD)', 'Earth System Science Data', 'Same ISSN'],
       ['F1000Research', 'F1000 Research', 'Same ISSN'],
       ['Codata data science journal', 'Data Science Journal',
        'Same Ubiquity code (up-j-dsj)'],
       ['Research Ideas and Outcomes (RIO)', 'Research Ideas and Outcomes',
        'Same Pensoft set (rio)']],
      [28, 28, 44], size=8.5)

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('6. Limitations and open items', 1)

heading('6.1 Confirmed: no data-paper type published', 2)
para('For these journals the earlier verification and the present measurement agree that the '
     'article type is simply not published. In each case the type recorded in the source list '
     'differed from what the journal actually issues.')
table(['Journal', 'Basis'],
      [['PLoS ONE, PLOS Pathogens',
        'The PLOS Solr API article_type facet contains no data report or database type'],
       ['Four APS journals (Phytopathology and others)',
        'No Data Note section appears in the issue tables of contents'],
       ['Deutsche Entomologische Zeitschrift',
        'OAI shows Research Article 200, Editorial 4, and similar — no Data Paper'],
       ['HardwareX',
        'No dat entries in the pubType distribution; the source list\'s "data in brief" was a '
        'misreading of a partner-journal link'],
       ['Journal of Statistical Software', 'Reclassified: a software journal'],
       ['NCHS Data Briefs',
        'Reclassified: a CDC/NCHS government statistical report series'],
       ['RIDE', 'Reclassified: a review journal for digital editions']],
      [32, 68], size=9)

heading('6.2 Not collectable — request data from the publisher', 2)
table(['Journal', 'Reason'],
      [['Data (MDPI)',
        'Akamai bot-verification interstitial; neither Crossref nor Europe PMC carries MDPI '
        'type information'],
       ['Big Earth Data, Ecosystems and People',
        'Taylor & Francis bot protection, and no type-filtered listing'],
       ['International Journal of Robotic Research and one other',
        'SAGE bot protection; article types are not labelled'],
       ['Frontiers in Marine Science',
        'A Data Report type does exist, but frontiersin.org was unreachable'],
       ['Geoscientific Model Development',
        'Copernicus provides no OAI endpoint and no type-filtered listing API'],
       ['Internet Archaeology, ing.grid, and others',
        'Custom site structures or no API — manual checking required']],
      [32, 68], head_fill='7B2A2A', size=9)

heading('6.3 Partial collection', 2)
bullet('Forest Ecosystems: pubType could not be resolved for 341 of 802 records, because the '
       'journal moved from Springer to Elsevier and older articles are not registered in '
       'ScienceDirect. None of the 461 records that did resolve carry the dat type.')

heading('6.4 Open question for the client', 2)
rich([('Italian Botanist', True),
      (' was recorded as zero, but this may warrant review. The OAI data contains no Data '
       'Paper type, yet it does contain several data-record types: Flora and Funga records '
       '(51), Red List assessments (17), Karyological records (16), and Checklist (2).', False)])
para('These are equivalent in character to List of Species and Notes on Geographic '
     'Distribution in the journal Check List. Those labels are registered in the article type '
     'list and were counted, yielding 3,553 DOIs; the Italian Botanist labels are not in the '
     'list and were therefore excluded under the stated criteria. Whether to include them is '
     'a decision to be made by updating the article type list.')

page_break()

# ══════════════════════════════════════════════════════════════════════════
heading('7. Deliverables', 1)

heading('7.1 Result files', 2)
table(['File', 'Contents'],
      [['DataPaper_DOI_목록_20260805.xlsx',
        'Data journals: 81 rows, 41,148 DOIs (sheets: collection status, DOI list)'],
       ['기존비데이터저널_DataPaper_DOI_20260805.xlsx',
        'Previously excluded journals: 92 rows, 5,226 DOIs (sheets: overview, collection '
        'status, DOI list)'],
       ['One CSV of each', 'For bulk processing']],
      [40, 60], size=9)
para('The "collection status" sheet in each workbook records the route used, the evidence '
     'field, and the full distribution of article-type labels observed, so that what was '
     'accepted and what was excluded can be traced.')

heading('7.2 Git repository', 2)
para('A Git repository was set up and documented at D:\\DataPaperStats_260803.')
bullet('README.md — overview, reproduction steps, data dictionary')
bullet('docs/METHODOLOGY.md — collection routes by platform, bot-protection handling, evidence fields')
bullet('docs/FINDINGS.md — corrections, aliases, unresolved items')
bullet('data/ — seven aggregate CSVs (DOI lists, per-journal status, publisher/year/type breakdowns)')
bullet('scripts/ — 15 pipeline scripts, all resume-safe through incremental saving')
rich([('Security: ', True),
      ('The four API keys are excluded via .gitignore and the scripts read them from external '
       'files. A pre-commit check confirmed no key is hard-coded anywhere in the staged content.',
       False)])
rich([('Outstanding: ', True),
      ('No GitHub remote has been connected yet. The gh CLI is not installed, and publishing '
       'externally is a decision that needs confirmation, so the work stops at a local commit.',
       False)])

heading('7.3 Validation', 2)
para('Collected figures were cross-checked against the count-based tallies from the previous '
     'study. Key agreements:')
table(['Journal', 'This collection', 'Previous tally'],
      [['Global Ecology and Biogeography', '81', '80'],
       ['Journal of Environmental Quality', '3', '3'],
       ['Human Genome Variation', '269', '269'],
       ['Neuroinformatics', '10', '10'],
       ['Nuclear Data Sheets (2000–2026)', '1,189', '1,189']],
      [48, 26, 26], head_fill='276221', numeric_cols=(1, 2), size=9)

# ── Document properties ─────────────────────────────────────────────────────
cp = doc.core_properties
cp.title = 'DOI Collection of Data Papers in Data Journals — Project Report'
cp.author = 'KISTI'
cp.subject = 'Data paper DOI collection'
cp.comments = ('Report on the collection of 46,367 data-paper DOIs across 173 data journals')

doc.save(OUT)
print(f'Created: {OUT}')
