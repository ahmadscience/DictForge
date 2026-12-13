#!/usr/bin/env python3
"""Checks for the large-dump guard used by --source pages.

The guard must never block a bounded run (a positive --max-articles cap) and
never block automation (non-interactive stdin), but it must be able to stop an
interactive user who asked for the entire dump of a huge wiki by mistake.

These tests monkeypatch the size lookup and the prompt so they run offline and
deterministically. Run directly (`python3 tests/test_guard.py`) or under pytest.
"""

import importlib.util
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parent.parent / "dictforge.py"
_spec = importlib.util.spec_from_file_location("wwg", _MODULE_PATH)
wwg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wwg)

_HUGE = 25 * 1024 * 1024 * 1024   # 25 GB, well over the threshold
_TINY = 7 * 1024 * 1024           # 7 MB, well under it


class _Stdin:
    def __init__(self, tty):
        self._tty = tty

    def isatty(self):
        return self._tty


def _setup(monkey_size, tty, answer=None):
    """Patch size lookup, stdin TTY state and the y/n prompt; return a restorer."""
    orig_size = wwg.pages_dump_size
    orig_stdin = wwg.sys.stdin
    orig_prompt = wwg.prompt_yes_no
    wwg.pages_dump_size = lambda lang: monkey_size
    wwg.sys.stdin = _Stdin(tty)
    if answer is not None:
        wwg.prompt_yes_no = lambda *a, **k: answer

    def restore():
        wwg.pages_dump_size = orig_size
        wwg.sys.stdin = orig_stdin
        wwg.prompt_yes_no = orig_prompt
    return restore


def test_positive_cap_always_proceeds_without_network():
    # A cap bounds the download, so the guard must not even look up the size.
    called = {"hit": False}

    def boom(lang):
        called["hit"] = True
        return _HUGE
    orig = wwg.pages_dump_size
    wwg.pages_dump_size = boom
    try:
        assert wwg.confirm_large_pages_dump("en", 10000) is True
        assert not called["hit"], "size lookup must be skipped when a cap is set"
    finally:
        wwg.pages_dump_size = orig


def test_small_whole_dump_is_silent_and_proceeds():
    restore = _setup(_TINY, tty=True)
    try:
        assert wwg.confirm_large_pages_dump("co", 0) is True
    finally:
        restore()


def test_huge_whole_dump_noninteractive_warns_but_proceeds():
    # Automation must never hang: warn, then honor the explicit --max-articles 0.
    restore = _setup(_HUGE, tty=False)
    try:
        assert wwg.confirm_large_pages_dump("en", 0) is True
    finally:
        restore()


def test_huge_whole_dump_interactive_yes_proceeds():
    restore = _setup(_HUGE, tty=True, answer=True)
    try:
        assert wwg.confirm_large_pages_dump("en", 0) is True
    finally:
        restore()


def test_huge_whole_dump_interactive_no_skips():
    restore = _setup(_HUGE, tty=True, answer=False)
    try:
        assert wwg.confirm_large_pages_dump("en", 0) is False
    finally:
        restore()


def test_unknown_size_proceeds():
    # A failed HEAD returns 0; the guard must not block on missing info.
    restore = _setup(0, tty=True)
    try:
        assert wwg.confirm_large_pages_dump("en", 0) is True
    finally:
        restore()


def test_human_bytes_formatting():
    assert wwg._human_bytes(7652321) == "7.3 MB"
    assert wwg._human_bytes(500) == "500 B"
    assert wwg._human_bytes(26008885529) == "24.2 GB"


if __name__ == "__main__":
    test_positive_cap_always_proceeds_without_network()
    test_small_whole_dump_is_silent_and_proceeds()
    test_huge_whole_dump_noninteractive_warns_but_proceeds()
    test_huge_whole_dump_interactive_yes_proceeds()
    test_huge_whole_dump_interactive_no_skips()
    test_unknown_size_proceeds()
    test_human_bytes_formatting()
    print("OK — large-dump guard asks only interactive whole-dump runs, "
          "never blocks caps or automation.")
