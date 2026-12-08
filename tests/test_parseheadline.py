"""Tests for parseheadline.py (v02 pywork template, plain Python - no Mako)."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "v02" / "makotemplates" / "pywork" / "parseheadline.py"

_spec = importlib.util.spec_from_file_location("parseheadline", SCRIPT)
parseheadline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(parseheadline)


def test_basic_parse():
    d = parseheadline.parseheadline("<L>16850<pc>292-3<k1>visarga<h>1")
    assert d == {"L": "16850", "pc": "292-3", "k1": "visarga", "h": "1"}


def test_trailing_key_without_value():
    # a key at end-of-string gets the trailing '' value, never an IndexError
    d = parseheadline.parseheadline("<L>1<k1>")
    assert d == {"L": "1", "k1": ""}


def test_test_output_is_text_not_bytes_repr(capsys):
    # bughunt 08.12.2026 LOW-3: print(out.encode('utf-8')) printed b'...'
    # reprs on Python 3; the diagnostic must be readable text.
    parseheadline.test()
    out = capsys.readouterr().out
    assert "headline:" in out
    assert "b'" not in out
