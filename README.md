# DictForge

> 🔨 **DictForge**: forge wordlists & cracker rules from the world's knowledge.
> _Formerly **Wikipedia Wordlist Generator**; renamed as the tool grew beyond
> Wikipedia. Old repo links redirect automatically._

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.6+](https://img.shields.io/badge/python-3.6%2B-blue.svg)](https://www.python.org/)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#installation)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Docs & guide](https://img.shields.io/badge/docs-dictforge.site-f0883e.svg)](https://ahmadscience.github.io/DictForge/)

**DictForge is a free, open-source wordlist generator for hashcat and John the
Ripper.** Build high-quality, **frequency-ranked password wordlists**, and
ready-to-use **cracker rules**, from live Wikipedia in any language, or by
crawling a website. One file, **zero dependencies**, friendly enough for your
first day and sharp enough for a real engagement.

📖 **[Website & guide](https://ahmadscience.github.io/DictForge/)** ·
[How-to](https://ahmadscience.github.io/DictForge/guide.html) ·
[vs CeWL / CUPP / Crunch](https://ahmadscience.github.io/DictForge/comparison.html) ·
[FAQ](https://ahmadscience.github.io/DictForge/faq.html)

> For **authorised** security testing, password auditing, research and
> education only. See [Responsible use](#responsible-use).

Credits to ChrisAD for the original PowerShell version:
<https://github.com/ChrisAD/wiki-dictionary-creator>

---

## Quick start

No installation, no packages, just Python 3.6+.

```sh
git clone https://github.com/ahmadscience/DictForge.git
cd DictForge

# 1) Guided mode: just run it and follow the prompts
python3 dictforge.py

# 2) A Norwegian wordlist, most-common words first
python3 dictforge.py --language no --no-numbers

# 3) A base list + hashcat rules, ready to crack
python3 dictforge.py --language no --rules hashcat
```

That's it. The tool prints where it saved your files and the exact command to
use them. See the [changelog](CHANGELOG.md) for what's new.

---

## Features

- **Live Wikipedia data source**: pulls the current, regularly-regenerated
  `all-titles-in-ns0` dump for any language edition. (The old `static_html_dumps`
  source this tool used was frozen in 2008 and is no longer published.)
- **Two depths of source (`--source`)**: `titles` (default) uses the compact
  titles dump; `pages` streams the full `pages-articles` dump and extracts words
  from real article *prose*, yielding several times more vocabulary (e.g. ~4×
  more unique words on a small wiki). The bz2 stream is decompressed on the fly
  and stopped early at `--max-articles`, so you never download the whole 20 GB+
  dump of a large language just to sample it.
- **Beautiful, friendly CLI**: colored output, a clean progress bar, a guided
  interactive mode, and plain output when piped (`--no-color` / `NO_COLOR` honored).
- **Smart output ordering (`--sort`)**: `freq` (default) puts the most common
  words first, which is what actually drives crack rate. `markov` orders by a
  learned character model (most typical letter sequences first, OMEN-style),
  `hybrid` blends the two, and `alpha` / `len` are also available.
- **Rule output for hashcat / John (`--rules`)**: instead of pre-expanding
  passwords to disk, emit a small base wordlist *plus* a rule file that mutates
  it at crack time (the professional approach). Prints the exact command to run.
- **Pipe straight into hashcat/John (`--stdout`)**: stream the final list to
  stdout; logs and stats go to stderr so the pipe stays clean.
- **Fuzzy interactive language search**: type part of a language name to filter the list.
- Downloads and processes article titles into cleaned wordlists.
- **Progress bars** during download and processing (no external deps).
- **Password-mode**: expands each word into realistic human password candidates:
  - Case variants: `word`, `Word`, `WORD`
  - Number suffixes: `word1`, `word123`, `word1234`
  - Year suffixes: `Word2020` … `Word2026`
  - Symbol suffixes: `Word!`, `word123!`
- **Multi-language merge**: download several languages and combine into one deduplicated list.
- **`--popular`**: one flag to grab all 18 major language dumps at once.
- Word length filtering (`--min-length`, `--max-length`).
- Strip purely numeric words (`--no-numbers`).
- Removes Wikipedia filename hash artifacts (`_d69e`, `_b835f1`, …).
- **Wordlist statistics** printed after every run.
- **Verbose / debug logging** via `--verbose`.
- Force re-download with `--force`.
- Cross-platform output directory (Linux/macOS/Windows).
- **Web-crawling mode** (`--url` / `--url-file`): crawl any website like [cewler](https://github.com/roys/cewler), no external deps.
- Emoji and Unicode symbol stripping from all output (always on).
- Graceful Ctrl+C: saves partial results instead of losing everything.
- Zero external dependencies: Python 3.6+ standard library only.

---

## Installation

```sh
git clone https://github.com/ahmadscience/DictForge.git
cd DictForge
```

No packages to install. It uses only the Python 3.6+ standard library.

---

## Usage

### Interactive mode (fuzzy language search)

```sh
python3 dictforge.py
```

After the language list appears, type a search term (e.g. `norsk` or `no`) or a number to select.

---

### Norwegian (Norsk) wordlist

The Norwegian Wikipedia titles dump is fetched from:
```
https://dumps.wikimedia.org/nowiki/latest/nowiki-latest-all-titles-in-ns0.gz
```

```sh
# Basic Norwegian wordlist
python3 dictforge.py --language no

# Norwegian with length filtering and no pure numbers
python3 dictforge.py --language no --min-length 5 --no-numbers

# Norwegian password candidates
python3 dictforge.py --language no --password-mode --min-length 5 --max-length 12
```

Output files saved to `~/.local/share/dictforge/`:
- `NO-unfiltered.txt`: raw title paths from the dump
- `NO-wordlist.txt`: cleaned word list
- `NO-passwords.txt`: password candidates (with `--password-mode`)

---

### Swedish (Svenska) wordlist

The Swedish Wikipedia titles dump is fetched from:
```
https://dumps.wikimedia.org/svwiki/latest/svwiki-latest-all-titles-in-ns0.gz
```

```sh
# Basic Swedish wordlist
python3 dictforge.py --language sv

# Swedish + English merged
python3 dictforge.py --language sv,en --min-length 4 --no-numbers
```

Output: `SV-wordlist.txt`, `EN-wordlist.txt`, and `MERGED-wordlist.txt`.

---

### Multi-language merge

```sh
# Merge Norwegian + Swedish + English into one deduplicated list
python3 dictforge.py --language no,sv,en --min-length 4 --no-numbers
```

When more than one language is specified, a `MERGED-wordlist.txt` (or `MERGED-passwords.txt` in password-mode) is created in addition to per-language files.

---

### Richer wordlists from article text (`--source pages`)

By default DictForge reads the compact *titles* dump. To mine the actual prose of
articles (proper nouns, inflected forms, domain jargon that never appears as a
page title), switch to `--source pages`:

```sh
# Sample the first 2,000 Corsican articles' body text
python3 dictforge.py --language co --source pages --max-articles 2000

# Take the entire dump of a small language (omit the cap)
python3 dictforge.py --language co --source pages --max-articles 0
```

The `pages-articles` dump is streamed and decompressed on the fly and parsing
stops as soon as `--max-articles` is reached, so you can sample a huge language
without downloading all of it. On a small wiki this typically yields **~4× more
unique words** than titles alone. Wikitext markup (templates, tables, refs,
`<math>`/code blocks, links and URLs) is stripped so only real words remain.

#### ⚠️ Prefer a small wiki (or a modest `--max-articles`)

**The `pages-articles` dump for a big language is enormous.** With a modest
`--max-articles` you download only as far as the cap, but `--max-articles 0`
pulls the *entire* dump, potentially tens of gigabytes. Current compressed
dump sizes:

| Language (code)      | `pages-articles` size | Recommendation |
|----------------------|-----------------------|----------------|
| Corsican (`co`)      | ~7 MB                 | ✅ Fine to take whole (`--max-articles 0`) |
| Simple English (`simple`) | ~350 MB          | ✅ Great balance of size vs. vocabulary |
| Norwegian (`no`)     | ~800 MB               | 🟡 Use a cap unless you need full coverage |
| Swedish (`sv`)       | ~1.5 GB               | 🟡 Keep `--max-articles` modest |
| German (`de`)        | ~7.5 GB               | 🔴 Cap it, don't use `0` |
| English (`en`)       | ~25 GB                | 🔴 **Always** cap it; whole dump is huge |

**Recommended recipes, start small:**

```sh
# Best starting point: a small/compact wiki, taken in full
python3 dictforge.py --language co --source pages --max-articles 0

# Rich English-language vocabulary without the 25 GB download:
# Simple English is small, and the cap keeps it quick
python3 dictforge.py --language simple --source pages --max-articles 5000

# Sampling a big language safely: the stream stops at the cap,
# so you never pull all 25 GB of the English dump
python3 dictforge.py --language en --source pages --max-articles 10000
```

> **Rule of thumb:** reach for the smallest wiki that still covers your target
> language, and keep `--max-articles` in the thousands. A few thousand articles
> already give a far richer list than titles, and doubling the cap rarely doubles
> the useful words. Save `--max-articles 0` for small wikis (≲ a few hundred MB).

**Built-in safety net:** if you ask for the whole dump (`--max-articles 0`) of a
wiki whose compressed dump is over ~500 MB, DictForge checks the real dump size
first and **asks you to confirm** in an interactive terminal (and prints a loud
warning when run non-interactively, so scripts still work). A positive
`--max-articles` cap never triggers the prompt; the download is already bounded.

---

### All major languages at once (`--popular`)

Downloads and merges 18 major Wikipedia languages: `en de fr es it pt nl pl ru sv no da fi ja zh ar tr ko`

```sh
python3 dictforge.py --popular --min-length 5 --no-numbers

# With password variants
python3 dictforge.py --popular --password-mode --min-length 5 --max-length 12
```

> **Note:** `--popular --password-mode` can generate hundreds of millions of lines. Use `--max-length 12` to keep the output manageable.

---

### Web-crawling mode (`--url` / `--url-file`)

Crawl any website and extract a wordlist, inspired by [cewler](https://github.com/roys/cewler). No extra dependencies needed.

```sh
# Crawl a single site (depth 2, same domain only)
python3 dictforge.py --url https://example.com --depth 2 --scope exact

# Crawl and generate password candidates
python3 dictforge.py --url https://example.com --depth 3 --password-mode --min-length 5

# Crawl including child subdomains
python3 dictforge.py --url https://example.com --scope children --depth 2

# Crawl multiple URLs from a file (one URL per line, # for comments)
python3 dictforge.py --url-file targets.txt --depth 2 --scope exact
```

**targets.txt example:**
```
# Company sites
https://example.com
https://docs.example.com
# https://skipped.example.com
```

Output saved as `{domain}-wordlist.txt` (single URL) or `crawl-merged-wordlist.txt` (multiple URLs).

**Crawl options:**

| Flag | Default | Description |
|------|---------|-------------|
| `--url URL` | none | Single start URL |
| `--url-file FILE` | none | File with one URL per line |
| `--depth N` | 2 | Max link-follow hops |
| `--rate N` | 5.0 | Requests per second |
| `--scope` | `exact` | `exact` same domain / `children` include subdomains / `all` parent+sister domains |
| `--user-agent STR` | Chrome UA | Custom User-Agent header |

---

### Force re-download / custom output dir

```sh
python3 dictforge.py --language no --force --output-dir /tmp/wordlists
```

---

## All options

```
usage: dictforge.py [-h] [--url URL | --url-file FILE]
                                       [--depth N] [--rate N]
                                       [--scope {exact,children,all}]
                                       [--user-agent STR]
                                       [--language CODE [CODE ...]]
                                       [--popular] [--source {titles,pages}]
                                       [--max-articles N] [--force]
                                       [--output-dir DIR] [--min-length N]
                                       [--max-length N] [--no-numbers]
                                       [--password-mode]
                                       [--sort {freq,markov,hybrid,alpha,len}]
                                       [--rules {hashcat,jtr}] [--stdout]
                                       [--no-color] [--verbose]

web crawl mode:
  --url URL             Crawl this URL and extract a wordlist
  --url-file FILE       Text file with one URL per line; crawls all, merges results
  --depth N, -d N       Maximum crawl depth (default: 2)
  --rate N, -r N        Requests per second (default: 5.0)
  --scope               exact (default) | children | all
  --user-agent STR      Custom User-Agent

wikipedia dump mode:
  --language CODE       Language code(s): 'no', 'sv', 'en,no,de', or repeated flags
  --popular             Download all 18 major language dumps
  --source {titles,pages}
                        titles (default): fast, article titles only.
                        pages: full article text (far richer vocabulary;
                        streamed from the pages-articles dump)
  --max-articles N      With --source pages, stop after N articles so big
                        languages stay quick (default: 25000; 0 = entire dump)
  --force, -f           Re-download even if cached file exists

shared options:
  --output-dir DIR      Directory to save output files
  --min-length N        Minimum word length (default: 3)
  --max-length N        Maximum word length (default: no limit)
  --no-numbers          Exclude purely numeric words
  --password-mode       Generate near-human password candidates (offline fallback)
  --sort                freq (default) | markov | hybrid | alpha | len
  --rules {hashcat,jtr} Emit base wordlist + rule file to mutate at crack time
  --stdout              Stream final list to stdout (logs/stats to stderr)
  --no-color            Disable coloured output (also honours NO_COLOR)
  --verbose, -v         Enable debug logging
```

### Rule mode (recommended over `--password-mode`)

Emit a base wordlist plus a rule file, then let the cracker mutate on the fly:

```sh
# hashcat rules
python3 dictforge.py --language no --no-numbers --rules hashcat
# -> writes NO-wordlist.txt + NO-hashcat.rule and prints:
#    hashcat -a 0 -m 0 <hashfile> NO-wordlist.txt -r NO-hashcat.rule

# John the Ripper rules
python3 dictforge.py --language no --no-numbers --rules jtr
# -> writes NO-wordlist.txt + NO-jtr.conf (a [List.Rules:DictForge] section)
#    add NO-jtr.conf to john.conf (or pass --config=NO-jtr.conf), then:
#    john --wordlist=NO-wordlist.txt --rules=DictForge <hashfile>
```

The generated rules reproduce every `--password-mode` candidate and then some,
but the base list stays small and the expansion happens in the cracker.

### Pipe straight into a cracker

```sh
# frequency-ranked Norwegian list, piped into hashcat with a community ruleset
python3 dictforge.py --language no --no-numbers --stdout \
    | hashcat -a 0 -m 0 hashes.txt -r /usr/share/hashcat/rules/best64.rule
```

---

## Output location (default)

| Platform | Path |
|----------|------|
| Linux    | `~/.local/share/dictforge/` |
| macOS    | `~/.local/share/dictforge/` |
| Windows  | `%LOCALAPPDATA%\dictforge\` |

---

## Output files

| File | Description |
|------|-------------|
| `{LANG}-unfiltered.txt` | Raw article titles downloaded from Wikipedia (one per line) |
| `{LANG}-wordlist.txt` | Cleaned, deduplicated, frequency-ranked word list |
| `MERGED-wordlist.txt` | Union of all selected languages (multi-language runs) |
| `{LANG}-passwords.txt` | Password candidates (`--password-mode`) |
| `MERGED-passwords.txt` | Merged password candidates (multi-language + `--password-mode`) |

Want to see real output before running it? The [`examples/`](examples/) directory
holds small, genuine samples (a frequency-ranked Corsican wordlist and its hashcat
rule file) with the exact commands used to generate them.

---

## Password-mode example output

Given the base word `London`, password-mode generates entries like:

```
london
London
LONDON
london1
london123
London2023
London2024
London!
london123!
```

> **Prefer `--rules`**: it reproduces all of the above at crack time without
> writing a giant file to disk. `--password-mode` stays as an offline fallback.

---

## How does DictForge compare to CeWL, CUPP and Crunch?

These tools solve different parts of the same job and are complementary more than
competing. A fuller write-up is on the
[comparison page](https://ahmadscience.github.io/DictForge/comparison.html).

| Capability | DictForge | CeWL | CUPP | Crunch |
|---|---|---|---|---|
| Primary approach | Wikipedia + web corpora | Crawls a website | OSINT personal profile | Brute-force charset patterns |
| Multilingual source (300+ languages) | ✅ | No | No | n/a |
| Website crawling | ✅ (`--url`) | ✅ | No | No |
| Frequency / Markov ordering | ✅ | No | No | No |
| hashcat / John rule output | ✅ | No | No | No |
| Password mutations | ✅ | No | ✅ | No |
| Dependencies | **None (stdlib)** | Ruby | Python | C |
| License | MIT | GPL | GPL | GPL |

- **CeWL** is the specialist for scraping a target's own website.
- **CUPP** profiles a specific person from personal details (OSINT).
- **Crunch** generates every combination of a character set (exhaustive brute force).
- **DictForge** is the language-aware, corpus-driven option that comes
  pre-ordered for crack rate and ready for hashcat/John, a strong fit for
  non-English targets.

---

## FAQ

**What is DictForge?**
A free, open-source, zero-dependency wordlist generator for authorized
password-strength testing. It builds wordlists from live Wikipedia data in any
language (or a crawled website), orders them by frequency or a Markov model, and
emits hashcat / John the Ripper rules. Formerly *Wikipedia Wordlist Generator*.

**Does it need any dependencies?**
No. Python 3.6+ standard library only. Nothing to `pip install`.

**Which languages are supported?**
Any Wikipedia language edition (300+) via its code, e.g. `--language ja`. The
`--popular` flag grabs 18 major languages at once.

**Why does word ordering matter?**
Crackers try candidates in order, so the sooner a likely password appears, the
faster it falls. DictForge ranks by frequency by default, which cracks real
passwords far earlier than an alphabetical list.

**Is it legal to use?**
Only against systems and accounts you own or are **authorized in writing** to
test (your own machines, CTFs, sanctioned engagements). See
[Responsible use](#responsible-use). More answers on the
[FAQ page](https://ahmadscience.github.io/DictForge/faq.html).

---

## Contributing

Contributions of every size are welcome: new languages, cleaning rules,
cracker integrations, docs, bug fixes. The one firm rule: **stay simple and
dependency-free** (standard library only).

```sh
# run the tests before you push
python3 -m py_compile dictforge.py
python3 tests/test_rules.py
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for guidelines and
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Good first issues are a great place
to start.

---

## Responsible use

This tool is for **authorised** security testing, password auditing, research
and education. Don't point it at systems, accounts or websites you don't own or
have written permission to test; in crawl mode, respect `robots.txt`, terms of
service and a considerate request `--rate`. You are responsible for how you use
what it produces. See [`SECURITY.md`](SECURITY.md).

---

## License

[MIT](LICENSE) © 2026 ahmadscience and the DictForge
contributors. Based on the original PowerShell version by
[ChrisAD](https://github.com/ChrisAD/wiki-dictionary-creator).
