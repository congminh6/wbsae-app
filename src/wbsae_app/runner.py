"""Start, watch and stop background runs. Each run lives in its own folder under the runs folder."""
from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from .config import RunConfig
from .worker import CONFIG, LOG, STOP, read_status, write_status


def runs_root() -> Path:
    """Folder holding one sub-folder per run (WBSAE_APP_RUNS, default ./app_runs)."""
    p = Path(os.environ.get("WBSAE_APP_RUNS", Path.cwd() / "app_runs"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def new_run_dir(title: str = "") -> Path:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_")[:40]
    name = datetime.now().strftime("%Y%m%d_%H%M%S") + (f"_{slug}" if slug else "")
    for i in range(1, 1000):  # two runs started in the same second get _2, _3, ...
        d = runs_root() / (name if i == 1 else f"{name}_{i}")
        try:
            d.mkdir(parents=True, exist_ok=False)
            return d
        except FileExistsError:
            continue
    raise RuntimeError("cannot create a run folder")


def launch(cfg: RunConfig, run_dir: Optional[Path] = None) -> Path:
    run_dir = Path(run_dir) if run_dir else new_run_dir(cfg.title)
    cfg.save(run_dir / CONFIG)
    write_status(run_dir, state="queued", phase="Queued")
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    env = os.environ.copy()
    src = Path(__file__).resolve().parents[1]
    old_pythonpath = env.get("PYTHONPATH", "")
    parts = [str(src)] + ([old_pythonpath] if old_pythonpath else [])
    env["PYTHONPATH"] = os.pathsep.join(parts)
    kw["env"] = env
    with open(run_dir / "worker_stdout.txt", "w", encoding="utf-8") as out:
        p = subprocess.Popen([sys.executable, "-m", "wbsae_app.worker", str(run_dir)],
                             stdout=out, stderr=subprocess.STDOUT, cwd=str(run_dir), **kw)
    write_status(run_dir, pid=p.pid)
    return run_dir


def status(run_dir) -> dict:
    st = read_status(run_dir)
    if st.get("state") in ("running", "queued") and st.get("pid") and not _alive(st["pid"]):
        st = read_status(run_dir)  # it may have finished between the two reads
        if st.get("state") in ("running", "queued"):  # died without a final state (killed, out of memory)
            details = ""
            stdout = Path(run_dir) / "worker_stdout.txt"
            if stdout.exists():
                details = "\n".join(stdout.read_text(encoding="utf-8", errors="replace").splitlines()[-20:])
            error = "the run ended unexpectedly; see run.log"
            if details:
                error = details
            write_status(run_dir, state="failed", phase="Failed", error=error)
            st = read_status(run_dir)
    return st


def log_tail(run_dir, n: int = 30) -> str:
    p = Path(run_dir) / LOG
    if not p.exists():
        return ""
    return "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])


def stop(run_dir) -> None:
    """Ask the worker to stop; end the process if it is inside a long phase."""
    (Path(run_dir) / STOP).write_text("stop requested\n")
    pid = read_status(run_dir).get("pid")
    if pid and _alive(pid):
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            else:
                os.killpg(os.getpgid(pid), signal.SIGTERM)
        except (OSError, ProcessLookupError):
            pass
        write_status(run_dir, state="stopped", phase="Stopped by user")


def _alive(pid: int) -> bool:
    if os.name == "nt":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    # a finished child that was not yet reaped is a zombie: treat as not alive
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().split()[2] != "Z"
    except OSError:
        return True
