# Installing Small Area Estimation Studio

## The usual way

1. Download `wbsae-app-<version>.zip` and unzip it anywhere (Documents, Desktop, OneDrive: all fine).
2. Windows: double-click `launch\Start_App.bat`. macOS: double-click `launch/Start_App.command`
   (the first time: right-click, Open).
3. The first start takes a few minutes: it installs **uv** (a small tool that manages Python),
   Python if needed, and the packages, all for your user account only. Later starts take seconds.
4. Your browser opens with the app. Keep the black window open while you use it; close it to stop.

The Python environment is kept outside the app folder (Windows: `%LOCALAPPDATA%\wbsae-app\env`),
so OneDrive does not sync it. Deleting that folder is safe: the next start rebuilds it.

## If setup stops

The window says what went wrong; `startup_setup.log` in the app folder has the details.

| Message | What to do |
|---|---|
| could not install uv | Your computer blocks downloads from astral.sh. Use an existing approved Python 3.10+ or install Python 3.10+ from python.org, then start again (the launcher can get uv through it), or ask IT to install uv. If uv is elsewhere, set `WBSAE_UV` to the full path of `uv.exe`. |
| certificate check / blocked download | The network inspects or blocks secure downloads. Try another network or off VPN, or ask IT to allow `pypi.org`, `files.pythonhosted.org` and `github.com`. The launcher already uses the Windows certificate store. |
| Python could not be downloaded | Install Python 3.10 or newer from an approved source, python.org or Anaconda and start again: the launcher uses the Python already on your computer. |
| a file is locked | Close other wbsae app windows; if it repeats, restart the computer. |
| no connection | The first start needs internet; later starts do not. |
| files are missing | Download the whole zip again and unzip all of it (do not run it from inside the zip). |

## If your computer's policy blocks the app

Managed Windows laptops often allow only approved programs (App Control, AppLocker). `Start_App.bat`
downloads uv and Python into your user folder, which such a policy blocks; it then says so.

1. Use an existing **Python 3.10 or newer** installation, or install Python or **Anaconda** from an approved source.
2. Double-click `launch\Start_App_Python.bat`. It finds that Python (Anaconda,
   Miniconda or python.org installs; or set `WBSAE_PYTHON` to the full path of `python.exe`),
   installs the packages for your user account with pip (first start: a few minutes; later starts:
   a second), and starts the app with `python -m wbsae_app`. No program is downloaded or created.
3. If the download of packages is blocked (certificates, proxy), the window says so; IT may need to
   allow `pypi.org` and `files.pythonhosted.org` or tell you the proxy settings for pip.

If Windows warns about the `.bat` file itself ("Windows protected your PC"): right-click the zip,
Properties, tick **Unblock**, OK, then unzip again.

## Without the launcher (Python users)

With Python 3.10 or newer, in a terminal or Anaconda Prompt opened in the unzipped folder:

```
pip install vendor\wbsae-1.0.0-py3-none-any.whl .
wbsae-app
```

If running `wbsae-app` is blocked by policy, use `python -m wbsae_app` instead.

Use a virtual or conda environment if you prefer (`python -m venv wbsae-env`). Results go to
`wbsae-app\app_runs` in your home folder; `wbsae-app --runs FOLDER` chooses another.

## Environment smoke test

The launchers install the Python application and the bundled `wbsae` wheel, then run:

```
python scripts\smoke_test_environment.py --json
```

On macOS or Linux:

```
python3 scripts/smoke_test_environment.py --json
```

The report checks:

- Python 3.10 or newer.
- The Python imports for `wbsae`, Shiny, pandas, NumPy, PyYAML, openpyxl, pyshp and statsmodels.
- Whether `Rscript` and the R `wbsae` package are installed.
- Whether a Stata executable is installed.

The smoke test is required to pass for Python packages. The start page also has **Check software**
and **One-time package setup**. R and Stata are optional; the check does not verify Stata's `sae`
package, so use `which sae` in Stata.

When R is already installed:

1. Use the smoke test to verify whether the R `wbsae` package is visible to `Rscript`.
2. Install or build `wbsae` for R only if the project maintainer provides the R package source or release.
3. R scripts reading Stata or Parquet files also need `haven` or `arrow`, respectively.

When Stata is already installed:

1. Use `ssc install sae` for the Stata `sae` package.
2. Run the generated `.do` file outside the app to validate it against the local Stata installation.
