#!/usr/bin/env python3
"""crack_eval.py — measure how good an *ordered* wordlist is, independently.

A wordlist is only as good as the passwords it actually recovers, and *how
early* it recovers them (crack rate is dominated by guess order). This harness
gives an objective, reproducible score that does not depend on anyone's opinion
of the list:

    Given an ORDERED candidate list and a held-out TARGET list of real
    passwords, at what rank does each target first appear, and what fraction
    is recovered within a fixed guess budget?

This is the offline, plaintext-vs-plaintext proxy for a real cracking run. For
*hashed* targets, use hashcat directly (see the command printed by --hashcat-cmd
and benchmark/README.md); the ranking logic here mirrors what straight
dictionary mode does, without needing GPUs or real hashes in the repo.

Methodology (see benchmark/README.md):
  1. Build your candidate list from a TRAINING split of some corpus.
  2. Evaluate against a disjoint TEST split you are authorised to use.
  3. Compare against a baseline (rockyou.txt, a SecLists file, raw CeWL output).
  A change to the generator is an improvement only if it moves the
  cracked@budget / guesses-to-crack curve the right way, or leaves it unchanged.

No third-party dependencies; standard library only.
"""

import argparse
import sys
from pathlib import Path

# Guess budgets at which to report cumulative crack rate.
DEFAULT_BUDGETS = [1_000, 10_000, 100_000, 1_000_000, 10_000_000]


def load_lines(path: Path) -> list:
    """Read a list file as ordered, de-duplicated lines (first occurrence wins)."""
    seen = set()
    out = []
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            w = line.rstrip("\n")
            if w and w not in seen:
                seen.add(w)
                out.append(w)
    return out


def rank_map(candidates: list) -> dict:
    """Map each candidate -> its 1-based rank (position in guess order)."""
    return {w: i + 1 for i, w in enumerate(candidates)}


def evaluate(candidates: list, targets: list, budgets: list) -> dict:
    """Return crack statistics of `candidates` against `targets`."""
    ranks = rank_map(candidates)
    total_guesses = len(candidates)
    hit_ranks = []  # rank at which each cracked target was found
    for pw in targets:
        r = ranks.get(pw)
        if r is not None:
            hit_ranks.append(r)

    hit_ranks.sort()
    result = {
        "targets": len(targets),
        "candidates": total_guesses,
        "cracked_total": len(hit_ranks),
        "coverage_pct": (100.0 * len(hit_ranks) / len(targets)) if targets else 0.0,
        "median_rank": hit_ranks[len(hit_ranks) // 2] if hit_ranks else None,
        "at_budget": {},
    }
    for b in budgets:
        # cracked within the first `b` guesses
        n = sum(1 for r in hit_ranks if r <= b)
        result["at_budget"][b] = n
    # also report "at full list"
    result["at_budget"][total_guesses] = len(hit_ranks)
    return result


def _fmt_budget(b: int) -> str:
    if b >= 1_000_000 and b % 1_000_000 == 0:
        return f"{b // 1_000_000}M"
    if b >= 1_000 and b % 1_000 == 0:
        return f"{b // 1000}k"
    return str(b)


def print_report(name: str, stats: dict, targets: int) -> None:
    print(f"\n=== {name} ===")
    print(f"  candidates (guesses) : {stats['candidates']:,}")
    print(f"  cracked / targets    : {stats['cracked_total']:,} / {targets:,}")
    print(f"  coverage             : {stats['coverage_pct']:.2f}%")
    if stats["median_rank"] is not None:
        print(f"  median guesses-to-crack (of cracked): {stats['median_rank']:,}")
    print("  cracked @ budget:")
    for b in sorted(stats["at_budget"]):
        n = stats["at_budget"][b]
        pct = 100.0 * n / targets if targets else 0.0
        print(f"    {_fmt_budget(b):>6} guesses : {n:>8,}  ({pct:5.2f}%)")


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Measure crack rate of an ordered candidate wordlist against "
                    "a held-out target list (plaintext proxy for a real run).",
    )
    ap.add_argument("--candidates", required=True, type=Path, nargs="+",
                    help="One or more ordered candidate wordlists to score and "
                         "compare (e.g. freq vs markov vs hybrid outputs)")
    ap.add_argument("--target", required=True, type=Path,
                    help="Held-out list of real passwords you are AUTHORISED to use")
    ap.add_argument("--baseline", type=Path, default=None,
                    help="Optional baseline list to compare against (e.g. rockyou.txt)")
    ap.add_argument("--budgets", type=int, nargs="+", default=DEFAULT_BUDGETS,
                    help="Guess budgets at which to report crack rate")
    ap.add_argument("--hashcat-cmd", action="store_true",
                    help="Print the equivalent hashcat command for hashed targets and exit")
    args = ap.parse_args()

    if args.hashcat_cmd:
        first = args.candidates[0]
        print("# For HASHED targets, run a straight dictionary attack and read the\n"
              "# recovered count / potfile. Example (mode 0 = MD5; set -m for yours):\n"
              f"hashcat -a 0 -m 0 TARGET_HASHES {first} --potfile-path run.pot\n"
              "hashcat -a 0 -m 0 TARGET_HASHES --show --potfile-path run.pot | wc -l\n"
              "# Add a ruleset to mutate on the fly, e.g.:  -r rules/best64.rule")
        return

    paths = list(args.candidates)
    if args.baseline:
        paths.append(args.baseline)
    for p in paths + [args.target]:
        if not p.is_file():
            print(f"error: file not found: {p}", file=sys.stderr)
            sys.exit(2)

    targets = load_lines(args.target)

    # Evaluate every candidate list (and the baseline, if given) on the same target.
    results = []  # (label, stats)
    for p in args.candidates:
        results.append((p.name, evaluate(load_lines(p), targets, args.budgets)))
    if args.baseline:
        results.append((f"{args.baseline.name} (baseline)",
                        evaluate(load_lines(args.baseline), targets, args.budgets)))

    for label, stats in results:
        print_report(label, stats, len(targets))

    # Comparison table when there's more than one list, ranked by coverage then
    # by how many were cracked within 1M guesses (ties -> earlier is better).
    if len(results) > 1:
        budgets_sorted = sorted(results[0][1]["at_budget"])
        key_budget = min((b for b in budgets_sorted if b >= 1_000_000),
                         default=budgets_sorted[-1])
        ranked = sorted(
            results,
            key=lambda r: (-r[1]["coverage_pct"], -r[1]["at_budget"].get(key_budget, 0)),
        )
        print("\n=== RANKING (best first) ===")
        print(f"  {'list':<28} {'coverage':>9}  {'@'+_fmt_budget(key_budget):>10}")
        for label, stats in ranked:
            print(f"  {label:<28} {stats['coverage_pct']:>8.2f}%  "
                  f"{stats['at_budget'].get(key_budget, 0):>10,}")
        print(f"\n  winner: {ranked[0][0]}")


if __name__ == "__main__":
    main()
