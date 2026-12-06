#!/usr/bin/env python3
"""Relocate two historical UI revisions without copying shared binary assets.

Run from any directory: python design/archives/build_archives.py
Only writes web/experiments/ and design/archives/manifest.json.
"""
from __future__ import annotations

import hashlib
import json
import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]
CATEGORIES = ("web", "engineering", "automation", "ai", "robotics", "media")
SNAPSHOTS = (
    ("studio-atlas", "6f9e87b83ad6608bc1045b5af13a480de442a014", ["index.html", "site.css", "site.js"]),
    ("multiverse", "fd41d6329e563393961cac3f3b40732bac9a2f98", [
        "index.html", "site.css", "site.js", "shared/common.css", "shared/common.js",
        *[f"{category}/{name}" for category in CATEGORIES for name in ("index.html", "style.css", "app.js")],
        "robotics/kinematics.mjs",
    ]),
)
ATTRIBUTE = re.compile(r"(?P<key>\b(?:href|src|poster)\s*=\s*)(?P<quote>[\"'])(?P<url>[^\"']*)(?P=quote)", re.I)
CSS_URL = re.compile(r"url\(\s*(?P<quote>[\"']?)(?P<url>[^)'\"]+)(?P=quote)\s*\)")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def relocated_url(url: str, source: str, target: str, archived: dict[str, str]) -> str:
    parsed = urlsplit(url)
    if not parsed.path or parsed.scheme or parsed.netloc or parsed.path.startswith("/"):
        return url
    original = posixpath.normpath(posixpath.join(posixpath.dirname(source), parsed.path))
    if original == ".":
        original = ""
    directory_index = posixpath.join(original, "index.html")
    if original in archived:
        destination = archived[original]
    elif directory_index in archived:
        destination = posixpath.dirname(archived[directory_index])
    else:
        destination = original
    relative = posixpath.relpath(destination or ".", posixpath.dirname(target))
    if parsed.path.endswith("/"):
        relative = relative.rstrip("/") + "/"
    return urlunsplit(("", "", relative, parsed.query, parsed.fragment))


def rewrite_static(text: str, source: str, target: str, archived: dict[str, str]) -> str:
    def attribute(match: re.Match[str]) -> str:
        return match["key"] + match["quote"] + relocated_url(match["url"], source, target, archived) + match["quote"]
    def css(match: re.Match[str]) -> str:
        return "url(" + match["quote"] + relocated_url(match["url"].strip(), source, target, archived) + match["quote"] + ")"
    if source.endswith(".html"):
        text = ATTRIBUTE.sub(attribute, text)
    if source.endswith((".css", ".html")):
        text = CSS_URL.sub(css, text)
    return text


def rewrite_runtime(text: str, name: str, source: str) -> str:
    if name == "studio-atlas" and source == "site.js":
        text = replace_once(text, "const caseRoot = 'engineering/parametric-tank-generator/';", "const caseRoot = '../../../engineering/parametric-tank-generator/';")
        text = text.replace("`assets/", "`../../../assets/")
        text = replace_once(text, "import('./assets/vendor/model-viewer.min.js')", "import('../../../assets/vendor/model-viewer.min.js')")
        text = replace_once(text, "$('#web-open').href = project.path;", "$('#web-open').href = '../../../' + project.path;")
        text = replace_once(text, "webPreview.src = project.path;", "webPreview.src = '../../../' + project.path;")
    if name == "multiverse" and source == "engineering/app.js":
        text = text.replace("`parametric-tank-generator/", "`../../../../engineering/parametric-tank-generator/")
        text = text.replace("`../assets/", "`../../../../assets/")
        text = replace_once(text, "import('../assets/vendor/model-viewer.min.js')", "import('../../../../assets/vendor/model-viewer.min.js')")
    if name == "multiverse" and source == "web/app.js":
        assert text.count("`../${data.path}/`") == 2
        text = text.replace("`../${data.path}/`", "`../../../../${data.path}/`")
    if name == "multiverse" and source == "shared/common.js":
        text = replace_once(text,
            "https://m0ves.github.io/portfolio/${category === 'home' ? '' : category + '/'}",
            "${new URL(category === 'home' ? '' : category + '/', base).href}")
    return text


def current_editorial_direction(text: str, name: str, source: str) -> str:
    """Keep the old visual design, respect the owner's current public naming."""
    if name != "multiverse":
        return text
    text = text.replace("ШТУРМАН", "MOTION").replace("Штурман", "Motion Study")
    text = text.replace("shturman", "motionstudy")
    if source == "shared/common.js":
        text = text.replace("Инструменты и локальные модели", "Интерактивная схема задачи")
    if source == "ai/index.html":
        text = text.replace("интерактивная концепция локальной агентной среды", "архивный интерактивный прототип агентной схемы")
        text = text.replace("Локальные модели / агентные системы", "Агентные схемы / дизайн-эксперимент")
        text = text.replace('<span class="n-concept">Концепт</span>', '<span class="n-concept">Архивный прототип</span>')
        text = text.replace("Проектируемые системы", "Идеи интерфейсов")
        text = text.replace("<h3>Локальный сервер</h3><p>Модели, память, хранилище и доступ с нескольких устройств.</p>", "<h3>Схема задачи</h3><p>Визуальный прототип маршрута: входные данные, инструменты и проверка результата.</p>")
    if source == "automation/app.js":
        text = text.replace("Локальный AI", "Агентные схемы").replace("Локальные AI-системы", "Агентные инструменты")
        text = text.replace("локальные модели", "агентные схемы").replace("Выделяем интерес к локальным моделям и инфраструктуре.", "Выделяем интерес к маршруту задачи и проверке результата.")
    if source.startswith("robotics/"):
        text = text.replace("Plotter Lab", "Кинематика / 2R-механизм").replace("plotter-", "kinematics-")
        text = text.replace("Траектории, кинематика и подготовка движения для небольшого рисующего механизма.", "Траектории и идеальная кинематика двухзвенного механизма в интерактивной схеме.")
    return text


def build() -> None:
    # Other snapshots (for example Orbital, captured before publication) have their
    # own source and builder. Rebuilding the two Git revisions must retain them.
    manifest_path = ROOT / "design/archives/manifest.json"
    preserved = []
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text())
        generated_names = {name for name, _, _ in SNAPSHOTS}
        preserved = [entry for entry in existing.get("snapshots", []) if entry["name"] not in generated_names]
    manifest = {"format": 1, "policy": "Historical HTML/CSS/JS; shared root assets, fonts, original demos and CAD case; current editorial naming.", "snapshots": []}
    for name, revision, files in SNAPSHOTS:
        prefix = f"web/experiments/{name}"
        archived = {source: f"{prefix}/{source}" for source in files}
        entry = {"name": name, "source_commit": revision, "entry": f"{prefix}/", "files": []}
        for source in files:
            original = subprocess.check_output(["git", "show", f"{revision}:{source}"], cwd=ROOT, text=True)
            target = archived[source]
            text = rewrite_static(original, source, target, archived)
            text = rewrite_runtime(text, name, source)
            text = current_editorial_direction(text, name, source)
            output = ROOT / target
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text)
            entry["files"].append({"source": source, "target": target, "source_sha256": sha256(original), "relocated_sha256": sha256(text), "bytes": len(text.encode())})
        manifest["snapshots"].append(entry)
    manifest["snapshots"].extend(preserved)
    (ROOT / "design/archives/manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(f"Created {sum(len(entry['files']) for entry in manifest['snapshots'])} text files; no binary assets copied.")


if __name__ == "__main__":
    build()
