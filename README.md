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
- Every author is rendered as surname + initials (`Lai ECC`), the convention used
  on danielhttsai.github.io, with Prof. Lai's name bolded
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

- Authors are written out in full and inconsistently: the same person appears as
  `Shih-Chieh Shao`, `Shih Chieh Shao` and `Shieh-Chieh Shao`. Abbreviating to
  surname + initials collapses all three onto `Shao SC`. The same applies to the
  six spellings of Prof. Lai's own name, one of which is a typo (`Chai-Cheng`,
  entry 154) — worth correcting in the CV itself.
- Two names lost their space in the CV (`Chih-HungChen`, `Yu-WeiChen`) and one
  compound surname is reversed once (`Yea-Huei Yang Kao` for `Kao Yang`). All are
  handled in `build.py` and listed there; also worth fixing at source.
- `authors-review.md` records every CV spelling and what it became, so the
  rewrite is auditable rather than trusted.
- A page range can look like a year (`2067-2076`), so the year is taken from the
  date block rather than the last four-digit number.
- The author block cannot be found by splitting on the first `. `: dotted
  initials sit inside names (`J. Simon Bell`, `Philip C. M. Au`), which truncated
  11 entries mid-name. Two boundary rules are computed and the earlier wins.
- Title, journal, date, impact factor and ranking are reproduced verbatim; only
  author names are rewritten.
