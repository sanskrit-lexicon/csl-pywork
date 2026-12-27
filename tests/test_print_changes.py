"""Tests for parse_print_changes in the make_xml.py Mako template.

The function has no Mako directives, so it is cut out of the template and run.
"""
import re
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).parent.parent / "v02" / "makotemplates" / "pywork" / "make_xml.py"
SOURCE = re.search(r"^def parse_print_changes\(x\):\n(?:[ \t].*\n|\n)+",
                   TEMPLATE.read_text(encoding="utf-8"), re.M).group(0)
_scope = {}
exec(SOURCE, _scope)
parse = _scope["parse_print_changes"]


@pytest.mark.parametrize("text, want", [
    # the correction is inside the reference (GRA, headword Sri)
    ("a {{{697,8->679,8||2018|JF|http://x|}}}. b",
     'a <chg type="chg" src="cdsl" date="2018" user="JF" href="http://x">'
     "<old>{697,8}</old><new>{679,8}</new></chg>. b"),
    ("{{{88,9->188,9||2017|JF||wrong number}}}",
     '<chg type="chg" src="cdsl" date="2017" user="JF" note="wrong number">'
     "<old>{88,9}</old><new>{188,9}</new></chg>"),
    ("{{{1,2->1,3}}}", '<chg type="chg" src="cdsl"><old>{1,2}</old><new>{1,3}</new></chg>'),
    ("{{{->1,3||2017}}}", '<chg type="add" src="cdsl" date="2017"><old></old><new>{1,3}</new></chg>'),
    ("{{{1,2->||2017}}}", '<chg type="del" src="cdsl" date="2017"><old>{1,2}</old><new></new></chg>'),
    # each reading has its own braces: unchanged behaviour
    ("{{{113,30}->{113,20}||2024|P|http://x|}} c",
     '<chg type="chg" src="cdsl" date="2024" user="P" href="http://x">'
     "<old>{113,30}</old><new>{113,20}</new></chg> c"),
    ("{{<s>a</s>-><s>b</s>||2026}}",
     '<chg type="chg" src="cdsl" date="2026"><old><s>a</s></old><new><s>b</s></new></chg>'),
    ("{12,3} {{no change}} {{open", "{12,3} {{no change}} {{open"),
])
def test_print_change(text, want):
    assert parse(text) == want
