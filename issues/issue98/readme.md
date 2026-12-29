_Created: 29-12-2026 · Last updated: 29-12-2026_

# Issue 98 — PE runtime error: `Redefinition of element pe`

**Ref:** <https://github.com/sanskrit-lexicon/csl-pywork/issues/98> · Handoff H9311 (OxAlpha)

## What was broken

`sh generate_dict.sh pe ../../PEScan/2020/` on the Cologne server stopped before the sqlite was built:

```text
pe.dtd:50: validity error : Redefinition of element pe
<!ELEMENT pe (#PCDATA) >  <!-- person ending/verbal ending, PWG-->
                        ^
xmllint is installed.
STOP redo_xml.sh: make_xml.py status 0, xmllint status 4 — redo_postxml.sh NOT run
STOP generate_dict.sh: redo_xml.sh exited with status 1
```

[`one.dtd`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/v02/makotemplates/pywork/one.dtd) is rendered once per dictionary as `<dict>.dtd`.
For PE the root element is `pe`, and the template also carried a PWG-only `<pe>` tag, so the rendered
`pe.dtd` declared `pe` twice.

## Fix

Already on `main` since [5f9d510](https://github.com/sanskrit-lexicon/csl-pywork/commit/5f9d510acafc786a6a413eb68fcddc64a5f41c3e)
(12-11-2026): the PWG tag is skipped when `dictlo == 'pe'`. This change adds the guard and the run receipt,
it does not touch the template.

## What this change adds

- [`tests/test_one_dtd_no_redefinition.py`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/tests/test_one_dtd_no_redefinition.py) — real-Mako
  render of `one.dtd` for all 46 registered dictionaries: no element declared twice, `pe` declared exactly
  once as the root, and the exact `redo_xml.sh` step (`xmllint --noout --valid`) exits 0 (skipped where
  xmllint is absent).
- CI: `mako` installed for the unit-test job; `pe` and `armh` added to the `dict-xml-build` matrix of
  [xml-parse.yml](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/.github/workflows/xml-parse.yml), which runs `generate_dict.sh` fail-closed.

## Run receipt — issue command, current `main` (29-12-2026)

Sandbox shaped like the CI `dict-xml-build` job: siblings `csl-orig` and `csl-websanlexicon` at their
`origin/main`, extracted with `git archive` (nothing written into the canonical clones).

```text
sandbox=<sandbox>/pe
csl-pywork tree: HEAD=9babad641c52464ff27db6b9b2fb111b3c25390d branch=h9311-drain
csl-pywork dirty files: 0
csl-orig: 6fc1ae9665faeac7297a693c717f944a2e98217d (sparse v02/pe)
csl-websanlexicon: 2a1570ec3bbae09a32fa71acb1c181da77270145
host: Darwin 27.2.0 | python3 Python 3.13.15 | xmllint: using libxml version 20913 | mako 1.4.3
```
**Command** (from `csl-pywork/v02`): `sh generate_dict.sh pe tempparent/pe` — **exit status 0**, 11 s.

Key lines:

```text
BEGIN generate_ab_bib_ls.sh pe tempparent/pe
Done. Scripts generated for pe.
END generate_ab_bib_ls.sh pe tempparent/pe
...
BEGIN make_xml.py
make_xml.py BEGINS !!!!!
All records parsed by ET
make_xml.py ENDS !!!!!
END make_xml.py
xmllint on pe.xml...
xmllint is installed.
pe.sqlite...
...
8804 rows written to pe.sqlite
...
create new petxt.zip
create new pexml.zip
```

Full output:

```text
GENERATING PE DICTIONARY DISPLAY AT tempparent/pe
BEGIN generate_orig.sh pe tempparent/pe
END generate_orig.sh pe tempparent/pe
BEGIN generate_pywork.sh pe tempparent/pe
END generate_pywork.sh pe tempparent/pe
BEGIN generate_ab_bib_ls.sh pe tempparent/pe
Done. Scripts generated for pe.
END generate_ab_bib_ls.sh pe tempparent/pe
BEGIN generate_web.sh pe tempparent/pe
END generate_web.sh pe tempparent/pe

BEGIN execution of pywork code at tempparent/pe/pywork
regenerate pe headwords
construct xxxhw.txt
BEGIN hw.py
0 extra headwords from hwextra/pe_hwextra.txt
144816 lines read from ../orig/pe.txt
8799 entries found
8799 lines written to pehw.txt
END hw.py

BEGIN hw2.py
END hw2.py
BEGIN hw0.py
END hw0.py
regenerate pe.xml and postxml files
BEGIN redo_xml.sh
construct pe.xml...
BEGIN make_xml.py
make_xml.py BEGINS !!!!!
All records parsed by ET
make_xml.py ENDS !!!!!
END make_xml.py
xmllint on pe.xml...
xmllint is installed.
pe.sqlite...
BEGIN pywork/redo_postxml.sh
cp peheader.xml ../web/

BEGIN sqlite
remaking pe.sqlite from ../pe.xml with python...
sqlite.py: dictionary code= pe
8804 lines read from ../pe.xml
create_index takes 0.02 seconds
8804 rows written to pe.sqlite
0.24 seconds for batch size 10000
moving pe.sqlite to web/sqlite/
END sqlite
8799 records read from ../pe.xml
6661 records written to query_dump.txt
6662 lines indexed from query_dump.txt
index written to query_dump.sqlite3
END redo_xml.sh
BEGIN pywork/redo_postxml.sh
cp peheader.xml ../web/

BEGIN sqlite
remaking pe.sqlite from ../pe.xml with python...
sqlite.py: dictionary code= pe
8804 lines read from ../pe.xml
create_index takes 0.01 seconds
8804 rows written to pe.sqlite
0.16 seconds for batch size 10000
moving pe.sqlite to web/sqlite/
END sqlite
8799 records read from ../pe.xml
6661 records written to query_dump.txt
6662 lines indexed from query_dump.txt
index written to query_dump.sqlite3
regenerate downloads 
BEGIN: downloads/redo_txt.sh
copying files from ../pywork to txt/
create new petxt.zip
END: downloads/redo_txt.sh
BEGIN: downloads/redo_xml.sh
copying files from ../pywork to xml/
create new pexml.zip
END: downloads/redo_xml.sh
BEGIN: downloads/redo_web1.sh
END: downloads/redo_web1.sh
*****************************************************
```


## Controls — the receipt means something

Pre-fix tree = same sandbox with `v02/makotemplates/pywork/one.dtd` taken from `5f9d510^`.

| Tree | `<!ELEMENT pe` in rendered `pe.dtd` | `xmllint --noout --valid` | exit |
|---|---|---|---|
| `5f9d510^` | 2 (lines 7 and 50) | `pe.dtd:50: validity error : Redefinition of element pe` | 4 |
| `main` 9babad6 | 1 (line 8) | no output | 0 |

Validating the real 8.3 MB `pe.xml` built above against the pre-fix DTD:

```text
pe.dtd:50: validity error : Redefinition of element pe
<!ELEMENT pe (#PCDATA) >  <!-- person ending/verbal ending, PWG-->
                        ^
xmllint exit_status=4
```
Regression tests on the pre-fix tree: 3 failures, all for `pe`
(`test_rendered_dtd_declares_no_element_twice[pe]`, `test_pe_dtd_declares_the_root_element_pe_exactly_once`,
`test_rendered_dtd_validates_a_minimal_document[pe]`); 0 on `main`. Suite 299 → 393 passed with this
change alone (94 new tests).

## Known limits

- Run on macOS (Darwin 27.2, libxml 2.9.13, Python 3.13), not on the Cologne server. The CI matrix job is
  the Linux receipt.
- Not changed here: `generate_dict.sh` runs `redo_postxml.sh` twice (once inside `redo_xml.sh`, once
  directly), visible as a repeated block in the output. Pre-existing, harmless, out of scope.

_Dr. Mārcis Gasūns_
