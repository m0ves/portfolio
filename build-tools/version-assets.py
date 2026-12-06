#!/usr/bin/env python3
"""Version local CSS/JS links on the current portfolio pages.

Run:   python build-tools/version-assets.py
Check: python build-tools/version-assets.py --check

The version is the first 12 bytes of the SHA-256 digest of the complete asset,
encoded as 24 hexadecimal characters. Existing query parameters are preserved.
Only the nine explicitly listed HTML pages can be changed. Archived experiments,
the five original demos, CSS/JS source files and binary assets are not modified.
"""
from __future__ import annotations

import argparse
import hashlib
import html
from pathlib import Path
import re
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parents[1]
PAGES = (
    "index.html",
    "web/index.html",
    "visual/index.html",
    "engineering/index.html",
    "engineering/cubesat/index.html",
    "automation/index.html",
    "ai/index.html",
    "robotics/index.html",
    "media/index.html",
)
TAG = re.compile(r"<(script|link)\b[^>]*>", re.IGNORECASE)
ATTRIBUTE = re.compile(
    r"(?P<prefix>\b(?P<name>src|href)\s*=\s*)(?P<quote>[\"'])(?P<url>[^\"']*)(?P=quote)",
    re.IGNORECASE,
)


def versioned_page(page: Path, assets: dict[Path, str]) -> tuple[str, int]:
    text = page.read_text(encoding="utf-8")
    references = 0

    def replace_tag(match: re.Match[str]) -> str:
        attribute_name = "src" if match[1].lower() == "script" else "href"

        def replace_attribute(attribute: re.Match[str]) -> str:
            nonlocal references
            if attribute["name"].lower() != attribute_name:
                return attribute[0]
            parsed = urlsplit(html.unescape(attribute["url"]))
            if parsed.scheme or parsed.netloc or not parsed.path:
                return attribute[0]
            if Path(parsed.path).suffix.lower() not in {".css", ".js", ".mjs"}:
                return attribute[0]
            if parsed.path.startswith("/"):
                raise ValueError(f"Use a relative asset path in {page.relative_to(ROOT)}: {parsed.path}")
            asset = (page.parent / unquote(parsed.path)).resolve()
            asset.relative_to(ROOT)
            if not asset.is_file():
                raise FileNotFoundError(f"Missing asset in {page.relative_to(ROOT)}: {parsed.path}")
            if asset not in assets:
                assets[asset] = hashlib.sha256(asset.read_bytes()).digest()[:12].hex()
            query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True) if key != "v"]
            query.append(("v", assets[asset]))
            url = urlunsplit(("", "", parsed.path, urlencode(query), parsed.fragment))
            references += 1
            return attribute["prefix"] + attribute["quote"] + html.escape(url, quote=True) + attribute["quote"]

        return ATTRIBUTE.sub(replace_attribute, match[0])

    return TAG.sub(replace_tag, text), references


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report stale versions without modifying files.")
    args = parser.parse_args()
    assets: dict[Path, str] = {}
    updates: list[tuple[Path, str]] = []
    references = 0
    for name in PAGES:
        page = ROOT / name
        updated, count = versioned_page(page, assets)
        references += count
        if updated != page.read_text(encoding="utf-8"):
            updates.append((page, updated))
    if args.check:
        if updates:
            print("Stale asset versions: " + ", ".join(str(page.relative_to(ROOT)) for page, _ in updates))
            return 1
        print(f"Current: {len(PAGES)} pages, {references} references, {len(assets)} assets.")
        return 0
    for page, updated in updates:
        page.write_text(updated, encoding="utf-8")
    print(f"Updated {len(updates)} pages; versioned {references} references to {len(assets)} assets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
