#!/usr/bin/env python3
"""Archive the captured v3 home exhibition without touching V1/V2 or current home.

python design/archives/build_orbital.py --source /path/to/v3-orbital-snapshot
Only writes web/experiments/orbital/{index.html,site.css,site.js} and manifest.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from build_archives import ROOT, replace_once, rewrite_static, sha256

FILES = ("index.html", "site.css", "site.js")
PREFIX = "web/experiments/orbital"


def relocate(original: str, source: str) -> str:
    archived = {name: f"{PREFIX}/{name}" for name in FILES}
    text = rewrite_static(original, source, archived[source], archived)
    if source == "index.html":
        text = replace_once(text, "<title>m0ves — форма, код, инженерия</title>", "<title>Orbital / пространственная выставка — m0ves</title>")
        text = replace_once(text,
            'content="Евгений Молдованов. Пространственная выставка проектов: веб-дизайн, CAD, 3D-графика и автоматизация. Исследуйте объекты и открывайте самостоятельные кейсы."',
            'content="Orbital — архив третьей версии портфолио Евгения Молдованова. Авторский веб-эксперимент: полноэкранная пространственная выставка семи объектов."')
        text = replace_once(text, 'content="m0ves — объекты, интерфейсы, системы"', 'content="Orbital / пространственная выставка"')
        text = replace_once(text,
            'content="Авторское портфолио Евгения Молдованова. Дизайн, код и инженерия в одной интерактивной выставке."',
            'content="Архив авторского веб-эксперимента: семь интерактивных объектов и переходы к самостоятельным проектам."')
        text = replace_once(text,
            '<footer class="exhibit-footer"><span>Исследуйте в своём порядке</span><span>Реальные кейсы и авторские концепты</span>',
            '<footer class="exhibit-footer"><span>Исследуйте в своём порядке</span><span>Реальные кейсы и авторские концепты</span><a class="archive-current" href="../../../">Текущее портфолио</a>')
        text = replace_once(text,
            '<p class="about-archive">Предыдущие версии этого сайта сохранены в <a href="../../">галерее веб-дизайна</a>.</p>',
            '<p class="about-archive">Orbital сохранён как авторский веб-эксперимент. <a href="../../../">Текущее портфолио</a> · <a href="../../../web/">Все веб-эксперименты</a>.</p>')
    elif source == "site.js":
        assert len(re.findall(r"\bhref:'[^']+'", text)) == 7
        text = re.sub(r"\bhref:'([^']+)'", lambda match: "href:'../../../" + match.group(1) + "'", text)
        text = text.replace("poster:'assets/", "poster:'../../../assets/")
        text = replace_once(text,
            "location.replace(`web/experiments/studio-atlas/?view=${legacy}`)",
            "location.replace(`../../../web/experiments/studio-atlas/?view=${legacy}`)")
        text = replace_once(text, "import('./shared/orbit-scene.js')", "import('../../../shared/orbit-scene.js')")
        text = replace_once(text, "Семь работ, которые можно открыть и попробовать.", "Восемь работ, которые можно открыть и попробовать.")
        # The history/hash handler intentionally stays relative to this archive.
        assert "history.replaceState(null,'',`#${p.id}`)" in text
    elif source == "site.css":
        text += "\n/* Archive-only return link; the original exhibition remains unchanged. */\n.exhibit-footer .archive-current{white-space:nowrap}\n@media(max-width:700px){.exhibit-footer>span:first-child{display:none}.exhibit-footer .archive-current{margin-left:0}}\n"
    assert "<base " not in text
    return text


def build(source_root: Path) -> None:
    source_root = source_root.resolve()
    for source in FILES:
        if not (source_root / source).is_file():
            raise SystemExit(f"Missing snapshot file: {source_root / source}")
    manifest_path = ROOT / "design/archives/manifest.json"
    manifest = json.loads(manifest_path.read_text())
    entry = {
        "name": "orbital",
        "source_kind": "captured_workspace_snapshot",
        "source_snapshot": source_root.name,
        "entry": f"{PREFIX}/",
        "scope": "V3 fullscreen home exhibition only; shared root engine, assets, fonts and current standalone case pages.",
        "files": [],
    }
    for source in FILES:
        original = (source_root / source).read_text()
        text = relocate(original, source)
        target = f"{PREFIX}/{source}"
        output = ROOT / target
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text)
        entry["files"].append({"source": source, "target": target, "source_sha256": sha256(original), "relocated_sha256": sha256(text), "bytes": len(text.encode())})
    manifest["snapshots"] = [snapshot for snapshot in manifest["snapshots"] if snapshot["name"] != "orbital"] + [entry]
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print("Archived Orbital: 3 text files, no copied models, STEP, renders, fonts or vendor modules. V1/V2 unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Directory containing the captured v3 index.html, site.css and site.js")
    build(parser.parse_args().source)
