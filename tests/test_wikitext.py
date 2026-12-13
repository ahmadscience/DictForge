#!/usr/bin/env python3
"""Checks for the wikitext -> words cleaner used by --source pages.

It isn't a full wikitext parser (a wordlist doesn't need one); these tests pin
the behaviour that matters: markup, templates, refs, links and URLs are removed,
while the human-readable words — including link captions and escaped entities —
survive.

Run directly (`python3 tests/test_wikitext.py`) or under pytest.
"""

import importlib.util
from collections import Counter
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parent.parent / "dictforge.py"
_spec = importlib.util.spec_from_file_location("wwg", _MODULE_PATH)
wwg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wwg)

SAMPLE = (
    "{{Infobox person|name=Ada Lovelace|born=1815}}\n"
    "'''Ada Lovelace''' was a [[mathematician]] and writer, known for the "
    "[[Analytical Engine|analytical engine]].<ref name=a>Menabrea 1842</ref>\n"
    "She worked with &quot;Charles Babbage&quot; on {{nowrap|early computing}}.\n"
    "[[File:Ada_Lovelace.jpg|thumb|A portrait of [[Ada]]]]\n"
    "See [https://example.com/ada the Ada archive] and == References ==\n"
    "{| class=wikitable\n|- || junkcell || tablejunk\n|}"
)


def words_from(wikitext, min_length=3):
    c = Counter()
    wwg._wikitext_to_words(wikitext, c, min_length=min_length,
                           max_length=None, no_numbers=False)
    return c


def test_real_words_survive():
    w = words_from(SAMPLE)
    # Note: File/Image captions are dropped wholesale (that's intended — it keeps
    # "File"/"thumb"/"jpg" junk out), so caption-only words aren't expected here.
    for expected in ("Lovelace", "mathematician", "writer", "analytical",
                     "engine", "Charles", "Babbage", "archive"):
        assert expected in w, f"expected word {expected!r} missing"


def test_markup_and_link_targets_removed():
    w = words_from(SAMPLE)
    # Link caption kept ("analytical engine"), but piped target token should not
    # leak as "Analytical" from the [[target|caption]] form.
    assert "Analytical" not in w, "piped link target leaked"
    # File/table/template/ref artefacts should be gone.
    for junk in ("File", "thumb", "Infobox", "nowrap", "wikitable",
                 "junkcell", "tablejunk"):
        assert junk not in w, f"markup artefact {junk!r} leaked into words"


def test_url_stripped_but_caption_kept():
    w = words_from("Visit [https://example.com/x the cool site] now")
    assert "cool" in w and "site" in w
    assert "https" not in w and "example" not in w


def test_bare_table_attributes_dropped():
    # Unquoted key=value pairs leak out of nested/unclosed tables; none are words.
    w = words_from(
        "Testu normale align=center colspan=2 valign=top insee=202251 "
        "bgcolor=red| biancu"
    )
    for junk in ("align", "center", "colspan", "valign", "top", "insee",
                 "202251", "bgcolor", "red"):
        assert junk not in w, f"bare attribute {junk!r} leaked"
    # ...but the surrounding real words stay, and a real spaced equation does not
    # swallow its operands.
    assert "normale" in w and "biancu" in w
    plain = words_from("the result = success here")
    assert "result" in plain and "success" in plain


def test_math_and_code_content_removed():
    w = words_from(
        "Pythagoras: <math>A=\\frac{1}{2}ab\\sin\\gamma</math> is the area. "
        "<syntaxhighlight lang=python>def foo(): return bar</syntaxhighlight> Fine."
    )
    for junk in ("frac", "sin", "gamma", "def", "foo", "bar"):
        assert junk not in w, f"notation token {junk!r} leaked from math/code"
    assert "Pythagoras" in w and "area" in w and "Fine" in w


if __name__ == "__main__":
    test_real_words_survive()
    test_markup_and_link_targets_removed()
    test_url_stripped_but_caption_kept()
    test_bare_table_attributes_dropped()
    test_math_and_code_content_removed()
    print("OK — wikitext cleaner keeps words and drops markup/templates/refs/URLs.")
