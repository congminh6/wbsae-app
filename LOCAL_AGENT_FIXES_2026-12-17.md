# wbsae-app: eight improvements (Minh, 2026-12-17)

Instructions for a coding agent working in `D:\Minh\wbsae-app` on Minh's computer.
Do these **after** `LOCAL_AGENT_INSTRUCTIONS.md` (the switch to wbsae 1.0.0 from PyPI,
version 0.11.0). If that has not been done, do it first.

Do not push, publish, upload or build a release zip. Show Minh the diff, screenshots of
each changed screen and the test results at the end.

---

## What you need to know about the app

Written from the app's build history (versions 0.1 to 0.10.3). Check each point against the
code and say where it differs.

- Python Shiny app. Work is done in numbered **steps**:
  1. data (survey, census, area codes, optional crosswalk);
  2. comparison (survey vs census covariates, area codes, model groups);
  3. model (model check, covariate selection, diagnostics, stability, assumption checks,
     compare transformations);
  4. run;
  5. results (tables, maps, survey vs model, workbook, report, scripts).
- **Separate models by group:** steps 2 and 3 have a "Settings for" selector, so each model
  group has its own covariates, selection, transformation and checks.
- **Covariate selection today:** "Select covariates" in step 3 calls `wbsae.model_auto`,
  using stepwise or forward AIC.
- **Scripts today:** step 5 generates `run.py`, `run.R` and `run.do`, with one block per model
  plus the recombination, and Copy and Download buttons. `run.py` reproduces the app exactly
  (tested). `run.R` and `run.do` have never been executed.
- **Report today:** `report.html` and `report.docx`, laid out like the Lao poverty map report.
- **Lao reference material:** in `D:\Minh\wbsae-app\old`. This holds the do-files 1.0, 2.0, 2.1,
  4.0, 5.1, 5.2, 6.0 and 7.4, and the report `Poverty Map_Report_Eng.pdf` ("Where are the poor
  in Lao PDR?").
- **Tests:** a pytest suite (about 142 tests), browser checks in `tests\browser\` (194 checks)
  and a settings round-trip (51 settings).

For each item below, Minh's own words come first, then what to build and how to know it is
done.

---

## 1. Model selection: sae auto model, stepwise or vselect, with code in three languages

> "modeling parts where I have the sae auto model using stepwise or vselect to find the best
> model, then we can also show the code by three software so one can run locally"

**What to build**
- In step 3 "Select covariates", offer these methods:
  - **sae auto model** (the Lao procedure, `sae_auto_model`):
    1. drop covariates with VIF > 5;
    2. backward stepwise at p < 0.2;
    3. fit the alpha model;
    4. refit by GLS, dropping insignificant terms until all p < 0.05.

    Check `wbsae.model_auto` and the Lao do-files in `old\` for the exact rules, and match them.
  - **Stepwise:** backward and forward, by p-value and by AIC. Keep the current options.
  - **vselect:** best-subset selection like Stata's `vselect` (Lindsey and Sheather), on the
    OLS welfare model, ranked by AIC, AICc, BIC and adjusted R².
    - Also offer vselect's forward and backward modes.
    - Best subsets grows fast, so cap it (for example 25 candidate covariates) and say so on
      screen when the cap applies.
- **Show what each method picked:** the chosen covariates, the score per step (or the best
  model of each size for vselect), and why each variable was dropped.
- **Separate models:** selection runs per model group, as now.
- **Code panel** under the selection, with Python, R and Stata tabs, each with Copy and
  Download. Each tab reproduces the same selection from the user's data:
  - **Python:** wbsae plus statsmodels.
  - **R:** wbsae, with `step()` for stepwise and `leaps::regsubsets` for best subsets.
  - **Stata:** `sae` 2.2.4, `stepwise`, and `vselect` with a commented `ssc install vselect`
    line.

**Done when**
- On the Albania example, each method returns a model.
- The Python code reproduces the app's chosen covariates exactly.
- Where R or Stata is installed, run their code once and report whether the chosen
  covariates match. If they differ, say why (for example ties, or how p-values are computed).
- The new options round-trip through saved settings.
- Tests cover each method.

---

## 2. Two dropdown menus at the top

> "fix the menu on tops there are 2 dropdowns"

**What to build**
- Find the two dropdowns at the top of the page. Take screenshots, and say what each one does
  and where it comes from in the code.
- If both lead to the same place (for example a navbar menu plus a step selector), keep one.
  - Keep the one that matches the numbered steps.
  - Move anything only the other one offers into the kept menu or into a Help menu.

**Done when**
- One menu at the top.
- Every page is still reachable.
- The browser checks are updated and pass.
- Before and after screenshots are in your report.

---

## 3. The changes list in the menu

> "changes list menu; need to move to git changes , short here"

**What to build**
- The full list of changes moves out of the app. It lives in `CHANGELOG.md` in the repo, with
  git commit history as the detailed record.
- In the app, the menu item shows a short list:
  - the current version and date;
  - the 3 to 5 most recent changes, one line each;
  - a line saying the full list is in `CHANGELOG.md` in the app folder.

  The app has no public repository, so no web link.
- The folder is already a git repository named wbsae-app; keep that name. Commit locally only.
  Check that `.gitignore` leaves out `dist\`, `.venv\`, outputs and `wbsae_source.txt`.
  Do not push.

**Done when**
- The menu item fits on one screen.
- `CHANGELOG.md` holds the full history.
- The change is a local commit.

---

## 4. A screen-by-screen walkthrough for users

> "screen by screen walkthrough for users (or auto record when you run it)"

**What to build**
- A script, for example `scripts\make_walkthrough.py`, that drives the app through the Albania
  example from step 1 to the results, using the same browser tooling as `tests\browser\`.
- At each screen it saves a screenshot. It writes `docs\walkthrough\walkthrough.md` with, for
  each screen:
  - the screenshot;
  - what the screen is for;
  - what to fill in or click;
  - what to look for before going on, such as a warning or a check.
- Option `--video`: record the whole run as a video (Playwright can record a video per page) to
  `docs\walkthrough\walkthrough.webm`. It has no narration; the markdown carries the words.
- Rerunning the script after a UI change refreshes all screenshots, so the guide stays
  current.
- Link the walkthrough from the in-app Help or guide.

**Done when**
- One command makes the markdown, the screenshots and (with `--video`) the video.
- Every step and every model sub-tab has a screen in it.

---

## 5. Next button inside the model step

> "when it is tab model, the next button should go to next sub tabs; not next step?"

**What to build**
- In step 3 (and in any other step with sub-tabs), Next moves to the next sub-tab.
- Only on the last sub-tab does Next go to the next step.
- Back mirrors this.
- Label the button so it says where it goes, for example "Next: Diagnostics" or
  "Next: Run".
- A sub-tab the user cannot use yet (for example before a model is fitted) is still visited,
  with its own message, rather than skipped silently.

**Done when**
- Clicking Next from the first model sub-tab visits each sub-tab in order, then the next step.
- The browser checks test this order.

---

## 6. Code at each stage, and all of it at the end

> "on code; we also can have code in each stage; then in the final stage all codes from
> comparison, var selection; modelling; and final code"

**What to build**
- **A code panel on each stage**, with Python, R and Stata tabs and Copy and Download:
  - step 1, data: loading, area codes, crosswalk;
  - step 2, comparison: covariate comparison and area means;
  - step 3, selection: as item 1;
  - step 3, model fit and checks;
  - step 5, the estimation run and recombination.
- **At the final stage**, one complete script per language that runs every stage in order,
  with a heading comment for each:
  1. data;
  2. comparison;
  3. variable selection;
  4. model and checks;
  5. estimation;
  6. outputs.

  It replaces today's `run.py`, `run.R` and `run.do`, and keeps their R and Stata version
  checks.
- Build the stage code and the final script from the same generator, so they never disagree.
- Separate models keep one block per model at each stage.

**Done when**
- On the Albania example, the final Python script reproduces the app's comparison table,
  selected covariates and estimates exactly.
- Each stage's Python code runs on its own.
- Where R or Stata is installed, run their final scripts once and report the differences
  (coefficients to about 1e-8; simulated estimates within Monte Carlo error).

---

## 7. A report structured like the Lao poverty map

> "how we can structure the report based on Lao example?"

**What to build**
- Read `old\Poverty Map_Report_Eng.pdf` and list its chapter and section titles, its tables
  and its figures.
- Compare them with the app's current `report.html` and `report.docx`, section by section, as a
  table: Lao section, app section, same / missing / different. Put this table in your report.
- Proposed outline. Adjust it to match the Lao report wherever they differ, and say where you
  did:
  1. **Summary:** the headline poverty rate, the number of poor, the main map and three or
     four findings.
  2. **Introduction:** purpose, and why small area estimation.
  3. **Data:** survey and census, years, coverage, area levels, and the comparison of
     covariates (Lao Appendix 1 style table).
  4. **Method:** the model (CensusEB or ELL), model groups (Lao: one per province, small ones
     pooled), variable selection (from item 1), transformation, and the alpha model.
  5. **Model checks:**
     - normality (Lao Figures 1 to 3);
     - x'b fit by quantile (Figure 4);
     - twentile check in-sample and out-of-sample (Figure 5);
     - stability;
     - the transformation comparison (Table 2).
  6. **Results:**
     - poverty headcount, gap and severity, and the number of poor by unit;
     - maps;
     - survey vs model at the representative level and nationally;
     - precision (CVs).
  7. **Limitations.**
  8. **Appendices:**
     - covariate comparison;
     - coefficients by model;
     - full tables by unit;
     - code (the final scripts from item 6).
- Each table and figure gets a one-line reading in plain words, as now.

**Done when**
- The comparison table is in your report.
- The report on the Albania example follows the agreed outline in both HTML and Word.
- No section is empty. Where something does not apply, the report says so, for example when
  there are no separate models.

---

## 8. Display name: wbsae Studio

> "Just the studio part in the landing page and logo or header"

The app's public name becomes **wbsae Studio**, with wbsae in lowercase as the package is
spelled. Use the subtitle "Small area estimation and poverty mapping" where there is room.

**Change the name only where users see it**
- the landing page title and the header or logo;
- the browser tab title;
- the About box: "wbsae Studio <version>, using wbsae <version>";
- `run_info.json`;
- the report's title page and footer, for example "Produced with wbsae Studio 0.12.0";
- the titles of `README.md`, `docs\INSTALL.md` and the in-app guide;
- the walkthrough from item 4;
- the comment header of the generated scripts, for example "Generated by wbsae Studio 0.12.0".

**Keep as they are**
- the repository and folder name `wbsae-app`;
- the Python package or module name;
- the launcher file names;
- the release zip name `wbsae-app-<version>.zip`;
- saved settings files, which must still load.

**Done when**
- No user-facing screen, report or generated script says "wbsae-app" or "wbsae app".
- A search for the old name lists only the kept places above.
- Settings saved by 0.11.0 still load.
- The browser checks are updated for the new titles and pass.

---

## Order and checks

1. **Order:** do items 3 and 2 first (small), then 5, then 1 and 6 together, then 4 last,
   so its screenshots show the final screens. Item 7 can go at any time, but show Minh the
   comparison table and the outline before changing the report.
2. **After each item:**
   - run the pytest suite, the browser checks and the settings round-trip;
   - add tests for new behaviour;
   - update the browser checks where the UI changed.
   Do item 8 (the name) before item 4, so the walkthrough shows the new name.
3. **Version:** bump to 0.12.0, with one CHANGELOG line per item.

## Leave for Minh

- **Not your call:** no push, publish, tag, upload or release zip.
- **Estimation stays as it is:** do not change how wbsae is called for the estimates
  themselves. Items 1 and 6 add selection and code display only.
- **Installs:** do not install anything system-wide; packages go in the project environment.
  For R's `leaps` or Stata's `vselect`, put the install line in the generated code, and do not
  install them on the machine without asking Minh.
- **Ask before the report:** show the item 7 outline and get Minh's yes before rewriting the
  report.

## What to report back

1. Per item: what changed, files touched, screenshots, and done-when results.
2. Test results: pytest, browser checks, settings round-trip.
3. For items 1 and 6: whether R and Stata were run, and any differences from Python.
4. For item 7: the Lao vs app comparison table and the proposed outline.
5. Anything in these instructions that did not match the app.
