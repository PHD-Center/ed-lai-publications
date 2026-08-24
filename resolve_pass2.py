"""Second pass over the papers the first resolver could not match confidently.

The first pass required a near-exact title. That is the right default, but it
rejects correct matches for three avoidable reasons:

  * Crossref returns titles containing markup -- "<scp>NHIRD</scp>", "&lt;p&gt;" --
    which drags string similarity down for what is actually the same title;
  * the CV keeps a subtitle the publisher dropped ("... : A Population-Based
    Case-Control Study"), or vice versa;
  * a title containing ": " can be mistaken for the journal by the citation
    parser, so the journal passed to the search was wrong.

So this pass cleans the comparison, searches on the title alone as well as with
the journal, and accepts on corroboration rather than on title alone: either the
author and year agree, or the journal and a strong title match agree. Anything
still ambiguous is left unlinked and listed.
"""
import json, io, os, re, html, time, difflib, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
EMAIL = "danielhttsai@gmail.com"

_src = io.open(os.path.join(HERE, "resolve_ids.py"), encoding="utf-8").read()
_ns = {"__file__": os.path.join(HERE, "resolve_ids.py"), "__name__": "x"}
exec(_src, _ns)
title_journal, get, ids_for_dois = _ns["title_journal"], _ns["get"], _ns["ids_for_dois"]


def clean(s):
    """Strip markup and entities before comparing titles."""
    s = html.unescape(html.unescape(s or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def base(s):
    """Title without a trailing subtitle, so one side keeping it does not matter."""
    return clean(re.split(r"[:;]", s or "")[0])


def search(q):
    u = "https://api.crossref.org/works?" + urllib.parse.urlencode({
        "query.bibliographic": q, "rows": 5, "mailto": EMAIL,
        "select": "DOI,title,container-title,issued,author"})
    try:
        return get(u)["message"]["items"]
    except Exception:
        return []


def main():
    pubs = json.load(io.open(os.path.join(HERE, "publications.json"), encoding="utf-8"))
    ids_path = os.path.join(HERE, "ids.json")
    ids = json.load(io.open(ids_path, encoding="utf-8"))
    todo = [p for p in pubs if not ids.get(str(p["n"]), {}).get("doi")]
    print(f"{len(todo)} papers to re-examine\n")

    accepted, still = 0, []
    for p in todo:
        t, j = title_journal(p["citation"])
        ct_t, ct_b = clean(t), base(t)
        year = int(p["year"]) if p["year"].isdigit() else 0

        cands = search(t) + (search(f"{t} {j}") if j else [])
        best = None
        for it in cands:
            raw = (it.get("title") or [""])[0]
            if not raw:
                continue
            sim = max(difflib.SequenceMatcher(None, ct_t, clean(raw)).ratio(),
                      difflib.SequenceMatcher(None, ct_b, base(raw)).ratio())
            yr = ((it.get("issued") or {}).get("date-parts") or [[None]])[0][0] or 0
            lai = any((a.get("family") or "").lower() == "lai" for a in it.get("author") or [])
            cj = clean((it.get("container-title") or [""])[0])
            jm = bool(clean(j)) and (clean(j) in cj or cj in clean(j) or
                                     difflib.SequenceMatcher(None, clean(j), cj).ratio() > 0.8)
            score = (sim, lai, jm, abs(yr - year) if yr and year else 9)
            if best is None or sim > best["sim"]:
                best = {"sim": sim, "lai": lai, "jm": jm, "dy": score[3],
                        "doi": it.get("DOI"), "title": raw,
                        "journal": (it.get("container-title") or [""])[0], "yr": yr}
        if not best:
            still.append((p["n"], t, "no candidates")); continue

        # Corroboration, not title alone: the author and year agree, or the
        # journal agrees and the title is a strong match.
        ok = ((best["sim"] >= 0.65 and best["lai"] and best["dy"] <= 1) or
              (best["sim"] >= 0.85 and best["jm"] and best["dy"] <= 1))
        if ok:
            ids[str(p["n"])].update({"doi": best["doi"],
                                     "why": f"pass2 sim {best['sim']:.2f} lai={best['lai']} "
                                            f"journal={best['jm']} dy={best['dy']}"})
            accepted += 1
            print(f"  OK  #{p['n']} {best['doi']}\n      {best['title'][:78]}\n      {best['journal'][:60]} ({best['yr']})")
        else:
            still.append((p["n"], t, f"best sim {best['sim']:.2f} lai={best['lai']} "
                                     f"journal={best['jm']} dy={best['dy']} -> {best['doi']}"))
        time.sleep(0.35)

    # Identifiers for anything newly accepted
    new = [ids[str(n)]["doi"] for n in [x["n"] for x in pubs]
           if ids.get(str(n), {}).get("doi") and not ids[str(n)].get("pmid")]
    if new:
        print(f"\nfetching PubMed/PMC for {len(new)} new DOIs")
        m = ids_for_dois(new)
        for v in ids.values():
            if v.get("doi") and not v.get("pmid"):
                v["pmid"], v["pmcid"] = m.get(v["doi"].lower(), ("", ""))

    io.open(ids_path, "w", encoding="utf-8").write(json.dumps(ids, ensure_ascii=False, indent=1))
    print(f"\naccepted {accepted}; still unresolved {len(still)}")
    for n, t, why in still:
        print(f"  #{n}: {why}\n       {t[:78]}")


if __name__ == "__main__":
    main()
