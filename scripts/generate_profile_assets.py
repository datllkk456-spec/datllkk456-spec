from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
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
    "muted": "#C9D1D9",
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
        'font-size="21" font-weight="700" letter-spacing="1">'
        f"{escape(title.upper())}</text>",
    ]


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
        maximum = ranked[0][1]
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

        tooltip = tooltips.get(id_match.group(1), "") if id_match else ""
        count_match = re.search(r"([\d,]+)\s+contributions?", tooltip, re.IGNORECASE)
        days.append(
            {
                "date": date.fromisoformat(date_match.group(1)),
                "level": int(level_match.group(1)),
                "tooltip": tooltip,
                "count": int(count_match.group(1).replace(",", "")) if count_match else 0,
            }
        )

    if not days:
        raise RuntimeError("Could not find contribution days in GitHub's public calendar.")
    return days


def get_contribution_total(page: str, days: list[dict]) -> int:
    summary_matches = re.findall(
        r"<h2\b[^>]*>(.*?)</h2>", page, flags=re.IGNORECASE | re.DOTALL
    )
    for summary in summary_matches:
        text = html.unescape(re.sub(r"<[^>]+>", " ", summary))
        match = re.search(
            r"([\d,]+)\s+contributions?\s+in the last year", text, re.IGNORECASE
        )
        if match:
            total = int(match.group(1).replace(",", ""))
            daily_total = sum(day["count"] for day in days)
            if total != daily_total:
                raise RuntimeError(
                    "GitHub's annual contribution total does not match its daily calendar "
                    f"({total} != {daily_total}); refusing to publish inconsistent analytics."
                )
            return total
    raise RuntimeError("Could not read GitHub's annual contribution total from the public profile.")


def write_contributions(days: list[dict]) -> None:
    ordered_days = sorted(days, key=lambda day: day["date"])
    start = ordered_days[0]["date"]
    total = sum(day["count"] for day in ordered_days)
    active_days = sum(day["count"] > 0 for day in ordered_days)
    streak = 0
    longest_streak = 0
    previous_date = None
    for day in ordered_days:
        if day["count"] > 0:
            if previous_date == day["date"] - timedelta(days=1):
                streak += 1
            else:
                streak = 1
            longest_streak = max(longest_streak, streak)
        else:
            streak = 0
        previous_date = day["date"]

    cell = 14
    gap = 5
    step = cell + gap
    x_start = 80
    y_start = 160
    width = 1100
    height = 324
    palette = [
        COLORS["panel"],
        "#203553",
        "#2D5A8E",
        COLORS["blue"],
        COLORS["purple"],
    ]
    lines = card_start(width, height, "Contribution quest")
    lines.append(
        f'<text x="28" y="62" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="16">LAST YEAR · PUBLIC GITHUB CONTRIBUTIONS</text>'
    )
    metrics = [
        ("TOTAL CONTRIBUTIONS", f"{total:,}"),
        ("ACTIVE DAYS", str(active_days)),
        ("LONGEST STREAK", f"{longest_streak} days"),
    ]
    for index, (label, value) in enumerate(metrics):
        x = 32 + index * 345
        lines.extend(
            [
                f'<rect x="{x}" y="79" width="320" height="50" rx="8" '
                f'fill="{COLORS["panel"]}" stroke="{COLORS["border"]}"/>',
                f'<text x="{x + 14}" y="109" fill="{COLORS["muted"]}" '
                'font-family="Consolas, monospace" font-size="15">'
                f"{label}</text>",
                f'<text x="{x + 306}" y="111" text-anchor="end" '
                f'fill="{COLORS["purple"]}" font-family="Consolas, monospace" '
                f'font-size="23" font-weight="700">{value}</text>',
            ]
        )

    months_seen = set()
    for day in ordered_days:
        offset = (day["date"] - start).days
        column = offset // 7
        row = (day["date"].weekday() + 1) % 7
        x = x_start + column * step
        y = y_start + row * step
        month_key = (day["date"].year, day["date"].month)
        if day["date"].day == 1 and month_key not in months_seen:
            lines.append(
                f'<text x="{x}" y="151" fill="{COLORS["muted"]}" '
                f'font-family="Consolas, monospace" font-size="15">'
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
            f'font-family="Consolas, monospace" font-size="14">{label}</text>'
        )

    legend_x = width - 170
    legend_y = height - 31
    lines.append(
        f'<text x="{legend_x - 43}" y="{legend_y + 11}" fill="{COLORS["muted"]}" '
        'font-family="Consolas, monospace" font-size="14">LESS</text>'
    )
    for level, color in enumerate(palette):
        lines.append(
            f'<rect x="{legend_x + level * 16}" y="{legend_y}" width="13" height="13" '
            f'rx="2" fill="{color}"/>'
        )
    lines.append(
        f'<text x="{legend_x + 91}" y="{legend_y + 11}" fill="{COLORS["muted"]}" '
        'font-family="Consolas, monospace" font-size="14">MORE</text>'
    )
    lines.append("</svg>")
    (ASSETS / "contributions.svg").write_text("\n".join(lines), encoding="utf-8")


def write_achievement_board(profile: dict, repositories: list[dict], contribution_total: int) -> None:
    earned = [
        ("01", "Repository đầu tiên", "Đã có repository công khai", profile.get("public_repos", 0) > 0),
        ("02", "Người xây dựng dự án", "Có repository dự án đã xác minh", any(
            repo.get("name") in {"Project_FastAPI_Research", "Micromouse-Simulator"}
            for repo in repositories
        )),
        ("03", "Dấu chân Contribution", "Có hoạt động trên lịch GitHub", contribution_total > 0),
    ]
    goals = [
        ("G1", "Đóng góp mã nguồn mở", "MỤC TIÊU"),
        ("G2", "Duy trì nhịp học và xây dựng", "MỤC TIÊU"),
    ]
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="272" viewBox="0 0 900 272" '
        'role="img" aria-label="Bảng nhiệm vụ thành tựu GitHub">',
        "<title>Bảng nhiệm vụ thành tựu GitHub</title>",
        "<defs><linearGradient id=\"edge\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"0\">"
        f'<stop offset="0" stop-color="{COLORS["blue"]}"/>'
        f'<stop offset="1" stop-color="{COLORS["purple"]}"/>'
        "</linearGradient></defs>",
        f'<rect x="1" y="1" width="898" height="270" rx="16" fill="{COLORS["background"]}" '
        f'stroke="{COLORS["border"]}" stroke-width="2"/>',
        f'<rect x="1" y="1" width="898" height="4" rx="2" fill="url(#edge)"/>',
        f'<text x="28" y="39" fill="{COLORS["text"]}" font-family="Consolas, monospace" '
        'font-size="16" font-weight="700">QUEST BOARD · EARNED VS GOALS</text>',
    ]
    for index, (code, title, detail, is_earned) in enumerate(earned):
        y = 78 + index * 48
        state = "UNLOCKED" if is_earned else "GOAL"
        color = COLORS["green"] if is_earned else COLORS["muted"]
        lines.extend(
            [
                f'<rect x="27" y="{y - 19}" width="846" height="38" rx="8" '
                f'fill="{COLORS["panel"]}" stroke="{COLORS["border"]}"/>',
                f'<text x="43" y="{y + 4}" fill="{COLORS["blue"]}" '
                f'font-family="Consolas, monospace" font-size="12">{code}</text>',
                f'<text x="83" y="{y + 4}" fill="{COLORS["text"]}" '
                f'font-family="Consolas, monospace" font-size="13" font-weight="700">'
                f"{escape(title)}</text>",
                f'<text x="390" y="{y + 4}" fill="{COLORS["muted"]}" '
                f'font-family="Consolas, monospace" font-size="11">{escape(detail)}</text>',
                f'<text x="850" y="{y + 4}" text-anchor="end" fill="{color}" '
                f'font-family="Consolas, monospace" font-size="10" font-weight="700">'
                f"{state}</text>",
            ]
        )

    for index, (code, title, state) in enumerate(goals):
        y = 222 + index * 23
        lines.extend(
            [
                f'<text x="43" y="{y}" fill="{COLORS["purple"]}" '
                f'font-family="Consolas, monospace" font-size="11">{code}</text>',
                f'<text x="83" y="{y}" fill="{COLORS["muted"]}" '
                f'font-family="Consolas, monospace" font-size="11">{escape(title)}</text>',
                f'<text x="850" y="{y}" text-anchor="end" fill="{COLORS["purple"]}" '
                f'font-family="Consolas, monospace" font-size="10">{state}</text>',
            ]
        )
    lines.append("</svg>")
    achievements_dir = ASSETS / "achievements"
    achievements_dir.mkdir(parents=True, exist_ok=True)
    (achievements_dir / "quest-board.svg").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not USERNAME.strip():
        raise RuntimeError("GITHUB_USERNAME must be set to a GitHub account name.")

    ASSETS.mkdir(parents=True, exist_ok=True)
    profile = get_profile(USERNAME)
    repositories = get_owned_repositories(USERNAME)
    contribution_page = request(
        f"https://github.com/users/{urllib.parse.quote(USERNAME)}/contributions"
    ).decode("utf-8", "replace")
    days = parse_contributions(contribution_page)
    contribution_total = get_contribution_total(contribution_page, days)
    write_languages(repositories)
    write_contributions(days)
    write_achievement_board(profile, repositories, contribution_total)
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"Generated profile analytics for {USERNAME} from public GitHub data ({updated}).")


if __name__ == "__main__":
    main()
