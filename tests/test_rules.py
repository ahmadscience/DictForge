#!/usr/bin/env python3
"""Prove the emitted rule file is equivalent to --password-mode expansion.

The whole point of rule output is that `base_wordlist + rules`, applied by the
cracker, reproduces (and exceeds) what --password-mode writes to disk. This test
applies the generated rules with a tiny reference implementation of the rule
primitives we emit (:, l, u, c, $X) and asserts that every password-mode variant
for a set of sample words is reproduced.

Run directly (`python3 tests/test_rules.py`) or under pytest.
"""

import importlib.util
from pathlib import Path

# The generator filename contains hyphens, so load it by path.
_MODULE_PATH = Path(__file__).resolve().parent.parent / "Wikipedia-Wordlist-Generator.py"
_spec = importlib.util.spec_from_file_location("wwg", _MODULE_PATH)
wwg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wwg)


def apply_rule(word: str, rule: str) -> str:
    """Reference implementation of the rule ops this project emits."""
    out = word
    i = 0
    while i < len(rule):
        op = rule[i]
        if op == ":":
            pass
        elif op == "l":
            out = out.lower()
        elif op == "u":
            out = out.upper()
        elif op == "c":
            out = out.capitalize()
        elif op == "$":
            i += 1
            out = out + rule[i]
        else:
            raise AssertionError(f"unexpected rule op {op!r} in {rule!r}")
        i += 1
    return out


SAMPLE_WORDS = ["London", "corsica", "RÖDE", "Oslo", "test"]


def test_rules_reproduce_password_mode():
    rules = wwg.build_rules()
    for word in SAMPLE_WORDS:
        expected = set(wwg.generate_password_variants([word]))
        produced = {apply_rule(word, r) for r in rules}
        missing = expected - produced
        assert not missing, (
            f"rules miss {len(missing)} password-mode variants for {word!r}: "
            f"{sorted(missing)[:5]}"
        )


def test_rules_are_unique_and_nonempty():
    rules = wwg.build_rules()
    assert rules, "no rules generated"
    assert len(rules) == len(set(rules)), "duplicate rules emitted"
    assert ":" in rules, "identity rule missing (base word would never be tried)"


def test_jtr_file_has_section(tmp_path=None):
    import tempfile
    d = Path(tempfile.mkdtemp())
    p = d / "x.conf"
    n = wwg.write_rule_file(p, "jtr")
    text = p.read_text()
    assert text.startswith(f"[List.Rules:{wwg._JTR_SECTION}]"), "missing JtR section header"
    assert n > 0 and text.count("\n") >= n


if __name__ == "__main__":
    test_rules_reproduce_password_mode()
    test_rules_are_unique_and_nonempty()
    test_jtr_file_has_section()
    r = wwg.build_rules()
    print(f"OK — {len(r)} rules reproduce --password-mode for "
          f"{len(SAMPLE_WORDS)} sample words (hashcat + JtR).")
