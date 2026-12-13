import argparse
import bz2
import gzip
import html
import logging
import os
import re
import sys
import time
import urllib.request
from collections import Counter, deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

# ── Terminal UI: colours + progress (stdlib only) ───────────────────────────────
#
# Everything the user sees goes through `ui`. Colours turn themselves off when
# stderr is not a terminal, when NO_COLOR is set, or with --no-color, so piped
# output stays clean. Progress animations likewise only run on a real terminal.

class _UI:
    _CODES = {
        "reset": "\033[0m", "bold": "\033[1m", "dim": "\033[2m",
        "red": "\033[31m", "green": "\033[32m", "yellow": "\033[33m",
        "blue": "\033[34m", "magenta": "\033[35m", "cyan": "\033[36m",
    }

    def __init__(self) -> None:
        self.color = False

    def configure(self, force: bool = None) -> None:
        if force is not None:
            self.color = force
        else:
            self.color = (
                sys.stderr.isatty()
                and os.environ.get("NO_COLOR") is None
                and os.environ.get("TERM") != "dumb"
            )

    def paint(self, text: str, *styles: str) -> str:
        if not self.color or not styles:
            return text
        pre = "".join(self._CODES.get(s, "") for s in styles)
        return f"{pre}{text}{self._CODES['reset']}"


ui = _UI()


class _ColorFormatter(logging.Formatter):
    _STYLES = {
        "DEBUG": ("dim",), "INFO": ("cyan",), "WARNING": ("yellow",),
        "ERROR": ("red", "bold"), "CRITICAL": ("red", "bold"),
    }
    _GLYPH = {"DEBUG": "·", "INFO": "•", "WARNING": "!", "ERROR": "✗", "CRITICAL": "✗"}

    def format(self, record: logging.LogRecord) -> str:
        glyph = ui.paint(self._GLYPH.get(record.levelname, "•"),
                         *self._STYLES.get(record.levelname, ()))
        return f"  {glyph} {record.getMessage()}"


def setup_logging(verbose: bool) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_ColorFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.DEBUG if verbose else logging.INFO)


class ProgressBar:
    """Throttled progress bar on stderr. Silent when stderr is not a terminal."""

    BAR_WIDTH = 32
    _MIN_INTERVAL = 0.08  # seconds between redraws

    def __init__(self, total: int, label: str = "") -> None:
        self.total = total
        self.label = label
        self.current = 0
        self.active = ui.color  # a TTY with colour support implies interactive
        self._last = 0.0
        if self.active:
            self._draw(force=True)

    def update(self, n: int = 1) -> None:
        self.current = min(self.current + n, self.total) if self.total else self.current + n
        if self.active:
            self._draw()

    def close(self) -> None:
        if not self.active:
            return
        self.current = self.total
        self._draw(force=True)
        sys.stderr.write("\n")
        sys.stderr.flush()

    def _draw(self, force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last < self._MIN_INTERVAL:
            return
        self._last = now
        pct = 100 if not self.total else int(self.current * 100 / self.total)
        filled = self.BAR_WIDTH if not self.total else int(self.BAR_WIDTH * self.current / self.total)
        bar = ui.paint("█" * filled, "green") + ui.paint("░" * (self.BAR_WIDTH - filled), "dim")
        sys.stderr.write(f"\r  {self.label} {bar} {pct:3d}%  ")
        sys.stderr.flush()


class SpinnerBar:
    """Throttled spinner for unknown-size work. Silent off a terminal."""

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    _MIN_INTERVAL = 0.08

    def __init__(self, label: str = "") -> None:
        self.label = label
        self.tick = 0
        self.active = ui.color
        self._last = 0.0

    def update(self, n: int = 1) -> None:
        if not self.active:
            return
        now = time.monotonic()
        if now - self._last < self._MIN_INTERVAL:
            return
        self._last = now
        self.tick += 1
        frame = ui.paint(self.FRAMES[self.tick % len(self.FRAMES)], "cyan")
        sys.stderr.write(f"\r  {frame} {self.label}  ")
        sys.stderr.flush()

    def close(self) -> None:
        if not self.active:
            return
        check = ui.paint("✓", "green")
        sys.stderr.write(f"\r  {check} {self.label}  \n")
        sys.stderr.flush()


def print_banner() -> None:
    """A small, friendly header. Only on a terminal; never pollutes stdout."""
    if not ui.color:
        return
    print(file=sys.stderr)
    print("  " + ui.paint("DictForge", "bold", "cyan")
          + ui.paint("  · multilingual wordlist & rule generator", "dim"), file=sys.stderr)
    print("  " + ui.paint("live Wikipedia + web-crawl → wordlists & cracker rules",
                          "dim"), file=sys.stderr)
    print(file=sys.stderr)


def tip(message: str, to_stderr: bool = False) -> None:
    """Print a friendly next-step hint."""
    out = sys.stderr if to_stderr else sys.stdout
    print(ui.paint("  → ", "yellow") + message, file=out)


# ── Regex constants ────────────────────────────────────────────────────────────

_IP_RE = re.compile(r"^(?:[0-9]{1,3}\.){3}[0-9]{1,3}$")
_HASH_RE = re.compile(r"_[0-9a-f]{4,}$", re.IGNORECASE)
_SPLIT_RE = re.compile(r"[;,.!@#%&()]")
# In the all-titles dumps, words within a title are joined by underscores
# (e.g. "Oka_Tokat"); titles may also carry quotes, slashes and punctuation.
_TITLE_SPLIT_RE = re.compile(r"[\s_/\\;,.!?@#%&()\[\]{}<>\"'’:|+*=~\-]+")
_DIGITS_ONLY_RE = re.compile(r"^\d+$")
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002000-\U0000206F"
    "\U00002700-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "]+",
    flags=re.UNICODE,
)


# ── Live Wikipedia data source ─────────────────────────────────────────────────
#
# The old `other/static_html_dumps/` source this tool used was frozen in 2008 and
# is no longer published by Wikimedia. We now use the per-language "all-titles-in-
# ns0" dumps under https://dumps.wikimedia.org/{lang}wiki/latest/, which are
# regenerated regularly and contain every current article title, one per line.

DUMPS_BASE = "https://dumps.wikimedia.org/"
_TITLES_FILE = "{lang}wiki-latest-all-titles-in-ns0.gz"
_TITLES_HEADER = "page_title"

# Wikimedia's User-Agent policy rejects requests sent with the default
# library/bot agent (HTTP 403). A descriptive agent is required.
# https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
_WIKIMEDIA_UA = (
    "DictForge/1.0 "
    "(+https://github.com/ahmadscience/DictForge)"
)

# Wikis listed in the backup index that are not single-language Wikipedia
# editions (sister projects / multi-language wikis). Excluded from the browser.
_NON_LANGUAGE_WIKIS = {
    "commons", "wikidata", "meta", "species", "incubator", "mediawiki",
    "foundation", "sources", "login", "outreach", "beta",
    "wikimania", "test", "test2", "testwikidata", "centralauth", "nostalgia",
}

# Fallback language list if the live index cannot be fetched (offline, etc.).
_FALLBACK_LANGUAGES = sorted({
    "en", "de", "fr", "es", "it", "pt", "nl", "pl", "ru", "sv", "no", "da",
    "fi", "ja", "zh", "ar", "tr", "ko", "cs", "uk", "fa", "he", "id", "ro",
    "hu", "el", "vi", "th", "bg", "hr", "sr", "sk", "sl", "et", "lt", "lv",
    "simple",
})


def get_wikipedia_languages(retries: int = 3, delay: int = 5) -> list:
    """Return a sorted list of available Wikipedia language codes (live)."""
    index_url = urljoin(DUMPS_BASE, "backup-index.html")
    logging.info("Fetching available Wikipedia language editions...")
    req = urllib.request.Request(index_url, headers={"User-Agent": _WIKIMEDIA_UA})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                html = response.read().decode("utf-8", errors="replace")
            # Links look like <a href="enwiki/...">enwiki</a>
            codes = set(re.findall(r'href="([a-z0-9][a-z0-9_-]*)wiki/?', html))
            langs = sorted(
                c for c in codes
                if c not in _NON_LANGUAGE_WIKIS and not c.endswith("wiki")
            )
            if langs:
                logging.debug("Found %d language editions.", len(langs))
                return langs
            logging.warning("Index returned no language editions; using fallback list.")
            return list(_FALLBACK_LANGUAGES)
        except OSError as e:
            logging.warning("Attempt %d/%d failed: %s", attempt + 1, retries, e)
            if attempt < retries - 1:
                time.sleep(delay)
    logging.error("Could not fetch live language index; using fallback list.")
    return list(_FALLBACK_LANGUAGES)


# ── Download titles for one language ──────────────────────────────────────────

def download_titles(
    language: str,
    save_path: Path,
    force: bool = False,
    retries: int = 3,
    delay: int = 5,
) -> bool:
    """Download and gzip-decompress one language's all-titles dump to save_path.

    The on-disk cache (`save_path`) holds decompressed UTF-8 text, one title per
    line, so the rest of the pipeline is unchanged.
    """
    if save_path.exists() and not force:
        logging.info("Using cached file: %s", save_path)
        return True

    filename = _TITLES_FILE.format(lang=language)
    language_url = urljoin(DUMPS_BASE, f"{language}wiki/latest/{filename}")
    logging.info("Downloading %s ...", language_url)

    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                language_url, headers={"User-Agent": _WIKIMEDIA_UA}
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                # Decompressed size is unknown up front, so show a spinner that
                # ticks per MB of decompressed titles.
                bar = SpinnerBar(f"  Downloading {language}")

                # Stream-decompress gzip so we never hold the whole file in RAM.
                decompressor = gzip.GzipFile(fileobj=response)
                with save_path.open("w", encoding="utf-8") as out:
                    while True:
                        chunk = decompressor.read(1 << 20)
                        if not chunk:
                            break
                        out.write(chunk.decode("utf-8", errors="replace"))
                        bar.update()
                bar.close()

            logging.info("Saved to %s", save_path)
            return True
        except (OSError, EOFError, gzip.BadGzipFile) as e:
            logging.warning("Attempt %d/%d failed: %s", attempt + 1, retries, e)
            if save_path.exists():
                try:
                    save_path.unlink()
                except OSError:
                    pass
            if attempt < retries - 1:
                time.sleep(delay)

    logging.error("Failed to fetch %s after %d attempts.", language_url, retries)
    return False


# ── Language selection ─────────────────────────────────────────────────────────

def display_language_options(links: list) -> None:
    """Show a short, friendly summary instead of dumping ~400 languages."""
    if not links:
        print("  No Wikipedia language editions available.")
        return
    available = set(links)
    present = [c for c in POPULAR_LANGUAGES if c in available]
    print("  " + ui.paint(f"{len(links)} Wikipedia language editions available.", "bold"))
    if present:
        print("  Popular: " + ui.paint(", ".join(present), "cyan"))
    print("  " + ui.paint("Type part of a name or code to search "
                          "— e.g. 'norsk', 'no', 'deutsch'.", "dim"))


def fuzzy_select_language(links: list) -> str:
    """Interactive fuzzy search + numeric fallback."""
    stripped = [l.strip("/") for l in links]
    prompt = ui.paint("  search ▸ ", "yellow")
    while True:
        query = input(f"\n{prompt}").strip()
        if not query:
            continue

        if query.isdigit():
            idx = int(query) - 1
            if 0 <= idx < len(stripped):
                return stripped[idx]
            print(f"  Please enter a number between 1 and {len(stripped)}.")
            continue

        matches = [(i, lang) for i, lang in enumerate(stripped)
                   if query.lower() in lang.lower()]
        if not matches:
            print("  " + ui.paint(f"No language matching '{query}'. Try again.", "yellow"))
        elif len(matches) == 1:
            _, lang = matches[0]
            print("  " + ui.paint(f"✓ Selected: {lang}", "green"))
            return lang
        else:
            print(f"  Found {len(matches)} matches:")
            for i, (orig_idx, lang) in enumerate(matches[:40], 1):
                print(f"    {ui.paint(str(i), 'cyan')}. {lang}")
            if len(matches) > 40:
                print(ui.paint(f"    … and {len(matches) - 40} more — narrow your search.", "dim"))
            sub = input("  Pick a number (or search again): ").strip()
            if sub.isdigit():
                sub_idx = int(sub) - 1
                if 0 <= sub_idx < len(matches):
                    return matches[sub_idx][1]
            print(ui.paint("  Searching again.", "dim"))


def prompt_yes_no(question: str, default: bool = False) -> bool:
    """Friendly y/n prompt; returns `default` on empty input or non-interactive."""
    if not sys.stdin.isatty():
        return default
    suffix = " [Y/n] " if default else " [y/N] "
    try:
        answer = input(ui.paint("  ? ", "yellow") + question + suffix).strip().lower()
    except EOFError:
        return default
    if not answer:
        return default
    return answer[0] == "y"


# ── Title cleaning (dump mode) ─────────────────────────────────────────────────

def _filter_word(word: str, min_length: int, max_length, no_numbers: bool):
    """Return cleaned word or None if it should be excluded."""
    word = _EMOJI_RE.sub("", word).strip()
    if not word:
        return None
    if no_numbers and _DIGITS_ONLY_RE.fullmatch(word):
        return None
    length = len(word)
    if length < min_length:
        return None
    if max_length is not None and length > max_length:
        return None
    return word


def clean_titles(
    file_path: Path,
    min_length: int = 3,
    max_length: int = None,
    no_numbers: bool = False,
) -> Counter:
    """Extract words from an all-titles dump, keeping per-word frequency counts.

    Returns a Counter mapping word -> number of titles it appeared in, so output
    can later be ranked by how common a word actually is (not just alphabetically).
    """
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        logging.error("File not found: %s", file_path)
        return Counter()

    total = len(lines)
    logging.info("Processing %d titles from %s ...", total, file_path.name)
    bar = ProgressBar(total, "  Cleaning  ")

    cleaned: Counter = Counter()
    for line in lines:
        bar.update()
        clean = line.strip()
        if not clean or clean == _TITLES_HEADER:
            continue
        if _IP_RE.match(clean):
            continue
        clean = _HASH_RE.sub("", clean)
        for word in _TITLE_SPLIT_RE.split(clean):
            w = _filter_word(word, min_length, max_length, no_numbers)
            if w:
                cleaned[w] += 1

    bar.close()
    logging.info("Extracted %d unique words.", len(cleaned))
    return cleaned


# ── Full-article-text mode (pages-articles dump) ────────────────────────────────
#
# Titles are only ~1% of the vocabulary. The `pages-articles` dump holds the full
# article wikitext, which is a far richer source — but it is huge (English is tens
# of GB). We therefore STREAM the bz2 and stop at an article cap, so we never
# download more than needed. The default cap keeps even big languages quick; pass
# --max-articles 0 for the whole dump.

# Wikitext cleanup: strip the markup that isn't vocabulary. Not a full parser —
# good enough to recover words, which is all a wordlist needs.
_WT_COMMENT = re.compile(r"<!--.*?-->", re.S)
_WT_REF = re.compile(r"<ref[^>]*?/?>.*?</ref>|<ref[^>]*?/>", re.S | re.I)
# <math>, <syntaxhighlight>, <source>, <score> etc. hold notation, not prose.
_WT_NOWORD = re.compile(
    r"<(math|chem|score|syntaxhighlight|source|pre|code|timeline|hiero)\b[^>]*>"
    r".*?</\1>", re.S | re.I)
_WT_TAG = re.compile(r"<[^>]+>")
_WT_TABLE = re.compile(r"\{\|.*?\|\}", re.S)
_WT_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_WT_MEDIA_LINK = re.compile(r"\[\[(?:File|Image|Category|Categoria|Fichier|Datei)"
                           r":[^\[\]]*(?:\[\[[^\[\]]*\]\][^\[\]]*)*\]\]", re.I)
_WT_LINK = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]+)\]\]")
_WT_EXTLINK = re.compile(r"\[(?:https?:|ftp:|//)\S+\s+([^\]]*)\]")
_WT_URL = re.compile(r"https?://\S+|\bwww\.\S+")
# Stray HTML/wikitable/template attributes: quoted (align="center", style="...")
# or bare (colspan=2, align=center, insee=202251) key=value pairs that leak out of
# unclosed or nested tables. The bare form needs "=" with no surrounding spaces so
# a real sentence like "result = success" is never eaten.
_WT_ATTR = re.compile(r'[\w-]+\s*=\s*"[^"]*"?|[\w-]+=[^\s|]+')


def _wikitext_to_words(wikitext: str, counts: Counter,
                       min_length: int, max_length, no_numbers: bool) -> None:
    """Strip wikitext to plain words and fold them into `counts` with frequency."""
    t = html.unescape(wikitext)
    t = _WT_COMMENT.sub(" ", t)
    t = _WT_REF.sub(" ", t)
    t = _WT_NOWORD.sub(" ", t)
    t = _WT_TABLE.sub(" ", t)
    for _ in range(3):  # templates nest; a few passes clears most
        t, n = _WT_TEMPLATE.subn(" ", t)
        if not n:
            break
    t = _WT_MEDIA_LINK.sub(" ", t)
    t = _WT_EXTLINK.sub(r" \1 ", t)
    for _ in range(2):  # links can nest (piped captions)
        t, n = _WT_LINK.subn(r" \1 ", t)
        if not n:
            break
    t = _WT_URL.sub(" ", t)
    t = _WT_TAG.sub(" ", t)
    t = _WT_ATTR.sub(" ", t)
    for chunk in t.split():
        chunk = chunk.strip("'\".,!?;:-()[]{}|=*#<>/’“”")
        for word in _SPLIT_RE.split(chunk):
            w = _filter_word(word, min_length, max_length, no_numbers)
            if w:
                counts[w] += 1


# One <text>...</text> block per article revision; wikitext is XML-escaped inside,
# so a non-greedy match never trips over a stray "</text>".
_TEXT_BLOCK_RE = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S)


def stream_pages_articles(
    language: str,
    max_articles: int,
    min_length: int,
    max_length,
    no_numbers: bool,
    retries: int = 3,
    delay: int = 5,
) -> Counter:
    """Stream the pages-articles bz2 dump, extract words, stop at max_articles.

    max_articles == 0 means process the entire dump (can be very large).
    """
    filename = f"{language}wiki-latest-pages-articles.xml.bz2"
    url = urljoin(DUMPS_BASE, f"{language}wiki/latest/{filename}")
    counts: Counter = Counter()
    cap = max_articles if max_articles and max_articles > 0 else None

    for attempt in range(retries):
        pages = 0
        counts.clear()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _WIKIMEDIA_UA})
            label = f"Reading {language} articles"
            spinner = SpinnerBar(label)
            logging.info("Streaming %s (cap: %s articles)",
                         url, cap if cap else "all")
            with urllib.request.urlopen(req, timeout=60) as resp:
                dec = bz2.BZ2Decompressor()
                buf = ""
                done = False
                while not done:
                    raw = resp.read(1 << 16)
                    if not raw:
                        break
                    chunk = dec.decompress(raw)
                    # The file may be a single bz2 stream; tolerate concatenated ones.
                    while dec.eof and dec.unused_data:
                        leftover = dec.unused_data
                        dec = bz2.BZ2Decompressor()
                        chunk += dec.decompress(leftover)
                    if not chunk:
                        continue
                    buf += chunk.decode("utf-8", errors="replace")
                    last = 0
                    for m in _TEXT_BLOCK_RE.finditer(buf):
                        _wikitext_to_words(m.group(1), counts,
                                           min_length, max_length, no_numbers)
                        pages += 1
                        last = m.end()
                        spinner.update()
                        if cap and pages >= cap:
                            done = True
                            break
                    buf = buf[last:] if last else buf
                    # Guard against a pathological unterminated <text>.
                    if len(buf) > 16_000_000:
                        buf = buf[-4_000_000:]
            spinner.close()
            logging.info("Processed %d articles, %d unique words.", pages, len(counts))
            return counts
        except (OSError, EOFError) as e:
            logging.warning("Attempt %d/%d failed: %s", attempt + 1, retries, e)
            if attempt < retries - 1:
                time.sleep(delay)

    logging.error("Failed to stream %s after %d attempts.", url, retries)
    return counts


# Compressed-size threshold above which taking the WHOLE pages dump is flagged.
# Below it (e.g. Simple English ~350 MB) a full download is reasonable.
_PAGES_WARN_BYTES = 500 * 1024 * 1024  # 500 MB


def _human_bytes(n: int) -> str:
    """Human-readable byte size, e.g. 26008885529 -> '24.2 GB'."""
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024


def pages_dump_size(language: str) -> int:
    """Compressed size of a language's pages-articles dump in bytes (0 if unknown).

    A cheap HEAD request, so the guard reflects the real current dump rather than
    a hard-coded list that drifts as wikis grow.
    """
    filename = f"{language}wiki-latest-pages-articles.xml.bz2"
    url = urljoin(DUMPS_BASE, f"{language}wiki/latest/{filename}")
    try:
        req = urllib.request.Request(
            url, method="HEAD", headers={"User-Agent": _WIKIMEDIA_UA})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return int(resp.headers.get("Content-Length") or 0)
    except (OSError, ValueError):
        return 0


def confirm_large_pages_dump(language: str, max_articles: int) -> bool:
    """Guard against pulling an enormous whole dump by accident.

    Returns True to proceed, False to skip this language. Only the whole-dump
    case (``--max-articles 0``) can be "stupidly large" — a positive cap stops
    the stream early, so the download is already bounded. Interactive runs are
    asked; non-interactive runs (scripts, pipes) are warned but proceed, so
    automation never hangs on a prompt.
    """
    if max_articles and max_articles > 0:
        return True  # a cap bounds the download; nothing to warn about
    size = pages_dump_size(language)
    if not size or size < _PAGES_WARN_BYTES:
        return True  # unknown or sensibly small — let it run
    human = _human_bytes(size)
    logging.warning(
        "The entire '%s' article dump is ~%s (compressed) and --max-articles 0 "
        "downloads and decompresses ALL of it.", language, human)
    suggestion = (f"Sample it instead with --max-articles 10000 "
                  f"(stops early, downloads only a fraction).")
    if not sys.stdin.isatty():
        tip(suggestion, to_stderr=True)
        return True  # non-interactive: warn loudly, then honor the explicit flag
    if prompt_yes_no(f"Download the entire ~{human} '{language}' dump anyway?",
                     default=False):
        return True
    tip(suggestion, to_stderr=True)
    logging.info("Skipping %s (declined full-dump download).", language)
    return False


# ── Web-crawling mode ──────────────────────────────────────────────────────────

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


class HtmlWordExtractor(HTMLParser):
    """Extracts visible text and href links from HTML, skipping script/style."""

    _SKIP_TAGS = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._text_parts: list = []
        self.links: list = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self._SKIP_TAGS:
            self._skip_depth += 1
        if tag.lower() == "a":
            for attr, val in attrs:
                if attr == "href" and val and not val.startswith(
                    ("#", "mailto:", "javascript:", "tel:")
                ):
                    self.links.append(val)

    def handle_endtag(self, tag):
        if tag.lower() in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)

    def handle_data(self, data):
        if self._skip_depth == 0:
            self._text_parts.append(data)

    @property
    def text(self) -> str:
        return " ".join(self._text_parts)


def extract_words_from_html(
    html: str,
    base_url: str,
    min_length: int = 3,
    max_length: int = None,
    no_numbers: bool = False,
):
    """Parse HTML, return (Counter_of_words, list_of_absolute_urls)."""
    parser = HtmlWordExtractor()
    try:
        parser.feed(html)
    except Exception:
        pass  # tolerate malformed HTML

    # Resolve links to absolute URLs
    links = []
    for href in parser.links:
        try:
            absolute = urljoin(base_url, href).split("#")[0]
            if absolute.startswith(("http://", "https://")):
                links.append(absolute)
        except Exception:
            pass

    # Extract and filter words from visible text (keeping frequency counts)
    words: Counter = Counter()
    for chunk in parser.text.split():
        chunk = chunk.strip("'\".,!?;:-()")
        for word in _SPLIT_RE.split(chunk):
            w = _filter_word(word, min_length, max_length, no_numbers)
            if w:
                words[w] += 1

    return words, links


def is_in_scope(url: str, start_url: str, scope: str) -> bool:
    """Check whether url falls within the crawl scope relative to start_url."""
    try:
        url_netloc = urlparse(url).netloc.lower()
        start_netloc = urlparse(start_url).netloc.lower()
    except Exception:
        return False

    if scope == "exact":
        return url_netloc == start_netloc
    if scope == "children":
        return url_netloc == start_netloc or url_netloc.endswith("." + start_netloc)
    # "all": share the same registered domain (last two labels)
    def _root(netloc):
        parts = netloc.split(".")
        return ".".join(parts[-2:]) if len(parts) >= 2 else netloc
    return _root(url_netloc) == _root(start_netloc)


def crawl_url(
    start_url: str,
    depth: int,
    rate: float,
    scope: str,
    user_agent: str,
    min_length: int,
    max_length,
    no_numbers: bool,
) -> Counter:
    """BFS-crawl start_url up to depth hops; return Counter of extracted words."""
    ua = user_agent or _DEFAULT_UA
    min_interval = 1.0 / rate if rate > 0 else 0.0

    queue: deque = deque([(start_url, 0)])
    visited: set = set()
    all_words: Counter = Counter()
    last_request_time = 0.0

    spinner = SpinnerBar(f"  Crawling {urlparse(start_url).netloc}")
    page_count = 0

    while queue:
        url, current_depth = queue.popleft()
        url = url.split("#")[0]
        if not url or url in visited:
            continue
        visited.add(url)

        elapsed = time.time() - last_request_time
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)

        logging.debug("Crawling [depth=%d]: %s", current_depth, url)
        spinner.update()

        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=15) as response:
                content_type = response.headers.get("Content-Type", "")
                if "text/html" not in content_type:
                    continue
                html = response.read(5 * 1024 * 1024).decode("utf-8", errors="replace")
            last_request_time = time.time()
            page_count += 1
        except OSError as e:
            logging.debug("Skipping %s: %s", url, e)
            continue

        words, links = extract_words_from_html(html, url, min_length, max_length, no_numbers)
        all_words.update(words)

        if current_depth < depth:
            for link in links:
                if link not in visited and is_in_scope(link, start_url, scope):
                    queue.append((link, current_depth + 1))

    spinner.close()
    logging.info(
        "Crawl complete: %d pages visited, %d unique words extracted.",
        page_count, len(all_words),
    )
    return all_words


# ── Password variant generation ────────────────────────────────────────────────

_YEARS = [str(y) for y in range(2015, 2027)]
_NUM_SUFFIXES = ["1", "12", "123", "1234", "12345"]
_SYM_SUFFIXES = ["!", "@", "#", "1!", "123!"]


def generate_password_variants(words) -> list:
    """Expand base words into candidate passwords, preserving input order.

    `words` should be an ordered iterable (e.g. frequency-ranked). Candidates are
    emitted base-by-base in that order and de-duplicated on first occurrence, so a
    truncated output still favours the most common bases.
    """
    words = list(words)
    logging.info("Generating password variants for %d base words...", len(words))
    seen: set = set()
    result: list = []

    def _add(candidate: str) -> None:
        if candidate not in seen:
            seen.add(candidate)
            result.append(candidate)

    bar = ProgressBar(len(words), "  Variants  ")
    for word in words:
        bar.update()
        lower = word.lower()
        title = word.capitalize()
        upper = word.upper()

        for form in (lower, title, upper):
            _add(form)
        for suf in _NUM_SUFFIXES:
            _add(lower + suf)
            _add(title + suf)
        for year in _YEARS:
            _add(title + year)
            _add(lower + year)
        for sym in _SYM_SUFFIXES:
            _add(title + sym)
            _add(lower + sym)

    bar.close()
    logging.info("Generated %d password candidates.", len(result))
    return result


# ── Rule generation (hashcat / John the Ripper) ─────────────────────────────────
#
# Pre-expanding every variant to disk is the slow, storage-heavy way to do this.
# The professional approach is to keep a small base wordlist and let the cracker
# apply mutations on the fly. These builders emit a rule file equivalent to (and
# a superset of) `--password-mode`, so `base_wordlist + rules` reproduces the same
# candidates — generated in GPU/CPU memory instead of written out.
#
# Rule primitives used (identical in hashcat and John):
#   :  do nothing (keep the word as-is)
#   l  lowercase      u  uppercase      c  capitalise (first upper, rest lower)
#   $X append literal character X

_JTR_SECTION = "DictForge"


def _append_ops(s: str) -> str:
    """hashcat/JtR ops to append each character of `s` (e.g. '12' -> '$1$2')."""
    return "".join("$" + ch for ch in s)


def build_rules() -> list:
    """Return the ordered, de-duplicated list of mutation rules.

    Mirrors generate_password_variants: case folds (as-is / lower / cap / upper)
    plus number, year and symbol suffixes applied to the lower and capitalised
    forms. The result is cracker-agnostic (works with hashcat -r and, inside a
    [List.Rules] section, with John's --rules).
    """
    lines: list = []
    seen: set = set()

    def add(rule: str) -> None:
        if rule not in seen:
            seen.add(rule)
            lines.append(rule)

    add(":")               # keep the original word
    add("l")               # london
    add("c")               # London
    add("u")               # LONDON
    for suf in _NUM_SUFFIXES:
        add("l" + _append_ops(suf))
        add("c" + _append_ops(suf))
    for year in _YEARS:
        add("c" + _append_ops(year))
        add("l" + _append_ops(year))
    for sym in _SYM_SUFFIXES:
        add("c" + _append_ops(sym))
        add("l" + _append_ops(sym))
    return lines


def write_rule_file(path: Path, engine: str) -> int:
    """Write a rule file for `engine` ('hashcat' or 'jtr'). Returns rule count."""
    rules = build_rules()
    if engine == "jtr":
        body = "[List.Rules:%s]\n%s\n" % (_JTR_SECTION, "\n".join(rules))
    else:
        body = "\n".join(rules) + "\n"
    path.write_text(body, encoding="utf-8")
    return len(rules)


def rule_usage_hint(engine: str, wordlist: Path, rule_path: Path) -> str:
    """A ready-to-run command line showing how to use the base list + rules."""
    if engine == "jtr":
        return (
            f"# John the Ripper — add {rule_path.name} to john.conf (or --config), then:\n"
            f"john --wordlist={wordlist.name} --rules={_JTR_SECTION} <hashfile>"
        )
    return (
        f"# hashcat — straight dictionary + rules (set -m to your hash type):\n"
        f"hashcat -a 0 -m 0 <hashfile> {wordlist.name} -r {rule_path.name}"
    )


# ── Statistics ─────────────────────────────────────────────────────────────────

def print_stats(words: list, base_count: int = None, to_stderr: bool = False) -> None:
    out = sys.stderr if to_stderr else sys.stdout
    if not words:
        print("\n[Stats] No words to report.", file=out)
        return

    lengths = [len(w) for w in words]
    avg = sum(lengths) / len(lengths)
    shortest = min(words, key=len)
    longest = max(words, key=len)
    first_chars = Counter(w[0] for w in words if w)
    top5 = first_chars.most_common(5)

    rule = ui.paint("─" * 42, "dim")
    print("\n  " + rule, file=out)
    print("  " + ui.paint("wordlist statistics", "bold", "cyan"), file=out)
    print("  " + rule, file=out)
    if base_count is not None:
        print(f"  Base words extracted : {base_count:,}", file=out)
        print(f"  Password candidates  : {len(words):,}", file=out)
    else:
        print(f"  Total words          : {len(words):,}", file=out)
    print(f"  Average word length  : {avg:.1f} chars", file=out)
    print(f"  Shortest word        : '{shortest}' ({len(shortest)} chars)", file=out)
    print(f"  Longest word         : '{longest}' ({len(longest)} chars)", file=out)
    print(f"  Top 5 starting chars : {', '.join(f'{c!r}({n})' for c, n in top5)}", file=out)
    print("  " + rule, file=out)


# ── Popular language presets ───────────────────────────────────────────────────

POPULAR_LANGUAGES = [
    "en", "de", "fr", "es", "it", "pt", "nl", "pl", "ru",
    "sv", "no", "da", "fi", "ja", "zh", "ar", "tr", "ko",
]


# ── Cross-platform working dir ─────────────────────────────────────────────────

def get_working_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.getenv("LOCALAPPDATA", Path.home()))
    else:
        base = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "dictforge"


# ── Statistical (Markov) ordering ───────────────────────────────────────────────
#
# A character-level Markov model learns which letter sequences are typical of the
# corpus (frequency-weighted). Scoring candidates by that model and guessing the
# most-typical first is the ordering strategy behind tools like OMEN. Here it is
# offered as an opt-in ordering (and blended with raw frequency as "hybrid").
# Frequency stays the default; benchmark on your own target data before switching.

_MARKOV_ORDER = 3           # character n-gram order (context = order - 1 chars)
_MARKOV_START = "\x02"
_MARKOV_END = "\x03"


def build_markov_model(counts, order: int = _MARKOV_ORDER):
    """Frequency-weighted char n-gram counts: context -> {next_char: count}."""
    import collections
    k = order - 1
    model = collections.defaultdict(lambda: collections.defaultdict(int))
    for word, freq in counts.items():
        s = _MARKOV_START * k + word + _MARKOV_END
        for i in range(k, len(s)):
            model[s[i - k:i]][s[i]] += freq
    vocab = {ch for nexts in model.values() for ch in nexts} | {_MARKOV_END}
    return model, k, max(1, len(vocab))


def markov_score(word: str, model, k: int, vocab_size: int) -> float:
    """Mean log-probability per character (higher = more typical). Add-1 smoothed."""
    import math
    s = _MARKOV_START * k + word + _MARKOV_END
    total, n = 0.0, 0
    for i in range(k, len(s)):
        nexts = model.get(s[i - k:i])
        if nexts:
            c = nexts.get(s[i], 0)
            denom = sum(nexts.values()) + vocab_size
        else:
            c, denom = 0, vocab_size
        total += math.log((c + 1) / denom)
        n += 1
    return total / n if n else -math.inf


# ── Output helpers ─────────────────────────────────────────────────────────────

def order_words(counts, sort: str) -> list:
    """Order words for output.

    freq   -> most frequent first (ties broken alphabetically); the default, and
              a strong baseline since crack rate is dominated by guess order.
    markov -> most statistically typical letter sequences first (learned model).
    hybrid -> blend of frequency rank and Markov rank.
    alpha  -> alphabetical (legacy behaviour).
    len    -> shortest first, then alphabetical.
    """
    if sort == "alpha":
        return sorted(counts)
    if sort == "len":
        return sorted(counts, key=lambda w: (len(w), w))
    if sort in ("markov", "hybrid"):
        model, k, vocab_size = build_markov_model(counts)
        score = {w: markov_score(w, model, k, vocab_size) for w in counts}
        if sort == "markov":
            return sorted(counts, key=lambda w: (-score[w], w))
        # hybrid: average the two rank positions (lower = better on both)
        by_freq = sorted(counts, key=lambda w: (-counts[w], w))
        by_mk = sorted(counts, key=lambda w: (-score[w], w))
        fr = {w: i for i, w in enumerate(by_freq)}
        mr = {w: i for i, w in enumerate(by_mk)}
        return sorted(counts, key=lambda w: (fr[w] + mr[w], w))
    # default: frequency
    return sorted(counts, key=lambda w: (-counts[w], w))


def _emit(lines: list, path: Path, stream: bool, kind: str) -> None:
    """Write lines to stdout (stream) or to path, logging the destination."""
    if stream:
        sys.stdout.write("\n".join(lines))
        sys.stdout.write("\n")
        sys.stdout.flush()
        logging.info("Streamed %d %s to stdout.", len(lines), kind)
    else:
        path.write_text("\n".join(lines), encoding="utf-8")
        logging.info("%s saved: %s (%d lines)", kind.capitalize(), path, len(lines))


def _save_and_report(
    counts,
    working_dir: Path,
    label: str,
    password_mode: bool,
    args,
) -> None:
    """Shared final step: order (or expand), write/stream, and report stats."""
    if not counts:
        logging.error("No words extracted. Nothing to save.")
        return

    stream = getattr(args, "stdout", False)
    sort = getattr(args, "sort", "freq")
    rules_engine = getattr(args, "rules", None)
    base_count = len(counts)

    # Rule mode: emit the frequency-ranked base list plus a rule file, instead of
    # pre-expanding. This is the preferred path — the cracker mutates on the fly.
    if rules_engine:
        if password_mode:
            logging.warning(
                "--rules overrides --password-mode (rules are applied at crack time)."
            )
        ordered = order_words(counts, sort)
        wl_path = working_dir / f"{label}-wordlist.txt"
        _emit(ordered, wl_path, stream, "wordlist")
        rule_path = working_dir / (
            f"{label}-{rules_engine}.conf" if rules_engine == "jtr"
            else f"{label}-{rules_engine}.rule"
        )
        n_rules = write_rule_file(rule_path, rules_engine)
        logging.info("Rule file saved: %s (%d rules)", rule_path, n_rules)
        hint = rule_usage_hint(rules_engine, wl_path, rule_path)
        # The hint names files; when streaming the wordlist, the base list is on
        # stdout, so send guidance to stderr to keep the pipe clean.
        print(("\n" + hint) if not stream else hint,
              file=(sys.stderr if stream else sys.stdout))
        print_stats(ordered, to_stderr=stream)
        if not stream:
            print("\n  " + ui.paint("✓ Done.", "green", "bold"))
        return

    if password_mode:
        # Expand highest-frequency base words first so the stream is useful even
        # if truncated. Rule mode (--rules) is the lighter, preferred alternative.
        ordered_bases = order_words(counts, sort)
        final_words = generate_password_variants(ordered_bases)
        _emit(final_words, working_dir / f"{label}-passwords.txt", stream, "password candidates")
        print_stats(final_words, base_count=base_count, to_stderr=stream)
        if not stream:
            tip("`--rules hashcat` makes a smaller base list + rules that crack "
                "the same space faster.")
    else:
        final_words = order_words(counts, sort)
        wl_path = working_dir / f"{label}-wordlist.txt"
        _emit(final_words, wl_path, stream, "wordlist")
        print_stats(final_words, to_stderr=stream)
        if not stream:
            tip(f"Crack with:  hashcat -a 0 -m 0 <hashfile> {wl_path.name} "
                f"-r <rules>")
            tip("Make rules with:  --rules hashcat   (or --rules jtr)")

    if not stream:
        print("\n  " + ui.paint("✓ Done.", "green", "bold"))


# ── CLI ────────────────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Generate wordlists / password lists from Wikipedia dumps "
            "or by crawling any website."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  # interactive Wikipedia dump mode (fuzzy language search)
  %(prog)s

  # Norwegian Wikipedia wordlist with filters
  %(prog)s --language no --min-length 5 --no-numbers --verbose

  # Swedish + English merged dump
  %(prog)s --language sv,en --min-length 4 --no-numbers

  # human-like password candidates from English + Norwegian (offline expansion)
  %(prog)s --language en,no --password-mode --min-length 5 --max-length 12

  # preferred: base wordlist + hashcat rules (mutate at crack time)
  %(prog)s --language en,no --rules hashcat --min-length 5

  # all 18 major language dumps at once
  %(prog)s --popular --password-mode --min-length 5

  # crawl a single website (like cewler)
  %(prog)s --url https://example.com --depth 2 --scope exact

  # crawl with password-mode output
  %(prog)s --url https://example.com --depth 3 --password-mode --min-length 5

  # crawl multiple URLs from a file (one URL per line)
  %(prog)s --url-file targets.txt --depth 2 --scope exact

  # force re-download to a custom directory
  %(prog)s --language en --force --output-dir /tmp/wordlists
""",
    )

    # ── Crawl mode ──────────────────────────────────────────────
    crawl_group = parser.add_argument_group("web crawl mode")
    url_mx = crawl_group.add_mutually_exclusive_group()
    url_mx.add_argument(
        "--url",
        metavar="URL",
        help="Crawl this URL and extract a wordlist",
    )
    url_mx.add_argument(
        "--url-file",
        metavar="FILE",
        help="Text file with one URL per line; crawls all and merges results",
    )
    crawl_group.add_argument(
        "--depth", "-d",
        type=int,
        default=2,
        metavar="N",
        help="Maximum crawl depth from start URL (default: 2)",
    )
    crawl_group.add_argument(
        "--rate", "-r",
        type=float,
        default=5.0,
        metavar="N",
        help="Maximum requests per second (default: 5.0)",
    )
    crawl_group.add_argument(
        "--scope", "-s",
        choices=["exact", "children", "all"],
        default="exact",
        help="Domain crawl scope: exact (default), children, all",
    )
    crawl_group.add_argument(
        "--user-agent",
        metavar="STR",
        default=None,
        help="Custom User-Agent string for crawl requests",
    )

    # ── Wikipedia dump mode ──────────────────────────────────────
    dump_group = parser.add_argument_group("wikipedia dump mode")
    dump_group.add_argument(
        "--language", "-l",
        nargs="+",
        metavar="CODE",
        help="Language code(s), e.g. 'en' or 'en,no,de' or 'en' 'no'",
    )
    dump_group.add_argument(
        "--popular",
        action="store_true",
        help="Download all 18 major language dumps: " + ", ".join(POPULAR_LANGUAGES),
    )
    dump_group.add_argument(
        "--source",
        choices=["titles", "pages"],
        default="titles",
        help="titles (default): fast, article titles only. pages: full article "
             "text (far richer vocabulary; streamed from the pages-articles dump)",
    )
    dump_group.add_argument(
        "--max-articles",
        type=int,
        default=25000,
        metavar="N",
        help="With --source pages, stop after N articles so big languages stay "
             "quick (default: 25000; use 0 for the entire dump)",
    )
    dump_group.add_argument(
        "--force", "-f",
        action="store_true",
        help="Re-download even if a cached unfiltered file already exists",
    )

    # ── Shared options ───────────────────────────────────────────
    shared_group = parser.add_argument_group("shared options")
    shared_group.add_argument(
        "--output-dir",
        metavar="DIR",
        help="Directory to save output files (default: platform data dir)",
    )
    shared_group.add_argument(
        "--min-length",
        type=int,
        default=3,
        metavar="N",
        help="Minimum word length to include (default: 3)",
    )
    shared_group.add_argument(
        "--max-length",
        type=int,
        default=None,
        metavar="N",
        help="Maximum word length to include (default: no limit)",
    )
    shared_group.add_argument(
        "--no-numbers",
        action="store_true",
        help="Exclude words that are purely numeric",
    )
    shared_group.add_argument(
        "--password-mode",
        action="store_true",
        help="Generate near-human password candidates (case + number/year/symbol suffixes)",
    )
    shared_group.add_argument(
        "--sort",
        choices=["freq", "markov", "hybrid", "alpha", "len"],
        default="freq",
        help="Output order: freq (default, most common first), markov "
             "(most typical letter sequences, learned), hybrid (freq+markov), "
             "alpha, or len",
    )
    shared_group.add_argument(
        "--rules",
        choices=["hashcat", "jtr"],
        default=None,
        help="Instead of pre-expanding (--password-mode), emit a base wordlist "
             "plus a hashcat/John rule file to mutate it at crack time "
             "(recommended). Prints the exact command to run.",
    )
    shared_group.add_argument(
        "--stdout",
        action="store_true",
        help="Write the final wordlist/passwords to stdout instead of files "
             "(pipe straight into hashcat/john); logs and stats go to stderr",
    )
    shared_group.add_argument(
        "--no-color",
        action="store_true",
        help="Disable coloured output (also honours the NO_COLOR env var)",
    )
    shared_group.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging",
    )

    return parser.parse_args()


def resolve_languages(raw: list, links: list) -> list:
    codes = []
    for item in raw:
        codes.extend(c.strip() for c in item.split(",") if c.strip())
    stripped_links = [l.strip("/").lower() for l in links]
    selected = []
    for code in codes:
        code_lower = code.lower()
        if code_lower in stripped_links:
            selected.append(code_lower)
        else:
            logging.warning("Language '%s' not found in available dumps — skipping.", code)
    return selected


def _load_url_file(path: str) -> list:
    """Read URLs from a file, one per line. Skip blank lines and # comments."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError as e:
        logging.error("Cannot read URL file %s: %s", path, e)
        return []
    urls = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
    logging.info("Loaded %d URL(s) from %s", len(urls), path)
    return urls


# ── Main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    args = parse_args()
    ui.configure(force=False if args.no_color else None)
    setup_logging(args.verbose)
    print_banner()

    working_dir = Path(args.output_dir) if args.output_dir else get_working_dir()
    working_dir.mkdir(parents=True, exist_ok=True)
    logging.debug("Output directory: %s", working_dir)

    # ── Crawl mode ───────────────────────────────────────────────
    if args.url or args.url_file:
        urls = [args.url] if args.url else _load_url_file(args.url_file)
        if not urls:
            logging.error("No URLs to crawl.")
            return

        merged_words: Counter = Counter()
        try:
            for url in urls:
                logging.info("Starting crawl: %s (depth=%d, scope=%s)", url, args.depth, args.scope)
                merged_words.update(crawl_url(
                    start_url=url,
                    depth=args.depth,
                    rate=args.rate,
                    scope=args.scope,
                    user_agent=args.user_agent,
                    min_length=args.min_length,
                    max_length=args.max_length,
                    no_numbers=args.no_numbers,
                ))
        except KeyboardInterrupt:
            logging.warning(
                "Interrupted — saving partial results (%d words collected)...",
                len(merged_words),
            )

        if len(urls) == 1:
            label = urlparse(urls[0]).netloc.replace(":", "_") or "crawl"
        else:
            label = "crawl-merged"

        _save_and_report(merged_words, working_dir, label, args.password_mode, args)
        return

    # ── Wikipedia dump mode ──────────────────────────────────────
    links = get_wikipedia_languages()
    if not links:
        return

    if args.popular:
        logging.info("--popular selected: downloading %d major languages.", len(POPULAR_LANGUAGES))
        languages = resolve_languages(POPULAR_LANGUAGES, links)
        if not languages:
            logging.error("None of the popular languages found in available dumps.")
            return
    elif args.language:
        languages = resolve_languages(args.language, links)
        if not languages:
            logging.error("No valid languages selected. Run without --language to browse.")
            display_language_options(links)
            return
    else:
        display_language_options(links)
        languages = [fuzzy_select_language(links)]
        # One friendly extra for newcomers: offer rule output instead of a plain list.
        if not args.rules and not args.password_mode and prompt_yes_no(
            "Also generate hashcat rules to mutate the list at crack time?",
            default=False,
        ):
            args.rules = "hashcat"

    logging.info("Selected language(s): %s", ", ".join(languages))

    merged_words: Counter = Counter()
    try:
        for lang in languages:
            lang_upper = lang.upper()
            dict_path = working_dir / f"{lang_upper}-wordlist.txt"

            if args.source == "pages":
                if not confirm_large_pages_dump(lang, args.max_articles):
                    continue
                words = stream_pages_articles(
                    lang,
                    max_articles=args.max_articles,
                    min_length=args.min_length,
                    max_length=args.max_length,
                    no_numbers=args.no_numbers,
                )
            else:
                file_path = working_dir / f"{lang_upper}-unfiltered.txt"
                if not download_titles(lang, file_path, force=args.force):
                    logging.warning("Skipping %s due to download failure.", lang)
                    continue
                words = clean_titles(
                    file_path,
                    min_length=args.min_length,
                    max_length=args.max_length,
                    no_numbers=args.no_numbers,
                )
            merged_words.update(words)

            # For multi-language runs, write each language's own file too (the
            # combined output is handled below). Single-language runs are written
            # once by _save_and_report. Skipped when streaming or in password mode.
            if len(languages) > 1 and not args.stdout and not args.password_mode:
                ordered = order_words(words, args.sort)
                dict_path.write_text("\n".join(ordered), encoding="utf-8")
                logging.info("Wordlist saved: %s (%d words)", dict_path, len(ordered))

    except KeyboardInterrupt:
        logging.warning(
            "Interrupted — saving partial results (%d words collected)...",
            len(merged_words),
        )

    label = "MERGED" if len(languages) > 1 else (languages[0].upper() if languages else "OUTPUT")
    _save_and_report(merged_words, working_dir, label, args.password_mode, args)


if __name__ == "__main__":
    main()
