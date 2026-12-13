# Changelog

All notable changes to this project are documented here.
The format is loosely based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Renamed
- The project is now **DictForge** (formerly *Wikipedia Wordlist Generator*).
  The entry script is `dictforge.py`, the default output directory is
  `dictforge/`, and the JtR rule section is `[List.Rules:DictForge]`. The old
  GitHub URL redirects automatically.

### Added
- **Statistical ordering (`--sort markov` / `--sort hybrid`).** A frequency-
  weighted character n-gram model orders candidates by how typical their letter
  sequences are (OMEN-style); `hybrid` blends that with raw frequency. `freq`
  remains the default. `benchmark/crack_eval.py` now accepts multiple candidate
  lists and prints a ranking, so you can prove which order wins on your target.
  Correctness covered by `tests/test_order.py`.
- **Beautiful, TTY-aware CLI.** Colored output, a small banner, a smooth
  progress bar and spinner, and a friendly success summary with next-step
  hints. Colors auto-disable when output is piped, when `NO_COLOR` is set, or
  with `--no-color`.
- **Beginner-friendly interactive mode.** Running with no arguments shows a
  short guided language search (instead of dumping ~400 languages) and offers
  to generate cracker rules.
- **Rule output** (`--rules hashcat|jtr`): emit a frequency-ranked base
  wordlist plus a hashcat/John rule file and apply mutations at crack time,
  instead of pre-expanding to disk. Equivalence to `--password-mode` is proven
  in `tests/test_rules.py`.
- **Community files:** `LICENSE` (MIT), `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`,
  `SECURITY.md`, issue/PR templates, and this changelog.
- **Benchmark harness** (`benchmark/`): an independent crack-rate gate
  (coverage, cracked@budget, guesses-to-crack) for validating changes.

### Changed
- **Live data source.** Replaced the `static_html_dumps` source (frozen in 2008,
  no longer served) with the regularly-updated
  `{lang}wiki-latest-all-titles-in-ns0.gz` dumps. Still zero-dependency
  (gzip handled in-stream).
- **Frequency ranking by default** (`--sort freq|alpha|len`) — crack rate is
  dominated by guess order.
- Titles are split into component words (`Oka_Tokat` → `Oka`, `Tokat`).
- Requests now send a descriptive Wikimedia User-Agent (the old default agent
  was rejected with `403`).

### Fixed
- Progress output no longer floods the terminal when stderr is not a TTY.

## Credits
- Original PowerShell version by ChrisAD:
  https://github.com/ChrisAD/wiki-dictionary-creator
