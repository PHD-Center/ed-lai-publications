"""Build Prof. Edward Chia-Cheng Lai's full-CV page from his public CV.

Single self-contained HTML file — no build step, no external requests — styled to
match danielhttsai.github.io/publications (same brand tokens, year grouping,
sticky year headings, left-rule list).
"""
import json, io, re, html, os, zipfile, urllib.parse
import xml.etree.ElementTree as ET

# The CV is deliberately NOT kept in this repo. Point this at your local copy.
import sys
SRC_DOC = sys.argv[1] if len(sys.argv) > 1 else r"D:\Drive\Daniel website\Edward_Lai_CV_Public_Student_Version_Aug2026.docx"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
MON = r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# A proofread of the CV found these author-name errors, each corroborated by the
# correct spelling appearing elsewhere in the same document. "Kao-Yang" as one
# hyphenated word isn't recognised as the two-word compound surname, which broke
# the abbreviator itself, not just the spelling.
CITATION_FIXES = [
    ("Jung-Hsien Chian,", "Jung-Hsien Chiang,"),       # matches the other mention
    ("Jenni Ilomaki", "Jenni Ilomäki"),                # 3x: 7 of 10 mentions keep the diaeresis
    ("Pauline Bosco-Levy", "Pauline Bosco-Lévy"),      # matches the other mention
    ("Yea Huei Kao-Yang", "Yea-Huei Kao Yang"),        # matches the other 45+ mentions
]


def doc_paragraphs():
    """Every paragraph in word/document.xml, in document order, as plain text."""
    xml_bytes = zipfile.ZipFile(SRC_DOC).read("word/document.xml")
    body = ET.fromstring(xml_bytes).find(f"{W}body")
    out = []
    for p in body.iter(f"{W}p"):
        buf = []
        for node in p.iter():
            tag = node.tag.split("}")[-1]
            if tag == "t":
                buf.append(node.text or "")
            elif tag == "tab":
                buf.append("\t")
            elif tag == "br":
                buf.append("\n")
        out.append("".join(buf))
    return out


def between(paras, start_text, end_text):
    """Paragraphs strictly between two exact-match section headers."""
    i = next(k for k, p in enumerate(paras) if p.strip() == start_text)
    j = next(k for k, p in enumerate(paras) if p.strip() == end_text)
    return paras[i + 1:j]


def extract():
    paras = doc_paragraphs()

    stats_line = next(p for p in paras if p.startswith("Scopus metrics"))
    metric = re.search(r"([\d,]+)\s*indexed documents.*?([\d,]+)\s*citations.*?"
                       r"h-index\s*(\d+).*?impact\s*([\d.]+).*?collaboration\s*([\d.]+)%",
                       stats_line)
    stats = dict(zip(("papers", "citations", "hindex", "fwci", "intl"), metric.groups()))

    complete = between(paras, "* Indicates a corresponding author.",
                       "SELECTED INVITED AND AWARD LECTURES")
    complete = [c for c in complete if c.strip()]
    assert len(complete) == int(stats["papers"].replace(",", "")), \
        f"expected {stats['papers']} papers, found {len(complete)} paragraphs"

    def fix(c):
        for find, repl in CITATION_FIXES:
            c = c.replace(find, repl)
        return c

    def year_of(c):
        cands = []
        for m in re.finditer(r"(?<![-–:])\b((?:19|20)\d{2})\b(?!\s*[-–])", c):
            if re.match(r"\s*(?:" + MON + r"|[;:]|\.?\s*$)", c[m.end():m.end() + 12]):
                cands.append(m.group(1))
        return cands[-1] if cands else ""

    out = []
    for k, c in enumerate(complete, 1):
        c = re.sub(r"\s+", " ", fix(c)).strip()
        out.append({"n": k, "citation": c, "year": year_of(c)})

    for find, _ in CITATION_FIXES:
        if not any(find in p for p in paras):
            print(f"  WARNING: citation fix target not found anywhere: {find!r}")

    return stats, out

# ── Author names ──────────────────────────────────────────────────────────────
# The CV writes authors out in full, inconsistently: the same person appears as
# "Shih-Chieh Shao", "Shih Chieh Shao" and "Shieh-Chieh Shao". Every author is
# rewritten to the convention used on danielhttsai.github.io — surname followed
# by initials, "Lai ECC" — which also collapses those variants onto one form.
# Only the author block is touched; title, journal, date, IF and ranking are
# reproduced exactly as the CV has them.

PARTICLE = {"van", "von", "de", "der", "den", "del", "della", "di", "da",
            "dos", "du", "la", "le", "el", "bin", "binti", "al"}

# Surnames of two words. Without this list the first word would be read as a
# given name: "Hsin-Yu Fan Chiang" would become "Chiang HYF" instead of
# "Fan Chiang HY". Confirmed against the publisher-deposited family/given split
# in the RIS records on Daniel's own site ("Fan Chiang, Hsin-Yu").
COMPOUND_SURNAMES = {"kao yang", "fan chiang"}

# The CV reverses this surname once, in a single entry. Both spellings are the
# same person, so both map to the same output.
SURNAME_ALIASES = {"yang kao": "Kao Yang"}

# Two names lost their space in the CV. Worth correcting there too.
MALFORMED = {"Chih-HungChen": "Chih-Hung Chen", "Yu-WeiChen": "Yu-Wei Chen"}


def split_authors(c):
    """Split a citation into (author block, everything else).

    The naive "text before the first '. '" fails on 11 entries, because dotted
    initials sit inside names — "J. Simon Bell", "Philip C. M. Au". Two
    independent boundary rules are computed and the earlier one wins, because
    each covers the other's failure:

      (a) the first '. ' whose preceding token is a real word rather than a bare
          initial — needed for an all-Title-Case title ("Look-Alike Medication
          Packages and Patient Safety") that contains no lower-case word;
      (b) the last dotted token before the title's first lower-case word —
          needed when the author list ends on an initial ("Pratt Nicole L.
          Suitability of databases...").
    """
    toks = c.split(" ")
    a = None
    for i, t in enumerate(toks[:-1]):
        if t.endswith(".") and len(t.rstrip(".").rstrip("*")) > 1 and toks[i + 1][:1].isupper():
            a = i
            break
    b = low = None
    for i, t in enumerate(toks):
        w = re.sub(r"^[^\w]+", "", t)
        if w[:1].islower() and w.lower().strip(".,;:") not in PARTICLE and w.lower() != "and":
            low = i
            break
    if low is not None:
        for j in range(low - 1, -1, -1):
            if toks[j].endswith("."):
                b = j
                break
    cands = [x for x in (a, b) if x is not None]
    if not cands:
        return c, ""
    cut = min(cands)
    return " ".join(toks[:cut + 1]).rstrip("."), " ".join(toks[cut + 1:])


def split_names(block):
    """Author lists separate on commas, and the last pair on 'and' or '&'."""
    out = []
    for chunk in block.split(","):
        for part in re.split(r"\s+(?:and|&)\s+", chunk):
            part = part.strip()
            if part:
                out.append(part)
    return out


def abbrev(name):
    """One author -> 'Surname II', preserving a trailing corresponding-author *."""
    stars = re.search(r"\*+$", name.strip())
    stars = stars.group(0) if stars else ""
    n = MALFORMED.get(name.strip().rstrip("*"), name.strip().rstrip("*")).strip()
    n = re.sub(r"\s+", " ", n)
    if not n:
        return name

    toks = n.split(" ")
    # Compound surname (two trailing words), checked before the default rule.
    if len(toks) >= 3:
        tail = " ".join(toks[-2:]).lower().replace(".", "")
        alias = SURNAME_ALIASES.get(tail)
        if alias or tail in COMPOUND_SURNAMES:
            surname = alias or " ".join(w.capitalize() if w.islower() else w for w in toks[-2:])
            given = toks[:-2]
            return surname + " " + "".join(w[0].upper() for t in given
                                           for w in re.split(r"[-\s.]", t) if w) + stars
    surname = toks[-1]
    given = toks[:-1]
    initials = "".join(w[0].upper() for t in given for w in re.split(r"[-\s.]", t) if w)
    return (surname + (" " + initials if initials else "")) + stars


LAI = re.compile(r"^Lai ECC\**$")


def cite_html(c):
    """Rewrite the author block to 'Surname II', then escape and bold Prof. Lai."""
    block, rest = split_authors(c)
    names = split_names(block)
    if not names or not rest:
        return html.escape(c)          # unparseable: reproduce verbatim
    rebuilt = []
    for n in names:
        a = abbrev(n)
        e = html.escape(a)
        rebuilt.append(f"<strong>{e}</strong>" if LAI.match(a) else e)
    return ", ".join(rebuilt) + ". " + html.escape(rest)


def author_map(pubs):
    """Every original name and what it became — written out for review."""
    seen = {}
    for p in pubs:
        block, _ = split_authors(p["citation"])
        for n in split_names(block):
            key = n.strip().rstrip("*")
            seen.setdefault(key, [abbrev(key), 0])
            seen[key][1] += 1
    return seen



# ── Full CV, beyond the publication list ────────────────────────────────────
# Transcribed from Edward_Lai_CV_Public_Student_Version_Aug2026.docx, the CV's own
# public-facing full version (it is what a proofread of the CV was run against).
# Two changes Prof. Lai asked for directly, neither on the CV itself: his 2025
# ISPE Spotlight Poster Award goes under Daniel's own trainee-achievement line
# (it's Daniel's award, not Prof. Lai's), and Kevin Yi-Chen Liao's 2025 ACPE
# Rising Star line is dropped at his request. Kevin's surname is "Liao"; the CV
# spells it "Liou" throughout -- Prof. Lai confirmed the correct spelling directly.
# One typo is fixed here that the CV proofread caught: "and it applications" ->
# "and its applications" in the 2024 case-crossover workshop lecture.

PROFILE = {
    "tagline": "Pharmacist and pharmacoepidemiologist specializing in causal inference, medication safety and effectiveness, and federated multi-database research across health systems.",
    "orcid": "0000-0002-5852-7652",
    "expertise": [
        "Causal inference", "Dynamic treatment strategies and time-related bias",
        "Comparative effectiveness and medication safety", "Complex treatment decisions and evidence-limited populations",
        "Self-controlled designs", "Linked claims, electronic health records, and registry data studies",
        "Common-protocol and federated multi-database studies", "Transportability and cross-regional validation",
    ],
    "academic": [
        ("2023–Present", "Professor, School of Pharmacy, College of Medicine, National Cheng Kung University, Tainan, Taiwan"),
        ("2020–2023", "Associate Professor, School of Pharmacy, College of Medicine, National Cheng Kung University, Tainan, Taiwan"),
        ("2016–2020", "Assistant Professor, School of Pharmacy, College of Medicine, National Cheng Kung University, Tainan, Taiwan"),
        ("2013–2015", "Research Fellow, Duke Clinical Research Institute, Duke University School of Medicine, Durham, North Carolina, USA"),
    ],
    "education": [
        ("2010–2015", "Doctor of Philosophy (PhD), Institute of Clinical Pharmacy and Pharmaceutical Sciences, College of Medicine, National Cheng Kung University, Tainan, Taiwan"),
        ("2008–2010", "Master of Clinical Pharmacy (MClinPharm), Institute of Clinical Pharmacy, College of Medicine, National Cheng Kung University, Tainan, Taiwan"),
        ("2003–2008", "Bachelor of Science in Pharmacy, School of Pharmacy, China Medical University, Taichung, Taiwan"),
    ],
    "leadership": [
        ("2023–Present", "Founder and Director, Population Health Data Center (PHDc), National Cheng Kung University. Founded the center in August 2023 and was formally appointed Director in May 2024; leads a multidisciplinary research and training platform of approximately 20 researchers and staff"),
        ("2024–2026", "Division Head, Institutional Research Division, Office of Research and Development, National Cheng Kung University"),
        ("2024–2026", "Executive Secretary, Sustainable Development Committee, National Cheng Kung University"),
        ("2025–Present", "Board Director, Academic (Asia/Pacific), International Society for Pharmacoepidemiology (ISPE)"),
        ("2024–Present", "Educational Lead, Asian Pharmacoepidemiology Network (AsPEN)"),
        ("2023–Present", "Member, International Affairs Committee, Pharmaceutical Society of Taiwan"),
        ("2023–Present", "Member, Academic Development Committee, Pharmaceutical Society of Taiwan"),
        ("2022–Present", "Advisory Expert, Tainan City Drug Abuse Prevention Center"),
        ("2016–2018", "Chair, Asian Pharmacoepidemiology Network (AsPEN)"),
    ],
    "editor": [
        ("2026–Present", "Associate Editor, Journal of Food and Drug Analysis"),
        ("2013–Present", "Associate Editor, Pharmacoepidemiology and Drug Safety"),
    ],
    "awards": [
        ("2025", "21st Tien-Te Lee Youth Medical Science and Technology Award, Tien-Te Lee Biomedical Foundation"),
        ("2024", "Outstanding Research Award, National Science and Technology Council, Taiwan"),
        ("2024", "Teaching Excellence Award, National Cheng Kung University"),
        ("2024", "Best Paper Award, Humanities and Health Care Category, College of Medicine, National Cheng Kung University"),
        ("2024", "International Outstanding Young Scholar Research Grant, 2030 Cross-Generation Young Scholars Program"),
        ("2023", "K. T. Li Research Award, National Cheng Kung University"),
        ("2023", "Fellow (FISPE), International Society for Pharmacoepidemiology"),
        ("2020, 2022, 2024", "International Top Journal Awards, National Cheng Kung University"),
        ("2021–2024", "Cheng Hsing Outstanding Paper Awards, Cheng Hsing Medical Foundation; received in four consecutive years"),
        ("2022", "Best Paper Award, Clinical Medicine Category, College of Medicine, National Cheng Kung University"),
        ("2022", "Teaching Excellence Award, University Social Responsibility Category, National Cheng Kung University"),
        ("2020", "Anti-Drug Abuse Contribution Award, Tainan City Government"),
        ("2020", "Teaching Excellence Award, College of Medicine, National Cheng Kung University"),
        ("2019", "Outstanding Mentor Award, College of Medicine, National Cheng Kung University"),
    ],
    "lectures": [
        ("2026", "Building Decision-Grade Evidence from Real-World Data: Methods, Platforms, and Future Applications. Invited annual meeting opening lecture, Taiwan Medical Library Association 2026 Annual Meeting and 48th Annual Conference of Medical Library Professionals, Tainan, Taiwan, August 19."),
        ("2026", "Causal Inference in Real-World Data: Design, Methods, and Sensitivity Analyses. Full-day invited lecture, Health Data Research Center, National Taiwan University, Taipei, Taiwan, January 9."),
        ("2025", "Integrating Pharmaceutical Sciences and Real-World Data to Advance Global Sustainable Development. Outstanding Research Award Lecture, Seventh Taiwan Joint Conference on Pharmacy, Taiwan, November 23."),
        ("2025", "Real-World Evidence and Research Opportunities Using a Multi-Center, Million-Patient Electronic Health Record Database. All-hospital invited lecture, Keelung Chang Gung Memorial Hospital, Keelung, Taiwan, July 11."),
        ("2024", "Lessons from Nature Medicine: Finding Your “Somersault Cloud” to Travel the World. Invited closing lecture, Sixth Taiwan Joint Conference on Pharmacy, Taiwan, November 17."),
        ("2024", "Case-Crossover Study and its Applications. Full-day invited workshop, Clinical Pharmacy Research Forum, Taiwan Society of Health-System Pharmacists and Linkou Chang Gung Memorial Hospital, Taoyuan, Taiwan, January 27."),
    ],
    "mentoring_record": "Direct mentoring experience includes 20 MS students, 12 PhD students, four postdoctoral fellows, 10 clinical fellows across multiple specialties, three statistical analysts, and four visiting students (two from Thailand and two from Hong Kong). Mentoring takes place within multidisciplinary teams spanning clinical question development, study design, analysis, interpretation, and scientific communication. Selected career outcomes include Shih-Chieh Shao (Principal Data Scientist, Roche Taiwan) and Steven Chin-Yao Shen (Data Scientist, Amgen's global headquarters).",
    "trainee_awards": [
        ("2026", "ISPE Stanley A. Edlavitch Award, Third Place", "Daniel Hsiang-Te Tsai"),
        ("2026", "NCKU-Osaka University Joint Research Day Outstanding Poster Award", "Kevin Yi-Chen Liao"),
        ("2025", "ISPE Spotlight Poster Award", "Daniel Hsiang-Te Tsai"),
        ("2025", "Overseas Research Fellowship for Postdoctoral Scholars in Sustainable Development, Foundation for the Advancement of Outstanding Scholarship", "Miyuki Hsing-Chun Hsieh"),
        ("2025", "NCKU Research Day Oral Competition, First Prize", "Daniel Hsiang-Te Tsai"),
        ("2025", "NCKU Research Day Oral Competition, Second Prize", "Chris Tzu-Ting Su"),
        ("2025", "NCKU College of Medicine Summer Research Program, First Prize", "Vincent Ping-Sheng Chou"),
        ("2024–2025", "Included in the Stanford/Elsevier World's Top 2% Scientists list", "Shih-Chieh Shao"),
        ("2024", "NCKU PhD Student and Postdoctoral Research Competition Award", "Miyuki Hsing-Chun Hsieh"),
        ("2024", "ISPE Most Highly Rated Methods Abstract Submitted by a Student", "Michael Chun-Yuan Cheng"),
        ("2024", "ISPE Stanley A. Edlavitch Award, First Place", "Chris Tzu-Ting Su"),
        ("2024", "16th Asian Conference on Pharmacoepidemiology Rising Star Award", "Albert Tzu-Ming Chuang"),
        ("2024", "NCKU College of Medicine Summer Research Program, Second Prize", "Maddie Chen-Syuan Ma"),
        ("2023", "15th Asian Conference on Pharmacoepidemiology Rising Star Award", "Daniel Hsiang-Te Tsai"),
        ("2023", "NCKU PhD Student and Postdoctoral Research Competition Award", "Steven Chin-Yao Shen"),
        ("2023", "NCKU Research Day Poster Competition, Big Data Analysis Group, Second Prize", "Steven Chin-Yao Shen"),
        ("2023", "NCKU College of Medicine Summer Research Program, Outstanding Award", "Kevin Yi-Chen Liao"),
        ("2023", "NCKU College of Medicine Summer Research Program, Second Prize", "Vincent Ping-Sheng Chou"),
        ("2021", "ISPE Andrew McAfee Award", "Steven Chin-Yao Shen"),
        ("2021", "13th Asian Conference on Pharmacoepidemiology Rising Star Award", "Shih-Chieh Shao"),
    ],
    "courses": [
        ("Pharmacotherapy", "2016–Present", "PharmD program; 8 credits",
         "Integrates pathophysiology and pharmacotherapeutic management across major clinical specialties and prepares students for advanced clinical training."),
        ("Evidence-Based Medicine and Study Design", "2016–Present", "MS and PhD; 2 credits",
         "Introduces evidence-based medicine, meta-analysis, cohort studies, and case-control studies as a methodological foundation for pharmacoepidemiologic research."),
        ("Pharmacoepidemiology", "2016–Present", "MS and PhD; 2 credits",
         "Covers major study designs and methods, including propensity scores, target trial emulation, self-controlled designs, and counterfactual reasoning."),
        ("Secondary Data Management Using SAS", "2016–Present", "MS and PhD; 2 credits",
         "Develops skills in selecting, managing, and analyzing secondary data through hands-on SAS training using descriptive and inferential methods."),
        ("Advanced Pharmacoepidemiology", "2016–Present", "PharmD, MS, PhD, and professional learners; 2 credits",
         "Examines advanced causal methods, including time-related biases, competing risks, clone-censor-weight methods, and sequential target trial emulation. Offered annually for 10 years, with approximately 20 learners per year."),
        ("Seminar in Pharmacoepidemiology", "2016–Present", "PharmD, MS, PhD, and professional learners; 2 credits",
         "Builds logical reasoning, critical appraisal, presentation, and skills in developing research questions and projects through literature review, group discussion, and iterative feedback. Offered annually for 10 years, with approximately 20 learners per year."),
    ],
    # (group heading, [citation text exactly as in the complete list, used to look up DOI/PMID/JCR])
    "representative": [
        ("Complex Treatment Decisions and Evidence-Limited Populations", [
            "Yu Yang, Chin-Yao Shen, Michael Chun-Yuan Cheng, Wei Kang, Philip C M Au, Vincent K C Yan, Huei-Kai Huang, Chun Ka Wong, Kai Hang Yiu, Hung-Fat Tse, Ching-Lung Cheung, Timothy H Rainer, Bryan P Yan, David C W Siu, Ian Chi Kei Wong, Edward Chia-Cheng Lai*, Esther W Y Chan*. Real-World Effectiveness and Safety of Direct Oral Anticoagulants Versus Warfarin in Patients With Atrial Fibrillation and Mitral Stenosis: A Target Trial Emulation. Ann Intern Med. 2026 Aug 11.",
            "Brian Meng-Hsun Li, Shyh-Yuh Wei, Ming-Ta Chuang, Edward Chia-Cheng Lai*. Benzodiazepine Use in Pregnancy and the Risk of Pregnancy Outcomes. JAMA Intern Med. 2026;186(2):215–223.",
            "Ming-Jen Tsai, Chris Tzu-Ting Su, Sheng-Feng Sung, Hsin-Yi Yang, Michael Chun-Yuan Cheng, Albert Tzu-Ming Chuang, Shih-Chieh Shao, Edward Chia-Cheng Lai*. Transient anticholinergic burden and out-of-hospital cardiac arrest: a case-crossover study. Eur Heart J. 2025;46(47):5143–5156.",
            "Adrienne YL Chan, Le Gao, Miyuki Hsing-Chun Hsieh, Lars J Kjerpeseth, Raquel Avelar, Tobias Banaschewski, Amy Hai Yan Chan, David Coghill, Jacqueline M Cohen, Mika Gissler, Jeff Harrison, Patrick Ip, Øystein Karlstad, Wallis CY Lau, Maarit K Leinonen, Wing Cheong Leung, Tzu-Chi Liao, Johan Reutfors, Shih-Chieh Shao, Emily Simonoff, Kathryn Choon Beng Tan, Katja Taxis, Andrew Tomlin, Carolyn E Cesta*, Edward Chia-Cheng Lai*, Helga Zoega*, Kenneth KC Man*, Ian CK Wong*. Maternal diabetes and risk of attention-deficit/hyperactivity disorder in offspring in a multinational cohort of 3.6 million mother-child pairs. Nat Med. 2024;30(5):1416–1423.",
            "Grace Hsin-Min Wang, Kenneth K C Man, Wei-Hung Chang, Tzu-Chi Liao, Edward Chia-Cheng Lai*. Use of antipsychotic drugs and cholinesterase inhibitors and risk of falls and fractures: self-controlled case series. BMJ. 2021;374:n1925.",
        ]),
        ("Methodological Innovation", [
            "Wei-Ching Huang, Edward Chia-Cheng Lai*. Future-case control crossover analysis for adjusting bias in case crossover studies. BMJ. 2023;382:p2136.",
            "Wei-Ching Huang, Avery Shuei-He Yang, Daniel Hsiang-Te Tsai, Shih-Chieh Shao, Swu-Jane Lin, Edward Chia-Cheng Lai*. Association between recently raised anticholinergic burden and risk of acute cardiovascular events: nationwide case-case-time-control study. BMJ. 2023;382:e076045.",
            "Edward Chia-Cheng Lai, Nicole Pratt, Cheng-Yang Hsieh, Swu-Jane Lin, Anton Pottegård, Elizabeth E. Roughead*, Yea-Huei Kao Yang*, Jesper Hallas*. Sequence symmetry analysis in pharmacovigilance and pharmacoepidemiologic studies. Eur J Epidemiol. 2017;32(7):567–582.",
        ]),
        ("Multinational and Distributed Evidence Networks", [
            "Daniel Hsiang-Te Tsai, J Simon Bell, Shahab Abtahi, Brenda N Baak, Marloes T Bazelier, Ruth Brauer, Adrienne Y L Chan, Esther W Chan, Haoqian Chen, Celine S L Chui, Sharon Cook, Stephen Crystal, Poonam Gandhi, Sirpa Hartikainen, Frederick K Ho, Shao-Ti Hsu, Jenni Ilomäki, Ju Hwan Kim, Olaf H Klungel, Marjaana Koponen, Wallis C Y Lau, Kui Kai Lau, Terry Y S Lum, Hao Luo, Kenneth K C Man, Jill P Pell, Soko Setoguchi, Shih-Chieh Shao, Chin-Yao Shen, Ju-Young Shin, Patrick C Souverein, Anna-Maija Tolppanen, Li Wei, Ian C K Wong, Edward Chia-Cheng Lai*. Cross-Regional Data Initiative for the Assessment and Development of Treatment for Neurological and Mental Disorders. Clin Epidemiol. 2023;15:1241–1252.",
            "Sudha R Raman, Kenneth K C Man, Shahram Bahmanyar, Anick Berard, Scott Bilder, Takoua Boukhris, Greta Bushnell, Stephen Crystal, Kari Furu, Yea-Huei Kao Yang, Øystein Karlstad, Helle Kieler, Kiyoshi Kubota, Edward Chia-Cheng Lai, Jaana E Martikainen, Géric Maura, Nicholas Moore, Dolores Montero, Hidefumi Nakamura, Anke Neumann, Virginia Pate, Anton Pottegård, Nicole L Pratt, Elizabeth E Roughead, Diego Macias Saint-Gerons, Til Stürmer, Chien-Chou Su, Helga Zoega, Miriam C J M Sturkenboom, Esther W Chan, David Coghill, Patrick Ip, Ian C K Wong*. Trends in attention-deficit hyperactivity disorder medication use: a retrospective observational study using population-based databases. Lancet Psychiatry. 2018;5(10):824–835.",
            "Edward Chia-Cheng Lai, Patrick Ryan, Yinghong Zhang, Martijn Schuemie, N Chantelle Hardy, Yukari Kamijima, Shinya Kimura, Kiyoshi Kubota, Kenneth Kc Man, Soo Yeon Cho, Rae Woong Park, Paul Stang, Chien-Chou Su, Ian CK Wong, Yea-Huei Yang Kao, Soko Setoguchi*. Applying a common data model to Asian databases for multinational pharmacoepidemiologic studies: opportunities and challenges. Clin Epidemiol. 2018;10:875–885.",
            "Edward Chia-Cheng Lai, Kenneth K C Man, Nathorn Chaiyakunapruk, Ching-Lan Cheng, Hsu-Chih Chien, Celine S L Chui, Piyameth Dilokthornsakul, N Chantelle Hardy, Cheng-Yang Hsieh, Chung Y Hsu, Kiyoshi Kubota, Tzu-Chieh Lin, Yanfang Liu, Byung Joo Park, Nicole Pratt, Elizabeth E Roughead, Ju-Young Shin, Sawaeng Watcharathanakij, Jin Wen, Ian C K Wong, Yea-Huei Kao Yang, Yinghong Zhang, Soko Setoguchi*. Brief Report: Databases in the Asia-Pacific Region: The Potential for a Distributed Network Approach. Epidemiology. 2015;26(6):815–820.",
        ]),
    ],
}


def timeline_html(rows):
    return "".join(
        f'<li><span class="yr2">{html.escape(y)}</span><span class="tx">{html.escape(t)}</span></li>'
        for y, t in rows)


def load_ids():
    """DOI / PubMed / PMC identifiers resolved by resolve_ids.py, if it has run.

    The CV carries none, so they are looked up separately and cached. A paper with
    no confident match simply gets no links rather than a guessed one.
    """
    p = os.path.join(OUT_DIR, "ids.json")
    if not os.path.exists(p):
        return {}
    return json.load(io.open(p, encoding="utf-8"))


JCR_YEAR = 2025


def load_jcr():
    """journal title per paper, and title -> JCR abbreviation.

    JCR's profile URL accepts only its own abbreviation, never the journal name;
    a title yields a page that renders but shows every metric as N/A. Papers whose
    journal has no confirmed abbreviation get no JCR link.
    """
    def rd(name):
        p = os.path.join(OUT_DIR, name)
        return json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {}
    per_paper = rd("journals.json")
    abbrev = {k: v for k, v in rd("jcr-journals.json").items() if not k.startswith("_")}
    return per_paper, abbrev


def build():
    stats, pubs = extract()
    ids = load_ids()
    jrn, jcr_abbrev = load_jcr()
    for p in pubs:
        p.update({k: v for k, v in (ids.get(str(p["n"])) or {}).items()
                  if k in ("doi", "pmid", "pmcid")})
        jt = (jrn.get(str(p["n"])) or {}).get("title", "")
        p["journalTitle"] = jt
        p["jcr"] = jcr_abbrev.get(jt, "")
    for p in pubs:
        # An asterisk on any spelling of his name marks him corresponding; the
        # abbreviation carries the asterisk through, so test the rewritten form.
        block, _ = split_authors(p["citation"])
        p["corresponding"] = any(abbrev(n).startswith("Lai ECC") and abbrev(n).endswith("*")
                                 for n in split_names(block))
    years = sorted({p["year"] for p in pubs}, reverse=True)

    tags_html = "".join(f"<span>{html.escape(t)}</span>" for t in PROFILE["expertise"])
    academic_html = timeline_html(PROFILE["academic"])
    education_html = timeline_html(PROFILE["education"])
    leadership_html = timeline_html(PROFILE["leadership"])
    editor_html = timeline_html(PROFILE["editor"])
    awards_html = timeline_html(PROFILE["awards"])
    lectures_html = timeline_html(PROFILE["lectures"])
    trainee_html = "".join(
        f'<li><span class="yr2">{html.escape(y)}</span><span class="tx">{html.escape(t)}'
        f' <span class="who2">— {html.escape(who)}</span></span></li>'
        for y, t, who in PROFILE["trainee_awards"])
    courses_html = "".join(
        f'<div class="course"><h3>{html.escape(title)} <span class="cyrs">{html.escape(years_)}</span></h3>'
        f'<p class="cred">{html.escape(cred)}</p><p>{html.escape(desc)}</p></div>'
        for title, years_, cred, desc in PROFILE["courses"])

    def pub_li(p):
        # Impact factor and category ranking are deliberately not shown.
        meta = []
        doi, pmid, pmcid = p.get("doi", ""), p.get("pmid", ""), p.get("pmcid", "")
        if pmcid:
            meta.append(f'<a class="ft" href="https://pmc.ncbi.nlm.nih.gov/articles/{html.escape(pmcid)}/"'
                        f' target="_blank" rel="noopener" title="Free full text on PubMed Central">Full text &#8599;</a>')
        elif pmid:
            meta.append(f'<a class="ft" href="https://pubmed.ncbi.nlm.nih.gov/{html.escape(pmid)}/"'
                        f' target="_blank" rel="noopener" title="Abstract on PubMed">PubMed &#8599;</a>')
        if doi:
            meta.append(f'<a class="doi" href="https://doi.org/{html.escape(doi)}"'
                        f' target="_blank" rel="noopener">DOI &#8599;</a>')
            meta.append(f'<button type="button" class="cite-btn" data-doi="{html.escape(doi, quote=True)}"'
                        f' title="Download a RIS file for EndNote / Zotero / Mendeley">&#10697; Cite</button>')
        if p.get("jcr"):
            meta.append(
                '<a class="doi" target="_blank" rel="noopener"'
                f' title="{html.escape(p["journalTitle"], quote=True)} &mdash; impact factor on'
                ' Journal Citation Reports (needs Web of Science access)"'
                f' href="https://jcr.clarivate.com/jcr-jp/journal-profile?journal='
                f'{urllib.parse.quote(p["jcr"])}&amp;year={JCR_YEAR}">JCR &#8599;</a>')
        if p["corresponding"]:
            meta.append('<span class="corr">Corresponding author</span>')
        if pmcid:
            meta.append('<span class="oa">Open access</span>')
        return (
            f'<li class="pub{" corr-pub" if p["corresponding"] else ""}" '
            f'data-t="{html.escape(p["citation"].lower(), quote=True)}">'
            f'<p class="cite">{cite_html(p["citation"])}</p>'
            + (f'<div class="meta">{"".join(meta)}</div>' if meta else "")
            + "</li>")

    sections = []
    for y in years:
        items = [p for p in pubs if p["year"] == y]
        rows = "".join(pub_li(p) for p in items)
        sections.append(
            f'<section class="yr" data-year="{y}">'
            f'<h2>{y} <span class="ycount">{len(items)}</span></h2>'
            f'<ol class="list">{rows}</ol></section>')

    # Representative Publications quotes the same citations as the complete list,
    # minus a trailing "doi:..." a few of them carry there, so each one is looked
    # up (doi-suffix-insensitive) to reuse its resolved DOI / PMID / JCR links
    # rather than re-resolving them.
    def norm_cite(c):
        return re.sub(r"\s+doi:\S+\s*$", "", c).strip()

    by_citation = {norm_cite(p["citation"]): p for p in pubs}
    rep_groups = []
    for label, citations in PROFILE["representative"]:
        rows = []
        for c in citations:
            c_fixed = re.sub(r"\s+", " ", c).strip()
            for find, repl in CITATION_FIXES:
                c_fixed = c_fixed.replace(find, repl)
            p = by_citation.get(norm_cite(c_fixed))
            if not p:
                print(f"  WARNING: representative-publication citation not found in complete list: {c_fixed[:70]!r}")
                continue
            rows.append(pub_li(p))
        rep_groups.append(
            f'<h3 class="subhead">{html.escape(label)}</h3><ol class="list">{"".join(rows)}</ol>')
    representative_html = "".join(rep_groups)

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Edward Chia-Cheng Lai — Curriculum Vitae</title>
<meta name="description" content="Curriculum vitae of Edward Chia-Cheng Lai, Professor, School of Pharmacy, National Cheng Kung University, and Director of the Population Health Data Center (PHDc): research profile, positions, leadership, editor experience, awards, teaching, mentoring, and {stats['papers']} peer-reviewed publications." />
<meta property="og:title" content="Edward Chia-Cheng Lai — Curriculum Vitae" />
<meta property="og:description" content="Research profile, positions, leadership, awards, teaching, mentoring, and {stats['papers']} peer-reviewed publications." />
<meta property="og:type" content="profile" />
<style>
  :root {{
    --brand-50:#ebf3f0; --brand-100:#c8dfd8; --brand-500:#3d736a;
    --brand-600:#2e5a52; --brand-700:#21443e; --accent:#458557;
    --ink:#0f172a; --body:#334155; --muted:#64748b; --line:#e2e8f0;
  }}
  * {{ box-sizing:border-box; }}
  html {{ scroll-behavior:smooth; }}
  @media (prefers-reduced-motion:reduce) {{ html {{ scroll-behavior:auto; }} }}
  body {{ margin:0; background:#fff; color:var(--body);
    font-family:"Inter",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
    -webkit-font-smoothing:antialiased; }}
  h1,h2,h3 {{ font-weight:800; color:var(--ink); }}
  a {{ color:var(--brand-600); }}

  header.hero {{ background:linear-gradient(135deg,var(--brand-50),#fff 60%,rgba(200,223,216,.4));
    border-bottom:1px solid var(--line); }}
  .wrap {{ max-width:56rem; margin:0 auto; padding:0 1.5rem; }}
  .hero .wrap {{ padding-top:3rem; padding-bottom:3rem; }}
  .eyebrow {{ text-transform:uppercase; letter-spacing:.14em; font-size:.72rem;
    font-weight:700; color:var(--brand-600); margin:0 0 .6rem; }}
  h1 {{ font-size:clamp(1.9rem,4vw,2.6rem); margin:0; letter-spacing:-.02em; }}
  .who {{ margin:.85rem 0 0; font-size:1.02rem; line-height:1.6; color:var(--body); max-width:46rem; }}
  .who strong {{ color:var(--ink); font-weight:650; }}

  .stats {{ display:flex; flex-wrap:wrap; gap:.35rem 2rem; align-items:baseline;
    border-bottom:1px solid var(--line); padding-bottom:1.4rem; margin:2.5rem 0 1.1rem;
    font-size:.9rem; color:var(--muted); }}
  .stats b {{ color:var(--brand-700); font-size:1.18rem; font-weight:800;
    font-variant-numeric:tabular-nums; }}
  .legend {{ font-size:.78rem; color:var(--muted); margin:0 0 1.6rem; line-height:1.7; }}
  .legend .dot {{ display:inline-block; width:.5rem; height:.5rem; border-radius:50%;
    background:var(--accent); margin-right:.35rem; vertical-align:middle; }}
  .sep {{ margin:0 .7rem; color:#cbd5e1; }}

  .tools {{ display:flex; gap:.75rem; flex-wrap:wrap; align-items:center; margin-bottom:2rem; }}
  #q {{ flex:1 1 18rem; min-width:0; padding:.6rem .85rem; font:inherit; font-size:.92rem;
    border:1px solid #cbd5e1; border-radius:.6rem; color:var(--ink); }}
  #q:focus {{ outline:none; border-color:var(--brand-500); box-shadow:0 0 0 3px rgba(61,115,106,.15); }}
  #count {{ font-size:.85rem; color:var(--muted); font-variant-numeric:tabular-nums; }}

  section.yr {{ margin-bottom:2.6rem; }}
  section.yr h2 {{ font-size:1.22rem; color:var(--brand-700); margin:0 0 1rem;
    position:sticky; top:0; background:rgba(255,255,255,.93);
    backdrop-filter:blur(6px); padding:.45rem 0; z-index:2; }}
  .ycount {{ font-size:.72rem; font-weight:700; color:var(--brand-600);
    background:var(--brand-50); border-radius:999px; padding:.15rem .55rem;
    vertical-align:.18em; margin-left:.4rem; }}
  ol.list {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:1.15rem; }}
  li.pub {{ border-left:2px solid var(--line); padding-left:1rem; }}
  li.corr-pub {{ border-left-color:var(--brand-600); }}
  .cite {{ margin:0; font-size:.9rem; line-height:1.65; }}
  .cite strong {{ color:var(--ink); font-weight:700; }}
  .meta {{ margin-top:.45rem; display:flex; flex-wrap:wrap; gap:.35rem .85rem; align-items:center;
    font-size:.75rem; }}
  .meta a, .cite-btn {{ text-decoration:none; }}
  .meta a:hover, .cite-btn:hover {{ text-decoration:underline; }}
  .ft {{ font-weight:700; color:var(--brand-600); }}
  .doi {{ color:var(--muted); }}
  .doi:hover {{ color:var(--brand-600); }}
  .cite-btn {{ font:inherit; font-size:.75rem; font-weight:700; color:var(--brand-600);
    background:none; border:0; padding:0; cursor:pointer; }}
  .cite-btn[disabled] {{ opacity:.5; cursor:default; text-decoration:none; }}
  .oa {{ color:var(--accent); font-weight:600; }}
  .corr {{ font-weight:700; text-transform:uppercase; letter-spacing:.06em;
    color:var(--accent); }}

  footer {{ border-top:1px solid var(--line); margin-top:3rem; }}
  footer .wrap {{ padding-top:1.6rem; padding-bottom:2.5rem; font-size:.8rem; color:var(--muted); }}
  .none {{ display:none; }}
  #empty {{ display:none; color:var(--muted); font-size:.9rem; padding:1rem 0; }}

  nav.jump {{ display:flex; flex-wrap:wrap; gap:.3rem 1.1rem; margin-top:1.4rem; }}
  nav.jump a {{ font-size:.82rem; font-weight:600; color:var(--brand-600); text-decoration:none; }}
  nav.jump a:hover {{ text-decoration:underline; }}

  section.block {{ margin-bottom:2.8rem; scroll-margin-top:1rem; }}
  section.block h2 {{ font-size:1.22rem; color:var(--brand-700); margin:0 0 1.1rem; }}
  .bio p {{ margin:0 0 .9rem; line-height:1.7; font-size:.93rem; }}
  .bio p:last-child {{ margin-bottom:0; }}
  .tags {{ display:flex; flex-wrap:wrap; gap:.4rem; }}
  .tags span {{ background:var(--brand-50); color:var(--brand-700); font-size:.78rem;
    font-weight:600; padding:.3rem .65rem; border-radius:999px; }}

  ul.timeline {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:.7rem; }}
  ul.timeline li {{ display:flex; gap:1.1rem; font-size:.9rem; line-height:1.55; }}
  ul.timeline .yr2 {{ flex:0 0 8.5rem; color:var(--muted); font-variant-numeric:tabular-nums;
    font-weight:700; font-size:.82rem; padding-top:.1rem; }}
  ul.timeline .tx {{ flex:1; color:var(--body); }}
  ul.timeline .who2 {{ color:var(--muted); font-size:.85rem; }}
  h3.subhead {{ font-size:.78rem; text-transform:uppercase; letter-spacing:.08em;
    color:var(--muted); margin:1.3rem 0 .7rem; }}
  h3.subhead:first-child {{ margin-top:0; }}

  #teaching .bio-p {{ margin:0 0 1.6rem; line-height:1.7; font-size:.93rem; color:var(--body); }}
  .course {{ border-left:2px solid var(--line); padding-left:1rem; margin-bottom:1.2rem; }}
  .course:last-child {{ margin-bottom:0; }}
  .course h3 {{ margin:0 0 .2rem; font-size:.95rem; color:var(--ink); font-weight:700; }}
  .course h3 .cyrs {{ font-size:.72rem; font-weight:600; color:var(--muted); }}
  .course .cred {{ font-size:.76rem; color:var(--muted); margin:0 0 .4rem; text-transform:uppercase;
    letter-spacing:.04em; }}
  .course p {{ margin:0; font-size:.85rem; color:var(--body); line-height:1.6; }}

  #representative ol.list {{ margin-bottom:1.8rem; }}
</style>
</head>
<body>
<header class="hero">
  <div class="wrap">
    <p class="eyebrow">Population Health Data Center &middot; NCKU</p>
    <h1>Edward Chia-Cheng Lai</h1>
    <p class="who"><strong>Professor</strong>, School of Pharmacy, College of Medicine, National Cheng Kung University, Tainan, Taiwan &middot;
      <strong>Founder &amp; Director</strong>, Population Health Data Center (PHDc) &middot;
      Board Director, Academic (Asia/Pacific), ISPE &middot; Educational Lead, AsPEN</p>
    <p class="who" style="margin-top:.5rem">
      <a href="https://orcid.org/{PROFILE['orcid']}" target="_blank" rel="noopener">ORCID {PROFILE['orcid']} &#8599;</a>
    </p>
    <nav class="jump">
      <a href="#profile">Research Profile</a><a href="#positions">Positions</a><a href="#education">Education</a>
      <a href="#leadership">Leadership</a><a href="#editor">Editor Experience</a><a href="#awards">Awards</a>
      <a href="#lectures">Lectures</a><a href="#teaching">Teaching &amp; Mentoring</a><a href="#trainees">Trainee Awards</a>
      <a href="#representative">Representative Publications</a><a href="#publications">Publications</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="block bio" id="profile">
    <h2>Research Profile</h2>
    <p>{html.escape(PROFILE['tagline'])}</p>
  </section>

  <section class="block" id="expertise">
    <h2>Research Areas &amp; Methods</h2>
    <div class="tags">{tags_html}</div>
  </section>

  <section class="block" id="positions">
    <h2>Academic Appointments &amp; Research Training</h2>
    <ul class="timeline">{academic_html}</ul>
  </section>

  <section class="block" id="education">
    <h2>Education</h2>
    <ul class="timeline">{education_html}</ul>
  </section>

  <section class="block" id="leadership">
    <h2>Leadership &amp; Service</h2>
    <ul class="timeline">{leadership_html}</ul>
  </section>

  <section class="block" id="editor">
    <h2>Editorial Appointments</h2>
    <ul class="timeline">{editor_html}</ul>
  </section>

  <section class="block" id="awards">
    <h2>Honors &amp; Awards</h2>
    <ul class="timeline">{awards_html}</ul>
  </section>

  <section class="block" id="lectures">
    <h2>Selected Invited &amp; Award Lectures</h2>
    <ul class="timeline">{lectures_html}</ul>
  </section>

  <section class="block" id="teaching">
    <h2>Teaching &amp; Mentoring</h2>
    <p class="bio-p">{html.escape(PROFILE["mentoring_record"])}</p>
    <h3 class="subhead">Selected Courses Taught</h3>
    {courses_html}
  </section>

  <section class="block" id="trainees">
    <h2>Trainee Achievements</h2>
    <ul class="timeline">{trainee_html}</ul>
  </section>

  <section class="block" id="representative">
    <h2>Representative Publications</h2>
    {representative_html}
  </section>

  <section class="block" id="publications">
  <h2>Complete Publications</h2>
  <div class="stats">
    <span><b>{stats['papers']}</b> peer-reviewed papers</span>
    <span><b>{stats['citations']}</b> citations</span>
    <span>h-index <b>{stats['hindex']}</b></span>
    <span>FWCI <b>{stats['fwci']}</b></span>
    <span><b>{stats['intl']}%</b> international collaboration</span>
  </div>
  <p class="legend">
    <span class="dot"></span>A green rule and <span style="color:var(--accent);font-weight:700">Corresponding author</span> mark papers where Prof. Lai is corresponding author.
    <span class="sep">&middot;</span>Full text links to PubMed Central where the paper is open access, otherwise to the PubMed abstract.
    <span class="sep">&middot;</span>Cite downloads a RIS file for EndNote, Zotero or Mendeley.
    <span class="sep">&middot;</span>JCR opens the journal's impact factor (needs Web of Science access).
    <span class="sep">&middot;</span>Publication metrics from Scopus, updated August 2026.
  </p>

  <div class="tools">
    <label for="q" class="none">Search publications</label>
    <input id="q" type="search" placeholder="Search author, title, or journal…" autocomplete="off" />
    <span id="count"></span>
  </div>

  <p id="empty">No publications match that search.</p>
  {"".join(sections)}
  </section>
</main>

<footer>
  <div class="wrap">
    Compiled from Prof. Lai's public CV (August 2026).
  </div>
</footer>

<script>
(function () {{
  var q = document.getElementById('q');
  var count = document.getElementById('count');
  var empty = document.getElementById('empty');
  var items = [].slice.call(document.querySelectorAll('li.pub'));
  var secs = [].slice.call(document.querySelectorAll('section.yr'));
  var total = items.length;

  function show(n) {{
    count.textContent = n === total ? total + ' publications' : n + ' of ' + total;
    empty.style.display = n ? 'none' : 'block';
  }}
  show(total);

  // Cite: fetch RIS from Crossref on demand rather than embedding 204 records.
  document.addEventListener('click', function (ev) {{
    var b = ev.target.closest && ev.target.closest('.cite-btn');
    if (!b) return;
    var doi = b.getAttribute('data-doi'), label = b.textContent;
    b.disabled = true; b.textContent = 'Fetching…';
    fetch('https://api.crossref.org/works/' + encodeURIComponent(doi) +
          '/transform/application/x-research-info-systems')
      .then(function (r) {{ if (!r.ok) throw new Error(r.status); return r.text(); }})
      .then(function (ris) {{
        var url = URL.createObjectURL(new Blob([ris], {{ type: 'application/x-research-info-systems' }}));
        var a = document.createElement('a');
        a.href = url; a.download = doi.replace(/[^\\w.-]+/g, '-') + '.ris';
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () {{ URL.revokeObjectURL(url); }}, 1000);
        b.textContent = label;
      }})
      .catch(function () {{ b.textContent = 'Unavailable'; }})
      .then(function () {{ b.disabled = false; }});
  }});

  var t;
  q.addEventListener('input', function () {{
    clearTimeout(t);
    t = setTimeout(function () {{
      var s = q.value.trim().toLowerCase();
      var shown = 0;
      items.forEach(function (li) {{
        var hit = !s || li.getAttribute('data-t').indexOf(s) !== -1;
        li.classList.toggle('none', !hit);
        if (hit) shown++;
      }});
      secs.forEach(function (sec) {{
        var any = sec.querySelector('li.pub:not(.none)');
        sec.classList.toggle('none', !any);
      }});
      show(shown);
    }}, 120);
  }});
}})();
</script>
</body>
</html>
"""
    os.makedirs(OUT_DIR, exist_ok=True)
    io.open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8", newline="\n").write(doc)
    json.dump(pubs, io.open(os.path.join(OUT_DIR, "publications.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # An auditable record of every name change, so the rewrite can be checked
    # rather than trusted.
    amap = author_map(pubs)
    lines = ["# Author name mapping", "",
             f"Every distinct author string in the CV ({len(amap)}) and the form it is",
             "rendered as. Generated by `build.py`; do not edit by hand.", "",
             "| CV spelling | Rendered | Papers |", "|---|---|---|"]
    for orig, (new, n) in sorted(amap.items(), key=lambda x: (-x[1][1], x[0])):
        lines.append(f"| {orig} | `{new}` | {n} |")
    io.open(os.path.join(OUT_DIR, "authors-review.md"), "w", encoding="utf-8",
            newline="\n").write("\n".join(lines) + "\n")
    print("distinct author strings:", len(amap))
    print("papers:", len(pubs), "| years:", years[0], "-", years[-1],
          "| corresponding:", sum(1 for p in pubs if p["corresponding"]))
    print("wrote:", OUT_DIR, "| index.html", os.path.getsize(os.path.join(OUT_DIR, "index.html")) // 1024, "KB")


build()
