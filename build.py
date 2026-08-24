"""Build Prof. Edward Chia-Cheng Lai's publications page from his public CV.

Single self-contained HTML file — no build step, no external requests — styled to
match danielhttsai.github.io/publications (same brand tokens, year grouping,
sticky year headings, left-rule list).
"""
import json, io, re, html, os, subprocess

# The CV is deliberately NOT kept in this repo: even the "public version" carries
# a personal mobile number, birth year and sex. Point this at your local copy.
import sys
SRC_DOC = sys.argv[1] if len(sys.argv) > 1 else r"D:\Drive\Daniel website\CV_EDLai_20260821(公開版).doc"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LAI = "Edward Chia-Cheng Lai"
MON = r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"


def extract():
    raw = subprocess.run(["antiword", "-w", "0", SRC_DOC], capture_output=True).stdout
    txt = raw.decode("cp1252")
    lines = txt.split("\n")
    start = next(i for i, l in enumerate(lines) if l.strip() == "REFERRED PAPERS")
    body = "\n".join(lines[start:])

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


# The CV spells his name six ways across 204 entries: hyphenated, unhyphenated,
# initialised ("E C-C Lai"), and one typo ("Chai-Cheng" in entry 154). All of them
# are normalised to a single abbreviation, ECCL, so his name reads identically in
# every citation and the typo cannot surface. Only his own name is rewritten;
# co-author names and the rest of the citation are reproduced as the CV has them.
NAME_RE = re.compile(
    r"(?:Edward\s+Ch[ia]{2}[\s-]Cheng\s+Lai|E\s*C-?C\s+Lai)", re.I)
ABBREV = "ECCL"


def cite_html(c):
    """Escape first, then normalise every spelling of his name to ECCL, bolded."""
    e = html.escape(c)
    return NAME_RE.sub(f"<strong>{ABBREV}</strong>", e)


def build():
    stats, pubs = extract()
    for p in pubs:
        # Match any spelling, not just the canonical one — otherwise a variant
        # carrying the asterisk (entry 152, for instance) is silently missed.
        p["corresponding"] = bool(re.search(NAME_RE.pattern + r"\s*\*", p["citation"], re.I))
    years = sorted({p["year"] for p in pubs}, reverse=True)

    sections = []
    for y in years:
        items = [p for p in pubs if p["year"] == y]
        rows = []
        for p in items:
            meta = []
            if p["impactFactor"]:
                meta.append(f'<span class="if">IF {html.escape(p["impactFactor"])}</span>')
            if p["ranking"]:
                meta.append(f'<span class="rank">{html.escape(p["ranking"])}</span>')
            if p["corresponding"]:
                meta.append('<span class="corr">Corresponding author</span>')
            rows.append(
                f'<li class="pub{" corr-pub" if p["corresponding"] else ""}" '
                f'data-t="{html.escape(p["citation"].lower(), quote=True)}">'
                f'<p class="cite"><span class="num">{p["n"]}.</span> {cite_html(p["citation"])}</p>'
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
<title>Publications — Edward Chia-Cheng Lai</title>
<meta name="description" content="Peer-reviewed publications of Edward Chia-Cheng Lai, Professor, School of Pharmacy, National Cheng Kung University, and Director of the Population Health Data Center (PHDc)." />
<meta property="og:title" content="Publications — Edward Chia-Cheng Lai" />
<meta property="og:description" content="{stats['papers']} peer-reviewed publications." />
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
  .num {{ color:#94a3b8; font-variant-numeric:tabular-nums; margin-right:.15rem; }}
  .meta {{ margin-top:.4rem; display:flex; flex-wrap:wrap; gap:.4rem .55rem; align-items:center;
    font-size:.72rem; }}
  .if {{ font-weight:700; color:var(--brand-700); background:var(--brand-50);
    border-radius:999px; padding:.12rem .5rem; }}
  .rank {{ color:var(--muted); }}
  .corr {{ font-weight:700; text-transform:uppercase; letter-spacing:.06em;
    color:var(--accent); }}

  footer {{ border-top:1px solid var(--line); margin-top:3rem; }}
  footer .wrap {{ padding-top:1.6rem; padding-bottom:2.5rem; font-size:.8rem; color:var(--muted); }}
  .none {{ display:none; }}
  #empty {{ display:none; color:var(--muted); font-size:.9rem; padding:1rem 0; }}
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
  </div>
</header>

<main class="wrap">
  <div class="stats">
    <span><b>{stats['papers']}</b> peer-reviewed papers</span>
    <span><b>{stats['citations']}</b> citations</span>
    <span>h-index <b>{stats['hindex']}</b></span>
    <span>FWCI <b>{stats['fwci']}</b></span>
    <span><b>{stats['intl']}%</b> international collaboration</span>
  </div>
  <p class="legend">
    <span class="dot"></span>A green rule and <span style="color:var(--accent);font-weight:700">Corresponding author</span> mark papers where Prof. Lai is corresponding author.
    <span class="sep">&middot;</span>Impact factor and category ranking are as recorded in the CV at the time of publication.
    <span class="sep">&middot;</span>Source: Scopus, updated August 2026.
  </p>

  <div class="tools">
    <label for="q" class="none">Search publications</label>
    <input id="q" type="search" placeholder="Search author, title, or journal…" autocomplete="off" />
    <span id="count"></span>
  </div>

  <p id="empty">No publications match that search.</p>
  {"".join(sections)}
</main>

<footer>
  <div class="wrap">
    Compiled from the public version of Prof. Lai's curriculum vitae (August 2026).
    Impact factors and rankings are those recorded at the time each paper was listed.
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
    print("papers:", len(pubs), "| years:", years[0], "-", years[-1],
          "| corresponding:", sum(1 for p in pubs if p["corresponding"]))
    print("wrote:", OUT_DIR, "| index.html", os.path.getsize(os.path.join(OUT_DIR, "index.html")) // 1024, "KB")


build()
