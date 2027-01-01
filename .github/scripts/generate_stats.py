"""Generate dual-theme TUI telemetry SVGs from live GitHub GraphQL data.

Color tokens sampled directly from the Neon Genesis Evangelion profile banner:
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
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
      }
    }
    repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      totalCount
      nodes {
        name
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
            }
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "panel": "#111622",
        "border": "#27324a",
        "rule": "#1e273a",
        "title": "#89a6ca",
        "key": "#89a6ca",
        "val": "#dfeaf3",
        "muted": "#7b91b2",
        "track": "#1b2336",
        "bars": ["#e5484d", "#dfeaf3", "#89a6ca", "#3b5fa3"],
    },
    "light": {
        "bg": "#ffffff",
        "panel": "#f4f7fb",
        "border": "#c6d4e4",
        "rule": "#d7e2ee",
        "title": "#3b5fa3",
        "key": "#3b5fa3",
        "val": "#171d2c",
        "muted": "#536582",
        "track": "#dde6f0",
        "bars": ["#a10330", "#171d2c", "#3b5fa3", "#6a88b8"],
    },
}

FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"

PROFILE_ROWS = [
    ("Name", "Maliqy Tritata Numurti"),
    ("Role", "AI software developer and CS student"),
    ("Focus", "Agentic workflows, full-stack web, app security"),
    ("Spoken", "Indonesian (native), English (fluent)"),
]


def fetch_graphql(login: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "maliqy-tui-telemetry",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data


def compute_languages(nodes: list[dict]) -> list[dict]:
    totals: dict[str, int] = {}
    for repo in nodes:
        edges = (repo.get("languages") or {}).get("edges") or []
        for edge in edges:
            size = int(edge.get("size") or 0)
            name = (edge.get("node") or {}).get("name")
            if name and size > 0:
                totals[name] = totals.get(name, 0) + size

    grand = sum(totals.values())
    if grand == 0:
        return []

    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    return [{"name": name, "pct": size * 100.0 / grand} for name, size in ordered[:4]]


def build_tui_panel(user: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    cc = user["contributionsCollection"]
    contribs = f"{int(cc['contributionCalendar']['totalContributions']):,}"
    commits = f"{int(cc['totalCommitContributions']):,}"
    repos = f"{int(user['repositories']['totalCount']):,}"
    prs = f"{int(cc['totalPullRequestContributions']):,}"
    top_langs = compute_languages(user["repositories"]["nodes"])

    # One outer 1px border (U28), shared x=24..616 edges (U25), 4px spacing scale (U18).
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="372" viewBox="0 0 640 372" '
        'role="img" aria-label="Maliqy Tritata Numurti profile summary, GitHub activity, and top languages">',
        "  <title>Maliqy Tritata Numurti profile summary and GitHub activity</title>",
        f'  <rect x="0.5" y="0.5" width="639" height="371" rx="4" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="1"/>',
    ]

    # Section 1: Profile specs (y=24..140, 24px row rhythm)
    parts.append(
        f'  <text x="24" y="32" font-family="{FONT_MONO}" font-size="12" font-weight="600" fill="{t["title"]}">Profile</text>'
    )
    for idx, (k, v) in enumerate(PROFILE_ROWS):
        ry = 60 + idx * 24
        parts.append(
            f'  <text x="24" y="{ry}" font-family="{FONT_MONO}" font-size="12" fill="{t["key"]}">{html.escape(k)}</text>'
            f'  <text x="104" y="{ry}" font-family="{FONT_MONO}" font-size="12" fill="{t["val"]}">{html.escape(v)}</text>'
        )

    # Hairline divider (U28)
    parts.append(f'  <line x1="24" y1="152" x2="616" y2="152" stroke="{t["rule"]}" stroke-width="1"/>')

    # Section 2: GitHub activity (12 mo), with Contributions leading visually (U23) in neutral ink (U29)
    parts.append(
        f'  <text x="24" y="176" font-family="{FONT_MONO}" font-size="12" font-weight="600" fill="{t["title"]}">GitHub activity (12 mo)</text>'
    )
    # Primary figure (contributions) at 20px bold; supporting counts at 14px medium
    parts.append(
        f'  <text x="24" y="200" font-family="{FONT_MONO}" font-size="11" fill="{t["muted"]}">Contributions</text>'
        f'  <text x="24" y="224" font-family="{FONT_MONO}" font-size="20" font-weight="700" fill="{t["val"]}">{html.escape(contribs)}</text>'
    )
    supporting = [
        ("Commits", commits, 200),
        ("Public repos", repos, 344),
        ("Pull requests", prs, 488),
    ]
    for label, value, sx in supporting:
        parts.append(
            f'  <text x="{sx}" y="200" font-family="{FONT_MONO}" font-size="11" fill="{t["muted"]}">{html.escape(label)}</text>'
            f'  <text x="{sx}" y="220" font-family="{FONT_MONO}" font-size="15" font-weight="600" fill="{t["val"]}">{html.escape(value)}</text>'
        )

    # Hairline divider (U28)
    parts.append(f'  <line x1="24" y1="244" x2="616" y2="244" stroke="{t["rule"]}" stroke-width="1"/>')

    # Section 3: Languages, square segments (U30), single percentage readout (U14), aligned to x=616 (U25)
    parts.append(
        f'  <text x="24" y="268" font-family="{FONT_MONO}" font-size="12" font-weight="600" fill="{t["title"]}">Top languages</text>'
    )
    segs = 36
    seg_w = 8
    seg_gap = 4
    bar_x = 124
    for idx, lang in enumerate(top_langs):
        ry = 296 + idx * 20
        filled = max(1, round(segs * lang["pct"] / 100.0))
        bar_col = t["bars"][idx % len(t["bars"])]
        parts.append(
            f'  <text x="24" y="{ry}" font-family="{FONT_MONO}" font-size="12" fill="{t["val"]}">{html.escape(lang["name"])}</text>'
        )
        for s in range(segs):
            bx = bar_x + s * (seg_w + seg_gap)
            fill = bar_col if s < filled else t["track"]
            parts.append(f'  <rect x="{bx}" y="{ry - 10}" width="{seg_w}" height="10" fill="{fill}"/>')
        pct_str = f"{lang['pct']:5.1f}%"
        parts.append(
            f'  <text x="616" y="{ry}" text-anchor="end" font-family="{FONT_MONO}" font-size="12" font-weight="600" fill="{t["val"]}">{html.escape(pct_str)}</text>'
        )

    parts.append("</svg>\n")
    return "\n".join(parts)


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
        (out_dir / f"tui-panel-{theme_name}.svg").write_text(
            build_tui_panel(user, theme_name), encoding="utf-8"
        )

    print(f"Generated cleaned TUI telemetry SVGs in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
