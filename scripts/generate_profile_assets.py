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


PIXEL_GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "10000", "11110", "00001", "00001", "11110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    ",": ("00000", "00000", "00000", "00000", "00110", "00100", "01000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "00110", "00110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def pixel_text(
    x: int, y: int, value: str, scale: int, color: str
) -> list[str]:
    lines = []
    advance = 6 * scale
    for char_index, character in enumerate(value.upper()):
        glyph = PIXEL_GLYPHS.get(character)
        if glyph is None:
            raise ValueError(f"Unsupported character in pixel text: {character!r}")
        for row, pattern in enumerate(glyph):
            column = 0
            while column < len(pattern):
                if pattern[column] == "0":
                    column += 1
                    continue
                start = column
                while column < len(pattern) and pattern[column] == "1":
                    column += 1
                lines.append(
                    f'<rect x="{x + char_index * advance + start * scale}" '
                    f'y="{y + row * scale}" width="{(column - start) * scale}" '
                    f'height="{scale}" fill="{color}"/>'
                )
    return lines


def write_profile_status(profile: dict) -> None:
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="96" viewBox="0 0 880 96" '
        'role="img" aria-label="GitHub profile status">',
        "<title>GitHub profile status</title>",
        f'<rect x="1" y="1" width="878" height="94" rx="14" fill="{COLORS["background"]}" '
        f'stroke="{COLORS["border"]}" stroke-width="2"/>',
        f'<circle cx="34" cy="35" r="6" fill="{COLORS["green"]}"/>',
        f'<text x="51" y="40" fill="{COLORS["green"]}" font-family="Consolas, monospace" '
        'font-size="13" font-weight="700">ONLINE</text>',
        f'<text x="30" y="70" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="11">LEARNING &amp; BUILDING</text>',
        f'<text x="330" y="40" fill="{COLORS["blue"]}" font-family="Consolas, monospace" '
        'font-size="26" font-weight="700">'
        f'{int(profile.get("followers", 0))}</text>',
        f'<text x="330" y="68" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="11">GITHUB FOLLOWERS</text>',
        f'<text x="600" y="40" fill="{COLORS["purple"]}" font-family="Consolas, monospace" '
        'font-size="26" font-weight="700">'
        f'{int(profile.get("public_repos", 0))}</text>',
        f'<text x="600" y="68" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="11">PUBLIC REPOSITORIES</text>',
        "</svg>",
    ]
    (ASSETS / "profile-status.svg").write_text("\n".join(lines), encoding="utf-8")


def write_player_profile(
    profile: dict, repositories: list[dict], contribution_total: int
) -> None:
    stars = sum(repo.get("stargazers_count", 0) for repo in repositories)
    metrics = [
        ("CONTRIBUTION · 1 NĂM", contribution_total, COLORS["blue"]),
        ("REPOSITORY CÔNG KHAI", profile.get("public_repos", 0), COLORS["purple"]),
        ("STARS · REPOSITORY GỐC", stars, COLORS["green"]),
    ]
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="620" height="390" '
        'viewBox="0 0 620 390" role="img" aria-label="Player Profile DAT CTER">',
        "<title>Player Profile · DAT CTER</title>",
        f'<path d="M14 2H606V6H612V10H616V14H618V376H614V382H610V386H606V388H14V384H8V380H4V376H2V14H6V8H10V4H14Z" fill="{COLORS["border"]}"/>',
        f'<path d="M16 6H604V10H610V14H614V376H610V380H604V384H16V380H10V376H6V14H10V10H16Z" fill="{COLORS["background"]}"/>',
        f'<rect x="18" y="5" width="12" height="4" fill="{COLORS["blue"]}"/>',
        f'<rect x="34" y="5" width="12" height="4" fill="{COLORS["blue"]}"/>',
        f'<rect x="50" y="5" width="12" height="4" fill="{COLORS["blue"]}"/>',
        f'<rect x="66" y="5" width="12" height="4" fill="{COLORS["purple"]}"/>',
        f'<rect x="82" y="5" width="12" height="4" fill="{COLORS["purple"]}"/>',
        f'<rect x="98" y="5" width="12" height="4" fill="{COLORS["purple"]}"/>',
        f'<rect x="25" y="22" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="31" y="28" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="25" y="34" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="19" y="28" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="470" y="15" width="126" height="27" fill="{COLORS["panel"]}" '
        f'stroke="{COLORS["blue"]}" stroke-width="2"/>',
        f'<text x="533" y="33" text-anchor="middle" fill="{COLORS["blue"]}" '
        'font-family="Consolas, monospace" font-size="10" font-weight="700">'
        "LEVEL 01 · TRANG TRÍ</text>",
        f'<path d="M24 53H596" stroke="{COLORS["border"]}"/>',
        f'<rect x="30" y="73" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="36" y="67" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="42" y="73" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="36" y="79" width="6" height="6" fill="{COLORS["purple"]}"/>',
        f'<rect x="36" y="73" width="6" height="6" fill="{COLORS["blue"]}"/>',
        f'<text x="32" y="119" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="11">SINH VIÊN CÔNG NGHỆ PHẦN MỀM · PTIT</text>',
        f'<rect x="34" y="140" width="10" height="10" fill="{COLORS["green"]}"/>',
        f'<text x="53" y="149" fill="{COLORS["green"]}" font-family="Consolas, monospace" '
        'font-size="11" font-weight="700">TRẠNG THÁI · HỌC TẬP &amp; PHÁT TRIỂN</text>',
        f'<text x="32" y="174" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="10">NHIỆM VỤ · HỌC HỎI, THỰC HÀNH VÀ HOÀN THÀNH DỰ ÁN</text>',
        f'<text x="32" y="190" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="10">PROJECT LOG · REPOSITORY NỔI BẬT Ở BÊN DƯỚI</text>',
    ]

    card_width = 180
    for index, (label, value, color) in enumerate(metrics):
        x = 24 + index * 196
        lines.extend(
            [
                f'<rect x="{x}" y="202" width="{card_width}" height="83" '
                f'fill="{COLORS["border"]}"/>',
                f'<rect x="{x + 2}" y="204" width="{card_width - 4}" height="79" '
                f'fill="{COLORS["panel"]}"/>',
                f'<rect x="{x + 150}" y="211" width="6" height="6" fill="{color}"/>',
                f'<rect x="{x + 162}" y="211" width="6" height="6" fill="{color}"/>',
                f'<rect x="{x + 156}" y="217" width="6" height="6" fill="{color}"/>',
                f'<text x="{x + 14}" y="264" fill="{COLORS["muted"]}" '
                'font-family="Consolas, monospace" font-size="9">'
                f"{label}</text>",
            ]
        )

    lines.extend(pixel_text(54, 19, "PLAYER PROFILE", 2, COLORS["text"]))
    lines.extend(pixel_text(68, 67, "DAT CTER", 3, COLORS["text"]))
    for index, (_, value, color) in enumerate(metrics):
        x = 38 + index * 196
        lines.extend(pixel_text(x, 218, f"{int(value):,}", 3, color))

    for segment in range(10):
        fill = COLORS["purple"] if segment < 4 else COLORS["panel"]
        lines.append(
            f'<rect x="{32 + segment * 50}" y="332" width="43" height="10" fill="{fill}"/>'
        )

    lines.extend(
        [
            f'<text x="32" y="320" fill="{COLORS["text"]}" '
            'font-family="Consolas, monospace" font-size="10" font-weight="700">'
            "EXP · TRANG TRÍ</text>",
            f'<text x="575" y="344" text-anchor="end" fill="{COLORS["purple"]}" '
            'font-family="Consolas, monospace" font-size="10">40%</text>',
            f'<text x="32" y="370" fill="{COLORS["muted"]}" '
            'font-family="Consolas, monospace" font-size="9">'
            "SỐ LIỆU GITHUB · CẬP NHẬT HẰNG NGÀY</text>",
            "</svg>",
        ]
    )
    (ASSETS / "player-profile.svg").write_text("\n".join(lines), encoding="utf-8")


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


def write_stats(profile: dict, repositories: list[dict], contribution_total: int) -> None:
    languages = Counter(
        repo["language"]
        for repo in repositories
        if isinstance(repo.get("language"), str) and repo["language"]
    )
    ranked = languages.most_common(5)
    metrics = [
        ("CONTRIBUTIONS / 1 YEAR", contribution_total, COLORS["blue"]),
        ("PUBLIC REPOSITORIES", profile.get("public_repos", 0), COLORS["purple"]),
        ("STARS ON ORIGINAL REPOS", sum(repo.get("stargazers_count", 0) for repo in repositories), COLORS["green"]),
    ]
    positions = [(30, 111), (30, 173), (30, 235)]
    lines = card_start(960, 294, "GitHub analytics")
    lines.append(
        f'<text x="28" y="64" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="12">LIVE PROFILE DATA · PUBLIC REPOSITORIES ONLY</text>'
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

    lines.append(
        f'<text x="430" y="99" fill="{COLORS["text"]}" font-family="Consolas, monospace" '
        'font-size="13" font-weight="700">TOP LANGUAGES · REPOSITORY PRIMARY LANGUAGE</text>'
    )
    if ranked:
        max_count = ranked[0][1]
        for index, (language, count) in enumerate(ranked):
            y = 132 + index * 29
            bar_width = round(330 * count / max_count)
            color = LANGUAGE_COLORS.get(language, COLORS["purple"])
            lines.extend(
                [
                    f'<circle cx="440" cy="{y - 4}" r="5" fill="{color}"/>',
                    f'<text x="454" y="{y}" fill="{COLORS["text"]}" '
                    f'font-family="Consolas, monospace" font-size="12">{escape(language)}</text>',
                    f'<rect x="570" y="{y - 11}" width="330" height="8" rx="4" '
                    f'fill="{COLORS["panel"]}"/>',
                    f'<rect x="570" y="{y - 11}" width="{bar_width}" height="8" rx="4" '
                    f'fill="{color}"/>',
                    f'<text x="918" y="{y}" text-anchor="end" fill="{COLORS["muted"]}" '
                    f'font-family="Consolas, monospace" font-size="11">{count}</text>',
                ]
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
    start = min(day["date"] for day in days)
    cell = 11
    gap = 4
    step = cell + gap
    x_start = 83
    y_start = 82
    width = 1020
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


def write_activity(days: list[dict]) -> None:
    now = date.today()
    month_keys = []
    year, month = now.year, now.month
    for _ in range(12):
        month_keys.append((year, month))
        month -= 1
        if month == 0:
            year -= 1
            month = 12
    month_keys.reverse()
    totals = Counter(
        (day["date"].year, day["date"].month) for day in days for _ in range(day["count"])
    )
    values = [totals[key] for key in month_keys]
    labels = [date(key[0], key[1], 1).strftime("%b") for key in month_keys]

    width, height = 1020, 280
    left, top, chart_width, chart_height = 68, 90, 900, 125
    max_value = max(values, default=0) or 1
    step = chart_width / 12
    lines = card_start(width, height, "Contribution activity")
    lines.append(
        f'<text x="28" y="64" fill="{COLORS["muted"]}" font-family="Consolas, monospace" '
        'font-size="12">MONTHLY CONTRIBUTIONS · LAST 12 CALENDAR MONTHS</text>'
    )

    for tick in range(4):
        y = top + chart_height - tick * chart_height / 3
        lines.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + chart_width}" y2="{y:.1f}" '
            f'stroke="{COLORS["border"]}" stroke-width="1"/>'
        )

    points = []
    bar_width = 34
    for index, (label, value) in enumerate(zip(labels, values)):
        x = left + index * step + (step - bar_width) / 2
        bar_height = chart_height * value / max_value if value else 2
        y = top + chart_height - bar_height
        color = COLORS["blue"] if index % 2 == 0 else COLORS["purple"]
        lines.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width}" height="{bar_height:.1f}" '
            f'rx="4" fill="{color}"><title>{label}: {value} contributions</title></rect>'
        )
        points.append((x + bar_width / 2, y))
        lines.append(
            f'<text x="{x + bar_width / 2:.1f}" y="239" text-anchor="middle" '
            f'fill="{COLORS["muted"]}" font-family="Consolas, monospace" font-size="11">'
            f"{label}</text>"
        )

    if len(points) > 1:
        path = " ".join(
            ("M" if index == 0 else "L") + f" {x:.1f} {y:.1f}"
            for index, (x, y) in enumerate(points)
        )
        lines.append(
            f'<path d="{path}" fill="none" stroke="{COLORS["text"]}" '
            'stroke-opacity="0.4" stroke-width="2"/>'
        )
        for x, y in points:
            lines.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{COLORS["text"]}"/>'
            )

    lines.append("</svg>")
    (ASSETS / "activity-graph.svg").write_text("\n".join(lines), encoding="utf-8")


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
    write_profile_status(profile)
    write_player_profile(profile, repositories, contribution_total)
    write_stats(profile, repositories, contribution_total)
    write_languages(repositories)
    write_contributions(days)
    write_activity(days)
    write_achievement_board(profile, repositories, contribution_total)
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"Generated profile analytics for {USERNAME} from public GitHub data ({updated}).")


if __name__ == "__main__":
    main()
