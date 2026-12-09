"""Generate Shields.io Endpoint JSON badges from real GitHub Release download counts."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

OWNER = "oscarlosu-lab"
USBANYWHERE_SUITE = {
    "USBAnywhere",
    "USBAnywhere-Server",
    "USBAnywhere-Android",
    "USBAnywhere-Downloads",
    "SnakeUSBIP",
}
XBOX_SUITE = {"xenonstream", "greenlight"}


def gh_get_json(url: str, token: str | None) -> list | dict:
    """Fetch JSON from GitHub REST API with optional bearer token."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "oscarlosu-lab-stats-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_count(total: int) -> str:
    """Format download count cleanly for Shields.io badges."""
    if total >= 1000:
        return f"{total / 1000:.1f}k"
    return str(total)


def fetch_repo_downloads(owner: str, repo: str, token: str | None) -> int:
    """Sum release asset download_count across all pages for a single repo."""
    total = 0
    page = 1
    while True:
        url = f"https://api.github.com/repos/{owner}/{repo}/releases?per_page=100&page={page}"
        try:
            releases = gh_get_json(url, token)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 404, 451):
                break
            raise
        if not releases:
            break
        for rel in releases:
            for asset in rel.get("assets", []):
                total += int(asset.get("download_count", 0))
        if len(releases) < 100:
            break
        page += 1
    return total


def write_badge(path: Path, label: str, count: int, color: str) -> None:
    """Write a Shields.io endpoint JSON file (UTF-8 without BOM)."""
    payload = {
        "schemaVersion": 1,
        "label": label,
        "message": format_count(count),
        "color": color,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repos: list[str] = []
    page = 1
    while True:
        url = f"https://api.github.com/users/{OWNER}/repos?per_page=100&page={page}"
        batch = gh_get_json(url, token)
        if not batch:
            break
        for item in batch:
            if not item.get("private", False):
                repos.append(item["name"])
        if len(batch) < 100:
            break
        page += 1

    all_total = 0
    usb_total = 0
    xbox_total = 0

    for name in sorted(repos):
        dl = fetch_repo_downloads(OWNER, name, token)
        all_total += dl
        if name in USBANYWHERE_SUITE:
            usb_total += dl
        if name in XBOX_SUITE:
            xbox_total += dl

    badges_dir = Path(__file__).resolve().parent.parent / "badges"
    badges_dir.mkdir(parents=True, exist_ok=True)
    write_badge(badges_dir / "all-repos.json", "Total Downloads", all_total, "10b981")
    write_badge(badges_dir / "usbanywhere-suite.json", "USBAnywhere Suite", usb_total, "0ea5e9")
    write_badge(badges_dir / "xbox-suite.json", "Xbox Suite", xbox_total, "107c10")

    print(f"BADGES_OK all={all_total} ({format_count(all_total)}) usb={usb_total} ({format_count(usb_total)}) xbox={xbox_total} ({format_count(xbox_total)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
