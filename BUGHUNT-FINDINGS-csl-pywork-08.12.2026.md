# Bug hunt — csl-pywork — 08.12.2026

_Created: 08-12-2026 · Last updated: 08-12-2026_

By Гасунс · repo [`sanskrit-lexicon/csl-pywork`](https://github.com/sanskrit-lexicon/csl-pywork) ·
base commit `479802f` (`origin/main`, 04-12-2026).

## Verdict

**2 HIGH (both fixed in this run, each pinned failing-before/passing-after) · 1 MEDIUM (report-only) ·
3 LOW (report-only) · 1 class-level residual → handoff [H8842](https://github.com/gasyoun/Uprava/blob/main/handoffs/archive/H8842-DeepSeek_csl-pywork_updateByLine-lnum-zero-class-sweep_08.12.26.md).**

No committed secrets, no money rows, no `stenogrammy/` path read or touched.

**Follow-up (08-12-2026, same day):** MEDIUM-1 and LOW-1..3 were fixed on request after this
report landed - see [Follow-up fixes](#follow-up-fixes-08-12-2026).

## What verified green (baseline, before the hunt)

- `python3 -m pytest tests/ -q` — **276 passed** at `origin/main` `479802f`.
- `ruff check --select F,B,S301,S307,S310` over `v02/*.py`, `v02/utilities/`, `scripts/`, `tests/` —
  only style-class hits in the active set (`B904` ×2 in `redo_xampp_selective.py`, unused imports in tests);
  `v00/install.py` carries the one real `F821` (LOW-1).
- `shellcheck -S warning` over `v02/*.sh` + templates — no unquoted-expansion class beyond the
  already-known ones; the apparent `(` parse errors in `redo_hw.sh` are Mako `%if` syntax, not shell.

Method: bug-oriented ruff sweep → manual read of the active core (`redo_xampp_selective.py`,
`generate_dict.sh`, `redo_postxml.sh`, `sqlite/redo.sh`, `sqlite.py`, `make_xml.py`, `hwparse.py`,
`parseheadline.py`, `hw0/hw2.py`, the webtc2 builders, `utilities/`) → **live probe for every finding
below** (nothing here is inferred).

---

## HIGH

### 🔴 HIGH-1 — `updateByLine.py`: line number `0` silently edits the **last** line (FIXED)

[`v02/makotemplates/pywork/updateByLine.py#L100-L107`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/v02/makotemplates/pywork/updateByLine.py#L100-L107)

```python
lnum = int(change.lnumstr)
irec = lnum - 1 # since lnum assumed to start at 1
try:
 oldrec = recs[irec]
except Exception:
 print("lnum error: ", change.lnumstr)
 exit(1)
```

The guard was written for out-of-range **high** numbers. `lnum=0` makes `irec == -1`, and Python's
negative indexing returns the **last** record instead of raising: the `oldtext` comparison then passes
whenever the change file says `0 old <last line>`, the edit lands on the wrong line, and the script
exits 0. The module docstring's contract is "starting at 1", so `0` is invalid input that must be
refused, not re-mapped.

Live probe (4-line input, the canonical template):

```
$ printf 'line-one\nline-two\nline-three\nline-four\n' > in.txt
$ printf '0 old line-four\n0 new SILENT-WRONG-LINE\n' > chg.txt
$ python3 v02/makotemplates/pywork/updateByLine.py in.txt chg.txt out.txt
4 lines read from in.txt
4 records written to out.txt
1 change transactions from chg.txt
1 of type new            <- exit 0, no warning
$ diff in.txt out.txt
4c4
< line-four
---
> SILENT-WRONG-LINE
```

Why HIGH: this is the core correction-pipeline engine (the test file calls it exactly that) and every
dictionary correction is a change file applied through it. A silent wrong-line edit is corpus
corruption no downstream check attributes to this script.

**Fix:** reject `lnum < 1` before indexing, with the same loud exit as the out-of-range path.
**Pin:** `tests/test_updateByLine.py::TestErrorHandling::test_zero_line_number_is_refused_not_wrapped`
— same command both sides, `python3 -m pytest tests/test_updateByLine.py -q`:
**pre-fix 1 failed / 15 passed · post-fix 16 passed.**

**Class sibling sweep (not closed by this fix):** `grep -rl "irec = lnum - 1"` over `~/Documents/GitHub`
finds **101 copies** in 15 trees: MWS 28 · PWK 18 · PWG 17 · COLOGNE 6 · BUR 4 · BOP 4 · BEN 4 ·
AP90 4 · csl-corrections 3 · SCH 3 · GRA 3 · mw-dev 2 · csl-pywork 2 (`v00/makotemplates` + this
template) · csl-orig 2 (`v02/stc/abbrev`, `v02/gra/greek`) · SKD 1. COLOGNE's active copy was fixed
02-12-2026 but its `issues/` workspaces, `eascii/eachanges-degree` and `updateByLine_python2.py` remain.
Per the fix-lane contract an instance patch that leaves the class live is a defect, so ONE class-level
handoff was minted: **H8842**.

### 🔴 HIGH-2 — a failed sqlite build still ships an empty DB to `web/sqlite/` and the chain exits 0 (FIXED)

[`v02/makotemplates/pywork/sqlite/redo.sh`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/v02/makotemplates/pywork/sqlite/redo.sh)
· [`v02/makotemplates/pywork/redo_postxml.sh`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/v02/makotemplates/pywork/redo_postxml.sh)

`redo.sh` ran `python3 sqlite.py $xml $sqlitedb` with no status check and then `mv`'d the file into
`../../web/sqlite/` unconditionally; `redo_postxml.sh` captured its output but checked nothing, and its
last statement is a `cd`, so it always exits 0. `generate_dict.sh`'s P5 fail-closed gate therefore never
sees a failed sqlite build.

Live probe (real rendered `redo.sh` + `sqlite.py`, XML with a duplicate `<L>`):

```
$ printf '<H><key1>a</key1><L>1</L>\n<H><key1>b</key1><L>1</L>\n' > mw.xml
$ sh redo.sh
remaking mw.sqlite from ../mw.xml with python...
UNIQUE constraint failed: mw.lnum          <- sqlite.py dies, traceback
moving mw.sqlite to web/sqlite/
$ echo $?
0                                          <- the whole step reports success
$ python3 -c "import sqlite3; con=sqlite3.connect('web/sqlite/mw.sqlite'); print(con.execute('select count(*) from mw').fetchone())"
(0,)                                       <- the site now serves an EMPTY dictionary DB
```

Why HIGH: user-visible breakage of the deployed site with zero signal anywhere in the pipeline.

**Fix:** `redo.sh` fails closed (`|| exit 1` on the build and on the `mv`); `redo_postxml.sh`
propagates the sqlite step's status after its diagnostic awk, checks `cp` of the header, and
`|| exit 1` on every `sh redo.sh` it chains (webtc2, ab, auth, mw key/root tables).
**Pin:** `tests/test_redo_failclosed.py` (2 tests, stub-based). Same command both sides,
`python3 -m pytest tests/test_redo_failclosed.py -q`: **pre-fix 2 failed · post-fix 2 passed.**

---

## MEDIUM

### 🟠 MEDIUM-1 — `make_xml.py` replaces the previous good XML *before* the parse-error verdict

[`v02/makotemplates/pywork/make_xml.py`](https://github.com/sanskrit-lexicon/csl-pywork/blob/main/v02/makotemplates/pywork/make_xml.py) (end of `make_xml`)

```python
# P4: the completed file replaces the old one atomically, only on success
os.replace(fileout_tmp, fileout)
if (nerr == 0): ...
else:
 # P3: malformed records must fail the pipeline, not ship in <dict>.xml
 sys.exit(1)
```

When `nerr > 0` the malformed records are already written and the file has already replaced the
previous good `<dict>.xml`; the pipeline then exits 1. Both comments state the opposite contract.
The exit code is honest, but the on-disk artifact is the broken one and the last good XML is gone.
Report-only per the MEDIUM rule.

## LOW

- **LOW-1** `v00/install.py`: `copyfiles()` calls `copyfile` which is never imported (`F821`) — dead
  today (no caller), a `NameError` the moment someone calls it. Legacy `v00` tree.
- **LOW-2** `sqlite.py::insert_batch`: after a partial `executemany`, the diagnostic loop re-executes
  from the first row, which collides with itself and prints `UNIQUE constraint failed for lnum=1,
  key=a, row_index=0` while the true duplicate is a *pair* (`a`/`b` share lnum 1). The message names
  the wrong row and never shows the duplicate pair.
- **LOW-3** `parseheadline.py::test()`: `print(out.encode('utf-8'))` under Python 3 prints `b'…'`
  reprs (cosmetic; the function itself is correct).

## Checked and refuted (do not "fix")

- **`build_query_index.py` non-atomic rebuild** looked like a silent-corruption lead (old index
  removed first, `meta.dumpsize` inserted before the lines). Probe: a crash before `commit()` rolls
  the meta row back too, so `querymodel.php`'s dumpsize check fails and it falls back to the plain
  scan. Worst case is slow search, never wrong results.
- **`redo_xampp_selective.py`** (`B904` ×2): style only; the `DriverError` messages carry the cause.

## Coverage notes

Hunted the active core only: the `v02/distinctfiles/*` per-dictionary copies and `v00/distinctscripts/*`
are vendored per-dictionary copies of the same generators, swept by ruff but not hand-read.
Mako templates were read as templates (they are not valid Python and are not compiled).

## Follow-up fixes (08-12-2026)

MG asked to fix the MEDIUM and the three LOWs in the same day. Each row below is fixed and,
where a pin is possible without CI-only dependencies, pinned failing-before/passing-after.

- **MEDIUM-1** `make_xml.py`: `os.replace` now runs only when `nerr == 0`; on parse errors the
  temp file is dropped and the previous good `<dict>.xml` stays. No unit pin (the builder needs
  a full dictionary tree) - covered by the CI `Full make_xml build + ET parse` jobs + review.
- **LOW-1** `v00/install.py`: `copyfile` -> `shutil.copyfile`. Pin: `ruff check --select F821
  v00/install.py` - **before 1 error · after clean**.
- **LOW-2** `sqlite.py::insert_batch`: the partial batch is rolled back before the diagnostic, which
  now names the duplicate PAIR (`keys=a and b`) instead of an innocent row. Pin:
  `tests/test_sqlite_diagnostic.py` (mako-gated; skipped in CI where mako is absent) -
  **before failed · after passed**.
- **LOW-3** bytes-repr prints: every `print(x.encode('utf-8'))` in the ACTIVE templates
  (`hw.py`, `updateByLine.py`, `parseheadline.py`, `digentry.py`, v00 twins) is now `print(x)`.
  Pins: `tests/test_parseheadline.py::test_test_output_is_text_not_bytes_repr` and
  `tests/test_updateByLine.py::TestErrorHandling::test_error_message_is_text_not_a_bytes_repr`
  - both **failed before · passed after**. The vendored per-dictionary copies keep the old shape
  (same residual family as H8842).

Suite after the follow-up: **284 passed**.
