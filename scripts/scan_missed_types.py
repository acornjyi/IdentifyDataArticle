"""
분야별 특화 데이터 논문 유형 누락 재탐색.

배경: F1000 계열에서 'GENOME_NOTE'를 놓친 사례처럼, 분야별로 특화된
데이터 논문 유형(Genome Note, Clinical Data Paper, Biodiversity Data Paper 등)이
채택 기준에서 빠졌을 수 있다.

방법: 수집 당시 각 저널의 '전체 유형 라벨 분포'를 함께 기록해 두었으므로
(labels_seen / types_seen / sections_seen / genres_seen / pubtype_dist /
 issue_labels_of_D_pages / prefixes_seen), 이를 전수 재검토한다.
넓은 매처로 '데이터 논문 후보' 라벨을 찾아, 실제 채택된 유형과 대조해
누락 후보를 뽑는다.

출력: missed_types_scan.json  (+ 콘솔 리포트)
"""
import json, sys, re, glob, os
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding='utf-8')
D = 'D:/DataPaperStats_260803/'
OUT = D + 'missed_types_scan.json'

# 유형 분포가 기록된 필드들
DIST_FIELDS = ('labels_seen', 'types_seen', 'sections_seen', 'genres_seen',
               'pubtype_dist', 'issue_labels_of_D_pages', 'prefixes_seen',
               'counts_by_type', 'issue_labels_adopted')

SOURCES = ['pensoft_dp_dois.json', 'publisher_dp_dois.json', 'wiley_dp_dois.json',
           'remaining_dp_dois.json', 'elsevier_fla_dois.json', 'bmc_dp_dois.json',
           'nar_d1_dp_dois.json', 'discover_dp_dois.json', 'epjds_dp_dois.json',
           'f1000_family_dp_dois.json', 'nondj_bmc_dp_dois.json',
           'nondj_others_dp_dois.json']

# ── 데이터 논문 후보 판별 (넓은 매처) ───────────────────────────────────────
# 분야별 특화 유형까지 포괄: Genome Note, Clinical Data Paper, Bio-Image Data
# Paper, Biodiversity Data Paper, Crystallographic Data Note, Benchmark Data
# Paper 등. '문헌유형 명사'와 '데이터 성격 수식어'의 조합으로 잡는다.
DOC_NOUN = r'(?:paper|papers|article|articles|note|notes|report|reports|' \
           r'descriptor|descriptors|record|records|announcement|announcements|' \
           r'release|releases|resource|resources|description|descriptions|' \
           r'compilation|compilations|series|profile|summary|collection)'

# 데이터를 가리키는 수식어 (분야 접두어 포함)
DATA_WORD = r'(?:data|dataset|datasets|database|databases|metadata|' \
            r'genome|genomic|genomics|sequence|transcriptome|proteome|' \
            r'crystal|crystallographic|structure|biodiversity|occurrence|' \
            r'specimen|survey|polling|poll|corpus|corpora|textual|' \
            r'observational|observation|monitoring|benchmark|bio-image|' \
            r'bioimage|image|imaging|cohort|registry|clinical\s+data|' \
            r'health\s+data|measurement|checklist|distribution)'

BROAD = re.compile(rf'\b{DATA_WORD}\b[\s\-–]*(?:\w+[\s\-–]+){{0,2}}\b{DOC_NOUN}\b', re.I)
SIMPLE = re.compile(rf'^\s*{DATA_WORD}\s*$', re.I)

# 명백한 비데이터 유형 (오탐 제거)
NON_DATA = re.compile(
    r'^(editorial|erratum|corrigend|correction|retraction|book\s*review|'
    r'review\s*article|reviews?|research\s*article|research|original\s*(paper|article)|'
    r'short\s*communication|commentary|comment|letter|news|index|contents|'
    r'preface|foreword|obituary|announcement\s*of|meeting|conference|'
    r'software|method|methodology|protocol|study\s*protocol|case\s*(report|study)|'
    r'brief\s*report|opinion|policy|systematic\s*review|perspective|'
    r'editorial\s*board|publisher.s\s*note|acknowledg)',
    re.I)

# 이미 채택 기준에 포함된 표준 유형 (정상 수집됨)
ADOPTED = re.compile(
    r'^\s*(data\s*(note|notes|paper|papers|article|articles|descriptor|descriptors|'
    r'report|reports|release|compilation)|database(\s*article)?s?|'
    r'dataset\s*(paper|papers|description)|metadata\s*paper|'
    r'genome\s*note|full-length\s*article|list\s*of\s*species|'
    r'notes\s*on\s*geographic\s*distribution|annotated\s*list\s*of\s*species|'
    r'distribution\s*summary|data\s*resource\s*profile|'
    r'iupac-nist\s*solubility\s*data\s*series)\s*$', re.I)


def is_candidate(label):
    t = ' '.join((label or '').split()).strip()
    if not t or len(t) > 60:
        return False
    if NON_DATA.match(t):
        return False
    return bool(BROAD.search(t) or SIMPLE.match(t))


def main():
    # 저널별: (분포 라벨 → 건수), 채택된 유형
    dist_by_journal = defaultdict(Counter)
    adopted_by_journal = defaultdict(Counter)
    src_of_journal = {}

    for fn in SOURCES:
        path = D + fn
        if not os.path.exists(path):
            continue
        try:
            data = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        for jname, v in data.items():
            if not isinstance(v, dict):
                continue
            src_of_journal.setdefault(jname, fn)
            for f in DIST_FIELDS:
                d = v.get(f)
                if isinstance(d, dict):
                    for k, n in d.items():
                        if isinstance(n, int):
                            dist_by_journal[jname][str(k)] += n
            for dp in v.get('data_papers', []):
                adopted_by_journal[jname][str(dp.get('type', ''))] += 1

    # 후보 추출
    findings = []
    for jname, dist in dist_by_journal.items():
        adopted_labels = set()
        for t in adopted_by_journal[jname]:
            adopted_labels.add(' '.join(t.split()).strip().lower())
        for label, n in dist.items():
            lab = ' '.join(label.split()).strip()
            if not is_candidate(lab):
                continue
            low = lab.lower()
            # 이미 채택된 라벨이면 제외
            if low in adopted_labels:
                continue
            if any(low in a or a in low for a in adopted_labels if a):
                continue
            findings.append({
                'journal': jname, 'label': lab, 'count': n,
                'source_file': src_of_journal.get(jname, ''),
                'already_standard': bool(ADOPTED.match(lab)),
                'adopted_types_in_journal': dict(adopted_by_journal[jname].most_common(5)),
            })

    findings.sort(key=lambda x: (-x['count'], x['journal']))

    # 라벨별 집계
    by_label = Counter()
    for f in findings:
        by_label[f['label']] += f['count']

    json.dump({'findings': findings, 'by_label': dict(by_label.most_common())},
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f'검토한 저널: {len(dist_by_journal)}종')
    print(f'미채택 데이터 유형 후보: {len(findings)}건 / 고유 라벨 {len(by_label)}종\n')
    print(f'{"라벨":<44}{"건수":>7}  저널')
    print('-' * 96)
    shown = Counter()
    for f in findings:
        if shown[f['label']] >= 3:
            continue
        shown[f['label']] += 1
        print(f'{f["label"][:42]:<44}{f["count"]:>7}  {f["journal"][:42]}')
    print(f'\n저장: {OUT}')


if __name__ == '__main__':
    main()
