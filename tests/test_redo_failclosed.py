"""Fail-closed tests for the shell build chain (bughunt 08.12.2026 HIGH-2).

`sqlite/redo.sh` used to move a half-built (or empty) `<dict>.sqlite` into
`web/sqlite/` even after `sqlite.py` died, and `redo_postxml.sh` ignored that
script's exit status -- so `generate_dict.sh`'s P5 fail-closed gate never saw
the failure and the site could serve an empty dictionary database silently.

The templates are Mako; the tests render them textually. That shortcut is
valid only for dictlo='mw', where every `%if` condition in both files is
true, so dropping the `%` control lines keeps exactly the branch Mako would.
"""
import subprocess
from pathlib import Path

PYWORK = Path(__file__).parent.parent / "v02" / "makotemplates" / "pywork"


def render(text: str, dictlo: str = "mw") -> str:
    """Textual Mako render, valid only when every %if is true for `dictlo`."""
    out = []
    for line in text.splitlines():
        if line.startswith("%"):
            continue
        out.append(line.replace("${dictlo}", dictlo))
    return "\n".join(out) + "\n"


def write_stub(path: Path, exit_code: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\nexit {exit_code}\n", encoding="utf-8")
    path.chmod(0o755)


def test_sqlite_redo_does_not_ship_a_broken_db(tmp_path):
    """A failing sqlite.py must leave web/sqlite/ untouched and exit nonzero."""
    pywork = tmp_path / "pywork"
    sqlite_dir = pywork / "sqlite"
    sqlite_dir.mkdir(parents=True)
    (tmp_path / "web" / "sqlite").mkdir(parents=True)
    (sqlite_dir / "redo.sh").write_text(
        render((PYWORK / "sqlite" / "redo.sh").read_text(encoding="utf-8")), encoding="utf-8"
    )
    # stub: writes a partial db, then dies like the real sqlite.py does on a
    # malformed line or a UNIQUE(lnum) violation
    (sqlite_dir / "sqlite.py").write_text(
        "import pathlib, sys\n"
        "pathlib.Path(sys.argv[2]).write_text('partial')\n"
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    (pywork / "mw.xml").write_text("<H/>\n", encoding="utf-8")
    result = subprocess.run(
        ["sh", "redo.sh"], cwd=sqlite_dir, capture_output=True, text=True
    )
    assert result.returncode != 0, "redo.sh must fail when sqlite.py fails"
    assert not (tmp_path / "web" / "sqlite" / "mw.sqlite").exists(), (
        "the broken db must never reach web/sqlite/"
    )


def test_redo_postxml_propagates_sqlite_failure(tmp_path):
    """A failing sqlite/redo.sh must fail redo_postxml.sh, not be swallowed."""
    pywork = tmp_path / "pywork"
    pywork.mkdir()
    (pywork / "mwheader.xml").write_text("<header/>\n", encoding="utf-8")
    (pywork / "web").mkdir()
    write_stub(pywork / "sqlite" / "redo.sh", 1)
    for d in ("webtc2", "mwab", "mwauth", "westmwtab", "whitmwtab"):
        write_stub(pywork / d / "redo.sh", 0)
    rendered = render((PYWORK / "redo_postxml.sh").read_text(encoding="utf-8"))
    (pywork / "redo_postxml.sh").write_text(rendered, encoding="utf-8")
    result = subprocess.run(
        ["sh", "redo_postxml.sh"], cwd=pywork, capture_output=True, text=True
    )
    assert result.returncode != 0, (
        "redo_postxml.sh must propagate the sqlite build failure"
    )
