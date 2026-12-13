"""Choose where the app installs the wbsae package from, for every user (pyproject.toml + uv.lock).

    uv run python scripts/set_wbsae_source.py wheel [SOURCE]       bundled wheel in vendor/ (default)
    uv run python scripts/set_wbsae_source.py url URL               a wheel on the web (GitHub release)
    uv run python scripts/set_wbsae_source.py git URL --tag v1.0.0  a tagged commit of a git repository
    uv run python scripts/set_wbsae_source.py pypi                  the wbsae release on PyPI
    uv run python scripts/set_wbsae_source.py show

wheel  builds the wheel from SOURCE (default ../sae_new/Python) into vendor/. Works offline and for
       anyone who has the app folder. Use it until wbsae is published.
url    e.g. https://github.com/ORG/REPO/releases/download/v1.0.0/wbsae-1.0.0-py3-none-any.whl;
       users need internet but not git.
git    e.g. https://github.com/ORG/REPO --tag v1.0.0 (--subdirectory Python by default); users need
       git installed, which many Windows computers do not have; prefer url for users.
pypi   once wbsae is on PyPI: removes the override.

Each mode pins the exact build in uv.lock. Commit pyproject.toml, uv.lock (and vendor/) together.
For your own work on the package, do not use this: put the source folder in wbsae_source.txt
(see README); the launcher then installs your source code on top, on your computer only.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
PP = APP / "pyproject.toml"
LINE = re.compile(r"^wbsae = \{.*\}\s*$", re.M)


def _set(spec: str | None, version: str | None = None) -> None:
    t = PP.read_text(encoding="utf-8")
    if "[tool.uv.sources]" not in t:
        t = t.rstrip() + "\n\n[tool.uv.sources]\n"
    if LINE.search(t):
        t = LINE.sub(spec, t) if spec else LINE.sub("", t)
    elif spec:
        t = t.replace("[tool.uv.sources]\n", f"[tool.uv.sources]\n{spec}\n", 1)
    if version:
        t = re.sub(r'"wbsae==[^"]+"', f'"wbsae=={version}"', t)
    PP.write_text(t, encoding="utf-8")
    subprocess.run(["uv", "lock"], cwd=APP, check=True)


def wheel(src: Path) -> None:
    if not (src / "pyproject.toml").exists():
        sys.exit(f"wbsae source not found: {src}")
    version = re.search(r'^version\s*=\s*"([^"]+)"', (src / "pyproject.toml").read_text(), re.M).group(1)
    vendor = APP / "vendor"
    vendor.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["uv", "build", "--wheel", "-o", tmp, str(src)], check=True)
        whl = next(Path(tmp).glob("wbsae-*.whl"))
        for old in vendor.glob("wbsae-*.whl"):
            old.unlink()
        shutil.copy2(whl, vendor / whl.name)
    _set(f'wbsae = {{ path = "vendor/{whl.name}" }}', version)
    print(f"wbsae {version}: vendor/{whl.name}, built from {src}")


def show() -> None:
    m = LINE.search(PP.read_text(encoding="utf-8"))
    print(m.group(0) if m else "wbsae from PyPI (no override)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="mode", required=True)
    w = sp.add_parser("wheel")
    w.add_argument("source", nargs="?", default=str(APP.parent / "sae_new" / "Python"))
    u = sp.add_parser("url")
    u.add_argument("url")
    g = sp.add_parser("git")
    g.add_argument("url")
    ref = g.add_mutually_exclusive_group(required=True)
    ref.add_argument("--tag")
    ref.add_argument("--rev")
    g.add_argument("--subdirectory", default="Python")
    sp.add_parser("pypi")
    sp.add_parser("show")
    a = ap.parse_args()
    if a.mode == "wheel":
        wheel(Path(a.source).resolve())
    elif a.mode == "url":
        _set(f'wbsae = {{ url = "{a.url}" }}')
    elif a.mode == "git":
        kind, val = ("tag", a.tag) if a.tag else ("rev", a.rev)
        sub = f', subdirectory = "{a.subdirectory}"' if a.subdirectory else ""
        _set(f'wbsae = {{ git = "{a.url}"{sub}, {kind} = "{val}" }}')
    elif a.mode == "pypi":
        _set(None)
    show()
    if a.mode != "show":
        print("uv.lock updated. Next: uv sync, uv run pytest; commit pyproject.toml, uv.lock and vendor/.")


if __name__ == "__main__":
    main()
