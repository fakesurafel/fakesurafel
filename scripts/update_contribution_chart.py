#!/usr/bin/env python3
"""Generate a custom, day-by-day SVG from GitHub's contribution calendar."""

import html
import json
import os
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "fakesurafel")
TOKEN = os.environ["GH_TOKEN"]
QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date contributionCount contributionLevel weekday }
        }
      }
    }
  }
}"""

request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode(),
    headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
except urllib.error.HTTPError as error:
    raise SystemExit(f"GitHub GraphQL request failed with HTTP {error.code}") from None
except urllib.error.URLError as error:
    raise SystemExit(f"Could not reach GitHub GraphQL: {error.reason}") from None

if payload.get("errors"):
    raise SystemExit("GitHub GraphQL returned errors: " + "; ".join(e["message"] for e in payload["errors"]))
user = payload.get("data", {}).get("user")
if not user:
    raise SystemExit(f"GitHub user not found: {USERNAME}")
calendar = user["contributionsCollection"]["contributionCalendar"]
weeks = calendar["weeks"]
levels = {
    "NONE": "#282332",
    "FIRST_QUARTILE": "#4B3B5E",
    "SECOND_QUARTILE": "#765279",
    "THIRD_QUARTILE": "#B76591",
    "FOURTH_QUARTILE": "#FFC078",
}
cell, gap = 13, 5
step = cell + gap
x0, y0 = 112, 132
parts = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="330" viewBox="0 0 1200 330" role="img" aria-labelledby="title desc">',
    f'<title id="title">{html.escape(USERNAME)} GitHub contribution calendar</title>',
    '<desc id="desc">A day-by-day heatmap of GitHub contributions across the last year. Each square represents one day; brighter colors show more contributions.</desc>',
    '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#13111a"/><stop offset="1" stop-color="#211727"/></linearGradient><linearGradient id="accent" x2="1"><stop stop-color="#cf79a5"/><stop offset="1" stop-color="#ffc078"/></linearGradient></defs>',
    '<rect width="1200" height="330" rx="22" fill="url(#bg)"/>',
    '<rect x="1" y="1" width="1198" height="328" rx="21" fill="none" stroke="#66516c" stroke-opacity=".55"/>',
    '<text x="42" y="48" fill="#d5c7dc" font-family="ui-monospace,Menlo,monospace" font-size="11" letter-spacing="3">GITHUB / CONTRIBUTION MAP</text>',
    '<text x="40" y="91" fill="#f7f1f8" font-family="Arial,sans-serif" font-size="34" font-weight="700">A year, one day at a time.</text>',
    '<text x="43" y="113" fill="#a99bae" font-family="ui-monospace,Menlo,monospace" font-size="11">THE LAST 12 MONTHS · EVERY SQUARE IS A DAY</text>',
    f'<text x="1145" y="77" text-anchor="end" fill="url(#accent)" font-family="Arial,sans-serif" font-size="38" font-weight="700">{calendar["totalContributions"]:,}</text>',
    '<text x="1145" y="99" text-anchor="end" fill="#a99bae" font-family="ui-monospace,Menlo,monospace" font-size="10" letter-spacing="1">CONTRIBUTIONS</text>',
]
month_seen = None
for week_index, week in enumerate(weeks):
    first_day = date.fromisoformat(week["contributionDays"][0]["date"])
    month_key = (first_day.year, first_day.month)
    if month_key != month_seen:
        month = first_day.strftime("%b").upper()
        parts.append(f'<text x="{x0 + week_index * step}" y="151" fill="#a99bae" font-family="ui-monospace,Menlo,monospace" font-size="10" letter-spacing="1">{month}</text>')
        month_seen = month_key
    for day in week["contributionDays"]:
        x = x0 + week_index * step
        y = y0 + day["weekday"] * step
        color = levels.get(day["contributionLevel"], levels["NONE"])
        count = day["contributionCount"]
        label = f'{day["date"]}: {count} contribution' + ("s" if count != 1 else "")
        parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}"><title>{html.escape(label)}</title></rect>')

for weekday, label in ((0, "SUN"), (2, "TUE"), (4, "THU"), (6, "SAT")):
    parts.append(f'<text x="42" y="{y0 + weekday * step + 10}" fill="#81758a" font-family="ui-monospace,Menlo,monospace" font-size="9">{label}</text>')

legend_y = 292
parts.append(f'<text x="43" y="{legend_y + 10}" fill="#a99bae" font-family="ui-monospace,Menlo,monospace" font-size="9" letter-spacing="1">LESS</text>')
for index, color in enumerate(levels.values()):
    parts.append(f'<rect x="82" y="{legend_y}" width="13" height="13" rx="3" fill="{color}"/>')
parts.append(f'<text x="190" y="{legend_y + 10}" fill="#a99bae" font-family="ui-monospace,Menlo,monospace" font-size="9" letter-spacing="1">MORE</text>')
active_days = sum(day["contributionCount"] > 0 for week in weeks for day in week["contributionDays"])
parts.append(f'<text x="1155" y="{legend_y + 10}" text-anchor="end" fill="#a99bae" font-family="ui-monospace,Menlo,monospace" font-size="10">{active_days} ACTIVE DAYS · UPDATED {date.today().isoformat()}</text>')
parts.append('</svg>')
Path("assets/contribution-calendar.svg").write_text("\n".join(parts) + "\n", encoding="utf-8")
