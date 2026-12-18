#!/usr/bin/env python3
"""Build the dark-theme SVG cards used by the miravyndev profile README.

Everything here is drawn from scratch with the Python standard library. The
GitHub REST API supplies the profile, project and language numbers, and the
GraphQL API supplies the contribution calendar that feeds the activity chart
and the streak card. The SVGs are written to assets/ (or OUT_DIR).
"""

from __future__ import annotations

import html
import json
import os
import sys
import textwrap
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"

LOGIN = os.environ.get("PROFILE_USER", "miravyndev")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = os.environ.get("OUT_DIR", "assets")

BG = "#0D1117"
PANEL = "#161B22"
BORDER = "#21262D"
LINE = "#1C2128"
TEXT = "#E6EDF3"
BODY = "#C9D1D9"
MUTED = "#8B949E"
DIM = "#6E7681"
CYAN = "#22D3EE"
VIOLET = "#7C3AED"
VIOLET_SOFT = "#A78BFA"
CYAN_SOFT = "#67E8F9"

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

LANG_COLORS = {
    "Python": "#3572A5",
    "Rust": "#DEA584",
    "Dart": "#00B4AB",
    "C++": "#F34B7D",
    "C#": "#178600",
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "Shell": "#89E051",
    "Kotlin": "#A97BFF",
    "CMake": "#DA3434",
    "PowerShell": "#012456",
    "Batchfile": "#C1F12E",
    "Go": "#00ADD8",
    "Ruby": "#701516",
    "Swift": "#F05138",
    "Java": "#B07219",
    "C": "#8B8B8B",
    "Lua": "#000080",
    "Nix": "#7E7EFF",
    "Makefile": "#427819",
    "Dockerfile": "#384D54",
    "Inno Setup": "#26466D",
    "Objective-C": "#438EFF",
}

FALLBACK_COLORS = [
    "#7C3AED",
    "#22D3EE",
    "#A78BFA",
    "#67E8F9",
    "#38BDF8",
    "#C084FC",
    "#2DD4BF",
]


PROJECTS = [
    {
        "file": "repo-lobby-ledger.svg",
        "repo": "lobby-ledger",
        "kicker": "BOOKKEEPING APP",
        "blurb": (
            "An offline bookkeeping app under The Lobby brand, Persian first: "
            "Jalali calendar, toman and rial, with English, Turkish, Gregorian "
            "dates and the lira beside them. No account, no server, no "
            "telemetry."
        ),
        "tags": ["Flutter", "Offline", "Jalali calendar", "Toman", "Persian first"],
    },
    {
        "file": "repo-lobby-configs.svg",
        "repo": "lobby-configs",
        "kicker": "PROXY SUBSCRIPTION",
        "blurb": (
            "The Lobby's public subscription: free proxy configs gathered from "
            "Telegram channels, tested one by one for real traffic, tagged "
            "with country and exit IP, and refreshed every 30 minutes."
        ),
        "tags": ["Tested configs", "Country + exit IP", "Every 30 minutes"],
    },
    {
        "file": "repo-lobby-warp.svg",
        "repo": "lobby-warp",
        "kicker": "WARP GENERATOR",
        "blurb": (
            "The Lobby's own WARP shop: every hour it scans Cloudflare edge "
            "IPs, tunnel-tests each one for real, and publishes branded "
            "sing-box and mihomo subscriptions with country flags, plus "
            "Iran-direct streaming and a YouTube no-ads set."
        ),
        "tags": [
            "Hourly scan",
            "Cloudflare WARP",
            "Country flags",
            "Iran direct",
            "YouTube no-ads",
        ],
    },
]


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def lang_color(name: str) -> str:
    if name in LANG_COLORS:
        return LANG_COLORS[name]
    idx = sum(ord(ch) for ch in name) % len(FALLBACK_COLORS)
    return FALLBACK_COLORS[idx]


def api(path: str, *, data: bytes | None = None, method: str = "GET"):
    url = path if path.startswith("http") else API + path
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", f"{LOGIN}-profile-cards")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = resp.read().decode("utf-8")
    return json.loads(payload) if payload else {}


def parse_iso(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(
            timezone.utc
        )
    except ValueError:
        return None


CONTRIBUTIONS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_contributions(start: datetime, end: datetime):
    payload = json.dumps(
        {
            "query": CONTRIBUTIONS_QUERY,
            "variables": {
                "login": LOGIN,
                "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        }
    ).encode("utf-8")
    resp = api(GRAPHQL, data=payload, method="POST")
    if resp.get("errors"):
        message = "; ".join(err.get("message", "unknown") for err in resp["errors"])
        raise RuntimeError("GraphQL error: " + message)
    user = (resp.get("data") or {}).get("user") or {}
    coll = user.get("contributionsCollection") or {}
    calendar = coll.get("contributionCalendar") or {}

    today = end.date()
    weeks = []
    for week in calendar.get("weeks") or []:
        days = []
        for day in week.get("contributionDays") or []:
            try:
                d = date.fromisoformat(str(day.get("date")))
            except ValueError:
                continue
            if d > today:
                continue
            days.append((d, int(day.get("contributionCount") or 0)))
        if days:
            weeks.append(days)
    days = sorted((d, c) for week in weeks for d, c in week)
    return {
        "weeks": weeks,
        "days": days,
        "total": int(
            calendar.get("totalContributions") or sum(c for _, c in days)
        ),
        "commits": int(coll.get("totalCommitContributions") or 0),
        "start": start.date(),
        "end": end.date(),
    }


def fetch_all():
    user = api(f"/users/{LOGIN}")
    repos = []
    for page in range(1, 6):
        batch = api(f"/users/{LOGIN}/repos?per_page=100&type=owner&page={page}")
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break

    languages = {}
    for repo in repos:
        name = repo.get("name")
        if not name:
            continue
        try:
            langs = api(
                f"/repos/{LOGIN}/{urllib.parse.quote(str(name))}/languages"
            )
        except (urllib.error.URLError, urllib.error.HTTPError) as exc:
            print(f"languages skipped for {name}: {exc}", file=sys.stderr)
            continue
        if isinstance(langs, dict):
            for lang, size in langs.items():
                try:
                    languages[lang] = languages.get(lang, 0) + int(size)
                except (TypeError, ValueError):
                    continue

    now = datetime.now(timezone.utc)
    created = parse_iso(user.get("created_at")) or (now - timedelta(days=364))
    start = max(created, now - timedelta(days=364))
    contributions = fetch_contributions(start, now)

    projects = []
    for project in PROJECTS:
        meta = {}
        try:
            meta = api(f"/repos/{LOGIN}/{project['repo']}")
        except (urllib.error.URLError, urllib.error.HTTPError) as exc:
            print(f"project lookup skipped for {project['repo']}: {exc}", file=sys.stderr)
        projects.append(
            {
                **project,
                "stars": int(meta.get("stargazers_count") or 0),
                "forks": int(meta.get("forks_count") or 0),
            }
        )

    return {
        "login": LOGIN,
        "name": user.get("name") or LOGIN,
        "repos": int(user.get("public_repos") or 0),
        "followers": int(user.get("followers") or 0),
        "following": int(user.get("following") or 0),
        "stars": sum(int(r.get("stargazers_count") or 0) for r in repos),
        "languages": languages,
        "commits": contributions["commits"],
        "contrib": contributions,
        "projects": projects,
    }


# ---------------------------------------------------------------- helpers


def fmt_day(d: date, today: date | None = None) -> str:
    label = f"{d.strftime('%b')} {d.day}"
    if today is not None and d.year != today.year:
        label += f", {d.year}"
    return label


def fmt_range(first: date | None, last: date | None, today: date | None = None) -> str:
    if not first or not last:
        return ""
    if first == last:
        return fmt_day(first, today)
    return f"{fmt_day(first, today)} \u2013 {fmt_day(last, today)}"


def streak_stats(days, today: date):
    counts = {d: c for d, c in days}

    longest = 0
    longest_range = (None, None)
    run = 0
    run_start = None
    previous = None
    for d, c in sorted(days):
        if c > 0 and previous is not None and (d - previous).days == 1:
            run += 1
        elif c > 0:
            run = 1
            run_start = d
        else:
            run = 0
            run_start = None
        if c > 0:
            previous = d
            if run > longest:
                longest = run
                longest_range = (run_start, d)
        else:
            previous = None

    end = today if counts.get(today, 0) > 0 else today - timedelta(days=1)
    current = 0
    current_range = (None, None)
    if counts.get(end, 0) > 0:
        d = end
        start = end
        while counts.get(d, 0) > 0:
            current += 1
            start = d
            d -= timedelta(days=1)
        current_range = (start, end)

    return {
        "current": current,
        "current_range": current_range,
        "longest": longest,
        "longest_range": longest_range,
    }


def svg_doc(width: int, height: int, label: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(label)}" '
        f'font-family="{FONT}">\n'
        "  <defs>\n"
        '    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">\n'
        f'      <stop offset="0" stop-color="{VIOLET}"/>\n'
        f'      <stop offset="1" stop-color="{CYAN}"/>\n'
        "    </linearGradient>\n"
        '    <linearGradient id="bars" x1="0" y1="0" x2="0" y2="1">\n'
        f'      <stop offset="0" stop-color="{CYAN}"/>\n'
        f'      <stop offset="1" stop-color="{VIOLET}"/>\n'
        "    </linearGradient>\n"
        "  </defs>\n"
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" '
        f'fill="{BG}" stroke="{BORDER}"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def card_header(title: str, width: int, note: str | None = None) -> str:
    parts = [
        f'  <rect x="28" y="21" width="4" height="20" rx="2" fill="url(#accent)"/>',
        f'  <text x="42" y="38" font-size="16" font-weight="700" fill="{TEXT}" '
        f'letter-spacing="0.2">{esc(title)}</text>',
        f'  <line x1="28" y1="56" x2="{width - 28}" y2="56" stroke="{LINE}" '
        'stroke-width="1"/>',
    ]
    if note:
        parts.append(
            f'  <text x="{width - 28}" y="38" text-anchor="end" font-size="13" '
            f'fill="{MUTED}">{esc(note)}</text>'
        )
    return "\n".join(parts)


# ---------------------------------------------------------------- cards


def stats_svg(data) -> str:
    width, height = 880, 180
    columns = [
        (f"{data['repos']:,}", "Public repos", CYAN),
        (f"{data['stars']:,}", "Stars earned", VIOLET_SOFT),
        (f"{data['followers']:,}", "Followers", CYAN_SOFT),
        (f"{data['commits']:,}", "Commits, past year", VIOLET_SOFT),
    ]
    parts = [card_header("GitHub stats", width)]
    col_w = 824 / 4
    for index, (value, label, color) in enumerate(columns):
        cx = 28 + col_w * (index + 0.5)
        if index:
            x = 28 + col_w * index
            parts.append(
                f'  <line x1="{x:.0f}" y1="76" x2="{x:.0f}" y2="150" '
                f'stroke="{LINE}" stroke-width="1"/>'
            )
        parts.append(
            f'  <text x="{cx:.0f}" y="112" text-anchor="middle" font-size="34" '
            f'font-weight="800" fill="{color}">{esc(value)}</text>'
        )
        parts.append(
            f'  <text x="{cx:.0f}" y="138" text-anchor="middle" font-size="13" '
            f'font-weight="500" fill="{MUTED}">{esc(label)}</text>'
        )
    return svg_doc(width, height, f"GitHub stats for {LOGIN}", "\n".join(parts))

