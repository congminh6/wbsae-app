# Small Area Estimation Studio

A guided interface for unit-level small area estimation of poverty and inequality with
`wbsae`, the R and Python port of the World Bank Stata `sae` package. It combines
a household survey with a census and gives area estimates with their MSE.

## Install

**Anyone (no Python needed).** Download `wbsae-app-<version>.zip` from the Releases page, unzip it
anywhere, and double-click `launch\Start_App.bat` (Windows) or `launch/Start_App.command` (macOS).
The first start sets up Python and the packages for your user account: a few minutes, no
administrator rights, internet needed once. Later starts take seconds. Your browser opens with the
app. If setup stops, the window says why; `docs/INSTALL.md` lists the fixes.

**Computers that block programs in user folders** (App Control / AppLocker, common on managed
Windows laptops; `Start_App.bat` then says the policy blocks uv): use an existing Python 3.10 or newer
installation, or install Python or Anaconda from an approved source, then double-click `launch\Start_App_Python.bat`. It uses that
approved Python, installs only Python packages for your account, and downloads no programs.

**Python users.** With Python 3.10 or newer (Anaconda is fine), from the unzipped folder:

```
pip install .
wbsae-app
```

This installs the app and the pinned wbsae from PyPI. Once the app is on PyPI this becomes
`pip install wbsae-app`, or with uv simply `uvx wbsae-app`. Results are saved in `wbsae-app\app_runs` in your home folder.

Use **Check software** on the start page after setup. It reports Python packages, whether R and
the R `wbsae` package are available, and whether Stata is available. R and Stata are optional;
the Stata `sae` package must be checked separately in Stata.

## Use

1. Click **Try the demo** (simulated data) or **Albania example** (real municipal boundaries,
   simulated census and survey) to see a full run, or **New model run** to use your files.
   The folders `example_data` and `example_data_albania` hold the same data as files, to practise
   loading your own: see the README in each.
3. Go through the steps: input data, map variables, model, indicators, then **Check data readiness**
   and **Run model**.

For an in-app tutorial, choose **Start guided Albania example**. The pointing tour highlights controls
and explains what they do; choose a stage in the tour or when restarting it. Use Back and Next
to navigate, and **Find control** to return to the highlighted control after moving away. Operate the
controls yourself. Close the tour at any time or restart it with **Start pointing tour**. The tour uses
Tabs mode to point to section buttons and restores the previous layout when it closes unless you change
the layout yourself. Turn section guidance off using **Show Albania walkthrough guidance**. The example
uses simulated households; file fields still show local paths.

Selections stay in place as you move between steps. Use **Save settings** to download them for a
later session; every run also saves its settings.

In Step 2, paste a list of covariate names to verify and add those available in the files. Clear
buttons remove the current model's covariate, area-mean or alpha-variable selections.

Code panels appear in the relevant data, comparison, selection, model, checks and estimation sections.
Open a panel to view its code; one-time package setup instructions are on the start page.
Interactive Python code requires the installed Studio; R and Stata use native code. Stata model checks
require Stata 16 or later and write CSV tables and Stata graph files to the working directory. Selection
requires positive survey weights, and automatic selection may differ between implementations.

The scripts in **Review & check → Scripts** include the stages in order, followed by estimation and
outputs; they repeat preparation and can take substantial time. Selection is shown for review: estimation
uses the saved model, not an automatically changed selection. After applying selection, its original
candidates are saved while the relevant settings still match, including for separate model groups.
The comparison's selected domain level is saved with the settings. Unsupported Stata stages print an
explicit warning and are skipped in the combined script; the saved estimation still runs.

Each run gets its own folder under `app_runs/`, with:

| File | Content |
|---|---|
| `config.yml` | every setting; load it from the start page to repeat or change the run |
| `estimates.csv`, `estimates.xlsx` | estimates and MSE by area and aggregation level |
| `model.txt`, `report.html`, `report.docx` | first-stage model and Lao-style report (HTML contains figures; Word references them separately) |
| `scripts/run.py`, `run.R`, `run.do` | the same run in Python, R and Stata |
| `results_full.xlsx` | everything in one workbook: area codes by level (survey vs census), covariate comparisons (all and model), model and variance components, assumption checks, stability, estimates with SE/CV/intervals by level, direct vs model, profiles |
| `figures/`, `model.json` | maps, diagnostic and comparison plots (SVG); the fitted model |
| `run.log`, `run_info.json` | messages and the versions used |

The Python estimation script is tested against the app's numbers. R and Stata use different random
number generators; their simulated estimates and diagnostic folds can differ. Selection and diagnostic
implementations can also differ, so check the reported results before relying on them. Weighted
twentiles break welfare ties by weight for consistent results regardless of row order; tied values can
therefore yield different lines from earlier versions.

If setup fails, see `docs/INSTALL.md`, or send `startup_setup.log` from the app folder.

Maps: add an area boundary file in step 1 (GeoJSON, or a shapefile as `.shp` or `.zip`; other
formats such as GeoPackage: export to GeoJSON first) and choose its code column in step 2. The
codes can be area codes or a higher level of the area code.

For the Step 3 model check and H3/ELL methods, survey areas need at least three records, and at
least some records must have all selected model variables. Check the area code and missing values
if no survey rows remain.
Step 7 shows the final run's OLS, GLS and alpha model outputs when the chosen method reports them.
After changing settings, press **Fit model** again in Step 3. Outdated coefficients and full model
output are hidden until refitted; both displays come from the same fit.

Separate models by group (e.g. one per province, as the Lao poverty map): choose the group level
in step 1, write the groups in step 2 and set each model up on its own data; results are recombined
and the scripts follow the models. Step 3 has the Lao checks (normality, x'b by quantile, twentile)
and a comparison of transformations; the report (HTML and Word) follows the Lao report.

Area codes: if the files hold province, district ... in separate columns, step 1 builds the code
for you (as `lid2b` in the Lao do-files), names its levels and marks the survey-representative
level. Step 2 then shows how survey and census codes match at each level and how much welfare
differs between places.

## For developers

```bat
uv sync                 :: environment from uv.lock (wbsae from PyPI)
uv run wbsae-app        :: start the app
uv run pytest           :: tests
```

**Where wbsae comes from.** Every user gets the version pinned in `uv.lock`; today that is
wbsae from PyPI. `scripts/set_wbsae_source.py` changes it for everyone:

| Command | wbsae from | Users need |
|---|---|---|
| `... set_wbsae_source.py wheel [..\sae_new\Python]` | wheel built from the source, in `vendor/` | nothing |
| `... set_wbsae_source.py url https://github.com/ORG/REPO/releases/download/v1.0.0/wbsae-1.0.0-py3-none-any.whl` | a GitHub release file | internet |
| `... set_wbsae_source.py git https://github.com/ORG/REPO --tag v1.0.0` | a tagged commit | internet and git |
| `... set_wbsae_source.py pypi` | PyPI (now) | internet |

(`...` = `uv run python scripts`.) Commit `pyproject.toml` and `uv.lock` together (and `vendor/`
in wheel mode). Keep `wbsae==` in `launch/requirements.txt` the same as in `pyproject.toml`.

**Working on wbsae itself.** To run the app on your own copy of the package code, put its folder
(the one with wbsae's `pyproject.toml`, e.g. `D:\Minh\sae_new\Python`) on the first line of
`wbsae_source.txt` in the app folder (see `wbsae_source.example.txt`), or set `WBSAE_SOURCE`. The
launcher then installs that code in editable mode on top of the pinned version, so edits take
effect at the next start. The file is ignored by git and affects only your computer; the About
box and each run's `run_info.json` say which wbsae was used. From a terminal, put the source first
on the path: `set PYTHONPATH=D:\Minh\sae_new\Python` then `uv run wbsae-app` (or `uv run pytest`).
(`uv run --with-editable` does not work for this: the pinned wbsae still wins.)

The layout and the rules to keep are in `docs/DESIGN.md`. Releases and publishing (GitHub, PyPI):
`docs/RELEASING.md`.
