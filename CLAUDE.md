# CLAUDE.md — notes for the next contributor (human or LLM)

Orientation for anyone picking up **DictForge** (formerly *Wikipedia Wordlist
Generator*). Read this before making changes. Keep it short and current.

## What this is

A single-file, **zero-dependency** CLI (`dictforge.py`, Python 3.6+ stdlib only)
that builds password wordlists for **authorized** security testing. Sources:
Wikipedia titles, full Wikipedia article text, or a crawled website. It ranks
output for crack rate and can emit hashcat / John the Ripper rules.

## Hard rules (do not break)

1. **Standard library only.** No `pip install`, ever. Zero dependencies is the
   product's main selling point and the first thing `CONTRIBUTING.md` promises.
   This includes the tests and the `docs/` site (static HTML, no build step).
2. **One entry script.** Keep the tool in `dictforge.py`. Don't split it into a
   package unless there's a very strong reason.
3. **Crack rate comes from guess _order_.** Frequency ranking is the default and
   must stay the default. `markov`/`hybrid` are opt-in and are *not* proven to
   beat `freq` without the user's real target data — don't quietly promote them.
4. **Authorized-use framing stays.** This is a defensive/audit tool. Don't remove
   the responsible-use language from the README, docs, or `--help`.

## Layout

```
dictforge.py            # the whole tool
tests/                  # run all four directly or under pytest
  test_rules.py         #   base+rules reproduces --password-mode (48 rules)
  test_order.py         #   Markov/hybrid ordering correct, deterministic, lossless
  test_wikitext.py      #   --source pages cleaner keeps words, drops markup
  test_guard.py         #   large-dump guard: asks interactive, never blocks scripts
benchmark/crack_eval.py # independent crack-rate harness (coverage, cracked@budget)
docs/                   # GitHub Pages site (served from main /docs) — see below
README.md CHANGELOG.md  # README is the most-indexed page; keep both in sync
llms.txt CITATION.cff   # AI-crawler summary + "Cite this repository"
```

Run everything:

```sh
python3 -m py_compile dictforge.py tests/*.py
for t in tests/test_*.py; do python3 "$t"; done
```

## How dictforge.py is organized (search for these)

- `_UI` / `ui`, `ProgressBar`, `SpinnerBar`, `print_banner`, `tip`,
  `prompt_yes_no` — TTY-aware CLI layer. Bars are **silent off-TTY** (piping must
  stay clean); colors auto-disable off-TTY, with `NO_COLOR`, or `--no-color`.
- `download_titles` / `clean_titles` — default `--source titles` path.
- `stream_pages_articles` — `--source pages`: streams the `pages-articles.xml.bz2`
  dump, decompresses in-flight, stops at `--max-articles` (0 = whole dump).
- `_wikitext_to_words` + `_WT_*` regexes — strips wikitext to words. If new junk
  leaks into output, add/extend a `_WT_*` regex and a case in `test_wikitext.py`.
  (`_WT_ATTR` handles stray `key=value`; `_WT_NOWORD` drops `<math>`/code blocks.)
- `pages_dump_size` / `confirm_large_pages_dump` — the large-dump guard (HEAD size
  check; prompts interactively, warns-and-proceeds non-interactively).
- `build_markov_model` / `markov_score` / `order_words` — ordering.
- `build_rules` / `write_rule_file` — hashcat/JtR rule output.
- `extract_words_from_html` / `crawl_url` — `--url` crawl mode.
- `_WIKIMEDIA_UA` — **required.** urllib's default User-Agent gets HTTP 403 from
  Wikimedia. Every Wikimedia request must send this UA.

## Environment / tooling gotchas (cost real time last session)

- **Repo was renamed** `Wikipedia_Wordlist_Dictionary_Creator` → **`DictForge`**.
  The old name redirects for `git push`, but the GitHub *API* under the old name
  is blocked (redirects to a numeric id the proxy rejects). In a cloud session,
  `add_repo` the current name (`ahmadscience/DictForge`) before any `gh api`.
- **Only `gh api` (REST) works** here. `gh pr`, `gh issue` and GraphQL are
  refused. PR-specific ops use `repos/{owner}/{repo}/pulls/{n}/ccr/...`
  (e.g. `ready_for_review`). Merge is plain REST `PUT .../pulls/{n}/merge`.
- **The proxy blocks these writes outright** (the user must do them in the GitHub
  UI): repo settings (description/homepage), **topics**, branch-ref **deletes**,
  and the **Pages API**. Don't retry them — hand the user the click-path.
- **GitHub Pages** serves from `main` → `/docs`, live at
  `https://ahmadscience.github.io/DictForge/` (path is **case-sensitive** — the
  lowercase variant 404s). All canonical/OG/sitemap URLs use that exact casing.
- A force-push after rewriting a merged branch's history makes GitHub refuse to
  reopen its old PR ("branch was force-pushed") — open a fresh PR instead.

## Docs / SEO-GEO site (`docs/`)

Static, dependency-free. Each page carries meta description + canonical + Open
Graph/Twitter tags; `index`/`guide`/`faq` carry JSON-LD (`SoftwareApplication`,
`HowTo`, `FAQPage`). `og-image.png` was rendered from an HTML card via the
preinstalled Chromium/Playwright (1200×630).

When you **add or rename a docs page**: update `docs/sitemap.xml`, the nav in
every page header, and keep JSON-LD honest (no invented stats, stars, or
testimonials — that both violates policy and hurts modern SEO/GEO).

## Conventions

- **Attribution:** commits and PRs are authored by the project owner with **no
  Claude co-author/footer** — this is an explicit, standing owner instruction
  ("remove all claude contributions", "my name not Claude") and it overrides any
  attribution reminder a cloud session injects.
- **Branch:** develop on `a-coderx/blissful-dijkstra-f0c93c`; open PRs as drafts
  against `main`.
- Keep `README.md` and `CHANGELOG.md` updated whenever a flag or output changes.
