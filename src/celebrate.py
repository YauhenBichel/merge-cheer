#!/usr/bin/env python3
"""Pick a merge GIF and comment it on the pull request. Stdlib only."""

from __future__ import annotations

import datetime
import html
import json
import os
import random
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Files are 280px. Show that size in the comment — 2× was too large.
GIF_DISPLAY_WIDTH = 280

# Public group names. Users pass these as `topic`.
GROUPS = (
    "ship",
    "fix",
    "docs",
    "tests",
    "cleanup",
    "celebration",
    "welcome",
    "party",
    "space",
    "magic",
    "coffee",
    "robot",
    "comic",
    "sunny",
    "game",
    "sticker",
    "yeah",
    "devops",
    "sre",
    "qa",
    "design",
    "architecture",
    "engineering",
    "backend",
    "frontend",
    "java",
    "python",
    "cpp",
    "golang",
    "christmas",
    "newyear",
    "halloween",
    "hacktoberfest",
    "birthday",
)

# Valid as `topic` and from a title keyword, but never picked by `auto`:
# a tree in July would be odd. Leaving them out also keeps the `auto`
# pick for an existing pull request number unchanged.
SEASONAL_GROUPS = ("christmas", "newyear", "halloween", "hacktoberfest", "birthday")

# Extra spellings that resolve to a group. `auto` and `title` are not aliases.
ALIASES = {
    "ship": "ship",
    "launch": "ship",
    "ship-it": "ship",
    "ship it": "ship",
    "fix": "fix",
    "nailed-it": "fix",
    "nailed it": "fix",
    "docs": "docs",
    "doc": "docs",
    "nice-work": "docs",
    "nice work": "docs",
    "tests": "tests",
    "test": "tests",
    "ci": "tests",
    "high-five": "tests",
    "high five": "tests",
    "cleanup": "cleanup",
    "refactor": "cleanup",
    "clean": "cleanup",
    "celebration": "celebration",
    "welcome": "welcome",
    "first": "welcome",
    "first-contribution": "welcome",
    "party": "party",
    "congrats": "party",
    "woo": "party",
    "hooray": "party",
    "space": "space",
    "cosmos": "space",
    "galaxy": "space",
    "magic": "magic",
    "sparkle": "magic",
    "coffee": "coffee",
    "latte": "coffee",
    "robot": "robot",
    "bot": "robot",
    "comic": "comic",
    "kapow": "comic",
    "sunny": "sunny",
    "sunshine": "sunny",
    "game": "game",
    "level-up": "game",
    "levelup": "game",
    "combo": "game",
    "sticker": "sticker",
    "stickers": "sticker",
    "yeah": "yeah",
    "lets-go": "yeah",
    "let's-go": "yeah",
    "fist-pump": "yeah",
    "devops": "devops",
    "k8s": "devops",
    "kubernetes": "devops",
    "docker": "devops",
    "terraform": "devops",
    "sre": "sre",
    "oncall": "sre",
    "on-call": "sre",
    "qa": "qa",
    "testing": "qa",
    "sdet": "qa",
    "design": "design",
    "ux": "design",
    "ui": "design",
    "figma": "design",
    "architecture": "architecture",
    "arch": "architecture",
    "adr": "architecture",
    "engineering": "engineering",
    "swe": "engineering",
    "software-engineering": "engineering",
    "backend": "backend",
    "back-end": "backend",
    "frontend": "frontend",
    "front-end": "frontend",
    "javascript": "frontend",
    "typescript": "frontend",
    "js": "frontend",
    "react": "frontend",
    "java": "java",
    "jdk": "java",
    "jvm": "java",
    "python": "python",
    "py": "python",
    "cpp": "cpp",
    "c++": "cpp",
    "cplusplus": "cpp",
    "cxx": "cpp",
    "golang": "golang",
    "go": "golang",
    "gopher": "golang",
    "christmas": "christmas",
    "xmas": "christmas",
    "x-mas": "christmas",
    "noel": "christmas",
    "newyear": "newyear",
    "new-year": "newyear",
    "happy-new-year": "newyear",
    "nye": "newyear",
    "halloween": "halloween",
    "spooky": "halloween",
    "hacktoberfest": "hacktoberfest",
    "hacktober": "hacktoberfest",
    "birthday": "birthday",
    "anniversary": "birthday",
    "bday": "birthday",
}

# Giphy search text when a key is set.
GIPHY_TAG = {
    "ship": "ship it",
    "fix": "nailed it",
    "docs": "nice work",
    "tests": "high five",
    "cleanup": "cleanup",
    "celebration": "celebration",
    "welcome": "high five",
    "party": "celebration",
    "space": "stars",
    "magic": "magic",
    "coffee": "coffee",
    "robot": "robot",
    "comic": "comic",
    "sunny": "sunny",
    "game": "level up",
    "sticker": "sticker",
    "yeah": "yeah",
    "devops": "devops",
    "sre": "sre",
    "qa": "testing",
    "design": "design",
    "architecture": "architecture",
    "engineering": "engineering",
    "backend": "backend",
    "frontend": "frontend",
    "java": "java",
    "python": "python",
    "cpp": "c++",
    "golang": "golang",
    "christmas": "merry christmas",
    "newyear": "happy new year",
    "halloween": "happy halloween",
    "hacktoberfest": "autumn leaves",
    "birthday": "happy birthday",
}

# Alt text for the posted image.
LABEL = {
    "ship": "ship it",
    "fix": "nailed it",
    "docs": "nice work",
    "tests": "high five",
    "cleanup": "cleanup",
    "celebration": "celebration",
    "welcome": "welcome",
    "party": "party",
    "space": "space",
    "magic": "magic",
    "coffee": "coffee",
    "robot": "robot",
    "comic": "comic",
    "sunny": "sunny",
    "game": "game",
    "sticker": "sticker",
    "yeah": "yeah",
    "devops": "devops",
    "sre": "sre",
    "qa": "qa",
    "design": "design",
    "architecture": "architecture",
    "engineering": "engineering",
    "backend": "backend",
    "frontend": "frontend",
    "java": "java",
    "python": "python",
    "cpp": "c++",
    "golang": "golang",
    "christmas": "merry christmas",
    "newyear": "happy new year",
    "halloween": "happy halloween",
    "hacktoberfest": "hacktoberfest",
    "birthday": "happy birthday",
}

FIRST_TIMERS = frozenset({"FIRST_TIMER", "FIRST_TIME_CONTRIBUTOR"})

# Title keywords, first match wins. Conventional types stay above mood
# groups so "feat" / "fix" are not stolen. Keep "ship" and "space" off
# bare substrings ("fellowship", "namespace").
_TITLE_RULES = (
    # Seasonal first: rare, and otherwise "new " in "happy new year" goes
    # to ship.
    ("christmas", ("christmas", "xmas", "x-mas")),
    ("newyear", ("new year", "new-year", "newyear")),
    ("halloween", ("halloween", "spooky")),
    ("hacktoberfest", ("hacktoberfest",)),
    ("birthday", ("birthday", "anniversary")),
    ("fix", ("fix", "bug", "hotfix", "patch", "revert:", "revert ")),
    ("ship", ("feat", "add ", "added", "new ", "launch", "ship:", "ship ", "perf:", "perf ")),
    ("docs", ("doc", "readme")),
    ("tests", ("test", " ci", "ci:", "ci ", "-ci")),
    (
        "cleanup",
        (
            "refactor",
            "clean",
            "deps:",
            "deps ",
            "typo",
            "style",
            "lint",
            "format",
        ),
    ),
    ("welcome", ("welcome", "first contrib", "good first", "first-time")),
    ("party", ("party", "congrats", "woo", "hooray", "celebrate")),
    ("space", ("cosmos", "galaxy", "orbit", "planet", "outer space")),
    ("magic", ("magic", "sparkle", "wand", "spell")),
    ("coffee", ("coffee", "latte", "caffeine", "espresso")),
    ("robot", ("robot", "android")),
    ("comic", ("comic", "kapow")),
    ("sunny", ("sunny", "sunshine", "sunbeam")),
    ("game", ("level-up", "level up", "combo", "high-score", "high score")),
    ("sticker", ("sticker",)),
    ("yeah", ("yeah", "let's go", "lets go", "fist pump", "fist-pump")),
    ("devops", ("devops", "kubernetes", "k8s", "terraform", "docker", "helm")),
    ("sre", ("sre", "on-call", "oncall", "error budget", "slo")),
    ("qa", (" qa", "qa:", "sdet", "quality")),
    ("design", ("design", "figma", "ux ", " ui:", "mockup")),
    ("architecture", ("architecture", "adr", "system design")),
    ("engineering", ("software engineering", " swe ", "swe:", "swe ")),
    ("backend", ("backend", "back-end", "graphql")),
    ("frontend", ("frontend", "front-end", "javascript", "typescript", "react", "vue")),
    ("python", ("python", "django", "flask")),
    ("cpp", ("c++", "cplusplus", " cpp", "cpp:", "cpp ")),
    ("golang", ("golang", "gopher")),
    ("java", ("java:", "java ", "jdk", "jvm", "spring boot")),
    # After mood groups so "chore: coffee" stays coffee. Prefixes only —
    # "choreography" must not match.
    ("cleanup", ("chore:", "chore ")),
)

# Conventional prefixes, start of title only. "rebuild" must not match
# "build ", and "docker" must not steal via the docs "doc" substring
# after a later word scan — these run first.
_TITLE_PREFIXES = (
    ("tests", ("build:", "build ")),
)


def allowed_topics() -> str:
    return ", ".join(("auto", "title") + GROUPS)


def normalize_topic(value: str) -> str:
    """Empty means title, like the Action default. auto stays random."""
    raw = (value or "").strip().lower().replace("_", "-")
    if raw == "auto":
        return "auto"
    if raw in ("", "title"):
        return "title"
    return ALIASES.get(raw, "")


def _first_title_match(text: str) -> str:
    low = (text or "").lower()
    if not low.strip():
        return ""
    stripped = low.lstrip()
    for group, prefixes in _TITLE_PREFIXES:
        if any(stripped.startswith(prefix) for prefix in prefixes):
            return group
    for group, words in _TITLE_RULES:
        if any(word in low for word in words):
            return group
    return ""


def pick_from_title(title: str, association: str = "", body: str = "") -> str:
    matched = _first_title_match(title)
    if matched:
        return matched
    matched = _first_title_match(body)
    if matched:
        return matched
    if association.upper() in FIRST_TIMERS:
        return "welcome"
    return "celebration"


def pick_random_group(seed: str = "") -> str:
    """Seeded by PR number when set; otherwise the clock."""
    everyday = tuple(group for group in GROUPS if group not in SEASONAL_GROUPS)
    return random.Random(seed or None).choice(everyday)


def resolve_group(
    title: str,
    topic: str,
    association: str = "",
    seed: str = "",
    body: str = "",
) -> str:
    """Pick a group. Unknown explicit topics fall back to celebration."""
    chosen = normalize_topic(topic)
    if chosen == "auto":
        return pick_random_group(seed)
    if chosen == "title":
        return pick_from_title(title, association, body)
    if not chosen:
        print(
            f"unknown topic {topic!r}; allowed: {allowed_topics()}",
            file=sys.stderr,
        )
        return "celebration"
    return chosen


_TRUE = ("1", "true", "yes", "on")
HACKTOBERFEST_LABELS = ("hacktoberfest", "hacktoberfest-accepted")


def parse_day(value: str) -> datetime.date | None:
    """The date part of an ISO timestamp such as 2026-12-25T10:00:00Z."""
    try:
        return datetime.date.fromisoformat((value or "").strip()[:10])
    except ValueError:
        return None


def seasonal_group(
    day: datetime.date,
    labels: str = "",
    repo_created: datetime.date | None = None,
) -> str:
    """The seasonal group for this day, or "" on an ordinary day.

    Days are UTC, taken from when the pull request merged. Fixed
    holidays come first, then the repository's own birthday, then
    Hacktoberfest, which also needs the label so that an October of
    merges is not all one theme.
    """
    month_day = (day.month, day.day)
    if month_day in ((12, 24), (12, 25), (12, 26)):
        return "christmas"
    if month_day in ((12, 31), (1, 1)):
        return "newyear"
    if month_day == (10, 31):
        return "halloween"
    if (
        repo_created is not None
        and day.year > repo_created.year
        and month_day == (repo_created.month, repo_created.day)
    ):
        return "birthday"
    if day.month == 10:
        names = {name.strip().lower() for name in (labels or "").split(",")}
        if names & set(HACKTOBERFEST_LABELS):
            return "hacktoberfest"
    return ""


def seasonal_enabled(value: str) -> bool:
    return (value or "").strip().lower() in _TRUE


def action_root() -> Path:
    override = os.environ.get("ACTION_PATH", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[1]


# Filenames the Action ships. Used when gifs/ is not on disk (GitLab /
# Bitbucket curl the script only). Keep in sync with scripts/make_gifs.py.
BUNDLED_GIFS = {
    "ship": ("ship-it.gif", "alt.gif", "boost.gif", "rocket.gif"),
    "fix": ("nailed-it.gif", "alt.gif", "spark.gif", "wrench.gif"),
    "docs": ("nice-work.gif", "alt.gif", "glow.gif"),
    "tests": ("high-five.gif", "alt.gif"),
    "cleanup": ("cleanup.gif", "alt.gif", "sweep.gif"),
    "celebration": ("celebration.gif", "alt.gif", "burst.gif", "trophy.gif"),
    "welcome": ("high-five.gif", "celebration.gif"),
    "party": ("confetti.gif", "toast.gif"),
    "space": ("planet.gif", "comet.gif"),
    "magic": ("wand.gif", "sparkles.gif"),
    "coffee": ("mug.gif", "night.gif"),
    "robot": ("wave.gif", "dance.gif"),
    "comic": ("burst.gif", "pop.gif", "alt.gif"),
    "sunny": ("sun.gif", "rainbow.gif"),
    "game": ("levelup.gif", "combo.gif"),
    "sticker": ("star.gif", "thumb.gif"),
    "yeah": ("pump.gif", "jump.gif"),
    "devops": ("loop.gif", "pipeline.gif"),
    "sre": ("lighthouse.gif", "pager.gif"),
    "qa": ("lens.gif", "pass.gif"),
    "design": ("palette.gif", "frames.gif"),
    "architecture": ("blocks.gif", "blueprint.gif"),
    "engineering": ("wrench.gif", "build.gif"),
    "backend": ("db.gif", "server.gif"),
    "frontend": ("browser.gif", "cursor.gif"),
    "java": ("mug.gif", "steam.gif"),
    "python": ("snake.gif", "coil.gif"),
    "cpp": ("plus.gif", "gear.gif"),
    "golang": ("gopher.gif", "wave.gif"),
    "christmas": ("tree.gif", "gift.gif"),
    "newyear": ("fireworks.gif", "clock.gif"),
    "halloween": ("pumpkin.gif", "ghost.gif"),
    "hacktoberfest": ("leaves.gif", "branch.gif"),
    "birthday": ("cake.gif", "balloons.gif"),
}


def group_gif_names(root: Path, group: str) -> list[str]:
    folder = root / "gifs" / group
    names = [path.name for path in sorted(folder.glob("*.gif"))]
    if names:
        return names
    return list(BUNDLED_GIFS.get(group, ()))


def pick_gif_name(names: list[str], seed: str) -> str:
    if not names:
        return ""
    return names[random.Random(seed).randrange(len(names))]


def choose_gif(root: Path, group: str, seed: str) -> tuple[str, str]:
    names = group_gif_names(root, group)
    if not names and group != "celebration":
        group = "celebration"
        names = group_gif_names(root, group)
    return group, pick_gif_name(names, f"{seed}:{group}")


def slug(tag: str) -> str:
    return tag.replace(" ", "-")


def normalize_ref(ref: str) -> str:
    value = (ref or "main").strip() or "main"
    for prefix in ("refs/heads/", "refs/tags/"):
        if value.startswith(prefix):
            return value[len(prefix) :]
    return value


DEFAULT_ACTION_REPO = "YauhenBichel/merge-cheer"


def bundled_url(action_repo: str, action_ref: str, group: str, name: str) -> str:
    if not name:
        return ""
    repo = (action_repo or "").strip() or DEFAULT_ACTION_REPO
    return (
        f"https://raw.githubusercontent.com/{repo}/"
        f"{normalize_ref(action_ref)}/gifs/{group}/{name}"
    )


_IMAGE_SUFFIXES = (".gif", ".webp", ".png")
_GIFS_PATH = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")


def gifs_path_ok(path: str) -> bool:
    raw = (path or "").strip().strip("/")
    if not raw or ".." in raw.split("/"):
        return False
    return bool(_GIFS_PATH.fullmatch(raw))


def is_safe_gif_url(url: str) -> bool:
    raw = (url or "").strip()
    if not raw or not is_grated(raw):
        return False
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        return False
    host = parsed.hostname or ""
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".localhost"):
        return False
    path = (parsed.path or "").lower()
    return any(path.endswith(suffix) for suffix in _IMAGE_SUFFIXES)


def parse_custom_gifs(raw: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"[\s,]+", raw or ""):
        url = part.strip()
        if not url or url in seen:
            continue
        if not is_safe_gif_url(url):
            print(f"custom gif skipped: {url}", file=sys.stderr)
            continue
        seen.add(url)
        found.append(url)
    return found


def pick_custom_gif(urls: list[str], seed: str) -> str:
    if not urls:
        return ""
    return urls[random.Random(seed).randrange(len(urls))]


def list_repo_gif_urls(token: str, repo: str, path: str, ref: str = "") -> list[str]:
    """List image files in a folder on this repository. No pull-request head."""
    folder = (path or "").strip().strip("/")
    if not token or not repo or not gifs_path_ok(folder):
        return []
    api = (
        f"https://api.github.com/repos/{repo}/contents/"
        f"{urllib.parse.quote(folder)}"
    )
    if (ref or "").strip():
        api += f"?ref={urllib.parse.quote((ref or '').strip())}"
    try:
        data = _http_json(api, token, headers=_github_headers(token))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"gifs-path skipped: {exc}", file=sys.stderr)
        return []
    if not isinstance(data, list):
        return []
    urls: list[str] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict) or item.get("type") != "file":
            continue
        name = str(item.get("name") or "")
        low = name.lower()
        if not any(low.endswith(suffix) for suffix in _IMAGE_SUFFIXES):
            continue
        raw = str(item.get("download_url") or "").strip()
        if raw in seen or not is_safe_gif_url(raw):
            continue
        seen.add(raw)
        urls.append(raw)
    return urls


def giphy_url(key: str, tag: str, rating: str) -> str:
    if not key:
        return ""
    query = urllib.parse.urlencode(
        {"api_key": key, "tag": tag, "rating": rating or "g"}
    )
    request = urllib.request.Request(
        f"https://api.giphy.com/v1/gifs/random?{query}",
        headers={"User-Agent": "merge-cheer"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"giphy skipped: {exc}", file=sys.stderr)
        return ""
    images = (payload.get("data") or {}).get("images") or {}
    return str(
        (images.get("downsized") or {}).get("url")
        or (images.get("original") or {}).get("url")
        or ""
    )


CHEER_MARKER = "<!-- merge-cheer -->"
CHEER_MOMENTS = frozenset({"merge", "closed", "changes"})
SKIP_LABELS = frozenset({"no-cheer", "skip-cheer"})
_COAUTHOR_LINE = re.compile(r"(?im)^[ \t]*co-authored-by:[ \t]+(.+)$")
_GITHUB_NOREPLY = re.compile(
    r"(?:(?P<id>\d+)\+)?(?P<login>[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)"
    r"@users\.noreply\.github\.com$",
    re.I,
)
# The pull request's author writes every Co-authored-by line, so each one is a
# mention they can make the bot post. A few is thanks; more is spam.
MAX_COAUTHORS = 5
GITHUB_MODELS_URL = "https://models.github.ai/inference"
AZURE_MODELS_URL = "https://models.inference.ai.azure.com"
_UNSAFE = (
    "nsfw",
    "porn",
    "sex",
    "nude",
    "xxx",
    "kill yourself",
    "kys",
    "suicide",
    "slur",
)


FIRST_TIMER_LINE = "First contribution — welcome."
FIRST_TIMER_LINES = {
    "en": FIRST_TIMER_LINE,
    "es": "Primera contribución — te damos la bienvenida.",
    "de": "Erster Beitrag — willkommen.",
    "fr": "Première contribution — bienvenue.",
    "pt": "Primeira contribuição — damos as boas-vindas.",
    "uk": "Перший внесок — ласкаво просимо.",
    "it": "Prima contribuzione — ti diamo il benvenuto.",
    "be": "Першы ўклад — запрашаем.",
    "ja": "初めてのコントリビューション — ようこそ。",
}


def first_timer_line(locale: str = "") -> str:
    return FIRST_TIMER_LINES.get(normalize_locale(locale)) or FIRST_TIMER_LINE


def ensure_mention(text: str, login: str) -> str:
    """GitHub only notifies when the comment contains `@login`."""
    who = (login or "").lstrip("@")
    if not who:
        return text
    if re.search(r"@" + re.escape(who) + r"\b", text, flags=re.I):
        return text
    tagged, n = re.subn(
        r"(?<!@)\b" + re.escape(who) + r"\b",
        f"@{who}",
        text,
        count=1,
        flags=re.I,
    )
    if n:
        return tagged
    if not text.endswith("\n"):
        text += "\n"
    return f"{text}@{who}\n"


def cheer_marker(moment: str = "merge") -> str:
    """HTML comment that marks this moment so a later moment can still post."""
    name = (moment or "merge").strip().lower()
    if name not in CHEER_MOMENTS:
        name = "merge"
    return f"<!-- merge-cheer:{name} -->"


NOTE_MAX = 280


def clean_note(raw: str) -> str:
    """Optional extra line (Discord, docs). G-rated, short, or empty."""
    text = re.sub(r"\s+", " ", (raw or "").strip())
    if not text:
        return ""
    if not is_grated(text):
        print("note skipped: unsafe", file=sys.stderr)
        return ""
    if len(text) > NOTE_MAX:
        text = text[:NOTE_MAX].rstrip()
    return text


def comment_body(
    message: str,
    author: str,
    tag: str,
    gif: str,
    authors: str = "",
    association: str = "",
    locale: str = "",
    moment: str = "merge",
    note: str = "",
) -> str:
    who = (author or "").lstrip("@")
    named = authors or (f"@{who}" if who else "")
    text = message or "Merged — thank you @{author}."
    text = text.replace("{authors}", named)
    if "@{author}" in text:
        text = text.replace("{author}", named.lstrip("@") if named else who)
    else:
        text = text.replace("{author}", named or who)
    if not text.endswith("\n"):
        text += "\n"
    if (association or "").upper() in FIRST_TIMERS:
        line = first_timer_line(locale)
        already = (
            line.lower() in text.lower()
            or FIRST_TIMER_LINE.lower() in text.lower()
        )
        if not already:
            text += f"{line}\n"
    extra = clean_note(note)
    if extra:
        text += f"{extra}\n"
    text = ensure_mention(text, who)
    if gif:
        src = html.escape(gif, quote=True)
        alt = html.escape(tag or "celebration", quote=True)
        text += f'\n<img src="{src}" alt="{alt}" width="{GIF_DISPLAY_WIDTH}" />\n'
    return f"{cheer_marker(moment)}\n{text}"


DEFAULT_MESSAGES = {
    "merge": "Merged — thank you @{author}.",
    "closed": "Closed — thank you for the work @{author}.",
    "changes": "A bit more work — you have this @{author}.",
}

# Static catalog for `locale`. Unknown codes fall back to English.
# A pinned message / closed-message / changes-message still wins.
LOCALES = {
    "en": DEFAULT_MESSAGES,
    "es": {
        "merge": "Fusionado — gracias @{author}.",
        "closed": "Cerrado — gracias por el trabajo @{author}.",
        "changes": "Un poco más de trabajo — tú puedes @{author}.",
    },
    "de": {
        "merge": "Gemerged — danke @{author}.",
        "closed": "Geschlossen — danke für die Arbeit @{author}.",
        "changes": "Noch etwas Arbeit — du schaffst das @{author}.",
    },
    "fr": {
        "merge": "Fusionné — merci @{author}.",
        "closed": "Fermé — merci pour le travail @{author}.",
        "changes": "Encore un peu de travail — tu vas y arriver @{author}.",
    },
    "pt": {
        "merge": "Mesclado — obrigado @{author}.",
        "closed": "Fechado — obrigado pelo trabalho @{author}.",
        "changes": "Um pouco mais de trabalho — você consegue @{author}.",
    },
    "uk": {
        "merge": "Змерджено — дякую @{author}.",
        "closed": "Закрито — дякую за роботу @{author}.",
        "changes": "Ще трохи роботи — у тебе вийде @{author}.",
    },
    "it": {
        "merge": "Unito — grazie @{author}.",
        "closed": "Chiuso — grazie per il lavoro @{author}.",
        "changes": "Ancora un po' di lavoro — ce la fai @{author}.",
    },
    "be": {
        "merge": "Змерджана — дзякуй @{author}.",
        "closed": "Закрыта — дзякуй за працу @{author}.",
        "changes": "Яшчэ крыху працы — у цябе атрымаецца @{author}.",
    },
    "ja": {
        "merge": "マージしました — ありがとう @{author}。",
        "closed": "クローズしました — 作業をありがとう @{author}。",
        "changes": "もう少し作業を — いける @{author}。",
    },
}


def normalize_locale(raw: str) -> str:
    code = (raw or "").strip().lower().replace("_", "-")
    if not code:
        return "en"
    return code.split("-", 1)[0]


def localize_message(moment: str, message: str, locale: str) -> str:
    text = (message or "").strip()
    if text != DEFAULT_MESSAGES.get(moment, ""):
        return message
    pack = LOCALES.get(normalize_locale(locale)) or LOCALES["en"]
    return pack.get(moment) or DEFAULT_MESSAGES.get(moment, text)

DEFAULT_TOPICS = {
    "merge": "title",
    "closed": "coffee",
    "changes": "yeah",
}


def _flag(raw: str) -> bool:
    return (raw or "").strip().lower() in {"1", "true", "yes"}


def detect_moment(
    event_name: str = "",
    merged: str = "",
    review_state: str = "",
) -> str | None:
    """Which comment to post. None means skip (approve, comment, …)."""
    state = (review_state or "").strip().lower()
    if state:
        if state == "changes_requested":
            return "changes"
        return None
    name = (event_name or "").strip().lower()
    if _flag(merged):
        return "merge"
    if name in {"", "pull_request", "pull_request_target"}:
        if name == "" and merged == "":
            return "merge"
        return "closed"
    return None


def moment_topic(
    moment: str,
    topic: str = "title",
    closed_topic: str = "",
    changes_topic: str = "",
) -> str:
    if moment == "closed":
        return (closed_topic or "").strip() or DEFAULT_TOPICS["closed"]
    if moment == "changes":
        return (changes_topic or "").strip() or DEFAULT_TOPICS["changes"]
    return (topic or "").strip() or DEFAULT_TOPICS["merge"]


def moment_message(
    moment: str,
    message: str = "",
    closed_message: str = "",
    changes_message: str = "",
) -> str:
    if moment == "closed":
        return (closed_message or "").strip() or DEFAULT_MESSAGES["closed"]
    if moment == "changes":
        return (changes_message or "").strip() or DEFAULT_MESSAGES["changes"]
    return (message or "").strip() or DEFAULT_MESSAGES["merge"]


def detect_host() -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return "github"
    if os.environ.get("GITLAB_CI") == "true":
        return "gitlab"
    if os.environ.get("BITBUCKET_COMMIT") or os.environ.get("BITBUCKET_REPO_FULL_NAME"):
        return "bitbucket"
    return "github"


SKIP_MARKERS = ("no-cheer", "[skip cheer]")


def parse_labels(raw: str) -> list[str]:
    names: list[str] = []
    for part in (raw or "").replace("\n", ",").split(","):
        name = part.strip()
        if name:
            names.append(name)
    return names


def should_skip(title: str, labels: str = "") -> bool:
    low = (title or "").lower()
    if any(marker in low for marker in SKIP_MARKERS):
        return True
    return any(name.lower() in SKIP_LABELS for name in parse_labels(labels))


def parse_coauthors(*texts: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    blob = "\n".join(text or "" for text in texts)
    for match in _COAUTHOR_LINE.finditer(blob):
        login = _coauthor_login(match.group(1))
        key = login.lower()
        if not login or key in seen or is_bot_author(login):
            continue
        seen.add(key)
        found.append(login)
        if len(found) == MAX_COAUTHORS:
            break
    return found


def _coauthor_login(rest: str) -> str:
    raw = (rest or "").strip()
    name_part = raw.split("<", 1)[0].strip()
    if is_bot_author(name_part):
        return ""
    # Only Git's trailer form with a GitHub noreply address names a login, the
    # form GitHub itself writes. A bare login could mention anyone at all.
    email_match = re.search(r"<([^>]+)>", raw)
    if not email_match:
        return ""
    noreply = _GITHUB_NOREPLY.search(email_match.group(1).strip())
    return noreply.group("login") if noreply else ""


def format_authors(logins: list[str]) -> str:
    tagged = [f"@{login.lstrip('@')}" for login in logins if login.strip()]
    if not tagged:
        return ""
    if len(tagged) == 1:
        return tagged[0]
    if len(tagged) == 2:
        return f"{tagged[0]} and {tagged[1]}"
    return f"{', '.join(tagged[:-1])}, and {tagged[-1]}"


def collect_authors(
    author: str, *texts: str, extras: list[str] | None = None
) -> list[str]:
    people: list[str] = []
    seen: set[str] = set()

    def add(login: str) -> None:
        name = (login or "").strip().lstrip("@")
        key = name.lower()
        if not name or key in seen or is_bot_author(name):
            return
        seen.add(key)
        people.append(name)

    add(author)
    for login in parse_coauthors(*texts):
        add(login)
    for login in extras or []:
        add(login)
    return people


def people_to_credit(
    moment: str,
    author: str,
    pr_body: str,
    commit_text: str,
    reviewers: list[str],
    merged_by: str = "",
) -> list[str]:
    """Co-authors, reviewers and the person who clicked Merge are thanked on
    merge only. A closed or changes-requested pull request is its author's
    alone, so its text must not let them make the bot mention anyone else."""
    if moment != "merge":
        return collect_authors(author)
    extras = list(reviewers) + ([merged_by] if merged_by else [])
    return collect_authors(author, pr_body, commit_text, extras=extras)


REVIEW_MAX = 200


def _count(raw: str) -> int | None:
    text = (raw or "").strip()
    return int(text) if text.isdigit() else None


def event_facts(
    moment: str,
    review_body: str = "",
    additions: str = "",
    deletions: str = "",
    changed_files: str = "",
    merged_by: str = "",
    author: str = "",
) -> dict[str, object]:
    """Facts GitHub already sent with the event. No extra API call.

    The review text is for a changes request only, the size and the person
    who merged for a merge only. Bots and the author merging their own pull
    request are left out of merged_by.
    """
    facts: dict[str, object] = {}
    if moment == "changes":
        review = re.sub(r"\s+", " ", (review_body or "").strip())[:REVIEW_MAX]
        if review and is_grated(review):
            facts["review"] = review
    if moment == "merge":
        size = {
            key: value
            for key, value in (
                ("additions", _count(additions)),
                ("deletions", _count(deletions)),
                ("changed_files", _count(changed_files)),
            )
            if value is not None
        }
        if size:
            facts["size"] = size
        who = (merged_by or "").strip().lstrip("@")
        if (
            who
            and who.lower() != (author or "").strip().lstrip("@").lower()
            and not is_bot_author(who)
        ):
            facts["merged_by"] = who
    return facts


def size_hint(facts: dict[str, object] | None) -> str:
    """Say "3 files" in the stdlib merge line when more than one file landed."""
    size = (facts or {}).get("size")
    count = size.get("changed_files") if isinstance(size, dict) else None
    if isinstance(count, int) and count > 1:
        return f"{count} files"
    return ""


def already_cheered(comments: object, moment: str = "merge") -> bool:
    """True when this moment already has a cheer.

    Legacy comments used ``<!-- merge-cheer -->`` with no moment. Treat those
    as a merge cheer so a re-run does not post a second merge GIF. A
    changes or closed cheer uses ``<!-- merge-cheer:changes -->`` /
    ``<!-- merge-cheer:closed -->`` and does not block merge.
    """
    if not isinstance(comments, list):
        return False
    name = (moment or "merge").strip().lower()
    if name not in CHEER_MOMENTS:
        name = "merge"
    wanted = cheer_marker(name)
    for item in comments:
        if not isinstance(item, dict):
            continue
        body = str(item.get("body") or "")
        if wanted in body:
            return True
        if (
            name == "merge"
            and CHEER_MARKER in body
            and "<!-- merge-cheer:" not in body
        ):
            return True
    return False


def is_grated(text: str) -> bool:
    low = (text or "").lower()
    if not low.strip():
        return False
    return not any(word in low for word in _UNSAFE)


def is_bot_author(author: str, kind: str = "") -> bool:
    if (kind or "").lower() == "bot":
        return True
    low = (author or "").lower()
    if not low:
        return False
    return (
        low.endswith("[bot]")
        or low.endswith("_bot")
        or low.endswith("-bot")
        or "dependabot" in low
        or low in {"ghost", "renovate-bot", "bitbucket-pipelines"}
    )


def _http_json(
    url: str, token: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None
) -> object:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers=headers
        or {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "merge-cheer",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read()
        print(f"{method} {response.status}")
        if not raw:
            return {}
        return json.loads(raw)


def _github_headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "merge-cheer",
        "Content-Type": "application/json",
    }


def post_github_comment(token: str, repo: str, number: str, body: str) -> None:
    if not token or not repo or not number:
        raise SystemExit("GITHUB_TOKEN, GITHUB_REPOSITORY, and PR_NUMBER are required")
    _http_json(
        f"https://api.github.com/repos/{repo}/issues/{number}/comments",
        token,
        method="POST",
        payload={"body": body},
        headers=_github_headers(token),
    )


def list_github_comments(token: str, repo: str, number: str) -> list:
    if not token or not repo or not number:
        return []
    try:
        data = _http_json(
            f"https://api.github.com/repos/{repo}/issues/{number}/comments?per_page=100",
            token,
            headers=_github_headers(token),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"comments lookup skipped: {exc}", file=sys.stderr)
        return []
    return data if isinstance(data, list) else []


def list_pr_commit_messages(token: str, repo: str, number: str) -> list[str]:
    if not token or not repo or not number:
        return []
    try:
        data = _http_json(
            f"https://api.github.com/repos/{repo}/pulls/{number}/commits?per_page=100",
            token,
            headers=_github_headers(token),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"commits lookup skipped: {exc}", file=sys.stderr)
        return []
    if not isinstance(data, list):
        return []
    messages: list[str] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        commit = row.get("commit")
        if isinstance(commit, dict) and commit.get("message"):
            messages.append(str(commit["message"]))
    return messages


def list_pr_reviewers(token: str, repo: str, number: str) -> list[str]:
    if not token or not repo or not number:
        return []
    try:
        data = _http_json(
            f"https://api.github.com/repos/{repo}/pulls/{number}/reviews?per_page=100",
            token,
            headers=_github_headers(token),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"reviews lookup skipped: {exc}", file=sys.stderr)
        return []
    if not isinstance(data, list):
        return []
    people: list[str] = []
    seen: set[str] = set()
    for row in data:
        if not isinstance(row, dict):
            continue
        user = row.get("user")
        if not isinstance(user, dict):
            continue
        login = str(user.get("login") or "").strip()
        kind = str(user.get("type") or "")
        key = login.lower()
        if not login or key in seen or is_bot_author(login, kind):
            continue
        seen.add(key)
        people.append(login)
    return people


def list_pr_files(token: str, repo: str, number: str) -> list[str]:
    """File names on the pull request. No patch. No pull-request head."""
    if not token or not repo or not number:
        return []
    try:
        data = _http_json(
            f"https://api.github.com/repos/{repo}/pulls/{number}/files?per_page=100",
            token,
            headers=_github_headers(token),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"files lookup skipped: {exc}", file=sys.stderr)
        return []
    if not isinstance(data, list):
        return []
    names: list[str] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("filename") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        names.append(name)
    return names


def model_settings() -> tuple[str, str, str] | None:
    """Return (api_key, model, base_url) when a model call is allowed."""
    name = os.environ.get("MODEL", "").strip()
    key = os.environ.get("MODEL_API_KEY", "").strip()
    base = os.environ.get("MODEL_BASE_URL", "").strip().rstrip("/")
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    low = name.lower()
    githubish = (
        "models.github.ai" in base
        or "models.inference.ai.azure.com" in base
        or low in {"github", "github-models"}
    )
    if githubish:
        if not (key or token):
            return None
        model = name if name and low not in {"github", "github-models"} else "openai/gpt-4o-mini"
        return (key or token, model, base or GITHUB_MODELS_URL)
    if not key:
        return None
    return (key, name or "gpt-4o-mini", base or "https://api.openai.com/v1")


_GENERIC_CHEER = re.compile(
    r"^(?:(?:merged\s*[—\-]?\s*)?thank(?:s| you)"
    r"(?:\s+for(?:\s+the)?\s+(?:work|pr|help))?|thanks?)"
    r"[\s.,!]*"
    r"(?:\{authors?\}|@\{author\}|@\w+)?"
    r"[\s.,!]*$",
    re.I,
)
_TITLE_STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "the",
        "for",
        "from",
        "with",
        "this",
        "that",
        "into",
        "onto",
        "chore",
        "docs",
        "doc",
        "feat",
        "fix",
        "ci",
        "test",
        "tests",
        "merge",
        "merged",
        "pr",
        "pull",
        "request",
        "add",
        "added",
        "update",
        "updated",
        "bump",
    }
)


def title_tokens(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{4,}", (title or "").lower())
    return {word for word in words if word not in _TITLE_STOP}


def title_hint(title: str) -> str:
    """First specific word from the title for the stdlib thank-you."""
    for word in re.findall(r"[a-z0-9]{4,}", (title or "").lower()):
        if word in _TITLE_STOP:
            continue
        if not is_grated(word):
            continue
        return word
    return ""


_TYPE_PREFIX = re.compile(
    r"^(?:feat|fix|docs?|chore|test|tests|build|ci|refactor|perf|"
    r"style|revert|bump)(?:\([^)]*\))?:\s*",
    re.I,
)


PHRASE_WORDS = 2
# Language names say little about the work, and read badly after "the".
_WEAK_WORDS = frozenset(
    {
        "python",
        "java",
        "javascript",
        "typescript",
        "golang",
        "rust",
        "ruby",
        "kotlin",
        "swift",
        "cpp",
        "csharp",
        "php",
        "scala",
        "perl",
        "haskell",
        "elixir",
    }
)
_README = re.compile(r"^readme(\.[a-z0-9]+)?$")


def title_phrase(title: str) -> str:
    """One or two G-rated title words, without the conventional prefix."""
    text = _TYPE_PREFIX.sub("", (title or "").strip())
    words: list[str] = []
    for word in re.findall(r"[a-z0-9][a-z0-9._-]{2,}", text.lower()):
        if word in _TITLE_STOP:
            continue
        if not is_grated(word):
            continue
        words.append(word)
        if len(words) >= PHRASE_WORDS:
            break
    return " ".join(words)


def file_hint(files: list[str] | None) -> str:
    """First specific word from pull request file names. Basename first."""
    for raw in files or []:
        name = (raw or "").strip().replace("\\", "/")
        if not name:
            continue
        base = name.rsplit("/", 1)[-1]
        stem = base.rsplit(".", 1)[0] if "." in base else base
        for part in (
            stem.replace("-", " ").replace("_", " "),
            name.replace("/", " ").replace(".", " "),
        ):
            hint = title_hint(part)
            if hint:
                return hint
    return ""


def is_weak_hint(hint: str) -> bool:
    """True when the hint names a language (python, java) and not the work."""
    return any(word in _WEAK_WORDS for word in (hint or "").lower().split())


def display_hint(hint: str) -> str:
    """Show README.md as README, the way people write it."""
    return " ".join(
        _README.sub(lambda m: "README" + (m.group(1) or ""), word)
        for word in (hint or "").split()
    )


def work_hint(title: str, files: list[str] | None = None) -> str:
    """Name the work: a clean title phrase first, else a file name."""
    phrase = title_phrase(title) or title_hint(title)
    if phrase and not is_weak_hint(phrase):
        return display_hint(phrase)
    return display_hint(file_hint(files) or phrase)


# English stock lines once we know what the work is. No hint keeps
# DEFAULT_MESSAGES: plain is better than fake clever.
EN_HINTED = {
    "merge": "Landed {the}{hint} — thank you @{{author}}.",
    "changes": "A bit more on {the}{hint} — you've got this @{{author}}.",
    "closed": "Closed {the}{hint} — thank you for the work @{{author}}.",
}


def with_title_hint(
    message: str,
    title: str,
    locale: str = "en",
    moment: str = "merge",
    files: list[str] | None = None,
    facts: dict[str, object] | None = None,
) -> str:
    """Put one work word in the default thank-you. Pinned copy is unchanged.

    An English merge line also says how many files landed, when GitHub sent
    the count and it is more than one.
    """
    text = message or ""
    hint = work_hint(title, files)
    if not hint or hint.lower() in text.lower() or " — " not in text:
        return text
    loc = normalize_locale(locale)
    size = size_hint(facts) if moment == "merge" else ""
    if loc == "en" and text == DEFAULT_MESSAGES.get(moment):
        the = "" if is_weak_hint(hint.split()[0]) else "the "
        said = f"{hint} ({size})" if size else hint
        return EN_HINTED[moment].format(the=the, hint=said)
    if loc == "en" and moment == "changes":
        insert = f" on {hint} — "
    elif loc == "en" and size:
        insert = f" the {hint} ({size}) — "
    elif loc == "en" and is_weak_hint(hint.split()[0]):
        insert = f" {hint} — "
    elif loc == "en":
        insert = f" the {hint} — "
    elif loc == "ja":
        insert = f"（{hint}） — "
    else:
        insert = f" {hint} — "
    return text.replace(" — ", insert, 1)


def cheer_is_specific(
    title: str, message: str, files: list[str] | None = None
) -> bool:
    line = (message or "").strip()
    if not is_grated(line):
        return False
    if any(line.lower() == default.lower() for default in DEFAULT_MESSAGES.values()):
        return False
    stripped = re.sub(r"\{authors?\}|@\{author\}", "", line).strip()
    if _GENERIC_CHEER.match(line) or _GENERIC_CHEER.match(stripped):
        return False
    tokens = title_tokens(title)
    for name in files or []:
        tokens.update(title_tokens(name.replace("/", " ").replace(".", " ")))
        tokens.update(title_tokens(Path(name).stem.replace("-", " ").replace("_", " ")))
    if not tokens:
        return True
    low = line.lower()
    return any(token in low for token in tokens)


MODEL_LINE_MAX = 200
# A model reads the pull request, which its author wrote, so its reply can carry
# their instructions. Links, markup and extra mentions are refused outright.
_MODEL_LINE_UNSAFE = re.compile(
    r"https?://|www\.|\]\(|<[^>]*>|[\r\n]|@(?!\{author\})[A-Za-z0-9]", re.I
)


# A word that looks like a file: a name with a common extension, with or
# without a path in front. Bare words like "README" are not counted.
_FILE_EXTENSIONS = (
    "py|pyi|js|mjs|cjs|ts|tsx|jsx|go|rs|java|kt|kts|scala|rb|php|cs|swift|"
    "c|cc|cpp|cxx|h|hh|hpp|m|mm|sh|bash|zsh|ps1|md|rst|txt|adoc|yml|yaml|"
    "json|toml|ini|cfg|conf|xml|html|htm|css|scss|sass|less|vue|svelte|sql|"
    "lock|gradle|tf|proto|graphql|gif|png|jpg|jpeg|svg|webp|ipynb|env|"
    "dockerfile|mk|cmake|lua|dart|ex|exs|erl|hs|ml|r|jl|pl|bat"
)
_FILE_WORD = re.compile(
    rf"(?<![\w@./-])((?:[\w.-]+/)*[\w-][\w.-]*\.(?:{_FILE_EXTENSIONS}))(?![\w/-])",
    re.I,
)
# Advice or a "next step" is something the pull request never said.
_MODEL_ADVICE = re.compile(
    r"\b(?:next(?:\s+steps?|\s+up|\s+time)|consider(?:ing)?|you\s+(?:should|could|"
    r"might|may|can)|should|try\s+(?:to|adding|using)|don'?t\s+forget|"
    r"make\s+sure|remember\s+to|follow[\s-]?ups?|todo|going\s+forward)\b",
    re.I,
)


def _invented_files(line: str, known: list[str], facts: str) -> list[str]:
    """File-like words in the line that are not in the files or the facts."""
    paths = {(name or "").strip().replace("\\", "/").lower() for name in known}
    paths.update(word.lower() for word in _FILE_WORD.findall(facts or ""))
    allowed = paths | {path.rsplit("/", 1)[-1] for path in paths}
    return [
        word
        for word in _FILE_WORD.findall(line or "")
        if word.lower() not in allowed
        and word.lower().rsplit("/", 1)[-1] not in allowed
    ]


def model_line_ok(
    title: str,
    line: str,
    files: list[str] | None = None,
    body: str = "",
) -> bool:
    """A model reply is used only as one short plain line about this change.

    It may only reword facts we sent: no other people (any @mention but
    @{author} is refused), no file we did not pass, and no advice.
    """
    text = (line or "").strip()
    if not text or len(text) > MODEL_LINE_MAX or _MODEL_LINE_UNSAFE.search(line or ""):
        return False
    facts = f"{title or ''}\n{body or ''}"
    if _invented_files(text, list(files or []), facts):
        return False
    if _MODEL_ADVICE.search(text) and not _MODEL_ADVICE.search(title or ""):
        return False
    return cheer_is_specific(title, text, files)


def _parse_model_payload(raw: str) -> str | None:
    text = (raw or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    if not isinstance(data, dict):
        return None
    message = str(data.get("message") or "").strip()
    return message or None


# The whole model step (request and reply parsing) gets this long. The socket
# timeout in _http_json is per read, so a slow drip could last far longer.
MODEL_DEADLINE_SECONDS = 20.0
_MODEL_KEY_OK = re.compile(r"[\x21-\x7e]+")


def _model_skip_reason(exc: BaseException) -> str:
    """Why the model was skipped, without the key, headers, or reply text."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, (TimeoutError, urllib.error.URLError, json.JSONDecodeError)):
        return str(exc)
    return type(exc).__name__


def _warn_model_skipped(reason: str) -> None:
    print(f"model skipped: {reason}", file=sys.stderr)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(
            "::warning title=Merge Cheer::model unavailable "
            f"({reason}); posted the default thank-you"
        )


def ask_model(
    moment: str,
    title: str,
    body: str,
    author: str,
    authors: str,
    files: list[str] | None = None,
    facts: dict[str, object] | None = None,
) -> str | None:
    """The model line, or None. Never raises and never runs past the deadline."""
    result: dict[str, object] = {}

    def run() -> None:
        try:
            result["line"] = _ask_model(
                moment, title, body, author, authors, files, facts
            )
        except Exception as exc:  # a model must never fail the job
            result["error"] = exc

    worker = threading.Thread(target=run, name="merge-cheer-model", daemon=True)
    worker.start()
    worker.join(MODEL_DEADLINE_SECONDS)
    if worker.is_alive():
        _warn_model_skipped(f"no reply within {MODEL_DEADLINE_SECONDS:g}s")
        return None
    if "error" in result:
        _warn_model_skipped(_model_skip_reason(result["error"]))  # type: ignore[arg-type]
        return None
    line = result.get("line")
    return line if isinstance(line, str) else None


MODEL_VOICES = {
    "merge": "Mood: glad and short. Name what landed.",
    "changes": (
        "Mood: supportive. Name the work. Do not quote the review "
        "and do not mention or ping the reviewer."
    ),
    "closed": "Mood: kind. Name the attempt. No joke.",
}


def model_system(moment: str) -> str:
    """System prompt for one moment: shared rules plus that moment's mood."""
    return (
        "You write one G-rated pull-request thank-you that is about "
        "this pull request. "
        f"{MODEL_VOICES.get(moment, MODEL_VOICES['merge'])} "
        'Reply with JSON only: {"message": "<one short line>"}. '
        "The message must mention something from the title or from "
        "the file names we sent. "
        "Only reword the facts in the JSON we send. "
        "Never name a person other than @{author} or {authors}, never "
        "name a file that is not in files, and never give advice or a "
        "next step. A line that does is thrown away. "
        "Do not write a generic thanks. "
        "Use @{author} or {authors} so GitHub notifies them. "
        "When review is sent, name the work it asks for, short and kind; "
        "do not quote it. When size is sent, you may say how much landed. "
        "merged_by is already thanked in {authors}. "
        "No slurs, no adult content, no violence."
    )


def _ask_model(
    moment: str,
    title: str,
    body: str,
    author: str,
    authors: str,
    files: list[str] | None = None,
    facts: dict[str, object] | None = None,
) -> str | None:
    cfg = model_settings()
    if not cfg:
        if os.environ.get("MODEL", "").strip():
            _warn_model_skipped(
                "no API key. Set model-api-key (for OpenAI, "
                "secrets.OPENAI_API_KEY) or use model: github "
                "with models: read on GITHUB_TOKEN"
            )
        return None
    key, model, base = cfg
    parsed_base = urllib.parse.urlparse(base)
    if parsed_base.scheme not in {"http", "https"} or not parsed_base.netloc:
        _warn_model_skipped("model-base-url must be an http:// or https:// URL")
        return None
    if not _MODEL_KEY_OK.fullmatch(key):
        _warn_model_skipped("model-api-key has spaces or characters a header cannot carry")
        return None
    excerpt = (body or "")[:200]
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    names = [name for name in (files or []) if name][:20]
    system = model_system(moment)
    user = json.dumps(
        {
            "moment": moment,
            "repository": repo,
            "title": title,
            "body": excerpt,
            "author": author,
            "authors": authors,
            "files": names,
            **(facts or {}),
        }
    )
    url = f"{base.rstrip('/')}/chat/completions"
    try:
        data = _http_json(
            url,
            key,
            method="POST",
            payload={
                "model": model,
                "temperature": 0.4,
                "max_tokens": 60,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"model skipped: {exc}", file=sys.stderr)
        return None
    content = ""
    if isinstance(data, dict):
        choices = data.get("choices") or []
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            message = (choices[0].get("message") or {}) if isinstance(
                choices[0].get("message"), dict
            ) else {}
            content = str(message.get("content") or "")
    line = _parse_model_payload(content)
    review = str((facts or {}).get("review") or "")
    if not line or not model_line_ok(f"{title} {review}".strip(), line, names, excerpt):
        print("model skipped: generic or unsafe", file=sys.stderr)
        return None
    print(f"model: message={line}", file=sys.stderr)
    return line


def topic_is_default(moment: str, topic: str) -> bool:
    chosen = normalize_topic(topic)
    default = normalize_topic(DEFAULT_TOPICS.get(moment, "title"))
    if not (topic or "").strip():
        return True
    return chosen == default


def message_is_default(moment: str, message: str) -> bool:
    return (message or "").strip() == DEFAULT_MESSAGES.get(moment, "")


def gitlab_headers(token: str) -> dict[str, str]:
    job = os.environ.get("CI_JOB_TOKEN", "").strip()
    if job and token == job:
        return {
            "JOB-TOKEN": token,
            "User-Agent": "merge-cheer",
            "Content-Type": "application/json",
        }
    return {
        "PRIVATE-TOKEN": token,
        "User-Agent": "merge-cheer",
        "Content-Type": "application/json",
    }


def gitlab_api_root() -> str:
    explicit = os.environ.get("CI_API_V4_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    host = os.environ.get("CI_SERVER_URL", "https://gitlab.com").rstrip("/")
    return f"{host}/api/v4"


def post_gitlab_note(token: str, project: str, iid: str, body: str) -> None:
    if not token or not project or not iid:
        raise SystemExit("GITLAB_TOKEN, CI_PROJECT_ID, and merge request iid are required")
    encoded = urllib.parse.quote(str(project), safe="")
    _http_json(
        f"{gitlab_api_root()}/projects/{encoded}/merge_requests/{iid}/notes",
        token,
        method="POST",
        payload={"body": body},
        headers=gitlab_headers(token),
    )


def list_gitlab_notes(token: str, project: str, iid: str) -> list:
    if not token or not project or not iid:
        return []
    encoded = urllib.parse.quote(str(project), safe="")
    try:
        data = _http_json(
            f"{gitlab_api_root()}/projects/{encoded}/merge_requests/{iid}/notes?per_page=100",
            token,
            headers=gitlab_headers(token),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"notes lookup skipped: {exc}", file=sys.stderr)
        return []
    if not isinstance(data, list):
        return []
    notes = []
    for item in data:
        if isinstance(item, dict):
            notes.append({"body": str(item.get("body") or "")})
    return notes


def _requested_changes(entries: object) -> bool:
    if not isinstance(entries, list):
        return False
    for item in entries:
        if not isinstance(item, dict):
            continue
        state = str(
            item.get("state") or item.get("review_state") or ""
        ).lower().replace(" ", "_")
        if state not in {"changes_requested", "requested_changes"}:
            continue
        user = item.get("user") if isinstance(item.get("user"), dict) else item
        login = ""
        kind = ""
        if isinstance(user, dict):
            login = str(
                user.get("username")
                or user.get("login")
                or user.get("nickname")
                or ""
            )
            kind = str(user.get("type") or "")
        if login and is_bot_author(login, kind):
            continue
        return True
    return False


def _gitlab_reviewers(token: str, encoded: str, iid: str) -> list:
    if not token or not encoded or not iid:
        return []
    try:
        data = _http_json(
            f"{gitlab_api_root()}/projects/{encoded}/merge_requests/{iid}/reviewers",
            token,
            headers=gitlab_headers(token),
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"reviewers lookup skipped: {exc}", file=sys.stderr)
        return []
    return data if isinstance(data, list) else []


def lookup_gitlab_mr(token: str) -> dict[str, str]:
    project = os.environ.get("CI_PROJECT_ID", "").strip()
    iid = os.environ.get("CI_MERGE_REQUEST_IID", "").strip()
    sha = os.environ.get("CI_COMMIT_SHA", "").strip()
    if not token or not project:
        return {}
    encoded = urllib.parse.quote(project, safe="")
    data: object
    if iid:
        data = _http_json(
            f"{gitlab_api_root()}/projects/{encoded}/merge_requests/{iid}",
            token,
            headers=gitlab_headers(token),
        )
    elif sha:
        data = _http_json(
            f"{gitlab_api_root()}/projects/{encoded}/repository/commits/{sha}/merge_requests",
            token,
            headers=gitlab_headers(token),
        )
        if isinstance(data, list):
            data = data[0] if data else {}
    else:
        return {}
    if not isinstance(data, dict) or not data:
        return {}
    state = str(data.get("state") or "").lower()
    review = ""
    if state == "opened" or (iid and not state):
        people = data.get("reviewers")
        number = str(data.get("iid") or iid)
        if not _requested_changes(people):
            people = _gitlab_reviewers(token, encoded, number)
        if _requested_changes(people):
            review = "changes_requested"
        elif state == "opened":
            return {}
    elif iid and state and state not in {"merged", "closed"}:
        return {}
    user = data.get("author") or {}
    merged = ""
    if state == "merged":
        merged = "true"
    elif state == "closed":
        merged = "false"
    return {
        "number": str(data.get("iid") or iid),
        "title": str(data.get("title") or ""),
        "author": str(user.get("username") or ""),
        "body": str(data.get("description") or ""),
        "association": "FIRST_TIME_CONTRIBUTOR"
        if data.get("first_contribution")
        else "",
        "merged": merged,
        "review": review,
    }


def post_bitbucket_comment(token: str, workspace: str, slug: str, number: str, body: str) -> None:
    if not token or not workspace or not slug or not number:
        raise SystemExit(
            "BITBUCKET_ACCESS_TOKEN, BITBUCKET_WORKSPACE, BITBUCKET_REPO_SLUG, and PR id are required"
        )
    _http_json(
        f"https://api.bitbucket.org/2.0/repositories/{workspace}/{slug}/pullrequests/{number}/comments",
        token,
        method="POST",
        payload={"content": {"raw": body}},
    )


def list_bitbucket_comments(token: str, workspace: str, slug: str, number: str) -> list:
    if not token or not workspace or not slug or not number:
        return []
    try:
        data = _http_json(
            f"https://api.bitbucket.org/2.0/repositories/{workspace}/{slug}/pullrequests/{number}/comments?pagelen=100",
            token,
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"comments lookup skipped: {exc}", file=sys.stderr)
        return []
    values = data.get("values") if isinstance(data, dict) else data
    if not isinstance(values, list):
        return []
    comments = []
    for item in values:
        if not isinstance(item, dict):
            continue
        content = item.get("content") or {}
        raw = content.get("raw") if isinstance(content, dict) else ""
        comments.append({"body": str(raw or "")})
    return comments


def lookup_bitbucket_pr(token: str) -> dict[str, str]:
    workspace = os.environ.get("BITBUCKET_WORKSPACE", "").strip()
    slug = os.environ.get("BITBUCKET_REPO_SLUG", "").strip()
    number = os.environ.get("BITBUCKET_PR_ID", "").strip()
    commit = os.environ.get("BITBUCKET_COMMIT", "").strip()
    if not token or not workspace or not slug:
        return {}
    data: object
    if number:
        data = _http_json(
            f"https://api.bitbucket.org/2.0/repositories/{workspace}/{slug}/pullrequests/{number}",
            token,
        )
    elif commit:
        data = _http_json(
            f"https://api.bitbucket.org/2.0/repositories/{workspace}/{slug}/commit/{commit}/pullrequests",
            token,
        )
        values = data.get("values") if isinstance(data, dict) else None
        data = values[0] if values else {}
    else:
        return {}
    if not isinstance(data, dict) or not data:
        return {}
    state = str(data.get("state") or "").upper()
    review = ""
    if state == "OPEN":
        if _requested_changes(data.get("participants")):
            review = "changes_requested"
        else:
            return {}
    elif state and state not in {"MERGED", "DECLINED", "SUPERSEDED"}:
        return {}
    author = ((data.get("author") or {}).get("nickname") or "")
    merged = ""
    if state == "MERGED":
        merged = "true"
    elif state in {"DECLINED", "SUPERSEDED"}:
        merged = "false"
    return {
        "number": str(data.get("id") or number),
        "title": str(data.get("title") or ""),
        "author": str(author),
        "body": str(data.get("description") or ""),
        "association": "",
        "merged": merged,
        "review": review,
    }


def post_comment(token: str, repo: str, number: str, body: str) -> None:
    post_github_comment(token, repo, number, body)


def write_output(path: str, values: dict[str, str]) -> None:
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in values.items():
            handle.write(f"{key}={value}\n")


def main() -> int:
    host = detect_host()
    title = os.environ.get("PR_TITLE", "")
    pr_body = os.environ.get("PR_BODY", "")
    labels = os.environ.get("PR_LABELS", "")
    topic = os.environ.get("TOPIC", "title")
    association = os.environ.get("PR_AUTHOR_ASSOCIATION", "")
    author = os.environ.get("PR_AUTHOR", "").strip()
    number = os.environ.get("PR_NUMBER", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    found: dict[str, str] = {}
    if host == "gitlab" and not number:
        found = lookup_gitlab_mr(
            (
                os.environ.get("GITLAB_TOKEN")
                or os.environ.get("CI_JOB_TOKEN")
                or ""
            ).strip()
        )
        title = title or found.get("title", "")
        author = author or found.get("author", "")
        number = found.get("number", "")
        association = association or found.get("association", "")
        pr_body = pr_body or found.get("body", "")
    if host == "bitbucket" and not number:
        found = lookup_bitbucket_pr(
            os.environ.get("BITBUCKET_ACCESS_TOKEN", "").strip()
        )
        title = title or found.get("title", "")
        author = author or found.get("author", "")
        number = found.get("number", "")
        pr_body = pr_body or found.get("body", "")
    merged = os.environ.get("PR_MERGED", "") or found.get("merged", "")
    review = os.environ.get("REVIEW_STATE", "") or found.get("review", "")
    moment = detect_moment(
        os.environ.get("EVENT_NAME", ""),
        merged,
        review,
    )
    if moment is None:
        print("skip: not a cheer moment")
        return 0
    if is_bot_author(author, os.environ.get("PR_AUTHOR_TYPE", "")):
        print("skip bot author")
        return 0
    if moment == "changes" and is_bot_author(
        os.environ.get("REVIEW_AUTHOR", ""),
        os.environ.get("REVIEW_AUTHOR_TYPE", ""),
    ):
        print("skip bot reviewer")
        return 0
    if host in {"gitlab", "bitbucket"} and not number:
        print("skip: no merged merge request")
        return 0
    if should_skip(title, labels):
        print("skip cheer requested")
        return 0
    existing = []
    if host == "github":
        existing = list_github_comments(token, repo, number)
    elif host == "gitlab":
        existing = list_gitlab_notes(
            (
                os.environ.get("GITLAB_TOKEN")
                or os.environ.get("CI_JOB_TOKEN")
                or ""
            ).strip(),
            os.environ.get("CI_PROJECT_ID", "").strip(),
            number,
        )
    elif host == "bitbucket":
        existing = list_bitbucket_comments(
            os.environ.get("BITBUCKET_ACCESS_TOKEN", "").strip(),
            os.environ.get("BITBUCKET_WORKSPACE", "").strip(),
            os.environ.get("BITBUCKET_REPO_SLUG", "").strip(),
            number,
        )
    if existing and already_cheered(existing, moment):
        print("skip: already cheered")
        return 0
    topic = moment_topic(
        moment,
        topic,
        os.environ.get("CLOSED_TOPIC", ""),
        os.environ.get("CHANGES_TOPIC", ""),
    )
    message = moment_message(
        moment,
        os.environ.get("MESSAGE", ""),
        os.environ.get("CLOSED_MESSAGE", ""),
        os.environ.get("CHANGES_MESSAGE", ""),
    )
    commit_text = ""
    reviewers: list[str] = []
    files: list[str] = []
    if host == "github":
        commit_text = "\n".join(list_pr_commit_messages(token, repo, number))
        if moment == "merge":
            reviewers = list_pr_reviewers(token, repo, number)
        if message_is_default(moment, message):
            files = list_pr_files(token, repo, number)
    facts = event_facts(
        moment,
        os.environ.get("REVIEW_BODY", ""),
        os.environ.get("PR_ADDITIONS", ""),
        os.environ.get("PR_DELETIONS", ""),
        os.environ.get("PR_CHANGED_FILES", ""),
        os.environ.get("PR_MERGED_BY", ""),
        author,
    )
    logins = people_to_credit(
        moment,
        author,
        pr_body,
        commit_text,
        reviewers,
        str(facts.get("merged_by") or ""),
    )
    authors = format_authors(logins)
    group = ""
    # Opt-in, merges only, and never over a pinned topic.
    if (
        moment == "merge"
        and seasonal_enabled(os.environ.get("SEASONAL", ""))
        and normalize_topic(topic) in ("auto", "title")
    ):
        day = parse_day(os.environ.get("PR_MERGED_AT", "")) or datetime.datetime.now(
            datetime.timezone.utc
        ).date()
        group = seasonal_group(
            day, labels, parse_day(os.environ.get("REPO_CREATED_AT", ""))
        )
        if group:
            print(f"seasonal: {group} for {day.isoformat()}")
    if not group:
        group = resolve_group(title, topic, association, number, pr_body)
    if message_is_default(moment, message):
        hinted = ask_model(moment, title, pr_body, author, authors, files, facts)
        if hinted:
            message = hinted
        else:
            message = localize_message(
                moment, message, os.environ.get("LOCALE", "")
            )
            message = with_title_hint(
                message,
                title,
                os.environ.get("LOCALE", ""),
                moment,
                files,
                facts,
            )
    root = action_root()
    group, name = choose_gif(root, group, number)
    gif = ""
    if moment == "merge":
        custom = parse_custom_gifs(os.environ.get("CUSTOM_GIFS", ""))
        if not custom and host == "github":
            custom = list_repo_gif_urls(
                token,
                repo,
                os.environ.get("GIFS_PATH", ""),
                os.environ.get("DEFAULT_BRANCH", ""),
            )
        if custom:
            gif = pick_custom_gif(custom, number)
            if gif:
                print(f"custom gif: {gif}", file=sys.stderr)
    if not gif:
        gif = giphy_url(
            os.environ.get("GIPHY_API_KEY", "").strip(),
            GIPHY_TAG[group],
            os.environ.get("GIPHY_RATING", "g").strip() or "g",
        )
        if not gif:
            gif = bundled_url(
                os.environ.get("ACTION_REPO", "").strip(),
                os.environ.get("ACTION_REF", "main"),
                group,
                name,
            )
    label = LABEL[group]
    body = comment_body(
        message,
        author,
        label,
        gif,
        authors,
        association,
        os.environ.get("LOCALE", ""),
        moment,
        os.environ.get("NOTE", ""),
    )
    write_output(
        os.environ.get("GITHUB_OUTPUT", ""),
        {
            "url": gif,
            "tag": label,
            "group": group,
            "body": body.replace("\n", "%0A"),
        },
    )
    if os.environ.get("DRY_RUN") == "1":
        print(body)
        return 0
    if host == "gitlab":
        post_gitlab_note(
            (
                os.environ.get("GITLAB_TOKEN")
                or os.environ.get("CI_JOB_TOKEN")
                or ""
            ).strip(),
            os.environ.get("CI_PROJECT_ID", "").strip(),
            number,
            body,
        )
        return 0
    if host == "bitbucket":
        post_bitbucket_comment(
            os.environ.get("BITBUCKET_ACCESS_TOKEN", "").strip(),
            os.environ.get("BITBUCKET_WORKSPACE", "").strip(),
            os.environ.get("BITBUCKET_REPO_SLUG", "").strip(),
            number,
            body,
        )
        return 0
    post_github_comment(
        os.environ.get("GITHUB_TOKEN", "").strip(),
        os.environ.get("GITHUB_REPOSITORY", "").strip(),
        number,
        body,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
