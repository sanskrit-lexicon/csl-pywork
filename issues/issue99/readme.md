_Created: 29-12-2026 · Last updated: 29-12-2026_

# Issue 99 — ARMH runtime error: `unrecognised dictionary 'armh'`

**Ref:** <https://github.com/sanskrit-lexicon/csl-pywork/issues/99> · Handoff H9311 (OxAlpha)

## What was broken

`sh generate_dict.sh armh ../../ARMHScan/2020/` on the Cologne server stopped at its third stage,
and `fri` failed the same way (issue comment, 13-10-2026):

```text
BEGIN generate_ab_bib_ls.sh armh ../../ARMHScan/2020
ERROR: unrecognised dictionary 'armh' derived from path '../../ARMHScan/2020/pywork'
END generate_ab_bib_ls.sh armh ../../ARMHScan/2020
STOP generate_dict.sh: generate_ab_bib_ls.sh exited with status 1
```

`armh` and `fri` were missing from `DICT_LIST` in
[`generate_ab_bib_ls.sh`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/v02/generate_ab_bib_ls.sh).

## Fix

Already on `main` since [5f9d510](https://github.com/sanskrit-lexicon/csl-pywork/commit/5f9d510acafc786a6a413eb68fcddc64a5f41c3e)
(12-11-2026): both codes added. This change adds the guard and the run receipt, it does not touch the script.

## What this change adds

[`tests/test_generate_ab_bib_ls_dict_list.py`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/tests/test_generate_ab_bib_ls_dict_list.py) runs the
real script, in the 2-argument form `generate_dict.sh` uses, for every dictionary the generator can build:
the 46 codes in the `dictparms` registry plus every `generate_dict.sh` call in `redo_cologne_all.sh` and
`redo_xampp_all.sh`. Each must exit 0 and print `Done. Scripts generated for <dict>.` A negative control
keeps an unknown code refused. The full-build CI job for `armh` is added to the `dict-xml-build` matrix
of `xml-parse.yml` in the companion PR for #98 (same line, kept in one PR so the two merge in any order).

## Run receipt — issue command, current `main` (29-12-2026)

Sandbox shaped like the CI `dict-xml-build` job: siblings `csl-orig` and `csl-websanlexicon` at their
`origin/main`, extracted with `git archive` (nothing written into the canonical clones).

```text
sandbox=<sandbox>/armh
csl-pywork tree: HEAD=9babad641c52464ff27db6b9b2fb111b3c25390d branch=h9311-drain
csl-pywork dirty files: 0
csl-orig: 6fc1ae9665faeac7297a693c717f944a2e98217d (sparse v02/armh)
csl-websanlexicon: 2a1570ec3bbae09a32fa71acb1c181da77270145
host: Darwin 27.2.0 | python3 Python 3.13.15 | xmllint: using libxml version 20913 | mako 1.4.3
```
**Command** (from `csl-pywork/v02`): `sh generate_dict.sh armh tempparent/armh` — **exit status 0**, 5 s.

Key lines:

```text
BEGIN generate_ab_bib_ls.sh armh tempparent/armh
Done. Scripts generated for armh.
END generate_ab_bib_ls.sh armh tempparent/armh
BEGIN generate_web.sh armh tempparent/armh
END generate_web.sh armh tempparent/armh
...
All records parsed by ET
xmllint on armh.xml...
xmllint is installed.
armh.sqlite...
...
7912 rows written to armh.sqlite
...
create new armhtxt.zip
create new armhxml.zip
```

Full output:

```text
GENERATING ARMH DICTIONARY DISPLAY AT tempparent/armh
BEGIN generate_orig.sh armh tempparent/armh
END generate_orig.sh armh tempparent/armh
BEGIN generate_pywork.sh armh tempparent/armh
END generate_pywork.sh armh tempparent/armh
BEGIN generate_ab_bib_ls.sh armh tempparent/armh
Done. Scripts generated for armh.
END generate_ab_bib_ls.sh armh tempparent/armh
BEGIN generate_web.sh armh tempparent/armh
END generate_web.sh armh tempparent/armh

BEGIN execution of pywork code at tempparent/armh/pywork
regenerate armh headwords
construct xxxhw.txt
BEGIN hw.py
0 extra headwords from hwextra/armh_hwextra.txt
47058 lines read from ../orig/armh.txt
7907 entries found
7907 lines written to armhhw.txt
END hw.py

BEGIN hw2.py
END hw2.py
BEGIN hw0.py
END hw0.py
regenerate armh.xml and postxml files
BEGIN redo_xml.sh
construct armh.xml...
BEGIN make_xml.py
make_xml.py BEGINS !!!!!
All records parsed by ET
make_xml.py ENDS !!!!!
END make_xml.py
xmllint on armh.xml...
xmllint is installed.
armh.sqlite...
BEGIN pywork/redo_postxml.sh
cp armhheader.xml ../web/

BEGIN sqlite
remaking armh.sqlite from ../armh.xml with python...
sqlite.py: dictionary code= armh
7912 lines read from ../armh.xml
create_index takes 0.01 seconds
7912 rows written to armh.sqlite
0.05 seconds for batch size 10000
moving armh.sqlite to web/sqlite/
END sqlite
7907 records read from ../armh.xml
7903 records written to query_dump.txt
7904 lines indexed from query_dump.txt
index written to query_dump.sqlite3
END redo_xml.sh
BEGIN pywork/redo_postxml.sh
cp armhheader.xml ../web/

BEGIN sqlite
remaking armh.sqlite from ../armh.xml with python...
sqlite.py: dictionary code= armh
7912 lines read from ../armh.xml
create_index takes 0.01 seconds
7912 rows written to armh.sqlite
0.06 seconds for batch size 10000
moving armh.sqlite to web/sqlite/
END sqlite
7907 records read from ../armh.xml
7903 records written to query_dump.txt
7904 lines indexed from query_dump.txt
index written to query_dump.sqlite3
regenerate downloads 
BEGIN: downloads/redo_txt.sh
copying files from ../pywork to txt/
create new armhtxt.zip
END: downloads/redo_txt.sh
BEGIN: downloads/redo_xml.sh
copying files from ../pywork to xml/
create new armhxml.zip
END: downloads/redo_xml.sh
BEGIN: downloads/redo_web1.sh
END: downloads/redo_web1.sh
*****************************************************
```


## Controls — the receipt means something

Same sandbox, `v02/generate_ab_bib_ls.sh` taken from `5f9d510^` — the issue, reproduced in full:

```text
GENERATING ARMH DICTIONARY DISPLAY AT tempparent/armh
BEGIN generate_orig.sh armh tempparent/armh
END generate_orig.sh armh tempparent/armh
BEGIN generate_pywork.sh armh tempparent/armh
END generate_pywork.sh armh tempparent/armh
BEGIN generate_ab_bib_ls.sh armh tempparent/armh
ERROR: unrecognised dictionary 'armh' derived from path 'tempparent/armh/pywork'
END generate_ab_bib_ls.sh armh tempparent/armh
STOP generate_dict.sh: generate_ab_bib_ls.sh exited with status 1
exit_status=1
```
The failing step alone (`sh generate_ab_bib_ls.sh armh <dir>/pywork`):

| Tree | stdout (first line) | exit |
|---|---|---|
| `5f9d510^` | `ERROR: unrecognised dictionary 'armh' derived from path '<sandbox>/ctl/armhprefix/pywork'` | 1 |
| `main` 9babad6 | `Done. Scripts generated for armh.` | 0 |

Regression tests on the pre-fix tree: 4 failures, all for `armh` and `fri`; 0 on `main`.

## Known limits

- Run on macOS (Darwin 27.2, libxml 2.9.13, Python 3.13), not on the Cologne server. The CI matrix job is
  the Linux receipt.

_Dr. Mārcis Gasūns_
