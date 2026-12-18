"""Run the tests on the oldest Python and packages the app allows (Python 3.10, shiny 1.2, pandas 1.5,
numpy 1.23, scipy 1.10), as the pip route (launch/Start_App_Python.bat) can meet them.

    uv run python scripts/check_compat.py            # needs uv; downloads Python 3.10 if missing
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ["pandas==1.5.3", "numpy==1.23.5", "scipy==1.10.1", "shiny==1.2.0", "pyyaml==6.0.1", "openpyxl==3.1.0",
       "pyshp==3.1.6", "statsmodels==0.14.0", "pytest"]
WBSAE = re.search(r'"(wbsae==[^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8")).group(1)


def main() -> int:
    env_dir = Path(tempfile.gettempdir()) / "wbsae-app-compat-env"
    py = env_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        subprocess.run(["uv", "venv", "--python", "3.10", str(env_dir)], check=True)
        e = {**os.environ, "VIRTUAL_ENV": str(env_dir)}
        subprocess.run(["uv", "pip", "install", *OLD], check=True, env=e)
        subprocess.run(["uv", "pip", "install", "--no-deps", WBSAE], check=True, env=e)
    e = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run([str(py), "-m", "pytest", "-q", "-p", "no:cacheprovider", *sys.argv[1:]],
                          cwd=ROOT, env=e).returncode


if __name__ == "__main__":
    sys.exit(main())
