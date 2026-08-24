# Publications — Edward Chia-Cheng Lai

A single-page, self-contained publication list for Prof. Edward Chia-Cheng Lai,
Professor in the School of Pharmacy at National Cheng Kung University and
Director of the Population Health Data Center (PHDc).

## What this is

`index.html` is the whole site: no build step, no framework, no external
requests. It is generated from the public version of Prof. Lai's CV, so the
citations read exactly as the CV has them.

- 204 peer-reviewed papers, grouped by year, newest first
- His name is bolded in every entry, and papers where he is corresponding author
  are marked and given a green rule
- Impact factor and category ranking as recorded in the CV
- Client-side search across author, title and journal

## Regenerating

The page is built by `build.py` from the CV `.doc`. Update the CV, then:

```bash
python build.py
```

That rewrites `index.html` and `publications.json` (the same data as structured
JSON, if anything else ever needs to consume it).

Note the extraction handles a few quirks in the source: the CV spells his name
six different ways (hyphenated, unhyphenated, initialised as "E C-C Lai", and one
typo — "Chai-Cheng" in entry 154), and a page range can look like a year. The
citation text itself is never rewritten.
