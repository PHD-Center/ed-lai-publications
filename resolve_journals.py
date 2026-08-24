"""Map each paper's journal to its JCR abbreviation.

JCR will not accept a journal's name — its profile URL takes JCR's own
abbreviation ("BRIT J PSYCHIAT"). The CV writes NLM-style abbreviations
("Br J Clin Pharmacol"), which are a third vocabulary again, so the full title
is taken from Crossref (via the DOI) and looked up from there.

Known abbreviations are seeded from the map already built for
danielhttsai.github.io. The rest need JCR's own search endpoint, which requires a
signed-in Web of Science session; those are listed in journals-todo.json and
simply get no JCR link until then.
"""
import json, io, os, time, html, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
EMAIL = "danielhttsai@gmail.com"
UA = {"User-Agent": f"phd-center.github.io/ed-lai-publications (mailto:{EMAIL})"}
SEED = r"D:\Drive\Daniel website\src\data\jcr-journals.json"


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def norm(s):
    s = (s or "").lower().replace("&", "and")
    for a, b in [("the ", ""), ("-", " "), ("'", ""), ("’", "")]:
        s = s.replace(a, b)
    return " ".join(s.split())


def main():
    ids = json.load(io.open(os.path.join(HERE, "ids.json"), encoding="utf-8"))
    cache_path = os.path.join(HERE, "journals.json")
    cache = json.load(io.open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}

    # Full journal title per DOI, from Crossref.
    todo = [(n, v["doi"]) for n, v in ids.items() if v.get("doi") and n not in cache]
    print(f"fetching journal titles for {len(todo)} papers")
    for i, (n, doi) in enumerate(todo, 1):
        try:
            # 'select' is only valid on the query endpoint, not on /works/{doi}.
            m = get(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}?mailto={EMAIL}")["message"]
            # Crossref returns some titles HTML-escaped ('Pharmacology &amp; Therapeutics');
            # JCR would never match that, so unescape before storing.
            cache[n] = {"title": html.unescape((m.get("container-title") or [""])[0]),
                        "short": html.unescape((m.get("short-container-title") or [""])[0]),
                        "issn": (m.get("ISSN") or [""])[0]}
        except Exception as e:
            cache[n] = {"title": "", "short": "", "issn": "", "err": str(e)[:60]}
        if i % 25 == 0:
            io.open(cache_path, "w", encoding="utf-8").write(json.dumps(cache, ensure_ascii=False, indent=1))
            print(f"   {i}/{len(todo)}")
        time.sleep(0.2)
    io.open(cache_path, "w", encoding="utf-8").write(json.dumps(cache, ensure_ascii=False, indent=1))

    # Match against the abbreviations already confirmed for Daniel's site.
    seed = json.load(io.open(SEED, encoding="utf-8"))
    seed = {norm(k): v for k, v in seed.items() if not k.startswith("_")}

    jcr_path = os.path.join(HERE, "jcr-journals.json")
    jcr = json.load(io.open(jcr_path, encoding="utf-8")) if os.path.exists(jcr_path) else {}
    jcr = {k: v for k, v in jcr.items() if not k.startswith("_")}

    titles = sorted({v["title"] for v in cache.values() if v.get("title")})
    hit, miss = 0, []
    for t in titles:
        if t in jcr:
            hit += 1
            continue
        a = seed.get(norm(t))
        if a:
            jcr[t] = a
            hit += 1
        else:
            miss.append(t)

    out = {"_comment": "Journal full title -> JCR abbreviation. JCR's profile URL "
                       "accepts only its own abbreviation, never the title. Seeded from "
                       "danielhttsai.github.io's map; the rest need JCR's search endpoint "
                       "(a signed-in Web of Science session)."}
    out.update(dict(sorted(jcr.items())))
    io.open(jcr_path, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=2))
    io.open(os.path.join(HERE, "journals-todo.json"), "w", encoding="utf-8").write(
        json.dumps(sorted(miss), ensure_ascii=False, indent=1))

    papers = sum(1 for v in cache.values() if v.get("title") in jcr)
    print(f"\ndistinct journals: {len(titles)}")
    print(f"  with a JCR abbreviation : {hit}  ({papers} papers)")
    print(f"  still needing one       : {len(miss)}  -> journals-todo.json")


if __name__ == "__main__":
    main()
