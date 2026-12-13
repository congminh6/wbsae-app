"""Start the app:  wbsae-app [--port 8765] [--no-browser] [--runs FOLDER]"""
from __future__ import annotations

import argparse
import os
import socket
from pathlib import Path


def _free_port(preferred: int) -> int:
    for port in [preferred] + list(range(preferred + 1, preferred + 50)):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("no free local port found")


def _in_app_folder() -> bool:
    """Started from the app folder (launcher or `uv run`), not from a pip installation elsewhere."""
    p = Path.cwd() / "pyproject.toml"
    return p.exists() and 'name = "wbsae-app"' in p.read_text(encoding="utf-8", errors="ignore")


def main() -> None:
    ap = argparse.ArgumentParser(prog="wbsae-app", description="Guided small area estimation with wbsae")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--runs", help="folder for run outputs (default: app_runs in the app folder, "
                                   "else wbsae-app/app_runs in your home folder)")
    a = ap.parse_args()
    os.environ.setdefault("WBSAE_APP_LOCAL", "1")   # started on this computer: file dialogs, open folder
    if a.runs:
        os.environ["WBSAE_APP_RUNS"] = a.runs
    elif "WBSAE_APP_RUNS" not in os.environ and not _in_app_folder():
        os.environ["WBSAE_APP_RUNS"] = str(Path.home() / "wbsae-app" / "app_runs")   # installed with pip
    print(f"Results are saved in {os.environ.get('WBSAE_APP_RUNS', Path.cwd() / 'app_runs')}")
    port = _free_port(a.port)
    print(f"wbsae-app: http://127.0.0.1:{port}  (close this window to stop)")
    from shiny import run_app
    run_app("wbsae_app.app:app", host="127.0.0.1", port=port, launch_browser=not a.no_browser)


if __name__ == "__main__":
    main()
