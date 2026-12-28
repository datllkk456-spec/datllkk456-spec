from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path


USERNAME = os.environ.get("GITHUB_USERNAME", "datllkk456-spec")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API_ROOT = "https://api.github.com"
ASSETS = Path(__file__).resolve().parents[1] / "assets"

COLORS = {
    "background": "#0D1117",
    "panel": "#161B22",
    "border": "#30363D",
    "blue": "#58A6FF",
    "purple": "#A855F7",
    "text": "#E6EDF3",
    "muted": "#8B949E",
    "green": "#3FB950",
}


def request(url: str) -> bytes:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "dat-cter-profile-assets",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        body = error.read(300).decode("utf-8", "replace")
        raise RuntimeError(f"GitHub returned HTTP {error.code} for {url}: {body}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not fetch {url}: {error.reason}") from error


def fetch_json(url: str) -> object:
    return json.loads(request(url))


def get_profile(username: str) -> dict:
    result = fetch_json(f"{API_ROOT}/users/{urllib.parse.quote(username)}")
    if not isinstance(result, dict):
        raise RuntimeError("GitHub returned an unexpected user profile response.")
    return result


def get_owned_repositories(username: str) -> list[dict]:
    repositories = []
    page = 1
    encoded_username = urllib.parse.quote(username)

    while True:
        url = (
            f"{API_ROOT}/users/{encoded_username}/repos"
            f"?type=owner&per_page=100&page={page}&sort=updated"
        )
        result = fetch_json(url)
        if not isinstance(result, list):
            raise RuntimeError("GitHub returned an unexpected repositories response.")
        repositories.extend(repo for repo in result if isinstance(repo, dict))
        if len(result) < 100:
            break
        page += 1

    return [repo for repo in repositories if not repo.get("fork", False)]


def escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def card_start(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        f"<title>{escape(title)}</title>",
        "<defs><linearGradient id=\"edge\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"0\">"
        f'<stop offset="0" stop-color="{COLORS["blue"]}"/>'
        f'<stop offset="1" stop-color="{COLORS["purple"]}"/>'
        "</linearGradient></defs>",
        f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="16" '
        f'fill="{COLORS["background"]}" stroke="{COLORS["border"]}" stroke-width="2"/>',
        f'<rect x="1" y="1" width="{width - 2}" height="4" rx="2" fill="url(#edge)"/>',
        f'<text x="28" y="39" fill="{COLORS["text"]}" font-family="Consolas, monospace" '
        'font-size="16" font-weight="700" letter-spacing="1">'
        f"{escape(title.upper())}</text>",
    ]


def write_stats(profile: dict, repositories: list[dict]) -> None:
    metrics = [
        ("ORIGINAL REPOS", len(repositories), COLORS["blue"]),
        ("STARS EARNED", sum(repo.get("stargazers_count", 0) for repo in repositories), COLORS["purple"]),
        ("FORKS", sum(repo.get("forks_count", 0) for repo in repositories), COLORS["green"]),
        ("FOLLOWERS", profile.get("followers", 0), COLORS["blue"]),
    ]
    positions = [(30, 101), (365, 101), (30, 184), (365, 184)]
    lines = card_start(700, 230, "GitHub stats")
    lines.append(
        f'<text x="28" y="64" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="12">PUBLIC DATA · ORIGINAL REPOSITORIES</text>'
    )

    for (label, value, color), (x, y) in zip(metrics, positions):
        lines.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-family="Consolas, monospace" '
            f'font-size="29" font-weight="700">{int(value):,}</text>'
        )
        lines.append(
            f'<text x="{x}" y="{y + 22}" fill="{COLORS["muted"]}" '
            f'font-family="Consolas, monospace" font-size="11" letter-spacing="1">'
            f"{label}</text>"
        )

    lines.append("</svg>")
    (ASSETS / "github-stats.svg").write_text("\n".join(lines), encoding="utf-8")


LANGUAGE_COLORS = {
    "C": "#A8B9CC",
    "C++": "#F34B7D",
    "CSS": "#563D7C",
    "HTML": "#E34C26",
    "Java": "#B07219",
    "JavaScript": "#F1E05A",
    "Python": "#3572A5",
    "TypeScript": "#3178C6",
}


def write_languages(repositories: list[dict]) -> None:
    languages = Counter(
        repo["language"]
        for repo in repositories
        if isinstance(repo.get("language"), str) and repo["language"]
    )
    ranked = languages.most_common(5)
    lines = card_start(700, 250, "Top languages")
    lines.append(
        f'<text x="28" y="64" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="12">PRIMARY LANGUAGE PER ORIGINAL REPOSITORY</text>'
    )

    if ranked:
        maximum = max(count for _, count in ranked)
        for index, (language, count) in enumerate(ranked):
            y = 101 + index * 29
            color = LANGUAGE_COLORS.get(language, COLORS["purple"])
            bar_width = round(355 * count / maximum)
            lines.extend(
                [
                    f'<circle cx="34" cy="{y - 4}" r="5" fill="{color}"/>',
                    f'<text x="49" y="{y}" fill="{COLORS["text"]}" '
                    f'font-family="Consolas, monospace" font-size="13">{escape(language)}</text>',
                    f'<rect x="250" y="{y - 12}" width="355" height="8" rx="4" '
                    f'fill="{COLORS["panel"]}"/>',
                    f'<rect x="250" y="{y - 12}" width="{bar_width}" height="8" rx="4" '
                    f'fill="{color}"/>',
                    f'<text x="650" y="{y}" text-anchor="end" fill="{COLORS["muted"]}" '
                    f'font-family="Consolas, monospace" font-size="12">'
                    f'{count} {"repo" if count == 1 else "repos"}</text>',
                ]
            )
    else:
        lines.append(
            f'<text x="28" y="120" fill="{COLORS["muted"]}" '
            'font-family="Consolas, monospace" font-size="13">'
            "No public language data yet</text>"
        )

    lines.append("</svg>")
    (ASSETS / "top-languages.svg").write_text("\n".join(lines), encoding="utf-8")


def parse_contributions(page: str) -> list[dict]:
    tooltips = {}
    tooltip_pattern = re.compile(
        r'<tool-tip\b([^>]*)>(.*?)</tool-tip>', re.IGNORECASE | re.DOTALL
    )
    for attrs, body in tooltip_pattern.findall(page):
        for_match = re.search(r'\bfor="([^"]+)"', attrs)
        if for_match:
            text = html.unescape(re.sub(r"<[^>]+>", "", body)).strip()
            tooltips[for_match.group(1)] = text

    days = []
    for tag in re.findall(r"<td\b[^>]*>", page, flags=re.IGNORECASE):
        if "ContributionCalendar-day" not in tag:
            continue
        date_match = re.search(r'\bdata-date="(\d{4}-\d{2}-\d{2})"', tag)
        level_match = re.search(r'\bdata-level="([0-4])"', tag)
        id_match = re.search(r'\bid="([^"]+)"', tag)
        if not date_match or not level_match:
            continue

        days.append(
            {
                "date": date.fromisoformat(date_match.group(1)),
                "level": int(level_match.group(1)),
                "tooltip": tooltips.get(id_match.group(1), "") if id_match else "",
            }
        )

    if not days:
        raise RuntimeError("Could not find contribution days in GitHub's public calendar.")
    return days


def write_contributions(username: str) -> None:
    page = request(f"https://github.com/users/{urllib.parse.quote(username)}/contributions")
    days = parse_contributions(page.decode("utf-8", "replace"))
    start = min(day["date"] for day in days)
    cell = 11
    gap = 4
    step = cell + gap
    x_start = 83
    y_start = 82
    width = 980
    height = 210
    palette = [
        COLORS["panel"],
        "#203553",
        "#2D5A8E",
        COLORS["blue"],
        COLORS["purple"],
    ]
    lines = card_start(width, height, "Contribution graph")
    lines.append(
        f'<text x="28" y="62" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="12">LAST YEAR · PUBLIC GITHUB CONTRIBUTION CALENDAR</text>'
    )

    months_seen = set()
    for day in days:
        offset = (day["date"] - start).days
        column = offset // 7
        row = (day["date"].weekday() + 1) % 7
        x = x_start + column * step
        y = y_start + row * step
        month_key = (day["date"].year, day["date"].month)
        if day["date"].day == 1 and month_key not in months_seen:
            lines.append(
                f'<text x="{x}" y="77" fill="{COLORS["muted"]}" '
                f'font-family="Consolas, monospace" font-size="10">'
                f'{day["date"].strftime("%b")}</text>'
            )
            months_seen.add(month_key)
        title = escape(day["tooltip"] or day["date"].isoformat())
        lines.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" '
            f'fill="{palette[day["level"]]}"><title>{title}</title></rect>'
        )

    for row, label in ((1, "M"), (3, "W"), (5, "F")):
        y = y_start + row * step + 9
        lines.append(
            f'<text x="28" y="{y}" fill="{COLORS["muted"]}" '
            f'font-family="Consolas, monospace" font-size="10">{label}</text>'
        )

    legend_x = width - 154
    lines.append(
        f'<text x="{legend_x - 43}" y="196" fill="{COLORS["muted"]}" '
        'font-family="Consolas, monospace" font-size="10">LESS</text>'
    )
    for level, color in enumerate(palette):
        lines.append(
            f'<rect x="{legend_x + level * 16}" y="185" width="11" height="11" '
            f'rx="2" fill="{color}"/>'
        )
    lines.append(
        f'<text x="{legend_x + 91}" y="196" fill="{COLORS["muted"]}" '
        'font-family="Consolas, monospace" font-size="10">MORE</text>'
    )
    lines.append("</svg>")
    (ASSETS / "contributions.svg").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not USERNAME.strip():
        raise RuntimeError("GITHUB_USERNAME must be set to a GitHub account name.")

    ASSETS.mkdir(parents=True, exist_ok=True)
    profile = get_profile(USERNAME)
    repositories = get_owned_repositories(USERNAME)
    write_stats(profile, repositories)
    write_languages(repositories)
    write_contributions(USERNAME)
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"Generated profile analytics for {USERNAME} from public GitHub data ({updated}).")


if __name__ == "__main__":
    main()
