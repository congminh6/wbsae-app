"""Check the software and Python packages available for wbsae Studio."""
from __future__ import annotations

import argparse
import importlib
import json
import os
import shutil
import sys
from pathlib import Path


def command_version(command: str, args: list[str]) -> str:
    import subprocess

    found = shutil.which(command)
    if not found:
        return ""
    try:
        out = subprocess.run([found, *args], capture_output=True, text=True, timeout=20)
        text = (out.stdout or out.stderr).strip()
        return text.splitlines()[0] if text else "installed"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"version check failed: {exc}"


def python_check() -> dict:
    required = {
        "wbsae": "wbsae",
        "shiny": "shiny",
        "pandas": "pandas",
        "numpy": "numpy",
        "pyyaml": "yaml",
        "openpyxl": "openpyxl",
        "pyshp": "shapefile",
        "statsmodels": "statsmodels",
    }
    imports = {}
    for package, module in required.items():
        try:
            mod = importlib.import_module(module)
            imports[package] = getattr(mod, "__version__", "imported")
        except Exception as e:
            imports[package] = f"MISSING: {type(e).__name__}: {e}"

    return {
        "version": sys.version.split()[0],
        "executable": sys.executable,
        "wbsae": imports["wbsae"],
        "imports": imports,
        "python_ok": sys.version_info >= (3, 10)
            and all(not str(v).startswith("MISSING") for v in imports.values()),
    }


def r_check() -> dict:
    rscript = shutil.which("Rscript") or shutil.which("Rscript.exe")
    if not rscript:
        return {"installed": False, "found": False, "wbsae": "not checked"}
    import subprocess

    version = command_version(rscript, ["--version"])
    try:
        probe = subprocess.run(
            [rscript, "-e", "cat(requireNamespace('wbsae', quietly=TRUE))"],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"installed": True, "found": True, "version": version,
                "executable": rscript, "wbsae": "check failed", "error": str(exc)}
    if probe.returncode:
        return {"installed": True, "found": True, "version": version, "executable": rscript,
                "wbsae": "check failed", "error": (probe.stderr or probe.stdout).strip()
                or f"Rscript exited with status {probe.returncode}"}
    if probe.stdout.strip() not in ("TRUE", "FALSE"):
        return {"installed": True, "found": True, "version": version, "executable": rscript,
                "wbsae": "check failed", "error": "Unexpected output from Rscript."}
    return {
        "installed": True,
        "found": True,
        "version": version,
        "executable": rscript,
        "wbsae": "installed" if probe.stdout.strip() == "TRUE" else "not installed",
    }


def stata_check() -> dict:
    names = ("stata-mp", "stata-se", "stata", "stataic", "stata.exe", "StataMP-64.exe", "StataSE-64.exe")
    found = next((path for name in names if (path := shutil.which(name))), None)
    if not found:
        found = None
        candidates = []
        for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.path.join(os.environ["LOCALAPPDATA"], "Programs") if os.environ.get("LOCALAPPDATA") else None):
            if root and Path(root).is_dir():
                for base in sorted(Path(root).glob("Stata*")):
                    if base.is_dir():
                        candidates.extend(sorted(base.glob("Stata*.exe")))
        found = str(candidates[0]) if candidates else None
    if not found:
        return {"installed": False, "found": False, "sae": "not checked"}

    version = "installed"
    return {
        "installed": True,
        "found": True,
        "version": version,
        "executable": found,
        "sae": "run a Stata check for exact package version",
    }


def check() -> dict:
    return {"python": python_check(), "r": r_check(), "stata": stata_check()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--python-only", action="store_true",
                        help="Report optional R/Stata software without probing it")
    args = parser.parse_args()

    report = {
        "python": python_check(),
        "r": {"found": False, "wbsae": "skipped"} if args.python_only else r_check(),
        "stata": {"found": False, "sae": "skipped"} if args.python_only else stata_check(),
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        py = report["python"]
        print(f"Python: {py['version']} ({py['executable']})")
        print(f"wbsae: {py['wbsae']}")
        for name, value in py["imports"].items():
            print(f"  {name}: {value}")
        print("R:")
        print(json.dumps(report["r"], indent=2))
        print("Stata:")
        print(json.dumps(report["stata"], indent=2))

    return 0 if report["python"]["python_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
