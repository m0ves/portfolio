#!/usr/bin/env python3
"""Verify the independent showcase cases and their local HTML references.

Run from any directory. This is a static release gate, not a browser/CAD test.
"""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    "web/forma-configurator",
    "web/strata-atlas",
    "engineering/parametric-enclosure",
    "engineering/parametric-workshop",
    "web/lighting-lab",
    "web/operations-studio",
    "engineering/parametric-fixture",
    "engineering/parametric-retail",
)
ENTRY_PAGES = ("index.html", "web/index.html", "engineering/index.html")


class References(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []
    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if value and name in ("href", "src", "poster", "action"):
                self.urls.append(value)


def check() -> dict:
    fail = []
    checked = 0
    scripts = 0
    cases = []
    for case in CASES:
        directory = ROOT / case
        pages = list(directory.rglob("*.html"))
        if not (directory / "index.html").is_file():
            fail.append(f"Missing entry: {case}/index.html")
        if not (directory / "README.md").is_file():
            fail.append(f"Missing case README: {case}")
        for script in sorted(directory.rglob("*")):
            if script.is_file() and script.suffix in {".js", ".mjs"}:
                if any(c in script.parts for c in ("node_modules", ".venv", "vendor")):
                    continue
                result = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
                scripts += 1
                if result.returncode:
                    fail.append(f"Syntax: {script.relative_to(ROOT)}: {result.stderr[:300]}")
        cases.append({"path": case, "pages": len(pages)})
    pages = [ROOT / p for p in ENTRY_PAGES]
    pages.extend(p for case in CASES for p in (ROOT / case).rglob("*.html"))
    for page in pages:
        if not page.is_file():
            continue
        parser = References()
        parser.feed(page.read_text(encoding="utf-8"))
        for ref in parser.urls:
            url = urlsplit(ref)
            if url.scheme or url.netloc or not url.path:
                continue
            if url.path.startswith("/"):
                fail.append(f"Root-absolute reference unsupported on project Pages: {page.relative_to(ROOT)}: {ref}")
                continue
            path = (page.parent / unquote(url.path)).resolve()
            if not path.is_relative_to(ROOT):
                fail.append(f"Reference escapes repository: {page.relative_to(ROOT)}: {ref}")
                continue
            if path.is_dir():
                path /= "index.html"
            checked += 1
            if not path.is_file():
                fail.append(f"Missing reference: {page.relative_to(ROOT)}: {ref}")
    return {"ok": not fail, "cases": cases, "html_local_references": checked, "js_syntax_files": scripts, "failures": fail}

if __name__ == "__main__":
    report = check()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)
