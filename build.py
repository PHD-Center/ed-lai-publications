"""Build Prof. Edward Chia-Cheng Lai's publications page from his public CV.

Single self-contained HTML file — no build step, no external requests — styled to
match danielhttsai.github.io/publications (same brand tokens, year grouping,
sticky year headings, left-rule list).
"""
import json, io, re, html, os, subprocess, urllib.parse

# The CV is deliberately NOT kept in this repo: even the "public version" carries
# a personal mobile number, birth year and sex. Point this at your local copy.
import sys
SRC_DOC = sys.argv[1] if len(sys.argv) > 1 else r"D:\Drive\Daniel website\CV_EDLai_20260821(公開版).doc"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LAI = "Edward Chia-Cheng Lai"
MON = r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"


# A proofread of the CV (Aug 2026) found these author-name errors, each
# corroborated by the correct spelling appearing elsewhere in the same document.
# Two also broke the abbreviator itself, not just the spelling: "Kao-Yang" as one
# hyphenated word isn't recognised as the two-word compound surname, and
# "Pratt Nicole L." (surname-first, no comma) parsed "L." as the surname.
CITATION_FIXES = [
    ("Jung-Hsien Chian,", "Jung-Hsien Chiang,"),           # #50: matches #87
    ("Jenni Ilomaki", "Jenni Ilomäki"),                # 3x: 6 of 9 mentions keep the diaeresis
    ("Pauline Bosco-Levy", "Pauline Bosco-Lévy"),      # #97: matches #138
    ("Yea Huei Kao-Yang", "Yea-Huei Kao Yang"),             # #165: matches the other 45 mentions
    ("Robert T Chen, and Pratt Nicole L.", "Robert T Chen, Nicole L Pratt"),  # #140
]


def extract():
    raw = subprocess.run(["antiword", "-w", "0", SRC_DOC], capture_output=True).stdout
    txt = raw.decode("cp1252")
    lines = txt.split("\n")
    start = next(i for i, l in enumerate(lines) if l.strip() == "REFERRED PAPERS")
    body = "\n".join(lines[start:])
    for find, repl in CITATION_FIXES:
        if find not in body:
            print(f"  WARNING: citation fix target not found: {find!r}")
        body = body.replace(find, repl)

    metric = re.search(r"Papers:\s*([\d,]+).*?FWCI:\s*([\d.]+).*?Citations:\s*([\d,]+)"
                       r".*?H index:\s*(\d+).*?:\s*([\d.]+)%", body)
    stats = dict(zip(("papers", "fwci", "citations", "hindex", "intl"), metric.groups()))

    pat = re.compile(r"^\s*(\d{1,3})\.\s+(.*?)(?=\n\s*\d{1,3}\.\s|\Z)", re.S | re.M)
    ifpat = re.compile(r"\s*\(IF\s*([\d.]+)\s*;\s*Ranking\s*(.+?)\)\s*$")

    def year_of(c):
        cands = []
        for m in re.finditer(r"(?<![-–:])\b((?:19|20)\d{2})\b(?!\s*[-–])", c):
            if re.match(r"\s*(?:" + MON + r"|[;:]|\.?\s*$)", c[m.end():m.end() + 12]):
                cands.append(m.group(1))
        return cands[-1] if cands else ""

    out, expect = [], 1
    for m in pat.finditer(body):
        n = int(m.group(1))
        if n != expect:
            continue
        expect += 1
        t = re.sub(r"\s+", " ", m.group(2)).strip()
        im = ifpat.search(t)
        out.append({
            "n": n,
            "citation": ifpat.sub("", t).strip(),
            "impactFactor": im.group(1) if im else "",
            "ranking": im.group(2).strip() if im else "",
            "year": year_of(ifpat.sub("", t).strip()),
        })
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
# The CV's Chinese-language parentheticals (award names, grant titles) come out
# of antiword as literal "?" -- it has no CJK support at all -- so only the
# English portion of each entry is usable and is what's kept here. Everything
# below is transcribed from CV_EDLai_20260821, with two changes Prof. Lai asked
# for directly: his 2025 ISPE Spotlight Poster Award (not on the CV) is added,
# and Kevin Yi-Chen Liao's 2025 ACPE Rising Star line is dropped at his request.
# PII on the CV itself (sex, birth year, mobile, fax, personal email/extension)
# is never carried onto this public page.

PROFILE = {
    "bio": [
        "Edward Lai is a Professor in the School of Pharmacy at National Cheng Kung University in Taiwan and Director of the Population Health Data Center (PHDc). His research focuses on causal inference and methodological innovation in pharmacoepidemiology, with particular emphasis on evaluating medication effectiveness and safety, as well as broader clinical and population health questions, to generate rigorous real-world evidence. He has published more than 200 peer-reviewed papers, including articles in The BMJ, Nature Medicine, JAMA Internal Medicine, and the European Heart Journal. More than half of his publications involve international collaboration.",
        "Edward has developed PHDc into a multidisciplinary center comprising approximately 20 researchers and staff members. PHDc integrates research infrastructure, data governance, methodological development, and training while collaborating with academic institutions, healthcare organizations, government agencies, and industry stakeholders. Its research draws on population-linked claims data, electronic health records, clinical registries, and multinational distributed data networks. Edward also serves as an ISPE Board Director representing Academic Asia-Pacific and as Education Lead of the Asian Pharmacoepidemiology Network (AsPEN), in addition to holding several governmental advisory roles in Taiwan. These experiences have strengthened his commitment to building sustainable research programs, connecting clinical and academic departments, and facilitating collaboration among the Asia-Pacific regions and other continents.",
    ],
    "expertise": [
        "Pharmacoepidemiology", "International Pharmacoepidemiologic Studies", "Real-world Analysis",
        "Real-world Evidence", "Causal Inference", "Comparative Effectiveness Research", "Methodology",
        "Signal Detection", "Systematic Review and Meta-Analysis", "Clinical Pharmacy", "Biostatistics",
        "Quantitative and Outcome Research",
    ],
    # PHDc: preparation began August 2023; Prof. Lai was formally appointed Director in May 2024 --
    # split into two lines rather than the CV's single "2024-" entry.
    "education": [
        ("2023–Present", "Professor, School of Pharmacy, National Cheng Kung University, Tainan, Taiwan"),
        ("2023–Present", "Founder, Population Health Data Center (PHDc), National Cheng Kung University, Tainan, Taiwan"),
        ("2024–Present", "Director, Population Health Data Center (PHDc), National Cheng Kung University, Tainan, Taiwan"),
        ("2024–2026", "Leader of Division, Institutional Research Division, Office of Research and Development, National Cheng Kung University"),
        ("2024–2026", "Executive Secretary, NCKU Sustainable Development Committee"),
        ("2020–2023", "Associate Professor, School of Pharmacy, National Cheng Kung University, Tainan, Taiwan"),
        ("2016–2020", "Assistant Professor, School of Pharmacy, National Cheng Kung University, Tainan, Taiwan"),
        ("2013–2015", "Research Fellow, Duke Clinical Research Institute, Duke University School of Medicine, Durham, NC, USA"),
        ("2010–2015", "Ph.D., Institute of Clinical Pharmacy and Pharmaceutical Sciences, College of Medicine, National Cheng Kung University"),
        ("2008–2010", "M.S., Institute of Clinical Pharmacy, College of Medicine, National Cheng Kung University"),
    ],
    "leadership": [
        ("2025–Present", "Board of Directors, International Society for Pharmacoepidemiology (ISPE)"),
        ("2023–Present", "Education Lead, Asian Pharmacoepidemiology Network (AsPEN)"),
        ("2023–Present", "Fellow, International Society for Pharmacoepidemiology (FISPE)"),
        ("2023–Present", "International Affairs Committee, Pharmaceutical Society of Taiwan"),
        ("2023–Present", "Academic Development Committee, Pharmaceutical Society of Taiwan"),
        ("2022–Present", "Advisory Expert, Tainan City Drug Abuse Prevention Center"),
        ("2014–2017", "Chair, Asian Pharmacoepidemiology Network (AsPEN)"),
    ],
    "editor": [
        ("2026–Present", "Associate Editor, Journal of Food and Drug Analysis (Official Journal of the Taiwan Food and Drug Administration)"),
        ("2014–Present", "Associate Editor, Pharmacoepidemiology and Drug Safety (Official Journal of the International Society for Pharmacoepidemiology)"),
    ],
    "awards": [
        ("2025", "The 21st Tien Te Lee Biomedical Award"),
        ("2024", "National Science and Technology Council Outstanding Research Award"),
        ("2024", "Cheng Hsing Outstanding Paper Award"),
        ("2024", "National Cheng Kung University Medical College Distinguished Teacher Award"),
        ("2024", "National Cheng Kung University Medical College Best Paper Award"),
        ("2024", "2030 Cross-Generation Young Scholars Program"),
        ("2023", "K. T. Li Research Award"),
        ("2023", "Cheng Hsing Outstanding Paper Award"),
        ("2022", "National Cheng Kung University International Top Journal Award"),
        ("2022", "National Cheng Kung University Medical College Best Paper Award"),
        ("2022", "National Cheng Kung University University Social Responsibility Group Teaching Excellence Award"),
        ("2022", "Cheng Hsing Outstanding Paper Award"),
        ("2021", "Cheng Hsing Outstanding Paper Award"),
        ("2020", "Tainan City Anti-Drug Contribution Award"),
        ("2020", "National Cheng Kung University Medical College Distinguished Teacher Award"),
        ("2020", "National Cheng Kung University Medical College Excellent Teaching Mentor Award"),
        ("2019", "National Cheng Kung University Medical College Excellent Mentor Award"),
    ],
    "trainee_awards": [
        ("2026", "42nd ISPE Stanley A. Edlavitch 3rd Place Award", "Daniel Hsiang-Te Tsai"),
        ("2026", "NCKU–UOsaka Joint Research Day Poster Competition, Outstanding Poster Award", "Kevin Yi-Chen Liao"),
        ("2025", "ISPE Spotlight Poster Award", "Daniel Hsiang-Te Tsai"),
        ("2025", "Foundation for the Advancement of Outstanding Scholarship — Scholarship for Postdoctoral Researchers Conducting Overseas Research on Sustainable Development", "Miyuki Hsing-Chun Hsieh"),
        ("2025", "National Cheng Kung University Research Day Oral Competition, 1st Prize", "Daniel Hsiang-Te Tsai"),
        ("2025", "National Cheng Kung University Research Day Oral Competition, 2nd Prize", "Chris Tzu-Ting Su"),
        ("2025", "National Cheng Kung University College of Medicine Summer Research Program, 1st Prize", "Vincent Ping-Sheng Chou"),
        ("2024–2025", "Stanford / Elsevier World's Top 2% Scientists List", "Shih-Chieh Shao"),
        ("2024", "National Cheng Kung University Grand Review and Competition for PhD Student and Postdoctoral Research Fellow Research Award", "Miyuki Hsing-Chun Hsieh"),
        ("2024", "40th Most Highly Rated Methods Abstract Submitted by a Student", "Michael Chun-Yuan Cheng"),
        ("2024", "40th ISPE Stanley A. Edlavitch 1st Place Award", "Chris Tzu-Ting Su"),
        ("2024", "16th ACPE Rising Star Award", "Albert Tzu-Ming Chuang"),
        ("2024", "National Cheng Kung University College of Medicine Summer Research Program, 2nd Prize", "Maddie Chen-Syuan Ma"),
        ("2023", "15th ACPE Rising Star Award", "Daniel Hsiang-Te Tsai"),
        ("2023", "National Cheng Kung University Grand Review and Competition for PhD Student and Postdoctoral Research Fellow Research Award", "Steven Chin-Yao Shen"),
        ("2023", "National Cheng Kung University Research Day Poster Competition, Big Data Analysis Group, 2nd Prize", "Steven Chin-Yao Shen"),
        ("2023", "National Cheng Kung University College of Medicine Summer Research Program, Outstanding Award", "Kevin Yi-Chen Liao"),
        ("2023", "National Cheng Kung University College of Medicine Summer Research Program, 2nd Prize", "Vincent Ping-Sheng Chou"),
        ("2021", "37th ISPE Andrew McAfee Award", "Steven Chin-Yao Shen"),
        ("2021", "13th ACPE Rising Star Award", "Shih-Chieh Shao"),
    ],
    "courses": [
        ("Pharmacotherapy", "PharmD; 14 credits",
         "Covers the pathophysiology and pharmacotherapeutic management of diseases across major clinical specialties, including gastroenterology and hepatology, cardiology, pulmonology, nephrology, infectious diseases, hematology and oncology, and general internal medicine."),
        ("Evidence-based Medicine and Study Design", "MS and PhD; 2 credits",
         "Introduces the fundamental concepts and methods of evidence-based medicine, including meta-analysis, cohort studies and case-control studies, establishing the methodological foundation for further study in pharmacoepidemiology."),
        ("Pharmacoepidemiology", "MS and PhD; 2 credits",
         "Covers major pharmacoepidemiologic methods and study designs, including propensity score methods, target trial emulation, and self-controlled designs, developing students' ability to apply counterfactual reasoning to medication-related research questions."),
        ("Secondary Data Management (SAS software)", "MS and PhD; 1 credit",
         "Introduces the characteristics, strengths, limitations, and appropriate selection of secondary databases, with hands-on SAS training to manage and analyze secondary data using descriptive and inferential statistics."),
        ("Advanced Pharmacoepidemiology", "MS and PhD; 2 credits",
         "Builds on the foundational Pharmacoepidemiology course to examine advanced methods for causal inference in observational research, including time-related biases, competing risks, clone-censor-weight approaches, and sequential trial emulation."),
        ("Seminar in Pharmacoepidemiology", "MS and PhD; 8 credits",
         "Develops students' logical reasoning and critical appraisal skills through research presentations, literature reviews, and group discussions, identifying and refining feasible directions for pharmacoepidemiologic research."),
    ],
    "grants": [
        ("2026", "Preparedness for Unbiased Real World Evidence (PURE): federated network for transparency, outcome validity and the ICH standards (1/3)", "NSTC"),
        ("2026", "Development of Open Causal Effect Analysis Network for Real-world Data (OCEAN) (3/4)", "NSTC"),
        ("2025", "Development of Open Causal Effect Analysis Network for Real-world Data (OCEAN) (2/4)", "NSTC"),
        ("2024", "Development of Open Causal Effect Analysis Network for Real-world Data (OCEAN) (1/4)", "NSTC"),
        ("2023", "Predicting Real-world Effectiveness of new Drugs using International big data and Clinical Trial results (PREDICT) (3/3)", "NSTC"),
        ("2022", "Predicting Real-world Effectiveness of new Drugs using International big data and Clinical Trial results (PREDICT) (2/3)", "NSTC"),
        ("2021", "Predicting Real-world Effectiveness of new Drugs using International big data and Clinical Trial results (PREDICT) (1/3)", "NSTC"),
        ("2018", "Develop Data Protection Analytical Approaches for Medical Big Data Analysis — using the comparative effectiveness of ophthalmologic biologic agents as an example", "NSTC"),
        ("2017", "Establishment of Real World Research Model for Multinational Pharmacoepidemiologic Study — the Antipsychotics Use in Children, Adolescents, and Young Adults", "NSTC"),
        ("2025", "Sustainability Development and University Network Responsibility In Social Pharmacy Education (SUNRISE)", "Teaching & USR"),
        ("2024", "MBTI Framework Integration for Simulating Real Patient Personalities in Pharmacotherapy Courses: To Enhance Social Connections among Students", "Teaching & USR"),
        ("2022", "Real World Learning to Cultivate University Social Responsibility for Pharmacy Students (III)", "Teaching & USR"),
        ("2021", "Real World Learning to Cultivate University Social Responsibility for Pharmacy Students (II)", "Teaching & USR"),
        ("2020", "Real World Learning to Cultivate University Social Responsibility for Pharmacy Students (I)", "Teaching & USR"),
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

    bio_html = "".join(f"<p>{html.escape(p)}</p>" for p in PROFILE["bio"])
    tags_html = "".join(f"<span>{html.escape(t)}</span>" for t in PROFILE["expertise"])
    education_html = timeline_html(PROFILE["education"])
    leadership_html = timeline_html(PROFILE["leadership"])
    editor_html = timeline_html(PROFILE["editor"])
    awards_html = timeline_html(PROFILE["awards"])
    trainee_html = "".join(
        f'<li><span class="yr2">{html.escape(y)}</span><span class="tx">{html.escape(t)}'
        f' <span class="who2">— {html.escape(who)}</span></span></li>'
        for y, t, who in PROFILE["trainee_awards"])
    courses_html = "".join(
        f'<div class="course"><h3>{html.escape(title)}</h3>'
        f'<p class="cred">{html.escape(cred)}</p><p>{html.escape(desc)}</p></div>'
        for title, cred, desc in PROFILE["courses"])
    grant_groups = []
    for label in ("NSTC", "Teaching & USR"):
        rows = [(y, t) for y, t, g in PROFILE["grants"] if g == label]
        if rows:
            grant_groups.append(
                f'<h3 class="subhead">{html.escape(label)}</h3><ul class="timeline">'
                + timeline_html(rows) + "</ul>")
    grants_html = "".join(grant_groups)

    sections = []
    for y in years:
        items = [p for p in pubs if p["year"] == y]
        rows = []
        for p in items:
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
            rows.append(
                f'<li class="pub{" corr-pub" if p["corresponding"] else ""}" '
                f'data-t="{html.escape(p["citation"].lower(), quote=True)}">'
                f'<p class="cite">{cite_html(p["citation"])}</p>'
                + (f'<div class="meta">{"".join(meta)}</div>' if meta else "")
                + "</li>")
        sections.append(
            f'<section class="yr" data-year="{y}">'
            f'<h2>{y} <span class="ycount">{len(items)}</span></h2>'
            f'<ol class="list">{"".join(rows)}</ol></section>')

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Edward Chia-Cheng Lai — Curriculum Vitae</title>
<meta name="description" content="Curriculum vitae of Edward Chia-Cheng Lai, Professor, School of Pharmacy, National Cheng Kung University, and Director of the Population Health Data Center (PHDc): bio, positions, leadership, editor experience, awards, grants, teaching, and {stats['papers']} peer-reviewed publications." />
<meta property="og:title" content="Edward Chia-Cheng Lai — Curriculum Vitae" />
<meta property="og:description" content="Bio, positions, leadership, awards, grants, teaching, and {stats['papers']} peer-reviewed publications." />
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
  ul.timeline .yr2 {{ flex:0 0 7.2rem; color:var(--muted); font-variant-numeric:tabular-nums;
    font-weight:700; font-size:.82rem; padding-top:.1rem; }}
  ul.timeline .tx {{ flex:1; color:var(--body); }}
  ul.timeline .who2 {{ color:var(--muted); font-size:.85rem; }}
  h3.subhead {{ font-size:.78rem; text-transform:uppercase; letter-spacing:.08em;
    color:var(--muted); margin:1.3rem 0 .7rem; }}
  h3.subhead:first-child {{ margin-top:0; }}

  .course {{ border-left:2px solid var(--line); padding-left:1rem; margin-bottom:1.2rem; }}
  .course:last-child {{ margin-bottom:0; }}
  .course h3 {{ margin:0 0 .2rem; font-size:.95rem; color:var(--ink); font-weight:700; }}
  .course .cred {{ font-size:.76rem; color:var(--muted); margin:0 0 .4rem; text-transform:uppercase;
    letter-spacing:.04em; }}
  .course p {{ margin:0; font-size:.85rem; color:var(--body); line-height:1.6; }}
</style>
</head>
<body>
<header class="hero">
  <div class="wrap">
    <p class="eyebrow">Population Health Data Center &middot; NCKU</p>
    <h1>Edward Chia-Cheng Lai</h1>
    <p class="who"><strong>Professor</strong>, School of Pharmacy, National Cheng Kung University, Tainan, Taiwan &middot;
      <strong>Director</strong>, Population Health Data Center (PHDc) &middot;
      Board Director, ISPE &middot; Education Lead, AsPEN</p>
    <nav class="jump">
      <a href="#bio">Bio</a><a href="#positions">Positions</a><a href="#leadership">Leadership</a>
      <a href="#editor">Editor Experience</a><a href="#awards">Awards</a><a href="#grants">Grants</a>
      <a href="#teaching">Teaching</a><a href="#trainees">Trainee Awards</a><a href="#publications">Publications</a>
    </nav>
  </div>
</header>

<main class="wrap">
  <section class="block bio" id="bio">
    <h2>Bio</h2>
    {bio_html}
  </section>

  <section class="block" id="expertise">
    <h2>Expertise</h2>
    <div class="tags">{tags_html}</div>
  </section>

  <section class="block" id="positions">
    <h2>Education &amp; Work Experience</h2>
    <ul class="timeline">{education_html}</ul>
  </section>

  <section class="block" id="leadership">
    <h2>Leadership</h2>
    <ul class="timeline">{leadership_html}</ul>
  </section>

  <section class="block" id="editor">
    <h2>Editor Experience</h2>
    <ul class="timeline">{editor_html}</ul>
  </section>

  <section class="block" id="awards">
    <h2>Awards &amp; Honors</h2>
    <ul class="timeline">{awards_html}</ul>
  </section>

  <section class="block" id="grants">
    <h2>Funded Research Projects</h2>
    {grants_html}
  </section>

  <section class="block" id="teaching">
    <h2>Teaching</h2>
    <p class="legend" style="margin-top:-.3rem">As lead instructor, School of Pharmacy, National Cheng Kung University.</p>
    {courses_html}
  </section>

  <section class="block" id="trainees">
    <h2>Trainee Achievements</h2>
    <ul class="timeline">{trainee_html}</ul>
  </section>

  <section class="block" id="publications">
  <h2>Publications</h2>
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
    Compiled from the public version of Prof. Lai's curriculum vitae (August 2026).
    Impact factors and category rankings are recorded on file but not shown here.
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
