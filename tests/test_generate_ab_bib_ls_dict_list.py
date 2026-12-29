"""`generate_ab_bib_ls.sh` must recognise every dictionary the generator builds
(csl-pywork #99, H9311).

`generate_dict.sh <dict> <outdir>` runs `sh generate_ab_bib_ls.sh "$dict"
"$outdir/pywork"` as its third stage and stops on a nonzero status. `armh` and
`fri` were missing from the script's `DICT_LIST`, so on the Cologne server:

    BEGIN generate_ab_bib_ls.sh armh ../../ARMHScan/2020
    ERROR: unrecognised dictionary 'armh' derived from path '../../ARMHScan/2020/pywork'
    STOP generate_dict.sh: generate_ab_bib_ls.sh exited with status 1

The fix (5f9d510) added both codes. These tests run the real script for every
dictionary the generator can build -- the `dictparms` registry plus every
`generate_dict.sh` call in the batch scripts -- so a code added in one place and
not the other fails in pytest instead of on the server.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

V02 = Path(__file__).parent.parent / "v02"
SCRIPT = V02 / "generate_ab_bib_ls.sh"
BATCH_SCRIPTS = ("redo_cologne_all.sh", "redo_xampp_all.sh")
BATCH_CALL = re.compile(r"^\s*sh\s+generate_dict\.sh\s+(\w+)\s", re.MULTILINE)

sys.path.insert(0, str(V02))
from dictparms import alldictparms  # noqa: E402


def batch_dicts(name: str) -> set:
    """Dictionary codes a batch script passes to generate_dict.sh."""
    return set(BATCH_CALL.findall((V02 / name).read_text(encoding="utf-8")))


def buildable_dicts() -> set:
    dicts = set(alldictparms)
    for name in BATCH_SCRIPTS:
        dicts |= batch_dicts(name)
    return dicts


ALL_DICTS = sorted(buildable_dicts())


def run_script(dictlo: str, pywork_dir: Path, cwd: Path):
    """The 2-argument form generate_dict.sh uses (dict, then the pywork dir)."""
    return subprocess.run(
        ["sh", str(SCRIPT), dictlo, str(pywork_dir)],
        capture_output=True, text=True, cwd=str(cwd),
    )


@pytest.mark.parametrize("dictlo", ALL_DICTS)
def test_script_accepts_every_buildable_dictionary(tmp_path, dictlo):
    result = run_script(dictlo, tmp_path / "pywork", tmp_path)
    assert result.returncode == 0, f"generate_ab_bib_ls.sh {dictlo}: {result.stdout.strip()}"
    assert f"Done. Scripts generated for {dictlo}." in result.stdout


@pytest.mark.parametrize("dictlo", ["armh", "fri"])
def test_issue_99_dictionaries_are_accepted(tmp_path, dictlo):
    """Regression pin for #99 (ARMH, and FRI from the issue comment)."""
    result = run_script(dictlo, tmp_path / "pywork", tmp_path)
    assert "unrecognised dictionary" not in result.stdout
    assert result.returncode == 0, result.stdout


def test_registry_and_batch_scripts_agree():
    """A code one batch script builds but the registry lacks fails at stage 1."""
    assert set(batch_dicts("redo_cologne_all.sh")) == set(alldictparms)
    assert set(batch_dicts("redo_xampp_all.sh")) == set(alldictparms)


def test_unknown_dictionary_is_still_refused(tmp_path):
    """Negative control: the guard must not pass because the script accepts anything."""
    result = run_script("nosuchdict", tmp_path / "pywork", tmp_path)
    assert result.returncode != 0
    assert "unrecognised dictionary 'nosuchdict'" in result.stdout
