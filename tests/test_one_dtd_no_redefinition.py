"""`one.dtd` must never declare an element twice (csl-pywork #98, H9311).

The PE build on the Cologne server stopped at:

    pe.dtd:50: validity error : Redefinition of element pe
    STOP redo_xml.sh: make_xml.py status 0, xmllint status 4 — redo_postxml.sh NOT run

`v02/makotemplates/pywork/one.dtd` is rendered once per dictionary as
`<dict>.dtd`. For PE the root element is `pe`, and the template also carried a
PWG-only `<pe>` tag, so the rendered `pe.dtd` declared `pe` twice. `xmllint
--valid` exited 4 and `redo_xml.sh` fail-closed before the sqlite was built.

The fix (5f9d510) skips the PWG tag when `dictlo == 'pe'`. These tests pin that
and guard the whole class for every registered dictionary, so the next template
edit that redefines an element fails in pytest instead of on the server.

The DTD is rendered with real Mako and the real `dictparms` registry, the way
`generate.py` renders category-`T` inventory files
(`inventory.txt`: `*:pywork/one.dtd pywork/${dictlo}.dtd:T`).
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("mako", reason="one.dtd is a Mako template (generate.py needs mako)")
from mako.template import Template  # noqa: E402

V02 = Path(__file__).parent.parent / "v02"
ONE_DTD = V02 / "makotemplates" / "pywork" / "one.dtd"

sys.path.insert(0, str(V02))
from dictparms import alldictparms, microversion  # noqa: E402

ALL_DICTS = sorted(alldictparms)
ELEMENT_DECL = re.compile(r"^\s*<!ELEMENT\s+([A-Za-z0-9_.:-]+)", re.MULTILINE)
XML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def render_one_dtd(dictlo: str) -> str:
    """Render one.dtd for `dictlo` with the context generate.py hands to Mako."""
    parms = dict(alldictparms[dictlo])
    # generate.py adds these three keys before rendering; one.dtd reads only
    # `dictlo`, but the context is mirrored so the render stays faithful.
    parms["dictmmddyyyy"] = ""
    parms["dictversion"] = parms["dictversion"] + microversion
    parms["cologne_flag"] = False
    return Template(filename=str(ONE_DTD), input_encoding="utf-8").render_unicode(**parms)


def declared_elements(rendered: str) -> list:
    """Element names declared in the rendered DTD, ignoring commented-out drafts.

    one.dtd carries an old `ls` model inside an XML comment; a comment is not a
    declaration (libxml2 reports every real redefinition, identical or not).
    """
    return ELEMENT_DECL.findall(XML_COMMENT.sub("", rendered))


@pytest.mark.parametrize("dictlo", ALL_DICTS)
def test_rendered_dtd_declares_no_element_twice(dictlo):
    """A second `<!ELEMENT x>` is the 'Redefinition of element' validity error."""
    names = declared_elements(render_one_dtd(dictlo))
    twice = sorted({n for n in names if names.count(n) > 1})
    assert not twice, f"{dictlo}.dtd declares {twice} more than once"


def test_pe_dtd_declares_the_root_element_pe_exactly_once():
    """Regression pin for #98: root `pe` (Puranic Encyclopedia) vs PWG tag `pe`."""
    lines = [
        line for line in render_one_dtd("pe").splitlines()
        if re.match(r"\s*<!ELEMENT\s+pe\b", line)
    ]
    assert len(lines) == 1, f"pe.dtd must declare 'pe' once, found {len(lines)}: {lines}"
    assert "(H1)*" in lines[0], lines[0]


def test_every_dictionary_is_covered():
    """The parametrize above is only a guard if it actually spans the registry."""
    assert {"pe", "pwg", "mw", "ap", "armh"} <= set(ALL_DICTS)


@pytest.mark.skipif(not shutil.which("xmllint"), reason="xmllint not installed")
@pytest.mark.parametrize("dictlo", ALL_DICTS)
def test_rendered_dtd_validates_a_minimal_document(tmp_path, dictlo):
    """The exact step redo_xml.sh runs: `xmllint --noout --valid <dict>.xml`.

    An empty root is valid for every content model in one.dtd (`(H1)*` and
    `(H1 | H2 | ...)*`), so any nonzero status here is a DTD defect.
    """
    (tmp_path / f"{dictlo}.dtd").write_text(render_one_dtd(dictlo), encoding="utf-8")
    doc = tmp_path / f"{dictlo}.xml"
    doc.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<!DOCTYPE {dictlo} SYSTEM "{dictlo}.dtd">\n'
        f"<{dictlo}></{dictlo}>\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        ["xmllint", "--noout", "--valid", str(doc)], capture_output=True, text=True
    )
    assert result.returncode == 0, f"{dictlo}.dtd: {result.stderr.strip()}"
