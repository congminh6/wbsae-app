"""Replaced by scripts/set_wbsae_source.py (0.6.2). This forwards to `set_wbsae_source.py wheel`; delete it."""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.call([sys.executable, str(Path(__file__).with_name("set_wbsae_source.py")), "wheel", *sys.argv[1:]]))
