"""Render a WakaTime "this week" card as SVG.

Usage:
  WAKATIME_API_KEY=... python wakatime_card.py assets/wakatime.svg
  python wakatime_card.py out.svg --sample   # local preview with sample data
"""

import base64
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape

API_URL = "https://wakatime.com/api/v1/users/current/stats/last_7_days"

# Not really "languages", keep them out of the chips.
IGNORED = {
    "Other", "Text", "Markdown", "JSON", "YAML", "Diff", "Git", "Git Config",
    "INI", "TOML", "CSV", "XML", "Log", "Image (svg)", "Image (png)", "Docker",
    "Properties", "textmate", "Ignore List", "GitIgnore file",
}

TOP_N = 4
COLORS = ["#D97757", "#E39A7E", "#EDBFA9", "#6E7681"]

W, H = 840, 172
PAD = 28
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def fetch_stats(api_key):
    token = base64.b64encode(api_key.encode()).decode()
    req = urllib.request.Request(API_URL, headers={"Authorization": f"Basic {token}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["data"]


def sample_stats():
    return {
        "human_readable_total": "16 hrs 23 mins",
        "languages": [
            {"name": "Markdown", "total_seconds": 15300},
            {"name": "TypeScript", "total_seconds": 12900},
            {"name": "SCSS", "total_seconds": 7320},
            {"name": "PHP", "total_seconds": 5520},
            {"name": "Other", "total_seconds": 5280},
            {"name": "Go", "total_seconds": 3900},
            {"name": "Python", "total_seconds": 1200},
        ],
    }


def text_width(s, size):
    # Rough width estimate for the system sans font.
    return sum(size * (0.36 if c in "il.,:|' " else 0.62 if c.isupper() else 0.56) for c in s)


def render(stats):
    total = stats.get("human_readable_total") or "0 mins"
    langs = [l for l in stats.get("languages", []) if l["name"] not in IGNORED and l["total_seconds"] > 0]
    langs.sort(key=lambda l: l["total_seconds"], reverse=True)
    lang_total = sum(l["total_seconds"] for l in langs) or 1

    # Up to TOP_N chips; if there are more languages, the last chip is "Others".
    shown = langs if len(langs) <= TOP_N else langs[: TOP_N - 1]
    entries = [(l["name"], l["total_seconds"] / lang_total) for l in shown]
    if len(langs) > TOP_N:
        rest = sum(l["total_seconds"] for l in langs[TOP_N - 1:])
        entries.append(("Others", rest / lang_total))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="{FONT}" role="img" aria-label="Coding this week: {escape(total)}">',
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0D1117" stroke="#30363D"/>',
        # Header
        f'<text x="{PAD}" y="{PAD + 12}" font-size="12" letter-spacing="1.2" fill="#8B949E">CODING THIS WEEK</text>',
        f'<text x="{W - PAD}" y="{PAD + 12}" font-size="12" fill="#6E7681" text-anchor="end">via WakaTime</text>',
        f'<text x="{PAD}" y="{PAD + 50}" font-size="30" font-weight="600" fill="#E6EDF3">{escape(total)}</text>',
    ]

    # Distribution bar
    bar_y, bar_w, bar_h = PAD + 72, W - 2 * PAD, 8
    out.append(f'<clipPath id="bar"><rect x="{PAD}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath>')
    out.append(f'<g clip-path="url(#bar)"><rect x="{PAD}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#21262D"/>')
    x = PAD
    for i, (_, share) in enumerate(entries):
        w = bar_w * share
        out.append(f'<rect x="{x:.1f}" y="{bar_y}" width="{max(w - 2, 0):.1f}" height="{bar_h}" fill="{COLORS[i]}"/>')
        x += w
    out.append("</g>")

    # Chips
    chip_y, chip_h = bar_y + 26, 30
    x = PAD
    for i, (name, share) in enumerate(entries):
        pct = f"{share * 100:.0f}%"
        w = 14 + 8 + 8 + text_width(name, 13) + 8 + text_width(pct, 12) + 14
        out.append(f'<rect x="{x:.1f}" y="{chip_y}" width="{w:.1f}" height="{chip_h}" rx="15" fill="#161B22" stroke="#30363D"/>')
        cx = x + 14 + 4
        out.append(f'<circle cx="{cx:.1f}" cy="{chip_y + chip_h / 2}" r="4" fill="{COLORS[i]}"/>')
        tx = cx + 4 + 8
        out.append(f'<text x="{tx:.1f}" y="{chip_y + 19.5}" font-size="13" fill="#E6EDF3">{escape(name)}'
                   f'<tspan dx="8" font-size="12" fill="#8B949E">{pct}</tspan></text>')
        x += w + 10

    if not entries:
        out.append(f'<text x="{PAD}" y="{chip_y + 19.5}" font-size="13" fill="#8B949E">No coding activity tracked this week.</text>')

    updated = datetime.now(timezone.utc).strftime("%d %b %Y")
    out.append(f'<text x="{W - PAD}" y="{H - 14}" font-size="10" fill="#6E7681" text-anchor="end">Updated {updated}</text>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    if "--sample" in sys.argv:
        stats = sample_stats()
    else:
        key = os.environ.get("WAKATIME_API_KEY")
        if not key:
            sys.exit("WAKATIME_API_KEY is not set")
        stats = fetch_stats(key)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(stats))


if __name__ == "__main__":
    main()
