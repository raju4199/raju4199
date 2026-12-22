"""Refresh the README from GitHub and Raju's portfolio RSS feed (Python 3.10+, gh)."""

import json
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import escape
from itertools import groupby
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
FEED = "https://raju4199.github.io/rss.xml"
DAY = timedelta(days=1)
QUERY = """
query($from: DateTime!, $to: DateTime!, $cursor: String) {
  user(login: "raju4199") {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, after: $cursor, privacy: PUBLIC, ownerAffiliations: OWNER) {
      totalCount
      nodes { isFork primaryLanguage { name } }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""


def github(end):
    start = end - 364 * DAY
    args = ["gh", "api", "graphql", "-f", f"query={QUERY}",
            "-f", f"from={start}T00:00:00Z", "-f", f"to={end}T23:59:59Z"]
    languages = Counter()
    page = []
    while True:
        user = json.loads(subprocess.check_output(args + page, timeout=45))["data"]["user"]
        repos = user["repositories"]
        for repo in repos["nodes"]:
            if not repo["isFork"] and repo["primaryLanguage"]:
                languages[repo["primaryLanguage"]["name"]] += 1
        info = repos["pageInfo"]
        if not info["hasNextPage"]:
            break
        page = ["-f", "cursor=" + info["endCursor"]]

    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    counts = {date.fromisoformat(d["date"]): d["contributionCount"]
              for week in weeks for d in week["contributionDays"]}
    days = {start + i * DAY: counts[start + i * DAY] for i in range(365)}
    return days, repos["totalCount"], languages


def posts(xml):
    articles = {}
    for item in ET.fromstring(xml).findall("./channel/item"):
        url = item.findtext("link", "").strip()
        title = " ".join(item.findtext("title", "").split())
        if title and re.fullmatch(r"https://raju4199\.github\.io/blog/[\w-]+/?", url):
            published = parsedate_to_datetime(item.findtext("pubDate")).date()
            articles[url] = (published, title)
    if not articles:
        raise ValueError("No published portfolio articles found")
    latest = sorted(articles, key=lambda url: articles[url][0], reverse=True)[:3]
    lines = []
    for url in latest:
        published, title = articles[url]
        lines.append(f'- `{published:%d %b %Y}` &nbsp; <a href="{url}">{escape(title)}</a>')
    return "\n".join(lines)


def activity(days, repos, languages):
    start, end = min(days), max(days)
    runs = [len(list(run)) for active, run in groupby(days.values(), bool) if active]
    current = runs[-1] if days[end] else 0
    metrics = [
        (repos, "Public repos"),
        (sum(days.values()), "Contributions"),
        (sum(map(bool, days.values())), "Active days"),
        (current, "Streak (days)"),
        (max(runs, default=0), "Best (days)"),
    ]
    summary = " · ".join(f"{label} {n:,}" for n, label in metrics)
    period = f"{start:%d %b %Y} – {end:%d %b %Y}"
    alt = f"GitHub, {period} · {summary}"
    body = (
        '<picture>\n'
        '  <source media="(max-width: 640px)" srcset="./assets/github-mobile.svg">\n'
        f'  <img src="./assets/github.svg" width="100%" alt="{alt}">\n'
        '</picture>'
    )
    if languages:
        top = sorted(languages.items(), key=lambda item: (-item[1], item[0]))[:4]
        names = " · ".join(f"{escape(lang)} ({n})" for lang, n in top)
        body += f"\n\n<sub>Top languages by public repository count, excluding forks · {names}</sub>"

    return body, calendar(days, metrics, period, alt), calendar(days, metrics, period, alt, mobile=True)


def calendar(days, metrics, period, alt, mobile=False):
    height = 708 if mobile else 402
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{height}" viewBox="0 0 1080 {height}">',
        f'<title>{alt}</title>',
        f'<rect width="1080" height="{height}" rx="16" fill="#0a0b12"/>',
        '<g font-family="Arial,Helvetica,sans-serif" fill="#e6dfe5">',
    ]
    if mobile:
        svg.append(f'<text x="48" y="68" font-size="40">{period}</text>')
        positions = [(48, 183), (389, 183), (730, 183), (48, 361), (389, 361)]
    else:
        svg.append('<path d="M31 129H1049M31 325H1049" stroke="#35232e" stroke-width="2"/>')
        positions = [(37 + i * 211, 65) for i in range(5)]

    for (x, y), (n, label) in zip(positions, metrics):
        size = 86 if mobile else 46
        svg.append(f'<text x="{x}" y="{y}" font-weight="bold" font-size="{size}" fill="#fff6ee">{n:,}</text>')
        svg.append(f'<text x="{x}" y="{y + (52 if mobile else 34)}" font-size="{39 if mobile else 19}">{label}</text>')

    # Align to Sunday. Blank cells outside the reporting period stay transparent.
    start = min(days)
    first = start - (start.isoweekday() % 7) * DAY
    palette = ["#272734", "#92142c", "#c81b37", "#ff425c", "#ff9382"]
    if mobile:
        svg.append('<g transform="translate(-25 354)">')
        svg.append('<text x="754" y="-11" font-size="36">Less</text>')
        for i, color in enumerate(palette):
            svg.append(f'<rect x="{760+i*59}" y="15" width="52" height="44" rx="5" fill="{color}"/>')
        svg.append('<text x="959" y="-11" font-size="36">More</text>')
    else:
        svg.append('<g font-size="16" fill="#ada9b9">')
        for i, name in enumerate(("Mon", "Wed", "Fri")):
            svg.append(f'<text x="32" y="{205 + i*37}">{name}</text>')
    svg.append('</g>')
    if mobile:
        svg.append('<g transform="translate(-25 354)">')
    spacing = 12 if mobile else 4
    previous = -spacing
    for day, count in days.items():
        col, row = divmod((day - first).days, 7)
        x, y = 79 + 18.4 * col, 174 + 18.4 * row
        if day.day == 1 and col >= previous + spacing and col <= (48 if mobile else 50):
            svg.append(f'<text x="{x:g}" y="154" font-size="{34 if mobile else 17}">{day:%b}</text>')
            previous = col
        level = sum(count >= k for k in (1, 3, 6, 10))
        svg.append(f'<rect x="{x:g}" y="{y:g}" width="15" height="15" rx="3" fill="{palette[level]}"/>')

    if mobile:
        svg.append('</g>')
    else:
        svg.append(f'<text x="32" y="371" font-size="19" font-weight="bold">{period}</text>')
        svg.append('<text x="664" y="371" font-size="19" fill="#ada9b9">Contributions per day</text>')
        for i, label in enumerate(("0", "1", "3", "6", "10+")):
            x = 856 + i * 39
            svg.append(f'<rect x="{x}" y="344" width="36" height="36" rx="5" fill="{palette[i]}"/>')
            fg = "#0a0b12" if i >= 3 else "white"
            svg.append(f'<text x="{x+18}" y="368" fill="{fg}" font-size="16" text-anchor="middle">{label}</text>')
    svg.append("</g></svg>")
    return "\n".join(svg) + "\n"


def replace_section(text, name, body):
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError(f"Expected exactly one {name} section")
    return text[:text.index(start) + len(start)] + "\n" + body + "\n" + text[text.index(end):]


def main():
    # Use completed UTC days so an early run doesn't reset a streak mid-day.
    yesterday = datetime.now(timezone.utc).date() - DAY
    summary, svg, mobile = activity(*github(yesterday))
    with urlopen(FEED, timeout=25) as response:
        articles = posts(response.read())
    path = ROOT / "README.md"
    text = replace_section(path.read_text(encoding="utf-8"), "posts", articles)
    text = replace_section(text, "activity", summary)
    (ROOT / "assets/github.svg").write_text(svg, encoding="utf-8", newline="\n")
    (ROOT / "assets/github-mobile.svg").write_text(mobile, encoding="utf-8", newline="\n")
    path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
