#!/usr/bin/env python3
"""Fetch WakaTime last_7_days stats (languages & AI coding summary) and update README.md."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

API_URL = "https://wakatime.com/api/v1/users/current/stats/last_7_days"
README_PATH = os.environ.get("README_PATH", "README.md")
BAR_WIDTH = 25


def make_bar(percent: float, width: int = BAR_WIDTH) -> str:
    percent = max(0.0, min(100.0, percent))
    exact = percent / 100.0 * width
    full = int(exact)
    rem = exact - full
    has_half = 1 if (full < width and rem >= 0.35) else 0
    empty = width - full - has_half
    return "🟩" * full + ("🟨" if has_half else "") + "⬜" * empty


def format_row(label: str, metric: str, percent: float) -> str:
    bar = make_bar(percent)
    return f"{label:<14} {metric:<16} {bar}  {percent:05.2f} %"


def fetch_stats(token: str) -> dict:
    req = urllib.request.Request(
        API_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "gooin-waka-readme/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return payload.get("data", {})
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"WakaTime API HTTP {exc.code}: {body}") from exc


def build_section(data: dict) -> str:
    total = data.get("human_readable_total_including_other_language") or data.get("human_readable_total") or "0 mins"
    daily = data.get("human_readable_daily_average_including_other_language") or data.get("human_readable_daily_average") or "0 mins"
    sessions = data.get("ai_sessions", 0)
    prompts = data.get("ai_prompt_events_total", 0)

    summary = (
        f"> ⏱️ **Last 7 Days:** {total} · **Daily Avg:** {daily} · "
        f"🤖 **AI Sessions:** {sessions} · 💬 **Prompts:** {prompts}"
    )

    lines: list[str] = ["Languages:"]
    langs = [x for x in data.get("languages", []) if x.get("name") != "Other"]
    if not langs:
        langs = data.get("languages", [])
    for item in langs[:5]:
        lines.append(format_row(item["name"][:14], item["text"], float(item.get("percent", 0))))

    ai_add = int(data.get("ai_additions") or 0)
    human_add = int(data.get("human_additions") or 0)
    total_add = ai_add + human_add
    categories = {c.get("name"): c for c in data.get("categories", [])}
    ai_cat = categories.get("AI Coding")

    if ai_cat or total_add > 0:
        lines.extend(["", "AI Coding vs Manual:"])
        if ai_cat:
            lines.append(format_row("AI Coding", ai_cat["text"], float(ai_cat.get("percent", 0))))
        if total_add > 0:
            ai_pct = ai_add / total_add * 100.0
            human_pct = human_add / total_add * 100.0
            lines.append(format_row("AI Lines", f"{ai_add:,} lines", ai_pct))
            lines.append(format_row("Human Lines", f"{human_add:,} lines", human_pct))

    block = "\n".join(lines)
    return f"<!--START_SECTION:waka-->\n\n{summary}\n\n```txt\n{block}\n```\n\n<!--END_SECTION:waka-->"


def update_readme(section: str) -> bool:
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(r"<!--START_SECTION:waka-->.*?<!--END_SECTION:waka-->", re.DOTALL)
    if not pattern.search(content):
        raise RuntimeError("Markers <!--START_SECTION:waka--> / <!--END_SECTION:waka--> not found in README.md")

    updated = pattern.sub(section, content, count=1)
    if updated == content:
        return False

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(updated)
    return True


def main() -> int:
    token = os.environ.get("WAKATIME_API_KEY", "").strip()
    if not token:
        print("Error: WAKATIME_API_KEY environment variable is empty.", file=sys.stderr)
        return 1

    data = fetch_stats(token)
    section = build_section(data)
    changed = update_readme(section)
    print("README.md updated." if changed else "README.md already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
