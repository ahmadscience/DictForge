#!/usr/bin/env python3
"""Correctness checks for the ordering strategies, especially Markov.

We can't assert that Markov *beats* frequency on real passwords here (that needs
an authorised target corpus — see benchmark/). What we can check is that the
model behaves correctly: it learns letter statistics, scores typical sequences
higher than atypical ones, is deterministic, and that every ordering returns the
same multiset of words (ordering must never add or drop candidates).

Run directly (`python3 tests/test_order.py`) or under pytest.
"""

import importlib.util
from collections import Counter
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parent.parent / "dictforge.py"
_spec = importlib.util.spec_from_file_location("wwg", _MODULE_PATH)
wwg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wwg)


def test_orderings_preserve_the_word_set():
    counts = Counter({"apple": 5, "apply": 3, "orange": 2, "xqzw": 1, "banana": 4})
    for sort in ("freq", "markov", "hybrid", "alpha", "len"):
        out = wwg.order_words(counts, sort)
        assert sorted(out) == sorted(counts), f"{sort} changed the word set"
        assert len(out) == len(set(out)), f"{sort} produced duplicates"


def test_markov_prefers_typical_sequences():
    # A corpus where 'q' is always followed by 'u'. 'qu...' should score higher
    # than an atypical 'qx...' string of the same length.
    counts = Counter({"quick": 9, "queen": 8, "quiet": 7, "quart": 6, "quirk": 5})
    model, k, vocab = wwg.build_markov_model(counts)
    typical = wwg.markov_score("quack", model, k, vocab)
    atypical = wwg.markov_score("qxzzk", model, k, vocab)
    assert typical > atypical, "model should favour learned 'qu' over 'qx'"


def test_markov_is_deterministic():
    counts = Counter({"london": 10, "paris": 8, "berlin": 6, "oslo": 4})
    a = wwg.order_words(counts, "markov")
    b = wwg.order_words(counts, "markov")
    assert a == b, "markov ordering must be deterministic"


def test_markov_handles_edge_inputs():
    # Empty corpus, single char, and unicode must not crash.
    assert wwg.order_words(Counter(), "markov") == []
    counts = Counter({"a": 1, "é": 1, "zzzz": 1})
    out = wwg.order_words(counts, "markov")
    assert sorted(out) == sorted(counts)


if __name__ == "__main__":
    test_orderings_preserve_the_word_set()
    test_markov_prefers_typical_sequences()
    test_markov_is_deterministic()
    test_markov_handles_edge_inputs()
    print("OK — Markov/hybrid ordering is correct, deterministic, and lossless.")
