# Design

## One settings object drives everything

`RunConfig` (`config.py`) holds every setting of a run. The screens fill it, `readiness.py`
checks it, `worker.py` runs from it, it is saved as `config.yml`, and `codegen.py` turns it into
Python, R and Stata scripts. `methods.call_spec` is the only translation from settings to a
`wbsae` call. The worker executes it and the code generator prints it, so the scripts are what
the app ran. A test checks that the generated Python script reproduces the app's estimates.

```
screens ──► RunConfig ──► readiness check ──► worker (background process) ──► run folder
                 │                                  ▲
                 └──► codegen (py / R / Stata) ◄────┘  (both use methods.call_spec)
```

## Rules to keep

* **Estimation code lives in `wbsae`, never here.** If the app needs something the package cannot
  do, add it to the package first.
* **Hidden steps, not rebuilt steps.** The wizard steps are panels of a hidden navset, so every input
  keeps its value while another step is shown. Building step contents with `render.ui` would
  reset off-screen inputs.
* **Static step buttons.** The step buttons are created once, as icon tiles in the step dock (`dock()` in
  `app.py`); their status (green done, amber missing, blue current) is set by a custom message (`wb-stepper`,
  script in `ui_parts.py`). Re-rendering buttons would reset their click counts. The dock sits at the side
  or, as a horizontal bar, at the top (`wbSetDock`, remembered in the browser); only CSS changes between the two.
* **Look.** Styles, icons and help texts are in `ui_parts.py`: a glass frame (top bar, dock, headline cards)
  over a warm background, white cards per step part, dark code panels, and the Inter font bundled in
  `www/fonts/` (SIL Open Font License, licence alongside) so it works offline. Keep blur on the frame, not on
  large tables. Inputs and buttons share one height (`--ctl`) so rows line up. Browse buttons
  and "Open the run folder" appear only when the app runs on the user's computer (`WBSAE_APP_LOCAL`,
  set by the launcher); a hosted version shows path fields only.
* **Soft gating.** Next always works; incomplete steps show an amber note. Only Run is blocked,
  until the readiness check passes for the *current* settings (any change asks for a new check).
* **Runs happen in a separate process.** `runner.launch` starts `python -m wbsae_app.worker <run_dir>`.
  The app polls `status.json` and `run.log`. Stop writes `STOP` and ends the process. A crash in
  a run cannot take the app down.
* **Maps without GIS libraries.** `geo.py` reads GeoJSON and shapefiles (pyshp, pure Python) and
  draws SVG. No geopandas / GDAL, so installation stays simple; GeoPackage and other formats are
  converted to GeoJSON by the user. Boundary settings are part of RunConfig; on the results page,
  boundaries chosen after a run are used for that run's map.
* **One data-preparation step.** `prep.prepare` builds the census weight (household size × expansion
  factor), the area means and the benchmarking weight. The run, the readiness check, the comparison
  and the model check all use it, and `codegen` writes the same steps in Python, R and Stata; tests
  check that the generated Python script reproduces the app's estimates with area means.
* **Flags account for sampling error.** The survey/census comparison flags a difference only when it
  is large *and* larger than survey sampling error explains (cluster-robust, areas as clusters), so
  regional comparisons do not drown in noise.
* **Exact versions.** `uv.lock` pins every package; the launcher installs with `--frozen`.
* **Census row type is asked, not guessed.** Household rows are weighted by household size, person
  rows by 1. Getting this wrong inflates population totals, so the readiness check warns when the
  data contradict the choice.
* **`lny` means the welfare variable is already in logs.** The readiness check blocks `lny` on
  welfare in levels, and warns when welfare looks like logs without `lny`.

## Planned

* R engine: run `scripts/run.R` with Rscript when R and the R `wbsae` are installed; same outputs.
* Release builder: zip with `SHA256SUMS` and an inventory of the files it contains.
* Guides; methodology and validation pages inside the app.

Patterns and layout ideas adapted from the EU SAE Workbench (github.com/Noboyoshida227/eu-sae-application, MIT
licence for its code): the seven-step wizard, saved run configurations, a readiness check before
running, background runs with status files, and a changelog section for fixes that change results.
No code, text or images are copied; the illustration and wording are our own.

## Diagnostics, stability and profiles (0.5.0)

* `fitmodel.fit` returns the arrays behind the diagnostic plots (`diag`); `diagnostics.py` draws them as
  SVG and gives the hints. No plotting library.
* `stability.check` refits with `wbsae` on area folds (fixed seed, so it is reproducible). Left-out areas
  are predicted with the fixed part only; the headcount comparison uses the normal error model and is
  shown only for log or untransformed welfare with fixed poverty lines.
* Poverty profiles: the worker asks the package for the draws (`ydump`, `addvars`). Group poverty rates
  are aggregated **in the app** from those draws (`profiles.py`): for each draw the population-weighted
  headcount by unit × category, then the mean and SD over draws. `rate_sd` is Monte Carlo spread only,
  not MSE. Composition comes from `wbsae.proc_stats`. `draws.wbsae` is deleted after the run unless the
  user keeps it.

## Survey clusters (0.6.0)

`survey_cluster` (optional) names the survey's PSU. `compare.clusters_of` returns it, or the area code
when it is not set; both the survey-census comparison and the direct estimates use it for
linearized, with-replacement cluster standard errors. PSUs are assumed nested in areas (the readiness
check warns otherwise). The setting does not change the model or the simulation.

## Results package, run comparison, layout (0.8.0)

* `package.py`: `prepare()` runs while the worker still holds the census (area codes by level, survey-census
  comparisons, covariate plots); `build()` writes `results_full.xlsx`, `model.json` and `figures/` after the
  simulation. Failures there are logged and never fail the run. `ensure()` builds it later for older runs.
* `runs.py`: compares finished runs (settings that differ, `model.json`, estimates side by side). Differences
  in SE units are indicative only: runs on the same data have correlated errors.
* Layout: `part(title)` markers in `app.py`; the script in `ui_parts.JS` groups each marker's following
  siblings into a part and, in tabs mode, shows one part at a time, triggering Shiny's `shown`/`hidden`
  so hidden outputs draw when opened. No server code depends on the layout.
* The run page polls `status.json` every second but replaces `run_status` only when a shown field changes,
  so outputs are not redrawn needlessly (redrawing every second made the page jump).

## Area codes, levels, welfare scale (0.9.0)

* `areas.py` owns the area code: `with_area` builds it from parts (`area_build`) right after a file is
  read (`data.load_survey`/`load_census`, `prep.prepare`, readiness), so everything downstream sees one
  numeric column. Codegen writes the same arithmetic (`prefix*10^D + part*10^(D-d) ...`) in all three
  languages; `tests/test_areas.py` checks it equals the original code.
* `levels(cfg)` is the single list of levels (digits dropped, name). Every menu and result label goes
  through `level_label`. `rep_level` and `group_level` are stored now; group models use them next.
* `compare` is shared by step 2 and the workbook (sheets "Area codes", "Area codes per parent",
  "Area codes not in census").
* Welfare scale and transformation are separate: `welfare_log` (sae `lny`) says what the variable is;
  `transform` says what the model does to it. `methods.model_var` and `scale_flags` are the only places
  that turn them into a dependent variable and sae flags. Old `transform: lny` maps to
  `welfare_log: true` in `RunConfig.from_dict`.

## Separate models, checks, report (0.10.0)

* `groups.py`: `cfg.models` holds each model's own settings (`MODEL_KEYS`) and units at `cfg.group_level`.
  `sub_config(cfg, i)` turns model i into an ordinary single-model RunConfig with `subset` (applied in
  `areas.with_area`, so every loader, check and script works on that group's rows) and seed + i + 1. Nothing
  downstream needs to know about groups except the worker loop, the recombination and the package.
* `recombine_tables` is self-contained so the Python script embeds the same function (exact match tested);
  R and Stata have equivalents.
* The app keeps one set of per-model inputs. `last_edit` says whose settings they show; switching saves
  the inputs into that model (or the starting settings) and loads the next. `current_config()` always has
  every model; `work_cfg()` is the edited model's sub-config, used by the per-model tools.
* `checks.py`: normality, x'b by quantile, twentile (in-sample with EB area effects; out-of-sample by
  area folds), all on the model scale. Run in `package.prepare` (needs the census) for every model.
* `report.py`: one `Doc` written to HTML and to a minimal .docx (no dependency).

## Compatibility (0.10.1)

* Supported: Python 3.10-3.13, shiny >= 1.2, pandas >= 1.5, numpy >= 1.22. No f-strings that need 3.12; downloads
  use `render.download`; step navigation uses `update_navset` or, before shiny 1.5, `update_navs`.
  `scripts/check_compat.py` runs the tests on the oldest set; run it before every release.
* `.gitignore` patterns for top-level folders start with `/`; a test checks that no pattern drops an app file.
