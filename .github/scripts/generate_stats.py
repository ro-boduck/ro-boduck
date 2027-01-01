"""Generate dual-theme fastfetch + btop TUI telemetry SVGs from live GitHub GraphQL data.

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
        "title": "#89a6ca",
        "key": "#89a6ca",
        "val": "#dfeaf3",
        "muted": "#6e82a3",
        "accent": "#e5484d",
        "track": "#1b2336",
        "bars": ["#e5484d", "#dfeaf3", "#89a6ca", "#3b5fa3"],
    },
    "light": {
        "bg": "#ffffff",
        "panel": "#f4f7fb",
        "border": "#c6d4e4",
        "title": "#3b5fa3",
        "key": "#3b5fa3",
        "val": "#171d2c",
        "muted": "#536582",
        "accent": "#a10330",
        "track": "#dde6f0",
        "bars": ["#a10330", "#171d2c", "#3b5fa3", "#6a88b8"],
    },
}

FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"

PROFILE_ROWS = [
    ("name", "Maliqy Tritata Numurti"),
    ("edu", "Universitas Udayana, CS (GPA 3.8/4.0)"),
    ("work", "PT Tirtamakmur Wisesa Abadi / PERATIN"),
    ("focus", "agentic ai, full-stack web, appsec"),
    ("langs", "Indonesian (native), English (fluent)"),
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


def fmt_bytes(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} MB"
    if n >= 1_000:
        return f"{round(n / 1_000):,} KB"
    return f"{n} B"


def compute_languages(nodes: list[dict]) -> tuple[list[dict], int]:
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
        return [], 0

    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    top = []
    for name, size in ordered[:4]:
        top.append({"name": name, "size": size, "pct": size * 100.0 / grand})
    return top, len(ordered)


def pane_box(x: int, y: int, w: int, h: int, title: str, t: dict) -> str:
    title_text = html.escape(title)
    title_w = len(title) * 7.6 + 16
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="1"/>'
        f'<rect x="{x + 12}" y="{y - 7}" width="{title_w:.1f}" height="14" fill="{t["bg"]}"/>'
        f'<text x="{x + 20}" y="{y + 4}" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" fill="{t["title"]}">{title_text}</text>'
    )


def build_tui_panel(user: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    cc = user["contributionsCollection"]
    commits = f"{int(cc['totalCommitContributions']):,}"
    repos = f"{int(user['repositories']['totalCount']):,}"
    contribs = f"{int(cc['contributionCalendar']['totalContributions']):,}"
    prs = f"{int(cc['totalPullRequestContributions']):,}"
    top_langs, lang_count = compute_languages(user["repositories"]["nodes"])

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="372" viewBox="0 0 640 372" '
        f'role="img" aria-label="Maliqy Tritata Numurti TUI profile telemetry panel">',
        f"  <title>Maliqy Tritata Numurti TUI profile telemetry</title>",
        f'  <rect width="640" height="372" fill="{t["bg"]}"/>',
    ]

    # Pane 1: fastfetch-style profile specs (y=12..148)
    parts.append(pane_box(8, 12, 624, 134, "profile", t))
    for idx, (k, v) in enumerate(PROFILE_ROWS):
        ry = 40 + idx * 22
        parts.append(
            f'<text x="26" y="{ry}" font-family="{FONT_MONO}" font-size="12" fill="{t["key"]}">{html.escape(k)}</text>'
            f'<text x="98" y="{ry}" font-family="{FONT_MONO}" font-size="12" fill="{t["val"]}">{html.escape(v)}</text>'
        )

    # Pane 2: GitHub live telemetry (y=162..224)
    parts.append(pane_box(8, 162, 624, 62, "github telemetry (12 mo)", t))
    stats = [
        ("commits", commits, 26),
        ("repos", repos, 182),
        ("contributions", contribs, 314),
        ("pull requests", prs, 492),
    ]
    for idx, (label, value, sx) in enumerate(stats):
        val_col = t["accent"] if label == "contributions" else t["val"]
        parts.append(
            f'<text x="{sx}" y="188" font-family="{FONT_MONO}" font-size="11" fill="{t["muted"]}">{html.escape(label)}</text>'
            f'<text x="{sx}" y="210" font-family="{FONT_MONO}" font-size="16" font-weight="700" fill="{val_col}">{html.escape(value)}</text>'
        )

    # Pane 3: btop-style real language distribution (y=240..364)
    pane_title = f"languages ({lang_count} across public source)"
    parts.append(pane_box(8, 240, 624, 124, pane_title, t))
    segs = 28
    seg_w = 8
    seg_gap = 3
    bar_x = 132
    for idx, lang in enumerate(top_langs):
        ry = 272 + idx * 24
        filled = max(1, round(segs * lang["pct"] / 100.0))
        bar_col = t["bars"][idx % len(t["bars"])]
        parts.append(
            f'<text x="26" y="{ry}" font-family="{FONT_MONO}" font-size="12" fill="{t["val"]}">{html.escape(lang["name"])}</text>'
        )
        for s in range(segs):
            bx = bar_x + s * (seg_w + seg_gap)
            fill = bar_col if s < filled else t["track"]
            parts.append(f'<rect x="{bx}" y="{ry - 10}" width="{seg_w}" height="10" rx="1.5" fill="{fill}"/>')
        pct_str = f"{lang['pct']:5.1f}%"
        size_str = fmt_bytes(lang["size"])
        parts.append(
            f'<text x="518" y="{ry}" text-anchor="end" font-family="{FONT_MONO}" font-size="12" font-weight="600" fill="{t["val"]}">{html.escape(pct_str)}</text>'
            f'<text x="614" y="{ry}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{t["muted"]}">{html.escape(size_str)}</text>'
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

    print(f"Generated TUI telemetry SVGs in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
