# Changelog

Each release lists **Fixes that can change results** first: users who ran an earlier version
should rerun the affected models.

## 0.12.0 (2026-12-18)

New look. No change to the estimation, the settings or the scripts: results are the same as 0.11.1.

* **Glass frame and step dock:** the step buttons are coloured icon tiles with status chips (done, missing,
  current). Choose **Side** (a vertical dock) or **Top** (a horizontal bar) in the top bar; the choice is kept
  in the browser.
* **Start page as a dashboard:** headline cards, an example tile map, the seven steps, examples, software
  check and saved settings. It fills wide screens.
* **Every step:** a "Step n of 7" header, one card per section, pill tabs in Tabs mode, and a Back/Next bar that
  stays at the bottom of the screen. Code panels are dark cards with Python, R and Stata tabs.
* **Results:** on wide screens the OLS, GLS and alpha models sit side by side, and the survey-vs-model
  comparison next to the map.
* Inter font, bundled so it works offline. Inputs and buttons share one height and line up; blue buttons keep
  their colour on hover; notifications no longer cover the Next button.

## 0.11.1 (2026-12-18)

Fixes for the one-click Windows launcher (`launch\Start_App.bat`).

* **Fixed: setup failed on computers where OneDrive or policy refuses hard links** ("incompatible
  hardlinks", os error 396). The launcher now has uv copy packages instead of linking them.
* **Fixed: after a failed setup the launcher stopped with "The system cannot find the batch label
  specified"** instead of explaining the problem. Setup errors now show the usual hints (including one
  for this error), and a computer that blocks uv itself is told to use `Start_App_Python.bat`.
* Test: every `goto` and `call` target in the Windows launchers exists.

## 0.11.0 (2026-12-18)

Renamed **Small Area Estimation Studio**. wbsae now comes from PyPI.

**Fixes that can change results** (model checks only; estimates are unchanged)

* **Fixed: the normality, x'b and twentile checks were skipped for separate models on few areas**, and the
  generated `run.py` stopped there with an error. An out-of-sample refit could drop a covariate that was
  collinear in its training areas, so its coefficients no longer lined up with the data. Each refit now
  predicts with the covariates it kept.
* Weighted quantiles in the checks break ties in welfare by weight, so the twentile lines no longer depend
  on row order.

Changes

* **wbsae 1.0.0 from PyPI** instead of the wheel in `vendor/` (the same estimation code). `pip install .`
  in the app folder now installs everything; `launch/requirements.txt` pins `wbsae==1.0.0`.
* **Name and menus:** Small Area Estimation Studio in the header, reports, scripts and launcher windows.
  The top bar has two menus, **Guides** and **Notes**; Notes shows a short list of recent changes.
* **Check software** on the start page: Python packages and wbsae, plus R, the R `wbsae` package and
  Stata when present. The launchers run the same smoke test after setup.
* **Code for every section:** each step shows its Python, R and Stata code (comparison, covariate
  selection, model checks), in collapsible panels; the full scripts are still with each run.
* **Covariate selection:** the sae auto model (VIF, backward p < 0.2, alpha model, GLS until p < 0.05),
  backward and forward stepwise by p-value or AIC, and vselect-style best subsets ranked by AIC, AICc, BIC
  or adjusted R² (at most 25 candidates). Each model group selects on its own settings.
* **Report laid out like the Lao poverty map report:** summary, introduction, data, comparability,
  method, validation, results, conclusions, limitations, appendices and references, in HTML and Word.
* **Guided Albania example:** loads the example and points to each control and section button, stage by
  stage. Choose any stage to start; it never runs the model for you.
* **Next inside a step:** in Tabs layout the parts of a step have their own Next and Back buttons.
* Clearer errors when no survey sample remains (areas with fewer than 3 records, or missing model
  variables), in the model check, stability check and readiness check. A run that crashes reports the
  last lines of its output.
* Faster on large censuses: data preparation copies less, and the domain comparison groups rows once
  instead of scanning the whole file for every domain.
* Release: GPL-3.0 licence text added; developer scripts and design notes are left out of the user zip.

## 0.10.3 (2026-12-06)

Separate models tested on the Albania example against the true simulated population.

* **Fixed: models with a single unit at the group level (one county) were recombined wrongly.** sae numbers
  any level with one unit 0, so such a model's county row and national row both came back as unit 0; the
  county disappeared from the results and the nation counted that model twice (national headcount off by
  1.3 points on Albania). The units now get their real codes before recombining, in the app and in the
  Python, R and Stata scripts.
* **Fixed: the normality, x'b and twentile checks were skipped for a model with few areas** when one
  out-of-sample refit failed. A failing refit now drops that fold only, and the reading says how many
  failed (in-sample only when none succeeds, e.g. a county with 3 municipalities).
* Test: models of single regions next to a pooled model (every region once, the nation adds each
  population once, the script reproduces the run).

## 0.10.2 (2026-12-06)

Examples and settings.

* **Examples estimate the national level too** (aggregation levels 0, 2, 4), so the results and the report
  open with the national figure and its comparison with the survey. Example READMEs brought up to date
  (welfare in logs is a checkbox; levels; how to try separate models with the Albania data).
* **An example unpacked by an older version is unpacked again** when the app ships a new one. Before, the
  Albania example kept the settings and files of its first unpacking forever.
* Readiness: benchmarking other indicators than the headcount and the mean is now an error (it was
  dropped without a word).
* Checked: every one of the 51 settings survives loading and saving in the app, for the Demo and Albania
  buttons, both example folders and three files that set every field (separate models, built area code,
  crosswalk, all methods' options); on Shiny 1.2 and 1.9. The scripts are in `tests/browser/`.

## 0.10.1 (2026-12-06)

Fixes: the app now starts and works on every Python and Shiny version it allows.

* **The app did not start on Python 3.10 or 3.11** (0.10.0): one line in `results.py` used a form of
  f-string that only Python 3.12 accepts. Fixed.
* **With Shiny older than 1.7 (the pip route can meet one already installed) the app stopped as soon as the
  page opened**, and with Shiny older than 1.5 the step buttons did nothing. Downloads now use
  `render.download` and step navigation falls back to `update_navs`; tested with Shiny 1.2 and 1.9.
* Readiness: area codes of an unusual type (older pandas) no longer break the check.
* Loading grouped settings and choosing a model before the files were read could put the starting
  settings in that model; switching now waits for the settings to be applied.
* Tests: every method × transformation × welfare scale, as one model and as separate models
  (`tests/test_matrix.py`, the Python script must reproduce each run exactly); `scripts/check_compat.py`
  runs the tests on Python 3.10 with the oldest allowed packages.

## 0.10.0 (2026-12-05)

Second part of the Lao workflow plan: separate models by group, the Lao checks and the Lao-style report.

* **Separate models by group** (as the Lao provincial models). Choose the level of the groups in step 1;
  in step 2 (part "Model groups") write the groups, one line per model (`north: 101, 102, 103`), or press
  "One model per unit". A table shows each model's survey households, areas and census population and
  flags models under 300 households. **Each model has its own settings**: choose it under "Settings for"
  (steps 2 and 3) and its covariates, area means, transformation and alpha model are set on its own data;
  the covariate comparison, model check, selection, stability and checks then use only that model's
  survey and census rows. The readiness check fits every model and blocks one that cannot be estimated
  (area-effect variance at or below zero, as happens with a few areas) with the advice to pool it.
* **Recombination.** Units at or below the group level come from their own model; units above it
  (region, nation) are population-weighted: MSE = Σ (N_g/N)² MSE_g. The estimates have a `model`
  column; each model's own estimates, workbook and scripts are in `models/`. The workbook adds the sheets
  Models, Fit and checks by model, Coefficients by model.
* **Scripts follow the models**: Python, R and Stata have one block per model (its subset and settings),
  then the recombination; the Python script reproduces the app's estimates exactly (tested). **Copy** and
  download buttons next to each script in step 5.
* **Lao checks** (step 3, "Assumption checks", and in every workbook and report): normality of welfare on
  the model scale, of the residuals and of the area effects (density with the normal curve, P-P, Q-Q,
  Shapiro-Wilk, Jarque-Bera, with a reading); the linear prediction x'b by 100 quantiles in survey and
  census; the **twentile check** (share below each survey percentile, model vs survey), in-sample as in the
  Lao do-files and out-of-sample by area folds, in points and relative. **Compare transformations** repeats
  the fit and the checks for each transformation (Lao Table 2).
* **Survey vs model at the representative level** opens the results page, the workbook (sheet "Survey vs
  model") and the report: direct survey estimates with PSU-clustered intervals against the model,
  nationally and at the survey-representative level.
* **Report in the Lao structure** (report.html, print to PDF; report.docx for Word): summary, data and
  area codes with location effects, comparability, model and checks with readings, validation, results by
  level with maps, appendix.
* **Number of poor**: headline, workbook columns (with SE) and a map measure.
* Step 2: **% difference** column (|census − survey| / census, Lao do-file 4.0) and "Tick all within
  1% / 5% / 10% / 15%". **Area means at several levels** ("Also averaged over", e.g. district and
  province). Step 1: optional **crosswalk** file from survey to census area codes.

## 0.9.0 (2026-12-05)

First part of the Lao workflow plan (project doc `lao-workflow-plan.md`).

* **Area code in step 1.** Choose the area code column, or **build it from columns** (e.g. province +
  district, named differently in the survey and the census), each part with its digits and a leading
  digit, as `lid2b = "1" + province + district` in the Lao do-files. The Python, R and Stata scripts
  build it the same way. A digit diagram shows what each part of the code means and how it collapses
  level by level, with units per level in census and survey. **Levels have names** (district,
  province, national ...) used in every menu and result, and you mark the **survey-representative
  level** and the level of **model groups** (used from the next version).
* **Area codes: survey vs census** (step 2, new part): level by level, units in the census, in the
  survey, in both, survey-only (code mismatches, listed) and census-only (not sampled); survey
  households and PSUs per unit; units per parent (e.g. districts per province in each file); and
  **location effects**: the share of the variance of log welfare between units at each level and what
  each level adds within the level above. Also in the results workbook.
* **Welfare in logs is now a checkbox** (step 2), separate from the **transformation** (step 3: none,
  log, Box-Cox, log-shift), so combinations such as `lny bcox` and `lny lnskew` (used in Lao) are
  possible. "Log" models ln(welfare) for welfare in levels. Settings files with the old
  `transform: lny` load unchanged.

## 0.8.0 (2026-12-04)

* **All results in one package.** Every run now also writes `results_full.xlsx`, `model.json` and
  `figures/`. Workbook sheets: read me (settings, versions); area codes, survey vs census at every
  aggregation level and by unit (units, households, population, PSUs, sampled or model-only);
  survey-census comparison of all variables and of the model covariates (also by domain); model
  (GLS coefficients, SE, p, VIF), variance components and alpha model; assumptions (normality of area
  effects and household errors with skewness, kurtosis and Jarque-Bera; heteroskedasticity);
  stability; estimates by level with SE, CV and 95% intervals; direct vs model; poverty profiles.
  Figures: maps (estimate and CV, every indicator and level), diagnostic plots, direct-vs-model and
  covariate distributions, as SVG. Results page: **All results (.zip)** and **Full workbook
  (.xlsx)**; for older runs the package is built when first asked for.
* **Compare runs.** Results, *Compare runs*: choose 2-4 finished runs of the same exercise (default:
  this run and the previous one on the same data). Shows the settings that differ (covariates as added
  or removed), the models side by side (R2, variance components, normality), agreement of the
  estimates for any indicator and level (correlation, mean and largest differences, CVs), scatter plots
  against run A, the estimates side by side, and an Excel download.
* **Layout: long page or tabs** (switch in the header, remembered in the browser). In tabs mode the
  parts of steps 2-5 and of the results become sub-tabs; the indicator and level stay on top.
* **Fix: the run page no longer jumps while a model runs.** The status is still checked every second,
  but the progress panel, the readiness note and the log are redrawn only when something changed, the
  log has a fixed height and follows the newest line, and the outputs no longer fade while redrawn.

## 0.7.3 (2026-12-04)

* Long tables scroll in their own box with the header row frozen: survey-census comparison (step 2),
  model coefficients and stability (step 3), direct vs model and poverty profiles (results). The main
  estimates grid already kept its header.

## 0.7.2 (2026-12-04)

* **Choose covariates from the survey-census comparison** (step 2). The table has a tick box per
  variable (ticked = in the covariate list) and three buttons: *Tick all without flags*, *Untick all*
  and *Use ticked as covariates*, which updates the covariate list (area means and other covariates
  stay) and warns if a flagged variable was added. The tick boxes follow later edits of the list.
* The comparison now covers every numeric variable in both files (current covariates first), so
  variables not yet in the model can be added from it.

## 0.7.1 (2026-12-04)

* **`launch\Start_App_Python.bat` for computers whose policy blocks programs in user folders**
  (App Control / AppLocker). It uses Python 3.10+ or Anaconda already approved on the computer
  (an approved source), installs only Python packages for the user with pip (retrying with the Windows
  certificate store), and runs the app as `python -m wbsae_app`: no program is downloaded or created.
  Handles Anaconda's library folders without `conda activate`. `wbsae_source.txt` works with it too.
* `Start_App.bat` recognises a policy block (uv or Python not allowed to run) and points to it.
* The About box and `run_info.json` report the wbsae copy actually imported. Fix: the developer
  instructions said `uv run --with-editable` to test against the wbsae source, but that still
  imports the pinned wheel; use `PYTHONPATH` instead.

## 0.7.0 (2026-12-04)

Easier installation.

* **Launchers that cope with company laptops.** They use the system certificate store (networks
  that inspect HTTPS), keep the Python environment outside the app folder so OneDrive does not sync
  it (Windows: `%LOCALAPPDATA%\wbsae-app\env`), fall back to a Python already on the computer if
  Python cannot be downloaded, and can get uv through an installed Python if astral.sh is blocked.
  When setup stops, the window says why in plain words (certificates, blocked downloads, no
  internet, locked files, missing files) and shows the end of `startup_setup.log`.
* **Any Python 3.10 or newer** (was 3.12 only); tested on 3.10, 3.11, 3.12 and 3.13.
* **Plain pip install works**: `pip install vendor/wbsae-1.0.0-py3-none-any.whl .` then `wbsae-app`.
  Started outside the app folder, results go to `wbsae-app/app_runs` in the home folder.
* **Albania example button** on the start page: the example ships inside the package, so it works
  after a pip install too.
* **Release packaging**: GitHub Actions run the tests on Windows and Linux and the real launchers on
  fresh Windows and macOS machines (`ci.yml`), and on a version tag attach the user zip to a GitHub
  release and, when enabled, publish to PyPI (`release.yml`). `docs/INSTALL.md` (users, with fixes)
  and `docs/RELEASING.md` (GitHub and PyPI steps, with a workflow for publishing wbsae).

## 0.6.2 (2026-11-27)

* **Use your own wbsae source code** (developers): put its folder in `wbsae_source.txt` (or set
  `WBSAE_SOURCE`); both launchers install it in editable mode on top of the pinned version. A wrong
  path gives a warning and the bundled wbsae. The file is git-ignored.
* `scripts/set_wbsae_source.py` (replaces `vendor_wbsae.py`) sets where every user gets wbsae:
  bundled wheel, a release URL (e.g. GitHub), a git tag, or PyPI; it updates `uv.lock`.
* The About box and `run_info.json` / `run.log` say which wbsae was used (bundled wheel, source
  folder, git commit or URL).

## 0.6.1 (2026-11-27)

* **Fix: setup failed when the app folder was not next to `sae_new`** ("Distribution not found at
  .../sae_new/Python"). The app now installs wbsae from the wheel bundled in `vendor/`, so the folder
  works wherever it is copied or cloned. The wheel is built from the current package source
  (includes the November change to `reml.py`). After changing the package, run
  `uv run python scripts/vendor_wbsae.py`.

## 0.6.0 (2026-11-27)

* **Albania example** (`example_data_albania/`): real municipal boundaries (61 municipalities, Global
  Map Albania) with a simulated population of 2.8 million people, a 10% census sample with expansion
  weights and a clustered survey of 5,752 households in 719 enumeration areas (county x urban/rural
  strata). Shapefiles for municipalities and counties, a lookup table, settings and a README. The
  households are simulated: the results describe nothing about Albania. Rebuild with
  `scripts/make_albania_example.py`.
* **Survey clusters (PSU)** (step 2, optional): used for the standard errors of direct survey
  estimates (results page) and in the survey-census comparison. Direct intervals are now available at
  the area level when the survey has several PSUs per area; before, areas were the clusters and the
  area level had no intervals. The readiness check reports PSUs per area.
* Direct vs model: share intervals are kept within 0-100%; a unit whose direct estimate has a zero
  standard error (e.g. no poor household among those surveyed) has no interval and is shown in grey
  instead of being counted as outside. If a level has no intervals the card says why.

## 0.5.1 (2026-11-27)

* **Example data set to download and run**: `example_data/` holds the simulated survey and census,
  boundary shapefiles for the 400 areas (`areas.shp`, also as `areas.zip`) and the 40 regions
  (`regions.shp`, id `region` at level 2), a GeoJSON copy, `example_settings.yml` and a README.
  Recreate it with `uv run python -m wbsae_app.example_data example_data`.
* Settings files may use paths relative to their own folder (survey, census, boundaries), so a
  folder of data plus settings can be moved or shared as it is.

## 0.5.0 (2026-11-26)

* **Model diagnostics** (step 3, with the model check): area effects with ±2 SE, predicted against
  actual welfare, distributions of area effects and household errors (skewness, kurtosis), and the
  spread of household errors by decile of the prediction, with hints (transformation, alpha model).
* **Stability check** (step 3): refits the model 10 times leaving out a tenth of the survey areas;
  range of each coefficient, largest shift in SE, sign changes; mean welfare and headcount of the
  left-out areas predicted against their direct estimates. Warns about over-fitting.
* **Poverty profiles** (step 4, CensusEB and ELL): poverty rate, population share and share of the
  poor by category of census variables, by area and nationally, from the simulated welfare
  (`profiles.csv`; composition from `wbsae.proc_stats` in `profiles_proc_stats.csv`). The national
  rates average to the headline estimate. The scripts reproduce the step in Python, R and Stata.
* **Keep the simulated welfare** (`draws.wbsae`, optional): the readiness check gives its size.

## 0.4.0 (2026-11-26)

Additions from a review of the PovMap2 user guide (Zhao and Lanjouw):

* **Census expansion factor** (step 2): when the census file is a sample, the census weight becomes
  household size × expansion factor (or the factor alone for person rows).
* **Rows lost to missing values**: the readiness check and the run log report rows left out because
  a model variable is missing, overall and by area, and survey areas that become out of sample.
* **Area means from the census** (step 2): census variables averaged by area (or a higher level,
  weighted by the expansion factor if any) are added to both files as `<variable>_m<level>`, can be
  chosen as covariates, and are reproduced in the Python, R and Stata scripts.
* **Compare survey and census** (step 2): means, distributions (Kolmogorov-Smirnov) or category
  shares, census values outside the survey's range, nationally and by domain, with plots.
  Differences are flagged only when larger than survey sampling error explains (survey areas as
  clusters). The readiness check uses the same comparison.
* **Model check** (step 3): fit the welfare model before simulating; R², area-effect share,
  coefficients, p-values and VIFs, with rule-of-thumb warnings. **Select covariates** runs
  `wbsae.model_auto` (stepwise or forward AIC) and applies the selected welfare and alpha models.
  Alpha-model terms interacted with the prediction (`yhat`, `yhat2`) can be set.
* **Benchmarking** (step 4, CensusEB methods): ratio benchmarking of the headcount and/or mean to
  direct survey estimates at a chosen level.
* **Direct survey estimates vs model** (results): direct estimates with 95% intervals next to the
  model estimates, chart and table; household size in the survey (step 2) weights them by people.
* Demo data redone: realistic covariates (R² about 0.45), 30% of areas out of the survey, and one
  covariate (`water`) defined differently in survey and census.

### Fixes that can change results
* Generated R scripts: census weight columns created by the app are now written as
  `cen[["_wbsae_pw"]]` (the earlier `cen$_wbsae_one` was not valid R). Estimates from the app itself
  are unchanged.

## 0.3.0 (2026-11-06)

* Maps. Give an area boundary file in step 1 (GeoJSON, or a shapefile as .shp or .zip) and its
  code column in step 2. The results page maps the estimate or its coefficient of variation, with
  quantile or equal-interval classes, hatches areas that are not in the survey, shows estimate,
  95% interval and CV on hover, and downloads the map as SVG. Boundaries at area level also map
  higher levels (each polygon gets its parent's value). The HTML report includes a map.
* Readiness: reports how many census areas have a boundary.
* Demo: area boundaries; 30% of demo areas are left out of the survey, as in real applications.

### Fixes that can change results
* None.

## 0.2.0 (2026-11-06)

* New look: front page, top bar with guides and About, numbered step buttons (green done, amber
  missing, blue current), one card per step with what is still missing, grouped fields with
  required marks and help tips.
* Browse buttons (file dialog) and "Open the run folder" when the app runs on your computer.
* Review page: configuration summary, data files found / not found, readiness status and results.
* Run page: stages and progress. Results page: headline numbers, area estimates with 95% intervals
  by level, estimates table.
* Readiness: area codes must have the same number of digits.

### Fixes that can change results
* None.

## 0.1.0 (2026-11-06)

First skeleton.

* Seven-step wizard: input data, map variables, model, indicators and simulation, review and
  readiness check, run, results.
* Methods: CensusEB (H3 and ELL fits), EB and two-fold CensusEB by REML, ELL.
* Each run saved in its own folder with `config.yml`, estimates (.csv, .xlsx), report, and
  equivalent Python, R and Stata scripts.
* Demo on simulated data.

### Fixes that can change results
* None (first release).
