# Changelog

All notable changes to this project are documented here.
The format is loosely based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Changed
- **Documentation readability and SEO pass.** Reworded all prose and docs so the
  copy no longer leans on the em dash, which reads more naturally and avoids a
  common machine-writing signal that can work against search ranking. No wording
  in the sample output data files was altered.
- **Richer structured data.** Added a `TechArticle` and `BreadcrumbList` to the
  comparison page, `BreadcrumbList` to the guide and FAQ, `lastmod` dates to
  `sitemap.xml`, and `theme-color` to every page. Pointed the GitHub repository
  homepage at the docs site.

### Fixed
- README option synopsis and list now include `--no-color`, matching the CLI.
- README John the Ripper example notes that `NO-jtr.conf` must be registered
  with `john.conf` (or passed via `--config`) before `--rules=DictForge` works.

## [1.0.0] - 2026-12-13

### Renamed
- The project is now **DictForge** (formerly *Wikipedia Wordlist Generator*).
  The entry script is `dictforge.py`, the default output directory is
  `dictforge/`, and the JtR rule section is `[List.Rules:DictForge]`. The old
  GitHub URL redirects automatically.

### Added
- **Project website & docs (`docs/`).** A zero-dependency GitHub Pages site
  (landing page, how-to guide, tool comparison, FAQ) with full SEO metadata:
  Open Graph/Twitter cards, canonical URLs, `sitemap.xml`, `robots.txt`, and
  JSON-LD structured data (`SoftwareApplication`, `HowTo`, `FAQPage`). Plus a
  root `llms.txt` and `CITATION.cff`. Enable under Settings → Pages → `/docs`.
- **Full article-text extraction (`--source pages`).** Streams the
  `{lang}wiki-latest-pages-articles.xml.bz2` dump, decompresses it on the fly,
  and extracts words from real article prose, several times more unique
  vocabulary than titles alone (~4× on a small wiki). `--max-articles N`
  (default 25000; `0` = entire dump) stops parsing early so large languages
  stay quick and you never download the whole multi-gigabyte dump to sample it.
  Wikitext (templates, tables, refs, `<math>`/code blocks, links, URLs and
  stray `key=value` attributes) is stripped; covered by `tests/test_wikitext.py`.
  `--source titles` (the compact titles dump) remains the default.
- **Large-dump safety guard.** Asking for the entire dump (`--max-articles 0`)
  of a wiki larger than ~500 MB now checks the real compressed size first and
  prompts for confirmation in an interactive terminal (warns and proceeds when
  run non-interactively, so scripts never hang). A positive cap is always
  bounded and never prompts. Covered by `tests/test_guard.py`.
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
- **Frequency ranking by default** (`--sort freq|alpha|len`); crack rate is
  dominated by guess order.
- Titles are split into component words (`Oka_Tokat` → `Oka`, `Tokat`).
- Requests now send a descriptive Wikimedia User-Agent (the old default agent
  was rejected with `403`).

### Fixed
- Progress output no longer floods the terminal when stderr is not a TTY.

## Credits
- Original PowerShell version by ChrisAD:
  https://github.com/ChrisAD/wiki-dictionary-creator
