# Publications — Edward Chia-Cheng Lai

A single-page, self-contained publication list for Prof. Edward Chia-Cheng Lai,
Professor in the School of Pharmacy at National Cheng Kung University and
Director of the Population Health Data Center (PHDc).

**Live:** https://phd-center.github.io/ed-lai-publications/

## What this is

`index.html` is the whole site: no build step, no framework, no external
requests. It is generated from the public version of Prof. Lai's CV, so the
citations read as the CV has them.

- 204 peer-reviewed papers, grouped by year, newest first
- His name is normalised to **ECCL** and bolded in every entry, so it reads
  identically throughout and is easy to find in a long author list
- Papers where he is corresponding author are marked and given a green rule
- Impact factor and category ranking as recorded in the CV
- Client-side search across author, title and journal

## Regenerating

```bash
python build.py "path/to/CV_EDLai_<date>(public).doc"
```

That rewrites `index.html` and `publications.json` (the same data as structured
JSON, should anything else need to consume it).

**The CV is not kept in this repository, deliberately.** Even the "public
version" carries a personal mobile number, birth year and sex, none of which
belongs in a public repo. The generated page contains only publications.

## Notes on the source

The extraction handles a few quirks in the CV:

- His name is spelled six ways across the 204 entries — hyphenated,
  unhyphenated, initialised as `E C-C Lai`, and once as `Chai-Cheng` (entry 154,
  a typo). All are normalised to `ECCL`, so the typo never reaches the page.
  Worth correcting in the CV itself.
- A page range can look like a year (`2067-2076`), so the year is taken from the
  date block rather than the last four-digit number.
- Co-author names and the rest of each citation are reproduced verbatim.
