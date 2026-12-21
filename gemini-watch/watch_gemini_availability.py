#!/usr/bin/env python3
"""Watch Google's official Gemini for Home availability page for Israel / Hebrew.

Checks the official Google Home help page "Learn about Gemini for Home voice
assistant" (answer 16618650), where Google publishes the list of countries and
languages that have early access to Gemini for Home. When Israel or Hebrew
appears in those lists (and it didn't before), sends an ntfy notification to
the user's configured topic (config in ~/.config/takeout-pipeline/ntfy.env,
never printed).

State is kept in state.json next to this script. Designed for cron.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / "state.json"
LOG = HERE / "watch.log"

PAGE_URL = "https://support.google.com/googlehome/answer/16618650?hl=en"
NTFY_ENV_CANDIDATES = (
    Path.home() / ".config" / "takeout-pipeline" / "ntfy.env",
    Path.home() / "takeout-pipeline" / "work" / "ntfy.env",
)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"


def log(msg: str) -> None:
    ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    if sys.stdout.isatty():
        print(line)


def load_ntfy_config() -> dict:
    cfg: dict = {}
    for path in NTFY_ENV_CANDIDATES:
        if not path.exists():
            continue
        try:
            for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                raw = raw.strip()
                if not raw or raw.startswith("#") or "=" not in raw:
                    continue
                k, v = raw.split("=", 1)
                k = k.replace("export ", "").strip()
                v = v.strip().strip('"').strip("'")
                if k in ("NTFY_URL", "NTFY_TOPIC", "NTFY_SERVER", "NTFY_TOKEN"):
                    cfg[k] = v
        except OSError:
            continue
    return cfg


def send_ntfy(title: str, text: str, cfg: dict | None = None) -> tuple[bool, str]:
    cfg = cfg if cfg is not None else load_ntfy_config()
    url = cfg.get("NTFY_URL", "").strip()
    if not url and cfg.get("NTFY_TOPIC"):
        server = cfg.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
        url = f"{server}/{urllib.parse.quote(cfg['NTFY_TOPIC'].strip())}"
    if not url:
        return False, "ntfy not configured (missing NTFY_TOPIC/NTFY_URL)"
    data = text.encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "text/plain; charset=utf-8")
    # Title header must be ASCII-safe; use UTF-8 bytes as RFC 2047-free fallback.
    try:
        req.add_header("Title", title.encode("utf-8").decode("latin-1", "ignore"))
    except Exception:
        pass
    req.add_header("Tags", "rotating_light")
    token = cfg.get("NTFY_TOKEN", "").strip()
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return True, f"ntfy HTTP {r.status}"
    except Exception as e:  # never echo the URL (it contains the topic/token)
        return False, f"ntfy failed: {type(e).__name__}"


def fetch_page() -> str:
    req = urllib.request.Request(PAGE_URL, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode("utf-8", "ignore")
    # Keep the readable text only (strip scripts/styles/tags), unescape entities.
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"(?s)<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text


def extract_availability_section(text: str) -> str:
    """Return the 'Countries & languages with early access' section text."""
    m = re.search(r"Countries\s*&\s*languages with early access", text, re.I)
    if not m:
        return ""
    start = m.end()
    # The section ends at the next heading "Set up Gemini for Home voice assistant"
    end_m = re.search(r"Set up Gemini for Home voice assistant", text[start:])
    end = start + end_m.start() if end_m else start + 4000
    return text[start:min(end, start + 4000)]


def parse_lists(section: str) -> tuple[list[str], list[str], list[str]]:
    """Extract country names and language names from the section's two-list table."""
    countries: list[str] = []
    languages: list[str] = []
    # The page table renders as: <Countries cell> <Language cell>.
    # In text form, the country list cell is a run of names ending in 'United Kingdom United States',
    # then the language list. Split at 'Chinese Traditional' if present, otherwise at first
    # language-only token heuristics.
    # Normalize: find the first language marker.
    markers = ["Chinese Traditional", "Chinese (Traditional)", "Traditional Chinese"]
    split_at = -1
    for mk in markers:
        i = section.find(mk)
        if i != -1:
            split_at = i
            break
    if split_at == -1:
        return countries, languages, []
    # countries are before split_at, but the cell may begin with header words.
    pre = section[:split_at]
    post = section[split_at:]
    # stop post at the end of the language list (before "If you meet the requirements"/"Set up")
    stop = re.search(r"(If you meet the requirements|$)", post)
    post = post[: stop.end()] if stop else post
    names = [n.strip() for n in re.split(r"\s{2,}|\n", pre) if n.strip()]
    langs = [n.strip() for n in re.split(r"\s{2,}|\n", post) if n.strip()]
    # Flatten into token lists too (single-space separated country names make splitting ambiguous);
    # we only need to detect 'Israel' and 'Hebrew' as whole words.
    return names, langs, []


def check_hebrew_israel(section: str) -> dict:
    has_israel = bool(re.search(r"\bIsrael\b", section))
    has_hebrew = bool(re.search(r"\bHebrew\b", section))
    return {"israel_in_availability": has_israel, "hebrew_in_availability": has_hebrew}


def load_state() -> dict:
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def main() -> int:
    ap = argparse.ArgumentParser(description="Watch Gemini for Home availability for Israel/Hebrew")
    ap.add_argument("--test-ntfy", action="store_true", help="Send a test ntfy message and exit")
    ap.add_argument("--force-check", action="store_true", help="Run a check and print the result without notifying")
    args = ap.parse_args()

    if args.test_ntfy:
        ok, msg = send_ntfy(
            "Gemini for Home monitor",
            "✅ ניטור זמינות Gemini for Home הותקן ופועל (בדיקת ntfy). נבדוק פעם ביום אם ישראל/עברית נוספו לרשימה הרשמית.",
        )
        print(f"[ntfy-test] {msg}")
        return 0 if ok else 1

    try:
        text = fetch_page()
    except Exception as e:
        log(f"fetch failed: {type(e).__name__}: {e}")
        return 1

    section = extract_availability_section(text)
    if not section:
        log("availability section not found (page layout changed?)")
        return 2

    found = check_hebrew_israel(section)
    state = load_state()
    prev_israel = bool(state.get("israel_in_availability", False))
    prev_hebrew = bool(state.get("hebrew_in_availability", False))

    if args.force_check:
        print(json.dumps(found, ensure_ascii=False))
        print(section[:1500])

    new_israel = found["israel_in_availability"] and not prev_israel
    new_hebrew = found["hebrew_in_availability"] and not prev_hebrew

    state.update(found)
    state["last_check"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    if new_israel or new_hebrew:
        what = []
        if new_israel:
            what.append("ישראל (מדינות)")
        if new_hebrew:
            what.append("עברית (שפות)")
        title = "Gemini for Home: עודכן!"
        body = (
            "🎉 Gemini for Home: נוסף/ו לרשימת הזמינות הרשמית: " + ", ".join(what) + "\n"
            "פתח את Google Home app → פרופיל → Home settings → 'Set up Gemini for Home' (או https://home.google.com/gemini) כדי לשדרג את השעון.\n"
            f"מקור: {PAGE_URL}"
        )
        ok, msg = send_ntfy(title, body)
        log(f"NEW availability: {what} -> {msg}")

    log(
        "ok israel=%s hebrew=%s"
        % (found["israel_in_availability"], found["hebrew_in_availability"])
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
