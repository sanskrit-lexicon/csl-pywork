"""Mako-rendered probe for sqlite.py's duplicate-lnum diagnostic (bughunt LOW-2).

Mako is not installed in CI, so this module is skipped there; it runs on any
box with mako (the same dependency the real generation pipeline has).
"""
import subprocess
import sys
from pathlib import Path

import pytest

mako_template = pytest.importorskip("mako.template")

SCRIPT = Path(__file__).parent.parent / "v02" / "makotemplates" / "pywork" / "sqlite" / "sqlite.py"


def test_duplicate_lnum_names_the_pair(tmp_path):
    rendered = mako_template.Template(SCRIPT.read_text(encoding="utf-8")).render(dictlo="mw")
    script = tmp_path / "sqlite_mw.py"
    script.write_text(rendered, encoding="utf-8")
    # two records sharing lnum=1 -> UNIQUE(lnum) violation on the second
    (tmp_path / "mw.xml").write_text(
        "<H><key1>a</key1><L>1</L>\n<H><key1>b</key1><L>1</L>\n", encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, str(script), "mw.xml", "mw.sqlite"],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode != 0, "a duplicate lnum must fail the build"
    # pre-fix the message said "UNIQUE constraint failed for lnum=1, key=a,
    # row_index=0" (the innocent first row); it must name the real PAIR
    assert "keys=a and b" in result.stdout
