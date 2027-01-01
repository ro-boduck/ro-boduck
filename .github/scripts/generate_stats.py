"""Generate dual-theme Neon Genesis Evangelion micro-stats strip SVGs.

Color tokens sampled directly from the profile hero banner:
- Cobalt sky:    #3b5fa3 / #89a6ca
- Deep indigo:   #342e69
- Ice cloud:     #dfeaf3
- Crimson sea:   #821e5b / #a10330
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import urllib.request
from pathlib import Path

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
      }
    }
    repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      totalCount
    }
  }
}
"""

THEMES = {
    "dark": {
        "chip_bg": "#111622",
        "chip_border": "#27324a",
        "label": "#89a6ca",
        "value": "#dfeaf3",
        "icon": "#89a6ca",
        "accent": "#d82858",
    },
    "light": {
        "chip_bg": "#f2f6fa",
        "chip_border": "#c6d4e4",
        "label": "#3b527a",
        "value": "#171d2c",
        "icon": "#3b5fa3",
        "accent": "#821e5b",
    },
}

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"


def fetch_graphql(login: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "maliqy-profile-stats",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data


def build_strip_svg(user: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    cc = user["contributionsCollection"]
    commits = f"{int(cc['totalCommitContributions']):,}"
    repos = f"{int(user['repositories']['totalCount']):,}"
    contribs = f"{int(cc['contributionCalendar']['totalContributions']):,}"

    items = [
        {
            "x": 16,
            "w": 152,
            "label": "commits",
            "value": commits,
            "icon": (
                f'<circle cx="7" cy="7" r="2.75" fill="none" stroke="{t["icon"]}" stroke-width="1.5"/>'
                f'<line x1="1" y1="7" x2="4.25" y2="7" stroke="{t["icon"]}" stroke-width="1.5" stroke-linecap="round"/>'
                f'<line x1="9.75" y1="7" x2="13" y2="7" stroke="{t["icon"]}" stroke-width="1.5" stroke-linecap="round"/>'
            ),
        },
        {
            "x": 184,
            "w": 132,
            "label": "repos",
            "value": repos,
            "icon": (
                f'<rect x="2.25" y="1.75" width="9.5" height="10.5" rx="1.5" fill="none" stroke="{t["icon"]}" stroke-width="1.5"/>'
                f'<line x1="4.75" y1="5" x2="9.25" y2="5" stroke="{t["icon"]}" stroke-width="1.4" stroke-linecap="round"/>'
                f'<line x1="4.75" y1="8.25" x2="8.25" y2="8.25" stroke="{t["icon"]}" stroke-width="1.4" stroke-linecap="round"/>'
            ),
        },
        {
            "x": 332,
            "w": 192,
            "label": "contributions",
            "value": contribs,
            "icon": (
                f'<rect x="1.5" y="1.5" width="4.25" height="4.25" rx="0.8" fill="none" stroke="{t["icon"]}" stroke-width="1.4"/>'
                f'<rect x="8.25" y="1.5" width="4.25" height="4.25" rx="0.8" fill="none" stroke="{t["icon"]}" stroke-width="1.4"/>'
                f'<rect x="1.5" y="8.25" width="4.25" height="4.25" rx="0.8" fill="none" stroke="{t["icon"]}" stroke-width="1.4"/>'
                f'<rect x="8.25" y="8.25" width="4.25" height="4.25" rx="0.8" fill="{t["accent"]}"/>'
            ),
        },
    ]

    chips = []
    for item in items:
        x = item["x"]
        w = item["w"]
        label = html.escape(item["label"])
        val = html.escape(item["value"])
        chips.append(
            f'<g transform="translate({x}, 2)">'
            f'<rect x="0.5" y="0.5" width="{w - 1}" height="31" rx="4" fill="{t["chip_bg"]}" stroke="{t["chip_border"]}" stroke-width="1"/>'
            f'<g transform="translate(12, 9)">{item["icon"]}</g>'
            f'<text x="34" y="20.5" font-family="{FONT_SANS}" font-size="12.5" font-weight="400" fill="{t["label"]}">{label}</text>'
            f'<text x="{w - 14}" y="20.5" text-anchor="end" font-family="{FONT_MONO}" font-size="12.5" font-weight="600" fill="{t["value"]}">{val}</text>'
            f"</g>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="540" height="36" viewBox="0 0 540 36" '
        f'role="img" aria-label="GitHub public stats: {commits} commits, {repos} repos, {contribs} contributions">\n'
        f"  <title>GitHub public stats</title>\n"
        f"  {''.join(chips)}\n"
        f"</svg>\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-json", help="Read GraphQL response from a local JSON file")
    parser.add_argument("--out-dir", default="assets", help="Output directory for SVG files")
    args = parser.parse_args()

    if args.input_json:
        raw = Path(args.input_json).read_text(encoding="utf-8-sig")
        data = json.loads(raw)
    else:
        token = os.environ.get("GITHUB_TOKEN")
        login = os.environ.get("GITHUB_USER", "ro-boduck")
        if not token:
            print("Missing GITHUB_TOKEN environment variable", file=sys.stderr)
            return 1
        data = fetch_graphql(login, token)

    user = data["data"]["user"]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for theme_name in ("dark", "light"):
        (out_dir / f"stats-strip-{theme_name}.svg").write_text(
            build_strip_svg(user, theme_name), encoding="utf-8"
        )

    print(f"Generated Eva micro-stats strips in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
