"""Resolve DOI / PMID / PMCID for each CV entry, conservatively.

The CV carries no identifiers, so they are looked up from the citation text. A
wrong match would link a reader to someone else's paper, so a match is only
accepted when the title is a near-exact match AND the record is corroborated —
either Lai is among the authors or the journal agrees. Everything else is
reported as unresolved and simply gets no link.

Results are cached in ids.json; re-running only fetches what is still missing.
"""
import json, io, re, os, sys, time, difflib, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
EMAIL = "danielhttsai@gmail.com"
UA = {"User-Agent": f"phd-center.github.io/ed-lai-publications (mailto:{EMAIL})"}
TITLE_MIN = 0.90


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def load_parts():
    src = io.open(os.path.join(HERE, "build.py"), encoding="utf-8").read().split("def build(")[0]
    ns = {"__file__": os.path.join(HERE, "build.py")}
    exec(src, ns)
    return ns["split_authors"]


split_authors = load_parts()


def title_journal(citation):
    """Citation is 'Authors. Title. Journal. Date.' -- take the middle two.

    Splitting on every '. ' truncates titles at internal abbreviations
    ('Clopidogrel vs. Ticagrelor', 'Nicolini et al.'), which cost 8 papers their
    DOI on the first run. Those abbreviations are skipped explicitly.
    """
    _, rest = split_authors(citation)
    KEEP = ("vs", "al", "no", "dr", "st", "approx", "cf", "eg", "ie")
    parts, buf = [], ""
    for piece in re.split(r"(\.\s+)", rest):
        if re.fullmatch(r"\.\s+", piece or ""):
            last = re.search(r"([A-Za-z]+)$", buf)
            if last and (last.group(1).lower() in KEEP or len(last.group(1)) == 1):
                buf += piece          # abbreviation: keep going
            else:
                parts.append(buf.strip()); buf = ""
        else:
            buf += piece or ""
    if buf.strip():
        parts.append(buf.strip())
    parts = [p for p in parts if p]
    title = parts[0] if parts else ""
    journal = parts[1] if len(parts) > 1 else ""
    journal = re.sub(r"\s*\d{4}.*$", "", journal).strip(" .")
    return title, journal


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def crossref_lookup(title, journal, year):
    q = title if not journal else f"{title} {journal}"
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode({
        "query.bibliographic": q, "rows": 5, "mailto": EMAIL,
        "select": "DOI,title,container-title,issued,author,type"})
    try:
        items = get(url)["message"]["items"]
    except Exception as e:
        return None, f"crossref error: {e}"

    nt, nj = norm(title), norm(journal)
    best = None
    for it in items:
        ct = norm((it.get("title") or [""])[0])
        if not ct:
            continue
        # A peer-review record and a preprint carry the article's own title and
        # often its authors, so no amount of title matching distinguishes them --
        # three slipped through and linked to review stubs. Reject by record type
        # and DOI shape instead.
        if it.get("type") in ("peer-review", "posted-content", "component", "grant"):
            continue
        d = (it.get("DOI") or "").lower()
        if re.search(r"/review\d*$|/v\d+(/|$)", d) or d.startswith(("10.21203/", "10.1101/")):
            continue
        sim = difflib.SequenceMatcher(None, nt, ct).ratio()
        cj = norm((it.get("container-title") or [""])[0])
        lai = any((a.get("family") or "").lower() == "lai" for a in it.get("author") or [])
        jm = bool(nj) and (nj in cj or cj in nj or
                           difflib.SequenceMatcher(None, nj, cj).ratio() > 0.85)
        if best is None or sim > best["sim"]:
            best = {"sim": sim, "doi": it.get("DOI"), "lai": lai, "jm": jm,
                    "ctitle": (it.get("title") or [""])[0], "type": it.get("type")}
    if not best:
        return None, "no candidates"
    if best["sim"] < TITLE_MIN:
        return None, f"title similarity {best['sim']:.2f} below {TITLE_MIN}"
    if not (best["lai"] or best["jm"]):
        return None, f"title matched ({best['sim']:.2f}) but neither author nor journal corroborates"
    return best["doi"], f"sim {best['sim']:.2f}, lai={best['lai']}, journal={best['jm']}"


def ids_for_dois(dois):
    """DOI -> (pmid, pmcid) via NCBI's ID Converter, batched.

    Replaces one esearch per DOI, which was slow and unreliable: it resolved 20
    of 186 PubMed IDs and found no PMC records at all. The converter accepts
    DOIs directly and returns both identifiers together.
    """
    out = {}
    for i in range(0, len(dois), 150):
        chunk = [d for d in dois[i:i + 150] if d]
        if not chunk:
            continue
        try:
            j = get("https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/?" +
                    urllib.parse.urlencode({"tool": "edlai-pubs", "email": EMAIL,
                                            "format": "json", "ids": ",".join(chunk)}))
            for rec in j.get("records", []):
                key = (rec.get("doi") or "").lower()
                if key:
                    out[key] = (rec.get("pmid") or "", rec.get("pmcid") or "")
        except Exception as e:
            print("  idconv batch failed:", e)
        time.sleep(0.5)
    return out


def main():
    pubs = json.load(io.open(os.path.join(HERE, "publications.json"), encoding="utf-8"))
    cache_path = os.path.join(HERE, "ids.json")
    cache = {}
    if os.path.exists(cache_path):
        cache = json.load(io.open(cache_path, encoding="utf-8"))

    retry = os.environ.get("RETRY_UNRESOLVED") == "1"
    todo = [p for p in pubs if str(p["n"]) not in cache
            or (retry and not cache[str(p["n"])].get("doi"))]
    print(f"{len(pubs)} papers, {len(cache)} cached, {len(todo)} to resolve")

    for k, p in enumerate(todo, 1):
        t, j = title_journal(p["citation"])
        doi, why = crossref_lookup(t, j, p["year"])
        cache[str(p["n"])] = {"doi": doi or "", "why": why, "title": t, "journal": j}
        mark = "ok " if doi else "-- "
        print(f"  [{k}/{len(todo)}] {mark}#{p['n']} {doi or why}")
        io.open(cache_path, "w", encoding="utf-8").write(json.dumps(cache, ensure_ascii=False, indent=1))
        time.sleep(0.35)

    dois = [v["doi"] for v in cache.values() if v.get("doi")]
    print("resolving PubMed/PMC for " + str(len(dois)) + " DOIs")
    m = ids_for_dois(dois)
    for v in cache.values():
        v["pmid"], v["pmcid"] = m.get((v.get("doi") or "").lower(), ("", ""))

    # The ID Converter is PMC-centric: a paper indexed in PubMed but not
    # deposited in PMC comes back with no record at all, which is why the first
    # run found a PMID for every PMC article and for nothing else. Fill those in
    # from PubMed itself.
    gap = [n for n, v in cache.items() if v.get("doi") and not v.get("pmid")]
    print("looking up " + str(len(gap)) + " PubMed IDs not covered by the converter")
    for i, n in enumerate(gap, 1):
        doi = cache[n]["doi"]
        for term in (doi + "[AID]", '"' + doi + '"'):
            try:
                j = get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" +
                        urllib.parse.urlencode({"db": "pubmed", "retmode": "json",
                                                "tool": "edlai-pubs", "email": EMAIL,
                                                "term": term}))
                ids = j.get("esearchresult", {}).get("idlist") or []
                if ids:
                    cache[n]["pmid"] = ids[0]
                    break
            except Exception:
                pass
            time.sleep(0.4)
        if i % 25 == 0:
            print("   " + str(i) + "/" + str(len(gap)))
        time.sleep(0.4)

    io.open(cache_path, "w", encoding="utf-8").write(json.dumps(cache, ensure_ascii=False, indent=1))
    doi_n = sum(1 for v in cache.values() if v.get("doi"))
    pmid_n = sum(1 for v in cache.values() if v.get("pmid"))
    pmc_n = sum(1 for v in cache.values() if v.get("pmcid"))
    print(f"\nDOI {doi_n}/{len(pubs)} | PMID {pmid_n} | PMC full text {pmc_n}")
    print("unresolved:", [n for n, v in cache.items() if not v.get("doi")])


if __name__ == "__main__":
    main()
