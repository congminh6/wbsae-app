#!/bin/bash
# Small Area Estimation Studio - one-click start (macOS / Linux). Keep this window open while you use the app.
cd "$(dirname "$0")/.." || exit 1
LOG="$PWD/startup_setup.log"
printf '\033]0;Small Area Estimation Studio\007'
echo "Small Area Estimation Studio setup $(date)" > "$LOG"
# company networks that inspect HTTPS need the system certificate store
export UV_SYSTEM_CERTS=1 UV_NATIVE_TLS=1
# keep the Python environment out of synced folders (iCloud, OneDrive, Dropbox)
if [ -z "${UV_PROJECT_ENVIRONMENT:-}" ]; then
  if [ "$(uname)" = "Darwin" ]; then base="$HOME/Library/Application Support"; else base="${XDG_DATA_HOME:-$HOME/.local/share}"; fi
  export UV_PROJECT_ENVIRONMENT="$base/wbsae-app/env"
fi

UV="${WBSAE_UV:-$(command -v uv || echo "$HOME/.local/bin/uv")}"
if [ ! -x "$UV" ]; then
  echo "[1/3] Installing uv, which sets up Python for this app (no administrator rights) ..."
  curl -LsSf https://astral.sh/uv/install.sh | sh >> "$LOG" 2>&1
  UV="$HOME/.local/bin/uv"
fi
if [ ! -x "$UV" ]; then
  echo "ERROR: could not install uv. Install Python 3.10 or newer and run: python3 -m pip install --user uv"
  echo "or set WBSAE_UV to the path of uv. Details: startup_setup.log"; read -r; exit 1
fi
echo "[1/3] uv found: $UV"

echo "[2/3] Checking Python and packages (first start: a few minutes) ..."
if ! "$UV" sync --frozen >> "$LOG" 2>&1; then
  echo "      Trying again with a Python already installed on this computer ..."
  if ! "$UV" sync --frozen --python-preference only-system >> "$LOG" 2>&1; then
    echo; echo "ERROR: setup did not finish."
    grep -qiE "certificate|UnknownIssuer|invalid peer" "$LOG" && echo " - Secure downloads are blocked by the network's certificate check: try another network, or ask IT."
    grep -qiE "python-build-standalone|No interpreter found" "$LOG" && echo " - Python could not be downloaded: install Python 3.10 or newer, then start again."
    H=0
    grep -qiE "certificate|UnknownIssuer|invalid peer" "$LOG" && H=1
    grep -qiE "python-build-standalone|No interpreter found" "$LOG" && H=1
    grep -qiE "dns error|timed out|error sending request" "$LOG" && H=1 && echo " - No connection to the internet. The first start needs internet."
    grep -qiE "403 Forbidden|407|not found in the package registry|Failed to fetch" "$LOG" && H=1 && echo " - The network blocked a download: ask IT to allow pypi.org, files.pythonhosted.org and github.com, or try another network."
    [ "$H" = 0 ] && echo " - Not a known problem. Please send startup_setup.log from the app folder."
    echo; echo "Last lines of startup_setup.log:"; tail -n 12 "$LOG"; read -r; exit 1
  fi
fi

# optional, for developers: use the wbsae source code instead of the pinned package
# (folder with wbsae's pyproject.toml on the first line of wbsae_source.txt, or WBSAE_SOURCE)
SRC="${WBSAE_SOURCE:-}"
if [ -z "$SRC" ] && [ -f wbsae_source.txt ]; then
  SRC="$(head -n 1 wbsae_source.txt | tr -d '\r"' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"
fi
if [ -n "$SRC" ]; then
  if [ -f "$SRC/pyproject.toml" ]; then
    echo "      Using the wbsae source code in $SRC"
    "$UV" pip install --python "$UV_PROJECT_ENVIRONMENT" --no-deps -e "$SRC" >> "$LOG" 2>&1 \
      || echo "      WARNING: could not install the wbsae source code; using the pinned wbsae. See startup_setup.log."
  else
    echo "      WARNING: no wbsae source code at $SRC (wbsae_source.txt); using the pinned wbsae."
  fi
fi
[ -n "${WBSAE_SETUP_ONLY:-}" ] || {
  echo "[2b/3] Running environment smoke test ..."
  PYTHONPATH="$PWD/src" "$UV" run --frozen --no-sync python scripts/smoke_test_environment.py --json >> "$LOG" 2>&1
  if [ $? -ne 0 ]; then
    echo "ERROR: the Python environment smoke test found missing packages."
    tail -n 20 "$LOG"
    read -r
    exit 1
  fi
}
[ -n "${WBSAE_SETUP_ONLY:-}" ] && { echo "Setup finished."; exit 0; }
echo "[3/3] Starting. Your browser opens with the app; keep this window open while you use it."
"$UV" run --frozen --no-sync wbsae-app
