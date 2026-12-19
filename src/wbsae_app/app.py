"""Guided interface (wizard) for wbsae.

Front page -> 1 Input data -> 2 Map variables -> 3 Model -> 4 Indicators & simulation
-> 5 Review & check -> 6 Run -> 7 Results.

Design rules (docs/DESIGN.md):
* Steps are panels of a hidden navset: every input exists all the time and keeps its value while
  another step is shown. Never rebuild step contents with render.ui.
* The step buttons are static; their colours (done / todo / current) are set from the server with a
  custom message, so re-rendering never resets them.
* Gating is soft: Next always works and each step lists what is still missing. Only Run waits for a
  readiness check without errors for the current settings.
* Everything a run needs is in one RunConfig, built by `current_config()`.
"""
from __future__ import annotations

import asyncio
import hashlib
import html
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from shiny import App, reactive, render, req, ui

from . import APP_NAME, __version__, codegen, results, runner, wbsae_origin
from .config import RunConfig, parse_numbers
from .data import numeric_columns, read_table
from .methods import FGT, INDICATORS, METHODS, TRANSFORMS
from .prep import derived_names, prepare
from .readiness import ERROR, WARNING, check, has_errors
from .ui_parts import CSS, HELP, JS, STEP_LOOK, icon, lab, note, sec
from .worker import STAGES

STEPS = [("data", "Input data", "Select the survey and the census, and say what one census row is."),
         ("vars", "Map variables", "Choose the column that holds each variable. The lists show the columns of your files."),
         ("model", "Model", "Choose the estimation method and how welfare is transformed."),
         ("sim", "Indicators & simulation", "Indicators, poverty lines, aggregation levels and replications."),
         ("review", "Review & check", "Read the summary, then check the data before running the model."),
         ("run", "Run", "The run continues in the background. This page shows each stage, then the result."),
         ("results", "Results", "Headline numbers, area estimates with their intervals, and the files.")]
# Shiny < 1.5 calls it update_navs (the pip route can meet an older Shiny already installed)
_update_navset = getattr(ui, "update_navset", None) or ui.update_navs

IDS = ["start"] + [s for s, _, _ in STEPS]
NONE = ""
LOCAL = os.environ.get("WBSAE_APP_LOCAL") == "1"   # set by the launcher: the app runs on this computer

WALKTHROUGH = {
    "Files": ("The Albania example uses simulated households and real municipal boundaries. "
              "Review the preloaded files and household row type; click Read the files if needed.",
              "Both survey and census should show their row counts."),
    "Area code": ("Review the preloaded area code and level names. These connect the survey, census and map.",
                  "Check the area-code summary and any unmatched codes before continuing."),
    "Variables": ("Review welfare, weights, household size and the boundary identifier. "
                  "The example's welfare variable is already in logs.",
                  "Required variables should be selected for both files."),
    "Area codes": ("Compare survey and census coverage at each area level.",
                   "The census can contain areas not sampled in the survey."),
    "Model groups": ("The example uses a national model. Separate models are optional.",
                     "Leave the existing settings unchanged for this walkthrough."),
    "Covariates": ("Review the selected covariates and any census area means.",
                   "Covariates should be defined consistently in both files."),
    "Compare survey and census": ("Click Compare covariates and review the flagged differences.",
                                  "Investigate important discrepancies rather than automatically dropping variables."),
    "Model settings": ("Review the method and welfare transformation. Keep the example's settings for this walkthrough.",
                       "The welfare-in-logs setting and model transformation are separate choices."),
    "Model check": ("Click Fit model and review coefficients and diagnostics. Covariate selection and stability "
                    "checks are optional and can take longer.",
                    "Refit after changing model settings; inspect any error shown before continuing."),
    "Assumption checks": ("Click Run the checks to review normality, prediction and twentile diagnostics.",
                          "Review the figures and caveats; comparison of transformations is optional."),
    "Indicators and replications": ("Review the poverty line, indicators, aggregation levels and replications. "
                                    "For a quick practice run, reduce Monte Carlo and bootstrap replications to 10.",
                                    "Practice estimates are not suitable for reporting; use more replications "
                                    "for a final analysis."),
    "Optional: benchmarking and profiles": ("Review these optional settings, or leave them off for the example.",
                                           "Profiles and saved draws can increase runtime and disk use."),
    "Summary and readiness": ("Review the configuration and click Check data readiness.",
                              "Resolve blocking errors and review warnings before running."),
    "Readiness details": ("Inspect the readiness results for errors and warnings.",
                          "After changing settings, run the readiness check again."),
    "Scripts": ("Optionally open the generated Python, R or Stata script for review.",
                "The run uses the saved model settings, not an unapplied selection."),
    "OLS model": ("Review the fitted OLS model when available.", "Use the other result tabs to inspect the run."),
    "GLS model": ("Review the fitted GLS model when available.", "The reported output depends on the method."),
    "Alpha model": ("Review the alpha model when available.", "Not every method reports a separate alpha model."),
    "Survey vs model": ("Compare estimates where the survey is representative.",
                        "Review survey intervals and substantial differences."),
    "Chart": ("Choose an indicator and area level, then review the chart and estimates.",
              "Interpret estimates together with their uncertainty."),
    "Map": ("Choose an indicator, level and map measure.", "Check the legend and areas not covered by the survey."),
    "Direct vs model": ("Compare direct survey and model estimates.",
                        "Direct estimates can be imprecise at fine levels."),
    "Poverty profile": ("Review profiles if they were requested before the run.",
                        "If no profile was requested, this section may be empty."),
    "Compare runs": ("Optionally compare this run with another completed run.",
                     "Differences do not by themselves establish statistical significance."),
    "Table and downloads": ("Review the estimate table or download the workbook and scripts.",
                            "The final HTML and Word reports are at the top of Results."),
}


def nav(step: str):
    i = IDS.index(step)
    back = ui.input_action_button(f"back_{step}", "< Back", class_="wb-btn-glass") if i > 0 else ui.span()
    nxt = (ui.input_action_button(f"next_{step}", "Next >", class_="btn-primary wb-btn-primary")
           if i < len(IDS) - 1 else ui.span())
    return ui.div(back, nxt, class_="wb-nav")


def walkthrough_stage_select(id_: str, label: str):
    return ui.div(ui.tags.label(label, **{"for": id_}),
                  ui.tags.select(*[ui.tags.option(f"{i}. {title}", value=step)
                                   for i, (step, title, _) in enumerate(STEPS, 1)],
                                 id=id_, class_="form-select form-select-sm"),
                  class_="wb-tour-stage")


def part(title: str):
    """Marks the start of a part of a step: shown as a sub-tab or as a section of one long page."""
    tip = WALKTHROUGH.get(title)
    return ui.TagList(ui.div(class_="wb-part-mark", **{"data-part": title}),
                      walkthrough_tip(*tip) if tip else None)


def walkthrough_tip(action: str, expected: str):
    return ui.panel_conditional(
        "input.walkthrough_enabled",
        ui.div(ui.tags.b("Albania walkthrough"), ui.p(action),
               ui.p(ui.tags.b("Check: "), expected), class_="wb-walkthrough"),
    )


STAGE_ALIASES = {"means": "data", "model_settings": "model", "sim_options": "simulation",
                 "run_stage": "simulation"}
STAGE_LANGUAGES = {"files": ("python", "r", "stata"), "data": ("python", "r", "stata"),
                   "comparison": ("python", "r", "stata"), "selection": ("python", "r", "stata"), "model": ("python", "r", "stata"),
                   "checks": ("python", "r", "stata"), "simulation": ("python", "r", "stata")}


def stage_code_panel(stage: str, title: str):
    base = STAGE_ALIASES.get(stage, stage)
    panels = []
    for label, lang, ext in (("Python", "python", "py"), ("R", "r", "R"), ("Stata", "stata", "do")):
        if lang not in STAGE_LANGUAGES[base]:
            panels.append(ui.nav_panel(label, note("info", f"{label} code for this operation is not available yet.")))
        else:
            id_ = f"{stage}_{lang}"
            panels.append(ui.nav_panel(label,
                ui.div(ui.tags.button("Copy", class_="btn btn-sm btn-outline-primary", type="button",
                                      onclick=f"wbCopy('stage_code_{id_}', this)"),
                       ui.download_button(f"dl_stage_{id_}", f"Download {stage}.{ext}", class_="btn-sm"),
                       style="display:flex;gap:.5rem;margin:.5rem 0"),
                ui.output_code(f"stage_code_{id_}")))
    return ui.tags.details(ui.tags.summary(title, class_="wb-sec", style="cursor:pointer"),
                  ui.p("Code uses the current settings. Interactive Python stages require the installed Studio. "
                       "The estimation section uses the saved model; final scripts also show the earlier stages.",
                       class_="text-muted", style="font-size:.82rem"),
                  ui.navset_tab(*panels), class_="wb-code-panel", style="margin:.8rem 0")


def environment_summary(report: dict):
    py, r, stata = report["python"], report["r"], report["stata"]
    missing = [f"{name}: {value}" for name, value in py["imports"].items()
               if str(value).startswith("MISSING")]
    python_status = (f"Python {py['version']}: required packages available." if py["python_ok"] else
                     f"Python {py['version']}: not ready. " +
                     ("; ".join(missing) if missing else "Python 3.10 or newer is required."))
    r_status = ("R not found (optional)." if not r["found"] else
                f"R: wbsae {r['wbsae']}." + (f" {r['error']}" if r.get("error") else ""))
    stata_status = ("Stata not found (optional)." if not stata["found"] else
                    "Stata found; the sae package has not been checked. Run 'which sae' in Stata.")
    return ui.div(ui.p(python_status), ui.p(r_status), ui.p(stata_status),
                  style="font-size:.85rem;margin:.7rem 0")


def report_panel(run_dir):
    if not run_dir:
        return note("info", "Complete a run to download its Lao-style report.")
    folder = Path(run_dir)
    html_exists = (folder / "report.html").is_file()
    word_exists = (folder / "report.docx").is_file()
    buttons = []
    if html_exists:
        buttons.append(ui.download_button("dl_report", "Download report (.html)", class_="btn-sm"))
    if word_exists:
        buttons.append(ui.download_button("dl_report_docx", "Download report (Word)", class_="btn-sm"))
    warning = (ui.p("The full report may be incomplete or unavailable. Check the run log for report errors.",
                    class_="text-danger") if not (html_exists and word_exists) else None)
    return ui.div(ui.tags.b("Final report"),
                  ui.p("Lao-style report with the run's methods, checks, results and appendices. "
                       "The HTML report contains figures; Word refers to the figures separately.",
                       class_="text-muted", style="font-size:.85rem"),
                  ui.div(*buttons, style="display:flex;gap:.5rem;flex-wrap:wrap"), warning,
                  class_="wb-card", style="padding:.8rem 1rem;margin:.5rem 0")


def step_panel(step: str, *content):
    i = IDS.index(step)
    _, title, sub = STEPS[i - 1]
    head = ui.div(ui.div(ui.div(f"Step {i} of {len(STEPS)}", class_="wb-eyebrow"), ui.h1(title),
                         ui.p(sub, class_="wb-sub")), class_="wb-pagehead wb-stephead")
    tips = {
        "run": ("Click Run model and wait for completion. Open the run log if it fails.",
                "A successful run shows See the results. Earlier results may remain visible until a new run completes."),
        "results": ("After the run completes, download the final report at the top of this page. "
                    "Explore the model, comparison, chart, map and table sections below.",
                    "The HTML report contains figures; the Word report refers to figures separately. "
                    "If a report is missing, check the run log."),
    }
    tip = walkthrough_tip(*tips[step]) if step in tips else None
    return ui.nav_panel(title, ui.div(head, tip, ui.output_ui(f"todo_{step}"), *content, nav(step),
                                      class_=f"wb-card wb-step wb-step-{step}"),
                        value=step)


def file_field(id_: str, label, tip: str):
    browse = ui.input_action_button(f"browse_{id_}", "Browse…") if LOCAL else None
    return ui.div(ui.div(ui.input_text(id_, lab(label, tip, True), width="100%"), browse, class_="wb-file"),
                  ui.output_ui(f"active_{id_}"))


def front_page():
    head = ui.div(
        ui.div(ui.div("Small Area Estimation Studio", class_="wb-eyebrow"),
               ui.h1("Poverty and welfare, area by area"),
               ui.p("Combine a household survey with a census to estimate poverty and inequality for every area, "
                    "with a measure of uncertainty for each estimate.", class_="wb-sub")),
        ui.div(ui.input_action_button("new_run", "New model run  \u2192", class_="wb-btn-primary"),
               class_="wb-headctl"),
        class_="wb-pagehead")
    kpis = ui.div(*[ui.div(ui.div(label, class_="l"), ui.div(value, class_="v"), ui.div(sub, class_="s"),
                           class_="wb-glass wb-kcard")
                    for label, value, sub in (
                        ("Guided steps", "7", "from your files to the final report"),
                        ("Estimation methods", "3", "CensusEB, EB and ELL, bootstrap MSE"),
                        ("Interval for every area", "95%", "with standard error and CV"),
                        ("Scripts with every run", "3", "Python, R and Stata"))],
                  class_="wb-kgrid")
    names = ["Shkoder", "Kukes", "Lezhe", "Diber", "Durres", "Tirane", "Elbasan", "Fier",
             "Berat", "Korce", "Vlore", "Gjirokaster"]
    shades = ["#fde3cf", "#f4a66c", "#f8c4a0", "#e8704f", "#fbd5bb", "#fde7d6", "#f3a067", "#f8c09a",
              "#f8c4a0", "#f3a067", "#fbd5bb", "#fde7d6"]
    tile_map = ui.div(
        ui.div(ui.tags.b("Poverty map"), ui.span("Tile map, example shading"), class_="wb-ct"),
        ui.div(*[ui.div(n, style=f"background:{c}") for n, c in zip(names, shades)], class_="wb-tilemap"),
        ui.div(ui.span("Lower"), ui.tags.i(), ui.span("Higher"), class_="wb-legend"),
        ui.p("Your estimates appear here after a run, as a map with the boundaries you choose.", class_="wb-foot"),
        class_="wb-card2")
    steps = ui.div(
        ui.div(ui.tags.b("How a model run works"), ui.span("7 steps"), class_="wb-ct"),
        ui.tags.table(
            ui.tags.thead(ui.tags.tr(ui.tags.th("Step"), ui.tags.th("What you do"))),
            ui.tags.tbody(*[ui.tags.tr(ui.tags.td(ui.div(icon(*STEP_LOOK[s], "xs"), ui.span(f"{i}. {t}"),
                                                         class_="wb-stepcell")),
                                       ui.tags.td(sub))
                            for i, (s, t, sub) in enumerate(STEPS, 1)]),
            class_="wb-tbl"),
        class_="wb-card2")
    software = ui.div(
        ui.div(ui.tags.b("Software and packages"), ui.span("R and Stata optional"), class_="wb-ct"),
        ui.tags.ul(ui.tags.li("Python and the wbsae package"),
                   ui.tags.li("R and the R wbsae package, to run the R scripts"),
                   ui.tags.li("Stata and sae, to run the Stata scripts"), class_="wb-dots"),
        ui.input_action_button("check_environment", "Check software", class_="wb-btn-glass btn-sm"),
        ui.output_ui("environment_status"),
        ui.tags.details(ui.tags.summary("One-time package setup"),
            ui.p("Python 3.10 or newer, from the extracted Studio folder (Windows):"),
            ui.tags.pre(r"python -m pip install ."),
            ui.p("macOS or Linux:"),
            ui.tags.pre("python3 -m pip install ."),
            ui.p("R: install the wbsae source archive supplied by the maintainer, replacing the path:"),
            ui.tags.pre('install.packages("path/to/wbsae.tar.gz", repos = NULL, type = "source")\n'
                        "library(wbsae)"),
            ui.p("For R, install haven to read Stata files or arrow to read Parquet files."),
            ui.p("Stata:"),
            ui.tags.pre("ssc install sae\nwhich sae"),
            ui.p("Stata model checks require Stata 16 or newer."),
            style="font-size:.82rem;margin-top:.7rem"),
        ui.p("Checks run on the server." if not LOCAL else "", class_="wb-foot"),
        class_="wb-card2")

    def tile(id_, title, sub, ico, color, tip=None):
        kw = {"title": tip} if tip else {}
        kw["aria-label"] = f"{title}: {sub}"
        return ui.input_action_button(id_, ui.TagList(icon(ico, color, "xs"), ui.tags.b(title), ui.span(sub),
                                                      ui.span("\u2192", class_="go")),
                                      class_="wb-tile", **kw)
    start = ui.div(
        ui.div(ui.tags.b("Start from an example"), ui.span("no files needed"), class_="wb-ct"),
        ui.div(tile("walkthrough_start", "Guided example", "Albania; the guide points to each control",
                    "compass", "c-purple"),
               tile("demo_run", "Demo", "Simulated data, a full run in seconds", "run", "c-orange"),
               tile("albania_run", "Albania", "Real municipal boundaries, simulated households", "results",
                    "c-green", "Real municipal boundaries of Albania with a simulated census and household survey"),
               class_="wb-tiles3"),
        class_="wb-card2")
    load = ui.div(
        ui.div(ui.tags.b("Load saved settings"), ui.span("every run saves its settings"), class_="wb-ct"),
        ui.div(ui.div(ui.input_selectize("recent", "A previous run", choices={}, width="100%"),
                      ui.div(ui.input_action_button("load_recent", "Load", class_="wb-btn-glass btn-sm"),
                             class_="wb-btns"),
                      class_="wb-loadrow"),
               ui.div(ui.input_text("load_path", "Or a config.yml file", width="100%"),
                      ui.div(ui.input_action_button("browse_load_path", "Browse\u2026", class_="wb-btn-glass btn-sm")
                             if LOCAL else None,
                             ui.input_action_button("load_cfg", "Load file", class_="wb-btn-glass btn-sm"),
                             class_="wb-btns"),
                      class_="wb-loadrow"),
               class_="wb-grid-even"),
        class_="wb-card2")
    return ui.nav_panel("Start", ui.div(head, kpis,
                                        ui.div(tile_map, steps, class_="wb-grid-a"),
                                        ui.div(software, start, load, class_="wb-grid-b"),
                                        class_="wb-landing"),
                        value="start")


def dock():
    """The step buttons as a floating icon dock (static buttons; the wb-stepper message colours them)."""
    steps = [ui.input_action_button(f"go_{s}", ui.TagList(icon(*STEP_LOOK[s]), ui.span(str(i), class_="n"),
                                                          ui.span(t, class_="lbl")))
             for i, (s, t, _) in enumerate(STEPS, 1)]
    help_svg = ui.HTML('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
                       '<path d="M9.6 9.3a2.5 2.5 0 1 1 3.4 2.3c-.7.3-1 .8-1 1.5v.4"/><path d="M12 16.8h.01"/></svg>')
    return ui.div(
        ui.div(*steps, class_="wb-steps"),
        ui.div(class_="wb-dock-sep"),
        ui.tags.button(ui.span(help_svg, class_="wb-ico c-plain"), ui.span("How to run a model", class_="lbl"),
                       type="button", class_="btn wb-dock-btn", onclick="document.getElementById('help_steps').click()"),
        ui.tags.button(ui.span(__version__, class_="wb-ico c-plain wb-ver"), ui.span("About this Studio", class_="lbl"),
                       type="button", class_="btn wb-dock-btn", onclick="document.getElementById('notes_about').click()"),
        class_="wb-dock", role="navigation", **{"aria-label": "Steps"})


def guides_menu():
    items = [ui.tags.li(ui.input_action_link(f"help_{k}", t, class_="dropdown-item")) for k, (t, _) in HELP.items()]
    return ui.div(ui.tags.button("Guides", class_="btn btn-sm dropdown-toggle", type="button",
                                 **{"data-bs-toggle": "dropdown"}),
                  ui.tags.ul(*items, class_="dropdown-menu dropdown-menu-end"), class_="dropdown")


def notes_menu():
    items = [
        ui.tags.li(ui.input_action_link("help_changes", "Changes", class_="dropdown-item")),
        ui.tags.li(ui.input_action_link("notes_about", "About", class_="dropdown-item")),
    ]
    return ui.div(ui.tags.button("Notes", class_="btn btn-sm dropdown-toggle", type="button",
                                 **{"data-bs-toggle": "dropdown"}),
                  ui.tags.ul(*items, class_="dropdown-menu dropdown-menu-end"), class_="dropdown")


app_ui = ui.page_fluid(
    ui.tags.style(CSS), ui.tags.script(JS),
    ui.div(ui.div(icon("grid", "c-blue", "sm"),
                  ui.div(ui.input_action_link("go_start", APP_NAME),
                         ui.tags.small("Small area estimation and poverty mapping"), class_="wb-brand"),
                  class_="wb-brandrow"),
           ui.div(ui.div(ui.tags.button("Side", type="button", class_="btn btn-sm", **{"data-dock": "side"},
                                        onclick="wbSetDock('side')"),
                         ui.tags.button("Top", type="button", class_="btn btn-sm", **{"data-dock": "top"},
                                        onclick="wbSetDock('top')"),
                         class_="btn-group wb-layout wb-dockmode", title="Step menu at the side or at the top",
                         **{"aria-label": "Step menu position"}),
                  ui.div(ui.tags.button("Long page", type="button", class_="btn btn-sm", **{"data-layout": "long"},
                                        onclick="wbSetLayout('long')"),
                         ui.tags.button("Tabs", type="button", class_="btn btn-sm", **{"data-layout": "tabs"},
                                        onclick="wbSetLayout('tabs')"),
                         class_="btn-group wb-layout", title="Show each step as one long page, or its parts as tabs"),
                  guides_menu(), notes_menu(),
                  style="display:flex;gap:.4rem"), class_="wb-top"),
    dock(),
    ui.div(
        ui.panel_conditional("input.wizard !== 'start'",
            ui.div(walkthrough_stage_select("wb-tour-stage", "Walkthrough starting stage"),
                   ui.input_checkbox("walkthrough_enabled", "Show Albania walkthrough guidance", value=False),
                   ui.panel_conditional("input.walkthrough_enabled",
                       ui.div(ui.tags.button("Start pointing tour", type="button",
                                             class_="btn btn-sm btn-outline-primary", onclick="wbTourStart()"),
                              ui.span(" Uses the current settings; the tour will not run the model for you.",
                                      class_="text-muted", style="font-size:.8rem;margin-left:.4rem"))),
                   id="wb-walkthrough-controls", class_="wb-walkthrough-toggle", style="display:none")),
        ui.div(
            ui.div(ui.span(id="wb-tour-progress"),
                   ui.tags.button("Close", type="button", id="wb-tour-close",
                                  class_="btn btn-sm btn-outline-secondary"),
                   class_="wb-tour-header"),
            walkthrough_stage_select("wb-tour-jump", "Jump to stage"),
            ui.tags.h2(id="wb-tour-title"),
            ui.p(id="wb-tour-description"),
            ui.p(id="wb-tour-status", role="status"),
            ui.div(ui.tags.button("Back", type="button", id="wb-tour-back", class_="btn btn-sm btn-outline-primary"),
                   ui.tags.button("Find control", type="button", id="wb-tour-show",
                                  title="Return to the highlighted control if you moved away.",
                                  class_="btn btn-sm btn-outline-primary"),
                   ui.tags.button("Next", type="button", id="wb-tour-next", class_="btn btn-sm btn-primary"),
                   class_="wb-tour-actions"),
            id="wb-tour", class_="wb-tour", role="dialog", **{"aria-labelledby": "wb-tour-title"},
            style="display:none"),
        ui.div(id="wb-tour-arrow", class_="wb-tour-arrow", style="display:none", **{"aria-hidden": "true"}),
        ui.panel_conditional(
            "input.wizard !== 'start'",
            ui.div(ui.div(ui.download_button("save_cfg", "Save settings", class_="btn-sm wb-btn-glass"),
                          ui.input_action_button("to_load", "Load settings", class_="btn-sm wb-btn-glass"),
                          style="display:flex;gap:.4rem"), class_="wb-head")),
        ui.navset_hidden(
            front_page(),
            step_panel("data",
                       part("Files"),
                       ui.input_text("title", lab("Name of this run", "Used in the run folder name and the report."),
                                     width="50%"),
                       ui.layout_columns(
                           ui.div(sec("Survey"),
                                  file_field("survey_path", "Survey file", "Household survey with welfare. Accepted: "
                                             ".csv, .dta (Stata), .parquet. One row per household.")),
                           ui.div(sec("Census"),
                                  file_field("census_path", "Census file", "Census (or census sample) with the same "
                                             "covariates and area code as the survey."),
                                  ui.input_radio_buttons("census_rows", lab("Each row of the census file is",
                                                         "Decides how people are counted. A household row is weighted "
                                                         "by household size; a person row by 1.", True),
                                                         {"household": "a household", "person": "a person"}, inline=True)),
                       ),
                       ui.div(sec("Maps (optional)"),
                              ui.div(ui.div(ui.input_text("boundary_path", lab("Area boundaries", "GeoJSON (.geojson) or "
                                            "shapefile (.shp, or a .zip with the shapefile). Needed only for maps; "
                                            "it must hold the area code (or a higher-level code) of each polygon."),
                                                          width="100%"),
                                            ui.input_action_button("browse_boundary_path", "Browse…") if LOCAL else None,
                                            class_="wb-file"), ui.output_ui("active_boundary_path"))),
                       note("info", "A person file read as households counts each person once per household member. "
                                    "The readiness check warns when the household size contradicts your choice."),
                       ui.input_action_button("read_files", "Read the files", class_="btn-outline-primary btn-sm"),
                       stage_code_panel("files", "Code: read the files"),
                       part("Area code"),
                       sec("Area code"),
                       ui.p("The area code links survey and census households to places. It is numeric and "
                            "hierarchical: dropping its last digits gives the level above (e.g. 10203 = prefix 1, "
                            "province 02, district 03). Read the files first.", class_="text-muted",
                            style="font-size:.85rem"),
                       ui.input_radio_buttons("area_mode", None, {"column": "The area code is a column in both files",
                                                                  "build": "Build it from columns (e.g. province + "
                                                                           "district)"}, inline=True),
                       ui.panel_conditional("input.area_mode === 'column'",
                           ui.layout_columns(ui.input_selectize("area", lab("Area code", "Numeric hierarchical code, "
                                                                "the same in both files.", True), choices={}),
                                             ui.div(), col_widths=(5, 7))),
                       ui.panel_conditional("input.area_mode === 'build'",
                           ui.div(ui.layout_columns(
                                      ui.input_text("ab_name", lab("Name of the new code", "Added to both files."),
                                                    value="HID"),
                                      ui.input_numeric("ab_prefix", lab("Leading digit", "Keeps leading zeros (e.g. "
                                                       "province 01): 1 gives 10102 rather than 102. 0 for none."),
                                                       value=1, min=0, max=9),
                                      ui.div(), col_widths=(4, 3, 5)),
                                  ui.layout_columns(ui.tags.b("Part, from the top", style="font-size:.8rem"),
                                                    ui.tags.b("Digits", style="font-size:.8rem"),
                                                    ui.tags.b("Survey column", style="font-size:.8rem"),
                                                    ui.tags.b("Census column", style="font-size:.8rem"),
                                                    col_widths=(3, 2, 3, 4)),
                               ui.layout_columns(
                                   ui.input_text("ab_label_1", None, placeholder="province"),
                                   ui.input_numeric("ab_digits_1", None, value=None, min=1, max=9),
                                   ui.input_selectize("ab_svy_1", None, choices={}),
                                   ui.input_selectize("ab_cen_1", None, choices={}),
                                   col_widths=(3, 2, 3, 4)),
                               ui.layout_columns(
                                   ui.input_text("ab_label_2", None, placeholder="district"),
                                   ui.input_numeric("ab_digits_2", None, value=None, min=1, max=9),
                                   ui.input_selectize("ab_svy_2", None, choices={}),
                                   ui.input_selectize("ab_cen_2", None, choices={}),
                                   col_widths=(3, 2, 3, 4)),
                               ui.layout_columns(
                                   ui.input_text("ab_label_3", None, placeholder="village"),
                                   ui.input_numeric("ab_digits_3", None, value=None, min=1, max=9),
                                   ui.input_selectize("ab_svy_3", None, choices={}),
                                   ui.input_selectize("ab_cen_3", None, choices={}),
                                   col_widths=(3, 2, 3, 4)),
                               ui.layout_columns(
                                   ui.input_text("ab_label_4", None, placeholder="part 4"),
                                   ui.input_numeric("ab_digits_4", None, value=None, min=1, max=9),
                                   ui.input_selectize("ab_svy_4", None, choices={}),
                                   ui.input_selectize("ab_cen_4", None, choices={}),
                                   col_widths=(3, 2, 3, 4)),
                                  ui.p("Each part is padded to its digits, the same in both files (as tostring with "
                                       "leading zeros). The names may differ between the files.",
                                       class_="text-muted", style="font-size:.8rem"),
                                  class_="wb-card", style="padding:.6rem .9rem")),
                       ui.layout_columns(
                           ui.input_text("lvl_drops", lab("Levels: digits dropped", "From fine to coarse, e.g. 0 2 4 "
                                         "= the area itself, the code without its last 2 digits, without its last "
                                         "4. Filled from the built code."), placeholder="0 2 4"),
                           ui.input_text("lvl_names", lab("Level names", "In the same order, e.g. district, "
                                         "province, national. Used in every table, map and report."),
                                         placeholder="district, province, national"),
                           col_widths=(4, 8)),
                       ui.output_ui("area_view"),
                       ui.tags.details(
                           ui.tags.summary("Optional: crosswalk when the survey uses other area codes than the census",
                                           style="font-size:.85rem;margin:.4rem 0"),
                           ui.layout_columns(
                               ui.input_text("crosswalk_path", lab("Crosswalk file", "A table with one row per survey "
                                             "area code and the census code it corresponds to (e.g. after a change of "
                                             "boundaries). Survey codes not in it are kept."), placeholder="crosswalk.csv",
                                             width="100%"),
                               ui.input_text("crosswalk_from", lab("Survey-code column"), placeholder="svy_code"),
                               ui.input_text("crosswalk_to", lab("Census-code column"), placeholder="cen_code"),
                               col_widths=(6, 3, 3))),
                       ui.layout_columns(
                           ui.input_select("rep_level", lab("Survey-representative level", "Where the survey gives "
                                           "reliable direct estimates (often province or region). Results are "
                                           "compared with the survey there first."), {}),
                           ui.input_select("group_level", lab("Model groups", "One national model, or separate models "
                                           "for groups of units at this level (often the representative level); "
                                           "set up in step 3."), {}),
                           col_widths=(6, 6)),
                       stage_code_panel("data", "Code: prepare data and area codes")),
            step_panel("vars",
                       part("Variables"),
                       ui.layout_columns(
                           ui.div(sec("Survey"),
                                  ui.input_selectize("welfare", lab("Welfare per person", "Per capita (or equivalised) "
                                                     "welfare, not the household total.", True), choices={}),
                                  ui.input_checkbox("welfare_log", lab("Welfare is in logs (ln)", "Tick if the welfare "
                                                    "variable is already the natural log of welfare (sae option lny). "
                                                    "Estimates and poverty lines are then in welfare levels. The "
                                                    "transformation (step 3) is a separate choice.")),
                                  ui.input_selectize("survey_weight", lab("Sampling weight", "Household sampling weight. "
                                                     "Without it the model is fitted unweighted."), choices={}),
                                  ui.input_selectize("survey_hhsize", lab("Household size (survey)", "Used to weight "
                                                     "the direct survey estimates by people (results page, "
                                                     "benchmarking)."), choices={}),
                                  ui.input_selectize("survey_cluster", lab("Survey clusters (PSU)", "Primary sampling "
                                                     "unit (enumeration area). Used for the standard errors of "
                                                     "direct survey estimates and in the survey-census comparison. "
                                                     "Without it, areas are the clusters and direct intervals "
                                                     "exist only for levels above the area."), choices={})),
                           ui.div(sec("Census"),
                                  ui.input_selectize("uniqid", lab("Household id", "Unique id of each census row.", True),
                                                     choices={}),
                                  ui.panel_conditional("input.census_rows === 'household'",
                                                       ui.input_selectize("hhsize", lab("Household size",
                                                                          "Number of people in the household: used to "
                                                                          "count people in the census.", True), choices={})),
                                  ui.input_selectize("census_weight", lab("Expansion factor (census sample)", "Only when "
                                                     "the census file is a sample of the census (e.g. 10% of "
                                                     "households): the number of households each row stands for. "
                                                     "The census weight becomes household size × this factor."),
                                                     choices={})),
                           ui.div(sec("Both files"),
                                  ui.output_ui("area_shown")),
                       ),
                       ui.panel_conditional("input.boundary_path && input.boundary_path.trim() !== ''",
                           ui.layout_columns(
                               ui.div(sec("Boundary file (maps)"),
                                      ui.input_selectize("boundary_id", lab("Area code column", "The column of the "
                                                         "boundary file that holds the code of each polygon."),
                                                         choices={})),
                               ui.div(sec("\u00a0"),
                                      ui.input_select("boundary_level", lab("These codes are", "Areas: the same codes "
                                                      "as the area code. Higher levels: the area code without its "
                                                      "last digits, e.g. districts when the area code is "
                                                      "district + area."),
                                                      {str(k): ("Area codes" if k == 0 else f"Area code without last {k} digit(s)")
                                                       for k in range(7)})),
                               ui.div(), col_widths=(4, 4, 4))),
                       part("Area codes"),
                       ui.div(ui.tags.b("Area codes: survey and census", style="font-size:.95rem"),
                              ui.p("How the places in the survey match the census at each level, and how much of "
                                   "welfare differs between places (location effects). The top administrative level "
                                   "is usually the same in both files; the census is more detailed and complete "
                                   "below it.", class_="text-muted", style="font-size:.82rem;margin:.2rem 0 .5rem"),
                              ui.output_ui("area_cmp"), class_="wb-card", style="padding:.8rem 1rem"),
                       part("Model groups"),
                       ui.output_ui("groups_intro"),
                       ui.panel_conditional("input.group_level !== ''",
                           ui.div(ui.tags.b("Separate models by group", style="font-size:.95rem"),
                                  ui.p("One line per model: a name, a colon, and the units at the group level it "
                                       "covers (pool small units, e.g. 'north: 101, 102, 103'). Each model has its "
                                       "own covariates, comparison, transformation and alpha model: choose the model "
                                       "under 'Settings for' and set it up in this step and in step 3. Results are "
                                       "recombined after the run.", class_="text-muted",
                                       style="font-size:.82rem;margin:.2rem 0 .5rem"),
                                  ui.layout_columns(
                                      ui.div(ui.input_text_area("groups_text", None, rows=6, width="100%",
                                                                placeholder="north: 101, 102, 103\nsouth: 104, 105"),
                                             ui.div(ui.input_action_button("groups_apply", "Apply groups",
                                                                           class_="btn-sm btn-primary"),
                                                    ui.input_action_button("groups_default", "One model per unit",
                                                                           class_="btn-sm btn-outline-primary"),
                                                    ui.input_action_button("groups_copy", "Copy current settings to "
                                                                           "all models",
                                                                           class_="btn-sm btn-outline-secondary"),
                                                    style="display:flex;gap:.5rem;flex-wrap:wrap")),
                                      ui.output_ui("groups_view"), col_widths=(5, 7)),
                                  class_="wb-card", style="padding:.8rem 1rem")),
                       part("Covariates"),
                       ui.panel_conditional("input.group_level !== ''",
                           ui.div(ui.input_select("edit_model", lab("Settings for", "The covariates, area means, "
                                                  "comparison (this step) and model settings and checks (step 3) "
                                                  "below belong to this model, on its own data."),
                                                  {"": "Starting settings (copied to new models)"}, width="100%"),
                                  ui.output_ui("edit_banner2"), class_="wb-editing")),
                       ui.layout_columns(
                           ui.div(sec("Area means from the census"),
                                  ui.input_selectize("area_means", lab("Census variables to average by area",
                                                     "Census means by area (e.g. share of households with electricity) "
                                                     "are added to both files as <variable>_m<level> and can be chosen "
                                                     "as covariates. They capture local conditions and reduce the area "
                                                     "effect, and so the MSE. Any census variable can be used, also "
                                                     "ones not in the survey."), choices={}, multiple=True,
                                                     width="100%"),
                                  ui.input_action_button("clear_area_means", "Clear area-mean variables",
                                                         class_="btn-sm btn-outline-secondary")),
                           ui.div(sec("\u00a0"),
                                  ui.input_select("area_means_level", lab("Averaged over", "The level of the means: the "
                                                  "area itself, or a higher level (area code without its last digits)."),
                                                  {str(k): ("Area code" if k == 0 else f"Area code without last {k} digit(s)") for k in range(7)})),
                           ui.div(sec("\u00a0"),
                                  ui.input_selectize("area_means_levels", lab("Also averaged over", "More levels for the "
                                                     "same variables, e.g. district and province means together "
                                                     "(as _m_d_ and _m_p_ in the Lao do-files)."),
                                                     {str(k): ("Area code" if k == 0 else f"Area code without last {k} digit(s)") for k in range(7)},
                                                     multiple=True)),
                           col_widths=(6, 3, 3)),
                       ui.input_selectize("covariates", lab("Covariates", "Variables in both files with the same "
                                          "definition, and area means. Compare them below before choosing.", True),
                                          choices={}, multiple=True, width="100%"),
                       ui.input_action_button("clear_covariates", "Clear covariates", class_="btn-sm btn-outline-secondary"),
                       ui.tags.details(
                           ui.tags.summary("Paste a covariate list", style="font-size:.85rem;margin:.5rem 0"),
                           ui.p("Paste names separated by spaces, commas, semicolons or new lines. Matching is "
                                "case-sensitive. Matched numeric variables in both files, and available area means, "
                                "are added to the current model.", class_="text-muted", style="font-size:.82rem"),
                           ui.input_text_area("covariates_text", None, rows=3, width="100%",
                                              placeholder="educ elec rooms"),
                           ui.input_action_button("match_covariates", "Verify and add matched variables",
                                                  class_="btn-sm btn-outline-primary"),
                           ui.output_ui("match_covariates_result")),
                       stage_code_panel("means", "Code: prepare area means"),
                       part("Compare survey and census"),
                       ui.div(ui.div(ui.tags.b("Compare survey and census", style="font-size:.95rem"),
                                     ui.div(ui.input_select("cmp_level", None, {"": "National only"} | {
                                                str(k): f"Also by area code without last {k} digit(s)" for k in range(1, 7)},
                                                width="20rem"),
                                            ui.input_action_button("cmp_btn", "Compare covariates",
                                                                   class_="btn-sm btn-outline-primary"),
                                            style="display:flex;gap:.6rem;align-items:center"),
                                     style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:.5rem"),
                              ui.p("Checks that each covariate measures the same thing in both files: means, "
                                   "distributions (continuous) or category shares, and census values outside the "
                                   "survey's range. Differences are flagged only when larger than survey sampling "
                                   "error explains.", class_="text-muted", style="font-size:.82rem;margin:.3rem 0"),
                              ui.output_ui("cmp_view"),
                              stage_code_panel("comparison", "Code: compare survey and census"),
                              class_="wb-card", style="padding:.8rem 1rem;margin-top:.8rem")),
            step_panel("model",
                       part("Model settings"),
                       ui.panel_conditional("input.group_level !== ''",
                           ui.div(ui.input_select("edit_model3", lab("Settings for", "Each model has its own "
                                                  "transformation, alpha model and checks; the method and "
                                                  "replications are shared."),
                                                  {"": "Starting settings (copied to new models)"}, width="100%"),
                                  ui.output_ui("edit_banner3"), class_="wb-editing")),
                       ui.layout_columns(
                           ui.div(sec("Method"),
                                  ui.input_radio_buttons("method", None, {k: m.label for k, m in METHODS.items()},
                                                         selected="h3"),
                                  ui.output_ui("method_note")),
                           ui.div(sec("Welfare"),
                                  ui.input_select("transform", lab("Transformation", "Applied to the welfare variable "
                                                  "as it is (in logs if ticked in step 2). Log: model ln(welfare) of "
                                                  "welfare in levels. Box-Cox and log-shift pick the parameter that "
                                                  "removes skewness."),
                                                  TRANSFORMS, selected="none", width="100%"),
                                  ui.panel_conditional("['h3','elleb','ell'].includes(input.method)",
                                                       ui.input_selectize("zvar", lab("Alpha model variables",
                                                                          "Optional: variables explaining "
                                                                          "heteroskedasticity of household errors."),
                                                                          choices={}, multiple=True, width="100%"),
                                                       ui.input_selectize("yhat", lab("… interacted with the prediction",
                                                                          "Alpha-model variables multiplied by the "
                                                                          "predicted welfare (_one: the prediction "
                                                                          "itself)."), choices={}, multiple=True,
                                                                          width="100%"),
                                                       ui.input_selectize("yhat2", lab("… with the squared prediction",
                                                                          "As above, with the squared prediction."),
                                                                          choices={}, multiple=True, width="100%"),
                                                       ui.input_action_button("clear_alpha", "Clear alpha variables",
                                                                              class_="btn-sm btn-outline-secondary")),
                                  ui.panel_conditional("input.method === 'reml2'",
                                                       ui.input_numeric("reml2_area_digits", lab("Area level",
                                                                        "The area is the area code without its last "
                                                                        "… digits; the code itself is the subarea."), 2,
                                                                        min=1)),
                                  ui.panel_conditional("input.method === 'ell'",
                                                       ui.input_select("eta", "Area effects", ["normal", "nonnormal"]),
                                                       ui.input_select("epsilon", "Household errors", ["normal", "nonnormal"]))),
                           col_widths=(6, 6)),
                       ui.p("Engine: Python. Every run also saves the same run as an R and a Stata script.",
                            class_="text-muted", style="font-size:.82rem"),
                       stage_code_panel("model_settings", "Code: fit the configured model"),
                       part("Model check"),
                       ui.div(ui.div(ui.tags.b("Model check", style="font-size:.95rem"),
                                     ui.div(ui.input_action_button("fit_btn", "Fit model", class_="btn-sm btn-primary"),
                                            ui.input_action_button("stab_btn", "Check stability",
                                                                   class_="btn-sm btn-outline-primary"),
                                            ui.input_select("sel_method", "Selection method",
                                                            {"sae_auto": "SAE auto model",
                                                             "stepwise_backward": "Stepwise — backward, by p-value",
                                                             "stepwise_forward": "Stepwise — forward, by p-value",
                                                             "aic_backward": "Stepwise — backward, by AIC",
                                                             "aic_forward": "Stepwise — forward, by AIC",
                                                             "vselect_best": "vselect — best subsets",
                                                             "vselect_forward": "vselect — forward",
                                                             "vselect_backward": "vselect — backward"},
                                                            selected="sae_auto", width="100%"),
                                            ui.input_numeric("sel_pr", "p-value threshold (%)", 5.0, min=0.1, max=50,
                                                             step=0.1),
                                            ui.input_numeric("sel_vif", "Maximum VIF", 5.0, min=1, step=0.1),
                                            ui.input_select("sel_metric", "Best-subset ranking",
                                                            {"aic": "AIC", "aicc": "AICc", "bic": "BIC",
                                                             "adj_r2": "Adjusted R²"},
                                                            selected="aic", width="100%"),
                                            ui.input_action_button("select_btn", "Select covariates",
                                                                   class_="btn-sm btn-outline-primary"),
                                            style="display:flex;gap:.8rem;align-items:center;flex-wrap:wrap;"
                                                  "font-size:.85rem"),
                                     style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:.5rem"),
                              ui.p("Fits the welfare model on the survey before simulating, with diagnostic plots. "
                                   "Check stability refits it 10 times, each time leaving out a tenth of the survey "
                                   "areas, and predicts the areas left out. "
                                   "Select covariates "
                                   "drops collinear variables (VIF above 5), then selects the welfare model and the "
                                   "alpha model from the covariates in step 2.", class_="text-muted",
                                   style="font-size:.82rem;margin:.3rem 0"),
                              ui.panel_conditional(
                                  "input.sel_method === 'vselect_best'",
                                  note("warn", "Best-subset selection can fit up to 33,554,431 models at the "
                                       "25-candidate cap. It may take a very long time; reduce the candidate list "
                                       "or use a stepwise method.")),
                              ui.output_ui("fit_view"), ui.output_ui("stab_view"),
                              stage_code_panel("selection", "Code: select covariates"),
                              stage_code_panel("model", "Code: fit the model"),
                              class_="wb-card", style="padding:.8rem 1rem;margin-top:.4rem"),
                       part("Assumption checks"),
                       ui.div(ui.div(ui.tags.b("Normality, prediction and twentile checks", style="font-size:.95rem"),
                                     ui.div(ui.input_action_button("lao_btn", "Run the checks",
                                                                   class_="btn-sm btn-primary"),
                                            ui.input_action_button("sweep_btn", "Compare transformations",
                                                                   class_="btn-sm btn-outline-primary"),
                                            style="display:flex;gap:.6rem;align-items:center"),
                                     style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:.5rem"),
                              ui.p("As in the Lao poverty map (Figures 1-5): is welfare on the model scale and are the "
                                   "residuals close to normal (density, P-P, Q-Q, Shapiro-Wilk); does the linear "
                                   "prediction x'b have the same distribution in the survey and the census; and does "
                                   "the model reproduce the share of the survey below each of its own percentiles "
                                   "(in-sample, and out-of-sample by leaving out a tenth of the areas at a time). "
                                   "Compare transformations repeats the fit and the checks for each transformation "
                                   "(Lao Table 2).", class_="text-muted", style="font-size:.82rem;margin:.3rem 0"),
                              ui.output_ui("lao_view"), ui.output_ui("sweep_view"),
                              stage_code_panel("checks", "Code: run assumption checks"),
                              class_="wb-card", style="padding:.8rem 1rem;margin-top:.4rem")),
            step_panel("sim",
                       part("Indicators and replications"),
                       ui.layout_columns(
                           ui.div(sec("Indicators"),
                                  ui.input_checkbox_group("indicators", None, INDICATORS, selected=["fgt0", "fgt1", "fgt2"])),
                           ui.div(sec("Poverty line"),
                                  ui.input_radio_buttons("pline_source", lab("Poverty line source", "A fixed value, or a "
                                                         "census column when lines differ across households."),
                                                         {"value": "Numeric value", "column": "Column in census"},
                                                         inline=True),
                                  ui.panel_conditional("input.pline_source === 'value'",
                                                       ui.input_text("plines", lab("Poverty line(s)", "Same unit as "
                                                                     "welfare (per person, per day or year). Several "
                                                                     "lines: separate with commas."), width="100%")),
                                  ui.panel_conditional("input.pline_source === 'column'",
                                                       ui.input_selectize("plinevar", "Poverty line variable", choices={}))),
                           ui.div(sec("Levels and replications"),
                                  ui.input_text("aggids", lab("Aggregation levels", "Digits dropped from the area code: "
                                                "0 = areas, 2 = the code without its last two digits, ..."), value="0"),
                                  ui.panel_conditional("input.method !== 'ell'",
                                                       ui.input_numeric("mcrep", lab("Monte Carlo replications",
                                                                        "Simulations of census welfare for the "
                                                                        "point estimates."), 100, min=1),
                                                       ui.input_numeric("bsrep", lab("Bootstrap replications",
                                                                        "Parametric bootstrap for the MSE."), 100, min=1)),
                                  ui.panel_conditional("input.method === 'ell'",
                                                       ui.input_numeric("rep", "Simulations", 100, min=1)),
                                  ui.panel_conditional("['reml','reml2'].includes(input.method)",
                                                       ui.input_checkbox("appendsvy", "Use observed survey households (EB)")),
                                  ui.input_numeric("seed", lab("Random seed", "The same seed, data, settings and "
                                                   "package versions give the same results."), 20261106)),
                       ),
                       note("info", "10–20 replications for a quick test; 100 or more (200+ for the bootstrap) "
                                    "for estimates you report."),
                       stage_code_panel("simulation", "Code: full estimation run"),
                       part("Optional: benchmarking and profiles"),
                       ui.panel_conditional("['h3','elleb'].includes(input.method)",
                           ui.layout_columns(
                               ui.div(sec("Benchmarking (optional)"),
                                      ui.input_checkbox("bm_on", lab("Benchmark to direct survey estimates",
                                                        "Ratio-adjusts the estimates so that they add up to the "
                                                        "direct survey estimates at a level where the survey is "
                                                        "representative (e.g. regions). Both the benchmarked and "
                                                        "the original estimates are kept.")),
                                      ui.panel_conditional("input.bm_on",
                                          ui.input_select("bm_level", "Benchmark level", {str(k): ("Area code" if k == 0 else f"Area code without last {k} digit(s)") for k in range(1, 7)}, selected="2"),
                                          ui.input_checkbox_group("bm_ind", None, {"fgt0": "Poverty headcount",
                                                                  "mean": "Mean welfare"}, selected=["fgt0"], inline=True))),
                               ui.div(), col_widths=(6, 6))),
                       ui.panel_conditional("['h3','elleb','ell'].includes(input.method)",
                           ui.layout_columns(
                               ui.div(sec("Poverty profiles (optional)"),
                                      ui.input_selectize("profile_vars", lab("Poverty by census characteristic",
                                                         "Categorical census variables (e.g. urban, head's "
                                                         "education, sector). The results show the poverty rate and "
                                                         "the share of the poor in each category, by area and "
                                                         "nationally, from the simulated welfare."), choices={},
                                                         multiple=True, width="100%")),
                               ui.div(sec("\u00a0"),
                                      ui.input_checkbox("save_draws", lab("Keep the simulated welfare (draws.wbsae)",
                                                        "One welfare value per census household and Monte Carlo "
                                                        "draw, for your own analysis (wbsae.proc_indicators, "
                                                        "proc_stats). Can be large: the readiness check gives the "
                                                        "size."))),
                               col_widths=(8, 4))),
                       stage_code_panel("sim_options", "Code: estimation with these options")),
            step_panel("review",
                       part("Summary and readiness"),
                       ui.layout_columns(
                           ui.div(sec("Configuration summary"), ui.output_ui("summary")),
                           ui.div(sec("Data files"), ui.output_ui("files_status"),
                                  sec("Data readiness"), ui.output_ui("readiness_status"),
                                  ui.input_action_button("check_btn", "Check data readiness", class_="btn-primary")),
                           col_widths=(7, 5)),
                       part("Readiness details"),
                       ui.output_ui("readiness_table"),
                       part("Scripts"),
                       sec("The same run as a script"),
                       ui.p("Follows every choice in steps 1-4: one national model, or one block per model group "
                            "with its own settings followed by the recombination.", class_="text-muted",
                            style="font-size:.82rem"),
                       ui.tags.details(ui.tags.summary("Show full scripts", class_="wb-sec", style="cursor:pointer"),
                       ui.navset_tab(*[ui.nav_panel(name, ui.div(
                           ui.tags.button("Copy", class_="btn btn-sm btn-outline-primary", type="button",
                                          onclick=f"wbCopy('code_{key}', this)"),
                           ui.download_button(f"dl_code_{key}", f"Download {fname}", class_="btn-sm"),
                           style="display:flex;gap:.5rem;margin:.5rem 0"), ui.output_code(f"code_{key}"))
                           for name, key, fname in (("Python", "python", "run.py"), ("R", "r", "run.R"),
                                                    ("Stata", "stata", "run.do"))]), class_="wb-code-panel")),
            step_panel("run",
                       part("Run model"),
                       ui.output_ui("run_gate"),
                       ui.div(ui.input_action_button("run_btn", "Run model", class_="btn-success"),
                              ui.input_action_button("stop_btn", "Stop", class_="btn-outline-danger"),
                              style="display:flex;gap:.5rem;margin-bottom:.8rem"),
                       ui.output_ui("run_panel"),
                       ui.output_ui("run_poll_warning"),
                       stage_code_panel("run_stage", "Code: full estimation run"),
                       ui.tags.details(ui.tags.summary("Run log", style="font-size:.85rem"),
                                       ui.output_code("run_log"))),
            step_panel("results",
                       ui.output_ui("results_head"),
                       ui.div(ui.output_ui("results_report"), id="report_area"),
                       ui.layout_columns(ui.input_select("res_ind", "Indicator", {}),
                                         ui.input_select("res_level", "Level", {}, width="100%"), col_widths=(6, 5)),
                       part("OLS model"),
                       ui.output_ui("result_ols"),
                       part("GLS model"),
                       ui.output_ui("result_gls"),
                       part("Alpha model"),
                       ui.output_ui("result_alpha"),
                       part("Survey vs model"),
                       ui.div(ui.tags.b("Survey vs model where the survey is representative", style="font-size:.95rem"),
                              ui.p("The model takes its welfare distribution from the survey, so the first check is "
                                   "that it reproduces the survey's own estimates where the survey is reliable: "
                                   "nationally and at the survey-representative level (step 1). Each model estimate "
                                   "should lie inside the survey's 95% interval (PSU-clustered).", class_="text-muted",
                                   style="font-size:.82rem;margin:.3rem 0"),
                              ui.output_ui("rep_view"), class_="wb-card", style="padding:.8rem 1rem;margin-top:.4rem"),
                       part("Chart"),
                       ui.output_ui("kpis"),
                       ui.output_ui("chart"),
                       part("Map"),
                       ui.div(ui.div(ui.tags.b("Map", style="font-size:.95rem"),
                                     ui.div(ui.input_radio_buttons("map_measure", None, {"estimate": "Estimate",
                                                                   "cv": "Coefficient of variation",
                                                                   "number": "Number of poor"}, inline=True),
                                            ui.input_radio_buttons("map_classes", None, {"quantile": "Quantile classes",
                                                                   "equal": "Equal intervals"}, inline=True),
                                            ui.input_checkbox("map_oos", "Hatch areas not in the survey", True),
                                            ui.download_button("dl_map", "Map (.svg)", class_="btn-sm"),
                                            style="display:flex;gap:1.2rem;flex-wrap:wrap;align-items:center;"
                                                  "font-size:.85rem"),
                                     style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:.5rem"),
                              ui.output_ui("map_view"), class_="wb-card", style="padding:.8rem 1rem;margin-top:.8rem"),
                       part("Direct vs model"),
                       ui.div(ui.tags.b("Direct survey estimates vs model", style="font-size:.95rem"),
                              ui.p("Where the survey has households, compares the model estimate with the direct "
                                   "survey estimate and its 95% interval (survey PSUs, or else areas, as clusters). Use a level where "
                                   "the survey is representative; at finer levels the direct intervals are wide.",
                                   class_="text-muted", style="font-size:.82rem;margin:.3rem 0"),
                              ui.output_ui("direct_view"), class_="wb-card", style="padding:.8rem 1rem;margin-top:.8rem"),
                       part("Poverty profile"),
                       ui.div(ui.output_text("has_profiles"), style="display:none"),
                       ui.panel_conditional("output.has_profiles === 'yes'",
                           ui.div(ui.div(ui.tags.b("Poverty profile", style="font-size:.95rem"),
                                         ui.div(ui.input_select("prof_var", None, {}, width="12rem"),
                                                ui.input_select("prof_line", None, {}, width="10rem"),
                                                ui.download_button("dl_profiles", "Profiles (.csv)", class_="btn-sm"),
                                                style="display:flex;gap:.6rem;align-items:center"),
                                         style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:.5rem"),
                                  ui.output_ui("profile_view"), class_="wb-card",
                                  style="padding:.8rem 1rem;margin-top:.8rem")),
                       part("Compare runs"),
                       ui.div(ui.div(ui.tags.b("Compare runs", style="font-size:.95rem"),
                                     ui.input_action_button("rc_refresh", "Refresh the list", class_="btn-sm"),
                                     style="display:flex;justify-content:space-between;align-items:center"),
                              ui.p("Runs of the same exercise with different settings: method, covariates, "
                                   "transformation, alpha model, replications. The first run chosen is A, the "
                                   "reference.", class_="text-muted", style="font-size:.82rem;margin:.3rem 0"),
                              ui.input_selectize("rc_runs", "Runs to compare (2 to 4)", choices={}, multiple=True,
                                                 width="100%", options={"maxItems": 4}),
                              ui.layout_columns(ui.input_select("rc_ind", "Indicator", {}),
                                                ui.input_select("rc_level", "Level", {}),
                                                ui.div(ui.download_button("dl_rc", "Comparison (.xlsx)",
                                                                          class_="btn-sm"),
                                                       style="margin-top:1.9rem"), col_widths=(5, 4, 3)),
                              ui.output_ui("rc_view"), class_="wb-card", style="padding:.8rem 1rem;margin-top:.8rem"),
                       part("Table and downloads"),
                       ui.div(ui.download_button("dl_all", "All results (.zip)", class_="btn-sm btn-primary"),
                              ui.download_button("dl_full", "Full workbook (.xlsx)", class_="btn-sm btn-outline-primary"),
                              ui.download_button("dl_csv", "Estimates (.csv)", class_="btn-sm"),
                              ui.download_button("dl_xlsx", "Estimates (.xlsx)", class_="btn-sm"),
                              ui.download_button("dl_scripts", "Scripts and settings (.zip)", class_="btn-sm"),
                              ui.input_action_button("open_folder", "Open the run folder", class_="btn-sm")
                              if LOCAL else None,
                              style="display:flex;gap:.5rem;flex-wrap:wrap;margin:.6rem 0 1rem"),
                       ui.tags.details(ui.tags.summary("Model", style="font-size:.9rem;font-weight:600"),
                                       ui.output_code("model_txt")),
                       sec("Estimates at this level"), ui.output_data_frame("est_table")),
            id="wizard", selected="start"),
        class_="wb-main"),
    title=APP_NAME,
)


def _choices(cols, optional=False):
    d = {c: c for c in cols}
    return ({NONE: "(not used)"} | d) if optional else d


def model_section(summary: str, kind: str) -> str:
    """Extract the actual fitted model's printed section, retaining group labels."""
    groups = re.split(r"(?m)^(==== Model .+ ====)\s*$", summary)
    if len(groups) > 1:
        return "\n\n".join(
            f"{groups[i]}\n{model_section(groups[i + 1], kind) or f'No separate {kind.upper()} model was reported.'}"
            for i in range(1, len(groups), 2)
        )
    sections = {"ols": "OLS model:", "gls": "GLS model:", "alpha": "Alpha model:"}
    out, lines, group, active = [], [], "", False

    def finish():
        if lines:
            out.append((group + "\n" if group else "") + "\n".join(lines).strip())
            lines.clear()

    for line in summary.splitlines():
        text = line.strip()
        if text.startswith("==== Model ") and text.endswith(" ===="):
            finish()
            group, active = text, False
        elif text in sections.values():
            finish()
            active = text == sections[kind]
        elif active and text in ("Model settings", "Beta model diagnostics", "Alpha model diagnostics",
                                 "Model parameters"):
            finish()
            active = False
        elif active:
            lines.append(line)
    finish()
    return "\n\n".join(out)


def _pick_file(kind: str) -> str:
    """Native file dialog on this computer (local use only), in a separate process."""
    types = {"data": "[('Data', '*.csv *.dta *.parquet'), ('All', '*.*')]",
             "boundary": "[('Boundaries', '*.geojson *.json *.shp *.zip'), ('All', '*.*')]"}.get(
        kind, "[('Settings', '*.yml *.yaml')]")
    code = ("import tkinter as tk; from tkinter import filedialog as f; r=tk.Tk(); r.withdraw(); "
            "r.attributes('-topmost', True); print(f.askopenfilename(filetypes=" + types + "))")
    try:
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=600)
        return out.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


SUMMARY_LABELS = [
    ("1. Input data", [("Survey file", "survey_path"), ("Census file", "census_path"), ("One census row is", "census_rows")]),
    ("2. Map variables", [("Welfare", "welfare"), ("Welfare in logs", "_wlog"), ("Sampling weight", "survey_weight"),
                          ("Household size (survey)", "survey_hhsize"), ("Survey clusters (PSU)", "survey_cluster"),
                          ("Household id", "uniqid"),
                          ("Household size", "hhsize"), ("Census expansion factor", "census_weight"),
                          ("Area code", "area"), ("Area means from the census", "_means"), ("Covariates", "covariates"),
                          ("Boundary file (maps)", "boundary_path"), ("Boundary code column", "boundary_id")]),
    ("3. Model", [("Method", "method"), ("Transformation", "transform"), ("Alpha model", "zvar"),
                  ("… × prediction", "yhat"), ("… × squared prediction", "yhat2")]),
    ("4. Indicators & simulation", [("Indicators", "indicators"), ("Poverty lines", "plines"),
                                    ("Poverty line variable", "plinevar"), ("Aggregation levels", "aggids"),
                                    ("Replications", "_reps"), ("Benchmarking", "_bm"),
                                    ("Poverty profiles by", "profile_vars"), ("Keep simulated welfare", "_draws"),
                                    ("Seed", "seed")]),
]


def summary_html(cfg: RunConfig) -> str:
    m = METHODS[cfg.method]
    rows = []
    for title, items in SUMMARY_LABELS:
        rows.append(f'<tr class="sec"><td colspan="2">{title}</td></tr>')
        for label, key in items:
            if key == "_reps":
                v = f"{cfg.mcrep} Monte Carlo × {cfg.bsrep} bootstrap" if m.reps == "mcbs" else f"{cfg.rep} simulations"
            elif key == "method":
                v = m.label
            elif key == "_wlog":
                v = "yes (lny)" if cfg.welfare_log else "no (levels)"
            elif key == "transform":
                v = TRANSFORMS.get(cfg.transform, cfg.transform)
            elif key == "hhsize" and cfg.census_rows == "person":
                v = "(not used: person rows)"
            elif key == "_means":
                lvl = "area" if cfg.area_means_level == 0 else f"area code without last {cfg.area_means_level} digit(s)"
                v = f"{', '.join(cfg.area_means)} (by {lvl})" if cfg.area_means else None
            elif key == "_draws":
                v = "yes" if cfg.save_draws else "no"
            elif key == "_bm":
                v = (f"{', '.join(cfg.benchmark_indicators)} at area code without last {cfg.benchmark_level} digit(s)"
                     if cfg.benchmark_level is not None else "none")
            else:
                v = getattr(cfg, key)
                v = ", ".join(f"{x:g}" if isinstance(x, float) else str(x) for x in v) if isinstance(v, list) else v
            v = v if v not in (None, "", []) else "(not selected)"
            rows.append(f"<tr><th>{label}</th><td>{html.escape(str(v))}</td></tr>")
    from . import areas, groups
    if groups.is_grouped(cfg):
        rows.append(f'<tr class="sec"><td colspan="2">Separate models by '
                    f'{html.escape(areas.level_label(cfg, cfg.group_level, False))} (step 2: model groups; the rows '
                    'above for covariates and model are the starting settings)</td></tr>')
        for m in cfg.models:
            v = (f"units {', '.join(map(str, m['units']))}; {len(m.get('covariates', []))} covariates; transformation "
                 f"{TRANSFORMS.get(m.get('transform', 'none'), m.get('transform'))}"
                 + (f"; alpha model {', '.join(m.get('zvar', []))}" if m.get("zvar") else ""))
            rows.append(f"<tr><th>{html.escape(m['name'])}</th><td>{html.escape(v)}</td></tr>")
    return f'<table class="wb-sum" width="100%">{"".join(rows)}</table>'


def server(input, output, session):
    cols = reactive.value({"survey": [], "census": []})
    checked = reactive.value(None)       # hash of the settings that passed the readiness check
    issues = reactive.value(None)
    current_run = reactive.value(None)
    pending = reactive.value(None)
    file_info = reactive.value({})
    both_cols = reactive.value([])      # numeric columns in both files
    cmp_res = reactive.value(None)      # covariate comparison
    fit_res = reactive.value(None)      # model check
    sel_res = reactive.value(None)      # covariate selection (to apply)
    selection_history = reactive.value(None)
    stab_res = reactive.value(None)     # stability check
    covariate_match = reactive.value(None)
    environment_result = reactive.value(None)

    @reactive.effect
    @reactive.event(input.check_environment)
    async def _check_environment():
        from . import environment
        with ui.Progress() as progress:
            progress.set(message="Checking software and packages...")
            try:
                report = await asyncio.to_thread(environment.check)
            except OSError as exc:
                environment_result.set(str(exc))
                return
        environment_result.set(report)

    @render.ui
    def environment_status():
        result = environment_result()
        if result is None:
            return ui.p("Not checked yet.", class_="text-muted", style="font-size:.85rem;margin:.5rem 0")
        if isinstance(result, str):
            return note("err", f"Software check failed: {result}")
        return environment_summary(result)

    # ---------------- navigation ----------------
    def goto(step):
        _update_navset("wizard", selected=step)

    def bind(step):
        i = IDS.index(step)

        @reactive.effect
        @reactive.event(input[f"go_{step}"])
        def _():
            goto(step)

        if i > 0:
            @reactive.effect
            @reactive.event(input[f"back_{step}"])
            def _b():
                goto(IDS[i - 1])

        if i < len(IDS) - 1:
            @reactive.effect
            @reactive.event(input[f"next_{step}"])
            def _n():
                goto(IDS[i + 1])

    for s in IDS:
        bind(s)

    @reactive.effect
    @reactive.event(input.to_load)
    def _to_load():
        goto("start")

    # ---------------- help ----------------
    def show_help(key):
        @reactive.effect
        @reactive.event(input[f"help_{key}"])
        def _():
            t, body = HELP[key]
            ui.modal_show(ui.modal(ui.HTML(body), title=t, easy_close=True, size="l"))

    for k in HELP:
        show_help(k)

    @reactive.effect
    @reactive.event(input.help_changes)
    def _changes():
        ui.modal_show(ui.modal(
            ui.p(ui.tags.b(f"Version {__version__}"),
                 ui.tags.br(),
                 ui.tags.small("Released 2026-12-18")),
            ui.tags.ul(
                ui.tags.li("Windows launcher: setup works where hard links are refused; clearer errors."),
                ui.tags.li("Small Area Estimation Studio: new name, Guides and Notes menus, software check."),
                ui.tags.li("Python, R and Stata code for each section, and a Lao-style final report."),
                ui.tags.li("Covariate selection: sae auto model, stepwise and vselect."),
                ui.tags.li("A guided Albania example that points to each control."),
                ui.tags.li("wbsae now installs from PyPI; faster data preparation and comparison."),
            ),
            ui.p(ui.tags.a("View full changelog on GitHub",
                           href="https://github.com/congminh6/wbsae-app/blob/main/CHANGELOG.md",
                           target="_blank", rel="noopener"),
                 " or open CHANGELOG.md in the app folder.", class_="text-muted"),
            title="Recent changes",
            easy_close=True,
        ))

    @reactive.effect
    @reactive.event(input.notes_about)
    def _about():
        import wbsae
        ui.modal_show(ui.modal(
            ui.p(f"{APP_NAME} {__version__} · using wbsae {wbsae.__version__} · Python {sys.version.split()[0]}"),
            ui.p(f"wbsae is used from: {wbsae_origin()}", class_="text-muted", style="font-size:.85rem"),
            ui.p("R and Python ports of the World Bank Stata package sae (Corral, Molina, Nguyen and others)."),
            ui.p(f"Runs are saved in {runner.runs_root()}"), title="About", easy_close=True))

    # ---------------- settings ----------------
    def current_config():
        problems = []
        try:
            plines = parse_numbers(input.plines()) if input.pline_source() == "value" else []
        except ValueError:
            plines = []
            problems.append("Poverty lines must be numbers separated by commas.")
        try:
            aggids = parse_numbers(input.aggids(), int) or [0]
        except ValueError:
            aggids = [0]
            problems.append("Aggregation levels must be whole numbers separated by commas.")
        area_build, area_name = area_build_input()
        lv = level_inputs()
        mk = model_inputs()
        ed = editing_index()
        nat = dict(national_rv()) if ed is not None else mk
        models = [dict(m) for m in models_rv()] if lv[2] is not None else []
        if ed is not None and ed < len(models):
            models[ed].update(mk)
        cfg = RunConfig(
            title=input.title() or "", survey_path=input.survey_path() or "", census_path=input.census_path() or "",
            census_rows=input.census_rows(), welfare=input.welfare() or "", area=area_name,
            area_build=area_build, area_levels=lv[0], rep_level=lv[1], group_level=lv[2],
            uniqid=input.uniqid() or "", survey_weight=input.survey_weight() or None,
            hhsize=(input.hhsize() or None) if input.census_rows() == "household" else None,
            census_weight=input.census_weight() or None, survey_hhsize=input.survey_hhsize() or None,
            survey_cluster=input.survey_cluster() or None,
            area_means=nat["area_means"], area_means_level=nat["area_means_level"],
            area_means_levels=nat["area_means_levels"], models=models,
            covariates=nat["covariates"], yhat=nat["yhat"], yhat2=nat["yhat2"],
            benchmark_level=int(input.bm_level()) if (input.bm_on() and input.bm_level()) else None,
            benchmark_indicators=list(input.bm_ind() or []),
            profile_vars=list(input.profile_vars() or []), save_draws=bool(input.save_draws()),
            plinevar=(input.plinevar() or None) if input.pline_source() == "column" else None,
            method=input.method(), welfare_log=bool(input.welfare_log()), transform=nat["transform"],
            zvar=nat["zvar"],
            reml2_area_digits=input.reml2_area_digits() or 1, eta=input.eta(), epsilon=input.epsilon(),
            selection_method=nat["selection_method"], selection_pr=nat["selection_pr"],
            selection_vif=nat["selection_vif"], selection_metric=nat["selection_metric"],
            selection_history=nat.get("selection_history"),
            comparison_level=int(input.cmp_level()) if input.cmp_level() else None,
            indicators=list(input.indicators() or []), plines=plines, aggids=aggids,
            mcrep=input.mcrep() or 1, bsrep=input.bsrep() or 1, rep=input.rep() or 1,
            appendsvy=bool(input.appendsvy()), seed=input.seed() or 0,
            boundary_path=(input.boundary_path() or "").strip() or None,
            boundary_id=input.boundary_id() or None, boundary_level=int(input.boundary_level() or 0),
            crosswalk_path=(input.crosswalk_path() or "").strip().strip('"') or None,
            crosswalk_from=(input.crosswalk_from() or "").strip() or None,
            crosswalk_to=(input.crosswalk_to() or "").strip() or None)
        return cfg.normalize(), problems

    # ---------------- separate models by group: the model whose settings the inputs show ----------------
    models_rv = reactive.value([])         # [{name, units, covariates, transform ...}] (groups.MODEL_KEYS)
    national_rv = reactive.value({})       # the starting settings while a model is being edited
    last_edit = reactive.value("")         # the model the inputs currently hold ("" = starting settings)

    def model_inputs() -> dict:
        return {"covariates": list(input.covariates() or []), "transform": input.transform(),
                "zvar": list(input.zvar() or []), "yhat": list(input.yhat() or []), "yhat2": list(input.yhat2() or []),
                "area_means": list(input.area_means() or []), "area_means_level": int(input.area_means_level() or 0),
                "area_means_levels": [int(x) for x in (input.area_means_levels() or [])],
                "selection_method": input.sel_method(), "selection_pr": float(input.sel_pr() or 5),
                "selection_vif": float(input.sel_vif() or 5),
                "selection_metric": input.sel_metric(), "selection_history": selection_history()}

    def editing_index():
        e = last_edit()
        if e in ("", None) or level_inputs()[2] is None:
            return None
        i = int(e)
        return i if i < len(models_rv()) else None

    def work_cfg():
        """The settings the per-model tools (comparison, model check, selection, stability) work on: the
        model being edited, on its group's data, or the national settings."""
        from . import groups
        cfg = state()[0]
        i = editing_index()
        if i is not None and groups.is_grouped(cfg) and i < len(cfg.models):
            return groups.sub_config(cfg, i)
        return cfg

    def show_model_inputs(d: dict):
        """Put one model's (or the starting) settings into the inputs."""
        from .prep import derived_names
        selection_history.set(d.get("selection_history"))
        tmp = RunConfig(area_means=list(d.get("area_means", [])), area_means_level=int(d.get("area_means_level", 0)),
                        area_means_levels=list(d.get("area_means_levels", []))).normalize()
        cov = list(both_cols()) + derived_names(tmp)
        ui.update_selectize("area_means", selected=list(d.get("area_means", [])))
        ui.update_select("area_means_level", selected=str(d.get("area_means_level", 0)))
        ui.update_selectize("area_means_levels", selected=[str(x) for x in d.get("area_means_levels", [])])
        ui.update_selectize("covariates", choices=_choices(cov), selected=list(d.get("covariates", [])))
        ui.update_selectize("zvar", choices=_choices(cov), selected=list(d.get("zvar", [])))
        for k in ("yhat", "yhat2"):
            ui.update_selectize(k, choices={"_one": "_one (the prediction itself)"} | _choices(cov),
                                selected=list(d.get(k, [])))
        ui.update_select("transform", selected=d.get("transform", "none"))
        ui.update_select("sel_method", selected=d.get("selection_method", "sae_auto"))
        ui.update_numeric("sel_pr", value=float(d.get("selection_pr", 5)))
        ui.update_numeric("sel_vif", value=float(d.get("selection_vif", 5)))
        ui.update_select("sel_metric", selected=d.get("selection_metric", "aic"))

    def edit_choices():
        return {"": "Starting settings (copied to new models)"} | {
            str(i): f"Model {i + 1}: {m['name']} ({len(m['units'])} unit(s))" for i, m in enumerate(models_rv())}

    def switch_to(new: str):
        """Keep the inputs' settings in the model they belong to, then show another model's."""
        with reactive.isolate():
            prev = last_edit()
            loading = pending() is not None       # settings still being applied: the inputs are not theirs yet
            cur = model_inputs()
            ms = [dict(m) for m in models_rv()]
            if loading:
                pass
            elif prev in ("", None):
                national_rv.set(cur)
            elif int(prev) < len(ms):
                ms[int(prev)].update(cur)
                models_rv.set(ms)
            target = national_rv() if new in ("", None) else (ms[int(new)] if int(new) < len(ms) else national_rv())
        if prev != new:
            show_model_inputs(target)
            cmp_res.set(None)
            fit_res.set(None)
            stab_res.set(None)
            lao_res.set(None)
            sweep_res.set(None)
        last_edit.set(new or "")

    @reactive.effect
    @reactive.event(input.edit_model, ignore_init=True)
    def _edit_model():
        new = input.edit_model() or ""
        if new != last_edit():
            switch_to(new)
        if (input.edit_model3() or "") != new:
            ui.update_select("edit_model3", selected=new)

    @reactive.effect
    @reactive.event(input.edit_model3, ignore_init=True)
    def _edit_model3():
        if (input.edit_model3() or "") != (input.edit_model() or ""):
            ui.update_select("edit_model", selected=input.edit_model3() or "")

    @reactive.effect
    def _edit_menus():
        ch = edit_choices()
        with reactive.isolate():
            sel = last_edit() if last_edit() in ch else ""
        ui.update_select("edit_model", choices=ch, selected=sel)
        ui.update_select("edit_model3", choices=ch, selected=sel)

    def group_units(cfg) -> list:
        from .data import load_census
        c = RunConfig.from_dict({**cfg.to_dict(), "models": [], "subset": None})
        cen = load_census(c)
        u = np.floor(pd.to_numeric(cen[cfg.area], errors="coerce").dropna() / 10 ** int(cfg.group_level))
        return sorted(set(u.astype("int64").tolist()))

    def groups_to_text(ms) -> str:
        return "\n".join(f"{m['name']}: {', '.join(str(u) for u in m['units'])}" for m in ms)

    def set_models(ms):
        """New list of models (the inputs go back to the starting settings)."""
        if last_edit() not in ("", None):
            switch_to("")
        models_rv.set(ms)
        ui.update_text_area("groups_text", value=groups_to_text(ms))

    def starting_settings() -> dict:
        return dict(national_rv()) if last_edit() not in ("", None) else model_inputs()

    @reactive.effect
    @reactive.event(input.groups_default)
    def _groups_default():
        from . import groups
        cfg = state()[0]
        if cfg.group_level is None or not cfg.area:
            return
        try:
            units = group_units(cfg)
        except Exception as e:  # noqa: BLE001
            ui.notification_show(f"Cannot read the census units: {e}", type="error")
            return
        base = starting_settings()
        set_models([{"name": str(u), "units": [u], **base} for u in units])
        ui.notification_show(f"{len(units)} models, one per unit, each starting from the current settings.",
                             type="message")

    @reactive.effect
    @reactive.event(input.groups_apply)
    def _groups_apply():
        from . import groups
        old = {m["name"]: m for m in models_rv()}
        base = starting_settings()
        if last_edit() not in ("", None):          # keep the edits of the model on screen
            i = int(last_edit())
            if i < len(models_rv()):
                old[models_rv()[i]["name"]] = {**models_rv()[i], **model_inputs()}
        ms, bad = [], []
        for ln in (input.groups_text() or "").splitlines():
            if not ln.strip():
                continue
            name, _, rest = ln.partition(":") if ":" in ln else (f"model {len(ms) + 1}", "", ln)
            try:
                units = [int(float(x)) for x in rest.replace(";", ",").replace(" ", ",").split(",") if x.strip()]
            except ValueError:
                bad.append(ln.strip())
                continue
            name = name.strip() or f"model {len(ms) + 1}"
            prev = old.get(name, {})
            ms.append({**base, **{k: v for k, v in prev.items() if k in groups.MODEL_KEYS}, "name": name,
                       "units": units})
        if bad:
            ui.notification_show("Lines not understood (name: unit, unit ...): " + "; ".join(bad[:3]), type="error")
            return
        last_edit.set("")
        models_rv.set(ms)
        ui.update_select("edit_model", selected="")
        ui.notification_show(f"{len(ms)} model(s) set.", type="message")

    @reactive.effect
    @reactive.event(input.groups_copy)
    def _groups_copy():
        cur = model_inputs()
        ms = [{**m, **cur} for m in models_rv()]
        models_rv.set(ms)
        if last_edit() in ("", None):
            national_rv.set(cur)
        ui.notification_show(f"Current settings copied to all {len(ms)} models.", type="message")

    @reactive.effect
    @reactive.event(input.group_level, ignore_init=True)
    def _groups_auto():
        """First choice of a group level: one model per unit."""
        if input.group_level() and not models_rv() and state()[0].area:
            try:
                units = group_units(state()[0])
            except Exception:  # noqa: BLE001
                return
            set_models([{"name": str(u), "units": [u], **model_inputs()} for u in units])

    @render.ui
    def groups_intro():
        cfg = state()[0]
        if cfg.group_level is None:
            return ui.p("One national model. To estimate separate models (e.g. one per province, as in the Lao "
                        "poverty map), choose a level under 'Model groups' in step 1.", class_="text-muted",
                        style="font-size:.85rem")
        from . import areas
        return ui.p(ui.tags.b("Separate models by " + areas.level_label(cfg, cfg.group_level, False) + ". "),
                    f"{len(cfg.models)} model(s).", style="font-size:.88rem")

    @render.ui
    def groups_view():
        from . import groups
        cfg = state()[0]
        if not cfg.models:
            return ui.p("No models yet: press 'One model per unit' or write the groups and press Apply.",
                        class_="text-muted", style="font-size:.85rem")
        try:
            c0 = RunConfig.from_dict({**cfg.to_dict(), "subset": None})
            svy, cen = prepare(c0, read_table(cfg.survey_path), read_table(cfg.census_path))
            t = groups.groups_table(cfg, svy, cen)
            units = group_units(cfg)
        except Exception as e:  # noqa: BLE001
            return ui.p(f"Groups table not available: {e}", class_="text-muted")
        errs, warns = groups.coverage_problems(cfg, units)
        notes = [note("err", e) for e in errs] + [note("warn", w) for w in warns]
        small = t[t["note"] != ""]
        if len(small):
            notes.append(note("warn", f"{len(small)} model(s) with fewer than {groups.MIN_HH} survey households: "
                              "consider pooling them with a neighbour (rule of thumb, Ahmed et al. 2014)."))
        shown = t.drop(columns=["note"]).rename(columns=lambda c: c.replace("_", " "))
        fmt = {"census population": lambda v: f"{v:,.0f}", "survey households": lambda v: f"{v:,}"}
        return ui.div(*notes, ui.HTML(f'<div class="wb-scroll" style="max-height:18rem">{_html_table(shown, fmt)}</div>'))

    @render.ui
    def edit_banner2():
        return edit_banner()

    @render.ui
    def edit_banner3():
        return edit_banner()

    def edit_banner():
        i = editing_index()
        if i is None:
            return ui.p("The starting settings are copied to models added later; they are not run themselves.",
                        class_="text-muted", style="font-size:.8rem;margin:.2rem 0 0")
        m = models_rv()[i]
        return ui.p(ui.tags.b(f"Editing model {m['name']}"), f" (units {', '.join(map(str, m['units']))}): the "
                    "comparison, model check, selection and stability use this model's survey and census rows only.",
                    style="font-size:.8rem;margin:.2rem 0 0")

    def cfg_hash(cfg):
        return hashlib.sha256(cfg.to_yaml().encode()).hexdigest()

    def todo(cfg, problems):
        t = {s: [] for s in IDS}
        if not cfg.survey_path:
            t["data"].append("Survey file not selected.")
        if not cfg.census_path:
            t["data"].append("Census file not selected.")
        if cfg.survey_path and cfg.census_path and not cols()["survey"]:
            t["data"].append("Press 'Read the files' (or Next) to read the columns.")
        for name, v in (("Welfare", cfg.welfare), ("Area code", cfg.area), ("Household id", cfg.uniqid)):
            if not v:
                t["vars"].append(f"{name} not selected.")
        if cfg.census_rows == "household" and not cfg.hhsize:
            t["vars"].append("Household size not selected (or set census rows to persons in step 1).")
        if not cfg.covariates:
            t["vars"].append("No covariates selected.")
        if cfg.transform not in METHODS[cfg.method].transforms:
            t["model"].append("This transformation is not available for the chosen method.")
        if not cfg.indicators:
            t["sim"].append("No indicators selected.")
        if FGT & set(cfg.indicators) and not (cfg.plines or cfg.plinevar):
            t["sim"].append("Poverty indicators need a poverty line.")
        t["sim"] += problems
        if checked() != cfg_hash(cfg):
            t["review"].append("Data readiness not checked for the current settings.")
        st = run_state()
        if st.get("state") != "done":
            t["run"].append("No finished run in this session yet.")
            t["results"].append("Results appear here after a run.")
        return t

    @reactive.calc
    def area_build_input():
        """(area_build, area column name) from the step 1 inputs."""
        if input.area_mode() != "build":
            return None, input.area() or ""
        parts = []
        for i in range(1, 5):
            parts.append({"label": (input[f"ab_label_{i}"]() or "").strip(), "digits": input[f"ab_digits_{i}"]() or 0,
                          "survey": input[f"ab_svy_{i}"]() or "", "census": input[f"ab_cen_{i}"]() or ""})
        name = (input.ab_name() or "HID").strip() or "HID"
        return {"name": name, "prefix": input.ab_prefix() or 0, "parts": parts}, name

    def level_inputs():
        """(area_levels, rep_level, group_level) from the step 1 inputs."""
        try:
            drops = parse_numbers(input.lvl_drops() or "", int)
        except ValueError:
            drops = []
        names = [n.strip() for n in (input.lvl_names() or "").split(",")]
        lv = [{"name": names[i] if i < len(names) else "", "drop": d} for i, d in enumerate(drops)]
        num = lambda v: int(v) if v not in (None, "") else None  # noqa: E731
        return lv, num(input.rep_level()), num(input.group_level())

    @reactive.calc
    def level_cfg():
        """Only what the level names depend on (so level menus do not redraw on every input)."""
        b, name = area_build_input()
        lv = level_inputs()[0]
        try:
            agg = parse_numbers(input.aggids() or "0", int) or [0]
        except ValueError:
            agg = [0]
        return RunConfig(area=name, area_build=b, area_levels=lv, aggids=agg).normalize()

    level_pick = reactive.value(None)      # (rep_level, group_level) to select once the menus exist
    levels_auto = reactive.value("")       # level text last filled automatically from the built code

    @reactive.effect
    def _level_menus():
        from . import areas
        cfg = level_cfg()
        lv = areas.levels(cfg)
        above = {str(x["drop"]): areas.level_label(cfg, x["drop"]) for x in lv if x["drop"] > 0}
        with reactive.isolate():
            cur_r, cur_g = input.rep_level(), input.group_level()
            pick = level_pick()
        r = (str(pick[0]) if pick and pick[0] is not None else cur_r)
        g = (str(pick[1]) if pick and pick[1] is not None else ("" if pick else cur_g))
        r = r if r in above else (sorted(above, key=int)[0] if above else None)
        g = g if g in above else ""
        ui.update_select("rep_level", choices=above, selected=r)
        ui.update_select("group_level", choices={"": "One national model"} | above, selected=g)
        if pick:
            level_pick.set(None)
        every = {str(k): areas.level_label(cfg, k) if areas.level_label(cfg, k).startswith("Area")
                 else f"{areas.level_label(cfg, k)} (code without last {k} digit(s))" if k else areas.level_label(cfg, k)
                 for k in range(7)}
        with reactive.isolate():
            cur = {k: input[k]() for k in ("boundary_level", "area_means_level", "bm_level")}
            cl = input.cmp_level()
        ui.update_select("boundary_level", choices=every, selected=cur["boundary_level"])
        ui.update_select("area_means_level", choices=every, selected=cur["area_means_level"])
        with reactive.isolate():
            cur_ml = list(input.area_means_levels() or [])
        ui.update_selectize("area_means_levels", choices=every, selected=cur_ml)
        ui.update_select("bm_level", choices={k: v for k, v in every.items() if k != "0"}, selected=cur["bm_level"])
        ui.update_select("cmp_level", choices={"": "National only"} | {k: f"Also by {v}" if not v.startswith("Area")
                                                                         else f"Also by area code without last {k} digit(s)"
                                                                         for k, v in every.items() if k != "0"},
                         selected=cl)

    @reactive.effect
    def _levels_from_build():
        """Fill the level fields from the parts of a built code (until the user edits them)."""
        from . import areas
        b, name = area_build_input()
        if not b:
            return
        cfg = RunConfig(area=name, area_build=b).normalize()
        if not cfg.area_build:
            return
        lv = areas.levels(cfg)
        drops = " ".join(str(x["drop"]) for x in lv)
        names = ", ".join(x["name"] for x in lv)
        with reactive.isolate():
            cur, last = (input.lvl_drops() or "", input.lvl_names() or ""), levels_auto()
        if not cur[0].strip() or cur == last:
            ui.update_text("lvl_drops", value=drops)
            ui.update_text("lvl_names", value=names)
            levels_auto.set((drops, names))

    @render.ui
    def area_view():
        from . import areas
        from .data import load_census, load_survey
        cfg = state()[0]
        if not (cfg.survey_path and cfg.census_path):
            return None
        if not cfg.area:
            return note("info", "Choose the area code column, or build it from columns.")
        try:
            svy, cen = load_survey(cfg), load_census(cfg)
        except Exception as e:  # noqa: BLE001
            return note("err", f"The files cannot be read: {e}")
        msgs = []
        if cfg.area_build:
            probs = areas.build_problems(cfg, read_table(cfg.survey_path), read_table(cfg.census_path))
            if probs:
                msgs.append(note("err", ui.tags.b("The code cannot be built from these columns:"),
                                 ui.tags.ul(*[ui.tags.li(p) for p in probs[:8]])))
        if cfg.area not in svy or cfg.area not in cen:
            return ui.div(*msgs, note("warn", f"'{cfg.area}' is not in both files."))
        info = areas.explain(cfg, svy, cen)
        if len(info["lengths"]) > 1:
            msgs.append(note("warn", f"Area codes have different lengths ({', '.join(map(str, info['lengths']))} "
                                     "digits): levels mean different things for different codes. Use a leading "
                                     "digit or build the code from its parts."))
        t = info["table"]
        rows = "".join(
            f"<tr><td><b>{html.escape(str(r.level))}</b></td><td>{r.drop}</td><td>{r.census_units:,}</td>"
            f"<td>{r.survey_units:,}</td><td>{r.in_both:,}</td>"
            f"<td{' style=color:#b3261e' if r.survey_only else ''}>{r.survey_only:,}</td>"
            f"<td>{'' if pd.isna(r.survey_households_per_unit) else f'{r.survey_households_per_unit:,.0f}'}</td></tr>"
            for r in t.itertuples())
        table = ('<table class="table table-sm wb-sum"><tr><th>Level</th><th>Digits dropped</th><th>Census units</th>'
                 '<th>Survey units</th><th>In both</th><th>Survey only</th><th>Survey households per unit '
                 f'(median)</th></tr>{rows}</table>')
        return ui.div(*msgs, ui.layout_columns(
            ui.div(sec(f"Example: {info['example']}"), ui.HTML(areas.digits_svg(cfg, info))),
            ui.div(sec("Units at each level"), ui.HTML(table),
                   ui.p("Survey only: codes in the survey that the census does not have (they must match). "
                        "Step 2 compares the codes in detail.", class_="text-muted", style="font-size:.8rem")),
            col_widths=(5, 7)), style="margin-top:.4rem")

    @render.ui
    def area_cmp():
        from . import areas
        cfg = state()[0]
        if not (cfg.survey_path and cfg.census_path and cfg.area):
            return note("info", "Set the files and the area code in step 1.")
        try:
            svy, cen = prepared(cfg)
        except Exception as e:  # noqa: BLE001
            return note("err", f"The data cannot be prepared: {e}")
        if cfg.area not in svy or cfg.area not in cen:
            return note("warn", f"'{cfg.area}' is not in both files.")
        r = areas.compare(cfg, svy, cen)
        t = r["table"]
        fmt = {c: (lambda v: f"{v:,.0f}") for c in t.columns if c not in ("level",)}
        fmt.update({c: (lambda v: f"{v:.1f}") for c in t.columns if c.endswith("_%")})
        fmt["drop"] = lambda v: f"{int(v)}"
        shown = t.rename(columns={"drop": "digits dropped", "welfare_variance_between_units_%":
                                  "welfare variance between units (%)", "added_by_this_level_%":
                                  "added by this level (pp)"})
        ren = {"drop": "digits dropped", "welfare_variance_between_units_%": "welfare variance between units (%)",
               "added_by_this_level_%": "added by this level (pp)"}
        fmt = {ren.get(k, k): v for k, v in fmt.items()}
        nice = lambda c: c.replace("_%", " (%)").replace("_", " ")  # noqa: E731
        shown.columns = [nice(c) for c in shown.columns]
        fmt = {nice(k): v for k, v in fmt.items()}
        out = [note(kind, msg) for kind, msg in r["notes"]]
        out += [sec("Level by level"), ui.HTML(f'<div class="wb-scroll">{_html_table(shown, fmt)}</div>'),
                ui.p("Welfare variance between units: share of the variance of log welfare in the survey (weighted) "
                     "that lies between units of the level; 'added' is the part a level adds within the level above. "
                     "Large shares at a level argue for area means or separate models there.",
                     class_="text-muted", style="font-size:.8rem")]
        if not r["per_parent"].empty:
            pp = r["per_parent"].copy()
            pp.columns = [nice(c) for c in pp.columns]
            out += [sec(f"{areas.level_label(cfg, r['child'])} per {areas.level_label(cfg, r['parent'], False)}"),
                    ui.HTML(f'<div class="wb-scroll">' + _html_table(pp, {c: (lambda v: f"{v:,.0f}") for c in pp.columns
                                                                         if c != pp.columns[0]} |
                                                       {pp.columns[0]: lambda v: f"{int(v)}"}) + "</div>")]
        if not r["mismatch"].empty:
            out += [sec("Survey codes not in the census"), ui.HTML(_html_table(r["mismatch"]))]
        return ui.div(*out)

    @render.ui
    def area_shown():
        cfg = state()[0]
        if not cfg.area:
            return ui.p("Area code: not set (step 1).", class_="text-muted", style="font-size:.85rem")
        from . import areas
        how = (" built from " + " + ".join(p["label"] or "part" for p in areas.build_parts(cfg.area_build))
               if cfg.area_build else "")
        return ui.p(ui.tags.b("Area code: "), f"{cfg.area}{how} (set in step 1)", style="font-size:.85rem")

    def state():
        cfg, problems = current_config()
        return cfg, problems, todo(cfg, problems)

    def render_todo(step):
        @output(id=f"todo_{step}", suspend_when_hidden=False)
        @render.ui
        def _todo():
            msgs = state()[2][step]
            if step in ("run", "results") or not msgs:
                return None
            return note("warn", ui.tags.b("Still outstanding on this step – you can continue anyway:"),
                        ui.tags.ul(*[ui.tags.li(m) for m in msgs]))

    for s in IDS[1:]:
        render_todo(s)

    @reactive.effect
    async def _stepper():
        t, cur = state()[2], input.wizard()
        msg = {s: ("current " if s == cur else "") + ("todo" if t[s] else "done") for s, _, _ in STEPS[:5]}
        msg.update({s: ("current " if s == cur else "") + ("done" if not t[s] else "") for s in ("run", "results")})
        await session.send_custom_message("wb-stepper", msg)

    # ---------------- front page / loading ----------------
    @reactive.effect
    def _recent():
        input.wizard()  # refresh when returning to the front page
        root = runner.runs_root()
        runs = sorted((d for d in root.iterdir() if (d / "config.yml").exists()), reverse=True)[:30]
        ui.update_selectize("recent", choices={str(d): d.name for d in runs})

    def apply_config(cfg: RunConfig, goto_step="data"):
        ui.update_text("title", value=cfg.title)
        ui.update_radio_buttons("area_mode", selected="build" if cfg.area_build else "column")
        b = cfg.area_build or {}
        ui.update_text("ab_name", value=b.get("name", cfg.area or "HID") if b else "HID")
        ui.update_numeric("ab_prefix", value=int(b.get("prefix", 1)) if b else 1)
        parts = b.get("parts", []) if b else []
        for i in range(1, 5):
            p = parts[i - 1] if i <= len(parts) else {}
            ui.update_text(f"ab_label_{i}", value=p.get("label", ""))
            ui.update_numeric(f"ab_digits_{i}", value=p.get("digits") or None)
        drops = " ".join(str(x["drop"]) for x in cfg.area_levels)
        names = ", ".join(x["name"] for x in cfg.area_levels)
        ui.update_text("lvl_drops", value=drops)
        ui.update_text("lvl_names", value=names)
        levels_auto.set((drops, names))
        level_pick.set((cfg.rep_level, cfg.group_level))
        ui.update_text("survey_path", value=cfg.survey_path)
        ui.update_text("census_path", value=cfg.census_path)
        ui.update_radio_buttons("census_rows", selected=cfg.census_rows)
        ui.update_radio_buttons("method", selected=cfg.method)
        ui.update_select("sel_method", selected=cfg.selection_method)
        ui.update_numeric("sel_pr", value=cfg.selection_pr)
        ui.update_numeric("sel_vif", value=cfg.selection_vif)
        ui.update_select("sel_metric", selected=cfg.selection_metric)
        ui.update_numeric("reml2_area_digits", value=cfg.reml2_area_digits)
        ui.update_select("eta", selected=cfg.eta)
        ui.update_select("epsilon", selected=cfg.epsilon)
        ui.update_checkbox_group("indicators", selected=cfg.indicators)
        ui.update_radio_buttons("pline_source", selected="column" if cfg.plinevar else "value")
        ui.update_text("plines", value=", ".join(f"{p:g}" for p in cfg.plines))
        ui.update_text("aggids", value=", ".join(str(a) for a in cfg.aggids))
        for k in ("mcrep", "bsrep", "rep", "seed"):
            ui.update_numeric(k, value=getattr(cfg, k))
        ui.update_checkbox("appendsvy", value=cfg.appendsvy)
        ui.update_text("boundary_path", value=cfg.boundary_path or "")
        for k in ("crosswalk_path", "crosswalk_from", "crosswalk_to"):
            ui.update_text(k, value=getattr(cfg, k) or "")
        ui.update_select("boundary_level", selected=str(cfg.boundary_level))
        ui.update_select("cmp_level", selected=str(cfg.comparison_level) if cfg.comparison_level is not None else "")
        ui.update_select("area_means_level", selected=str(cfg.area_means_level))
        ui.update_selectize("area_means_levels", selected=[str(x) for x in cfg.area_means_levels])
        from .groups import model_settings
        models_rv.set([dict(m) for m in cfg.models])
        national_rv.set(model_settings(cfg))
        selection_history.set(cfg.selection_history)
        last_edit.set("")
        ui.update_select("edit_model", selected="")
        ui.update_text_area("groups_text", value=groups_to_text(cfg.models))
        ui.update_checkbox("bm_on", value=cfg.benchmark_level is not None)
        if cfg.benchmark_level is not None:
            ui.update_select("bm_level", selected=str(cfg.benchmark_level))
        ui.update_checkbox_group("bm_ind", selected=cfg.benchmark_indicators)
        ui.update_checkbox("save_draws", value=cfg.save_draws)
        stab_res.set(None)
        cmp_res.set(None)
        fit_res.set(None)
        pending.set(cfg)
        load_columns(cfg.survey_path, cfg.census_path)
        checked.set(None)
        issues.set(None)
        goto(goto_step)

    @reactive.effect
    @reactive.event(input.new_run)
    def _new():
        apply_config(RunConfig())

    @reactive.effect
    @reactive.event(input.demo_run)
    async def _demo():
        from .demo import make_demo
        with ui.Progress() as p:
            p.set(message="Creating simulated data …", detail="Please wait while the demo files are prepared.")
            cfg = await asyncio.to_thread(make_demo, runner.runs_root().parent / "demo_data")
        apply_config(cfg)
        ui.notification_show("Demo loaded: simulated survey (2,800 households in 280 areas) and census "
                             "(about 20,000 households in 400 areas).", type="message")

    @reactive.effect
    @reactive.event(input.albania_run)
    def _albania():
        from .examples import open_example
        path = open_example("albania", runner.runs_root().parent / "examples")
        load_file(path)
        ui.notification_show(f"Albania example: real boundaries, simulated households. Files in {path.parent}",
                             type="message", duration=8)

    @reactive.effect
    @reactive.event(input.walkthrough_start)
    async def _walkthrough():
        from .examples import open_example
        try:
            path = open_example("albania", runner.runs_root().parent / "examples")
        except (OSError, KeyError, ValueError) as e:
            ui.notification_show(f"Could not open the Albania example: {e}", type="error", duration=10)
            return
        if load_file(path, goto_step="data"):
            ui.update_checkbox("walkthrough_enabled", value=True)
            await session.send_custom_message("wb-walkthrough-start", {})

    def load_file(path, goto_step="review"):
        try:
            apply_config(RunConfig.load(path), goto_step=goto_step)
            ui.notification_show("Settings loaded. Review them and check data readiness before running.", type="message")
            return True
        except Exception as e:  # noqa: BLE001
            ui.notification_show(f"Could not load settings: {e}", type="error", duration=10)
            return False

    @reactive.effect
    @reactive.event(input.load_recent)
    def _lr():
        req(input.recent())
        load_file(Path(input.recent()) / "config.yml")

    @reactive.effect
    @reactive.event(input.load_cfg)
    def _lc():
        req(input.load_path())
        load_file(input.load_path().strip().strip('"'))

    def bind_browse(target, kind):
        @reactive.effect
        @reactive.event(input[f"browse_{target}"])
        def _():
            p = _pick_file(kind)
            if p:
                ui.update_text(target, value=p)
            else:
                ui.notification_show("No file chosen (or no file dialog available): type the full path.", duration=6)

    if LOCAL:
        bind_browse("survey_path", "data")
        bind_browse("census_path", "data")
        bind_browse("load_path", "config")
        bind_browse("boundary_path", "boundary")

    # ---------------- step 1: files ----------------
    def load_columns(survey_path, census_path):
        out, info = {"survey": [], "census": []}, {}
        for key, path in (("survey", survey_path), ("census", census_path)):
            if not path:
                continue
            try:
                df = read_table(path)
                out[key] = list(df.columns)
                info[key] = ("ok", f"{Path(str(path).strip().strip(chr(34))).name}: {len(df):,} rows, {df.shape[1]} columns")
            except Exception as e:  # noqa: BLE001
                info[key] = ("err", str(e))
        cfg = pending()
        bpath = cfg.boundary_path if cfg else (input.boundary_path() or "").strip()
        bcols = []
        if bpath:
            from . import geo
            try:
                feats = geo.read_boundaries(bpath)
                bcols = geo.id_columns(feats)
                info["boundary"] = ("ok", f"{Path(bpath.strip(chr(34))).name}: {len(feats):,} polygons; "
                                          f"code columns: {', '.join(bcols) or 'none found'}")
            except Exception as e:  # noqa: BLE001
                info["boundary"] = ("err", str(e))
        if not cfg and any(info.get(key, (None,))[0] == "err" for key in ("survey", "census")):
            file_info.set(info)
            ui.notification_show("Could not read the survey or census file. Previous column selections "
                                 "have been kept; correct the file path and read again.", type="warning", duration=10)
            return
        first_read = not cols()["survey"]
        cols.set(out)
        file_info.set(info)
        boundary_id = cfg.boundary_id if cfg else input.boundary_id()
        if boundary_id and boundary_id not in bcols:
            ui.notification_show(f"Boundary code column '{boundary_id}' is not in the boundary file; "
                                 "choose another column.", type="warning", duration=10)
        ui.update_selectize("boundary_id", choices=_choices(bcols),
                            selected=(boundary_id if boundary_id in bcols
                                      else next((c for c in bcols if c == (cfg.area if cfg else input.area())), [])))
        update_variable_choices(out, pending(), first_read)
        pending.set(None)

    def update_variable_choices(c, cfg=None, first_read=False):
        try:
            svy = read_table(cfg.survey_path if cfg else input.survey_path()) if c["survey"] else None
            cen = read_table(cfg.census_path if cfg else input.census_path()) if c["census"] else None
        except Exception:  # noqa: BLE001
            svy = cen = None
        sn = numeric_columns(svy) if svy is not None else []
        cn = numeric_columns(cen) if cen is not None else []
        both = [x for x in sn if x in set(cn)]
        missing = []

        def update_choice(key, choices, selected, multiple=False):
            values = list(selected or []) if multiple else ([selected] if selected else [])
            kept = [v for v in values if v in choices]
            missing.extend(f"{key}: {v}" for v in values if v not in choices)
            ui.update_selectize(key, choices=choices, selected=kept if multiple or not kept else kept[0])

        def sel(key):
            return (getattr(cfg, key) if cfg else input[key]()) or None

        update_choice("welfare", _choices(sn), sel("welfare"))
        update_choice("survey_weight", _choices(sn, True), sel("survey_weight"))
        update_choice("survey_cluster", _choices(sn, True), sel("survey_cluster"))
        update_choice("uniqid", _choices(cn), sel("uniqid"))
        update_choice("hhsize", _choices(cn, True), sel("hhsize"))
        update_choice("plinevar", _choices(cn, True), sel("plinevar"))
        update_choice("area", _choices(both), None if cfg and cfg.area_build else sel("area"))
        bparts = (cfg.area_build or {}).get("parts", []) if cfg else []
        for i in range(1, 5):
            p = bparts[i - 1] if i <= len(bparts) else {}
            for side, columns, field in (("svy", sn, "survey"), ("cen", cn, "census")):
                key = f"ab_{side}_{i}"
                update_choice(key, _choices(columns, True), p.get(field) if cfg else input[key]())
        survey_hhsize = sel("survey_hhsize")
        if not cfg and first_read and not survey_hhsize and input.hhsize() in sn:
            survey_hhsize = input.hhsize()
        update_choice("survey_hhsize", _choices(sn, True), survey_hhsize)
        update_choice("census_weight", _choices(cn, True), sel("census_weight"))
        means = list(sel("area_means") or [])
        update_choice("area_means", _choices(cn), means, multiple=True)
        catn = [c for c in cn if cen is not None and cen[c].nunique() <= 30]
        update_choice("profile_vars", _choices(catn), sel("profile_vars"), multiple=True)
        both_cols.set(both)
        means_cfg = cfg if cfg else RunConfig(area_means=[v for v in means if v in cn],
                                               area_means_level=int(input.area_means_level() or 0),
                                               area_means_levels=[int(v) for v in (input.area_means_levels() or [])])
        cov = both + derived_names(means_cfg)
        update_choice("covariates", _choices(cov), sel("covariates"), multiple=True)
        update_choice("zvar", _choices(cov), sel("zvar"), multiple=True)
        for k in ("yhat", "yhat2"):
            update_choice(k, {"_one": "_one (the prediction itself)"} | _choices(cov), sel(k), multiple=True)
        if missing:
            ui.notification_show("Some selected columns are no longer available: " + ", ".join(missing),
                                 type="warning", duration=12)
        if cfg:
            ui.update_select("transform", selected=cfg.transform)
            ui.update_checkbox("welfare_log", value=cfg.welfare_log)
            with reactive.isolate():               # a model chosen while the settings were loading
                e = last_edit()
                if e not in ("", None) and int(e) < len(models_rv()):
                    show_model_inputs(models_rv()[int(e)])

    @reactive.effect
    @reactive.event(input.read_files, input.next_data)
    def _read():
        if (input.survey_path() and input.census_path()) or input.boundary_path():
            load_columns(input.survey_path(), input.census_path())

    def active_line(key, inp):
        @output(id=f"active_{inp}", suspend_when_hidden=False)
        @render.ui
        def _a():
            st = file_info().get(key)
            if not st:
                return ui.div(f"Active {key} file: none" if key != "boundary" else "No boundary file: results "
                              "without maps.", class_="wb-active none")
            cls = "wb-active" if st[0] == "ok" else "wb-active none text-danger"
            return ui.div(("Active " + key + " file: " if st[0] == "ok" else "") + st[1], class_=cls)

    active_line("boundary", "boundary_path")
    active_line("survey", "survey_path")
    active_line("census", "census_path")

    # ---------------- step 2: area means, comparison ----------------
    @reactive.effect
    @reactive.event(input.match_covariates)
    def _match_covariates():
        names = list(dict.fromkeys(x for x in re.split(r"[\s,;]+", input.covariates_text().strip()) if x))
        if not names:
            covariate_match.set(("warn", "Paste at least one variable name to verify."))
            return
        if not cols()["survey"] or not cols()["census"]:
            covariate_match.set(("warn", "Read both files in step 1 before verifying the list."))
            return
        available = set(both_cols()) | set(derived_names(work_cfg()))
        matched = [name for name in names if name in available]
        unmatched = [name for name in names if name not in available]
        current = list(input.covariates() or [])
        ui.update_selectize("covariates", selected=current + [name for name in matched if name not in current])
        msg = f"Matched {len(matched)} of {len(names)}: {', '.join(matched) or 'none'}."
        if unmatched:
            msg += (" Not available in both files as numeric variables, or as area means: "
                    + ", ".join(unmatched) + ". Check spelling and case.")
        covariate_match.set(("warn" if unmatched else "ok", msg))

    @render.ui
    def match_covariates_result():
        result = covariate_match()
        return note(*result) if result else None

    @reactive.effect
    @reactive.event(input.covariates_text, ignore_init=True)
    def _clear_covariate_match():
        covariate_match.set(None)

    @reactive.effect
    @reactive.event(input.clear_covariates)
    def _clear_covariates():
        ui.update_selectize("covariates", selected=[])
        covariate_match.set(None)
        ui.notification_show("Covariates cleared for the current model.", type="message")

    @reactive.effect
    @reactive.event(input.clear_area_means)
    def _clear_area_means():
        ui.update_selectize("area_means", selected=[])
        ui.notification_show("Area-mean variables cleared for the current model.", type="message")

    @reactive.effect
    @reactive.event(input.clear_alpha)
    def _clear_alpha():
        for key in ("zvar", "yhat", "yhat2"):
            ui.update_selectize(key, selected=[])
        ui.notification_show("Alpha-model variables cleared for the current model.", type="message")

    @reactive.effect
    @reactive.event(input.area_means, input.area_means_level, ignore_none=False, ignore_init=True)
    def _means_choices():
        """Offer the area-mean variables as covariates (and keep current selections that still exist)."""
        if pending() is not None:
            return
        cfg = work_cfg()
        cov = list(both_cols()) + derived_names(cfg)
        keep = lambda k: [v for v in (getattr(input, k)() or []) if v in cov or v == "_one"]  # noqa: E731
        ui.update_selectize("covariates", choices=_choices(cov), selected=keep("covariates"))
        ui.update_selectize("zvar", choices=_choices(cov), selected=keep("zvar"))
        for k in ("yhat", "yhat2"):
            ui.update_selectize(k, choices={"_one": "_one (the prediction itself)"} | _choices(cov), selected=keep(k))

    def prepared(cfg):
        return prepare(cfg, read_table(cfg.survey_path), read_table(cfg.census_path))

    def with_survey(fn, cfg, *args):
        svy, _ = prepared(cfg)
        return fn(cfg, svy, *args)

    def run_checks(cfg, **kwargs):
        from . import checks
        svy, cen = prepared(cfg)
        return checks.run_all(cfg, svy, cen, **kwargs)

    def compare_data(cfg, candidates, level):
        from . import compare
        svy, cen = prepared(cfg)
        nat = compare.compare(cfg, svy, cen, candidates)
        dom = compare.compare(cfg, svy, cen, candidates, domain_level=level) if level is not None else None
        return nat, dom

    @reactive.effect
    @reactive.event(input.cmp_btn)
    async def _compare():
        cfg = work_cfg()
        if not (cfg.survey_path and cfg.census_path and cfg.area):
            ui.notification_show("Read the files and choose the area code first.", type="warning")
            return
        derived = set(derived_names(cfg))
        both = [c for c in both_cols() if c not in derived and c != cfg.area]
        cand = [c for c in cfg.covariates if c in both] + [c for c in both if c not in cfg.covariates]
        cand = [c for c in cand if c not in (cfg.uniqid, cfg.survey_weight, cfg.welfare, cfg.census_weight,
                                             cfg.survey_cluster)]
        lvl = int(input.cmp_level()) if input.cmp_level() else None
        try:
            with ui.Progress() as p:
                p.set(message="Comparing survey and census …",
                      detail="Reading the files and comparing variables. Please wait; large files may take longer.")
                nat, dom = await asyncio.to_thread(compare_data, cfg, cand, lvl)
            cmp_res.set({"cfg": cfg, "nat": nat, "dom": dom, "level": lvl,
                         "scope": "all numeric variables in both files, the covariates first"})
        except Exception as e:  # noqa: BLE001
            ui.notification_show(f"Comparison failed: {e}", type="error", duration=10)

    @render.ui
    def cmp_view():
        r = cmp_res()
        if r is None:
            return None
        nat = r["nat"]
        if nat.empty:
            return note("warn", "No variable found in both files.")
        n_flag = int((nat["flags"].apply(len) > 0).sum())
        head = (note("warn", f"{n_flag} of {len(nat)} variables differ between survey and census more than sampling "
                             "error explains. Check their definitions before using them.") if n_flag else
                note("ok", f"No variable differs more than survey sampling error explains ({len(nat)} compared)."))
        choices = {v: v for v in nat["variable"]}
        sel = next((v for v in nat["variable"][nat["flags"].apply(len) > 0]), nat["variable"].iloc[0])
        doms = {"": "All"}
        if r["dom"] is not None and not r["dom"].empty:
            doms |= {str(d): str(d) for d in sorted(r["dom"]["domain"].unique())}
        js = "document.querySelectorAll('#cmp_table input.cmp-pick')"
        pick = (f"Shiny.setInputValue('cmp_pick', {{vars: Array.from({js}).filter(e => e.checked)"
                f".map(e => e.value), n: Date.now()}}, {{priority: 'event'}})")
        btns = ui.div(
            ui.tags.button("Tick all without flags", class_="btn btn-sm btn-outline-secondary", type="button",
                           onclick=f"{js}.forEach(e => e.checked = e.dataset.flag !== '1')"),
            ui.tags.button("Untick all", class_="btn btn-sm btn-outline-secondary", type="button",
                           onclick=f"{js}.forEach(e => e.checked = false)"),
            ui.span("Tick all within", class_="text-muted", style="font-size:.8rem"),
            *[ui.tags.button(f"{x}%", class_="btn btn-sm btn-outline-secondary", type="button",
                             title=f"Tick the variables whose survey and census means differ by at most {x}% (Lao "
                                   "candidate pools)",
                             onclick=f"{js}.forEach(e => e.checked = parseFloat(e.dataset.pct) <= {x})")
              for x in (1, 5, 10, 15)],
            ui.tags.button("Use ticked as covariates", class_="btn btn-sm btn-primary", type="button", onclick=pick),
            ui.span("Replaces the compared variables in the covariate list; area means and other covariates stay.",
                    class_="text-muted", style="font-size:.8rem"),
            style="display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;margin:.2rem 0 .8rem")
        return ui.div(head, ui.p(f"Compared: {r['scope']}. Survey weighted by the sampling weight; census by the "
                                 "expansion factor if any. Ticked = in the covariate list.",
                                 class_="text-muted", style="font-size:.8rem"),
                      ui.output_ui("cmp_table"), btns,
                      ui.layout_columns(ui.input_select("cmp_var", "Plot", choices, selected=sel),
                                        ui.input_select("cmp_dom", "Domain", doms), col_widths=(4, 4)),
                      ui.output_ui("cmp_plot"))

    @render.ui
    def cmp_table():
        r = cmp_res()
        req(r is not None and not r["nat"].empty)
        nat = r["nat"]
        current = set(input.covariates() or [])
        dsum = None
        if r["dom"] is not None:
            from .compare import domain_summary
            dsum = domain_summary(r["dom"]).set_index("variable")
        f = lambda v, d=3: "–" if v is None or not np.isfinite(v) else f"{v:.{d}g}"  # noqa: E731
        rows = []
        for _, x in nat.iterrows():
            dist = (f"KS {x['ks']:.2f}" if x["kind"] == "continuous" else f"max share diff {100 * x['share_diff']:.1f} pts")
            out_ = f"{100 * x['outside']:.1f}%" if np.isfinite(x.get("outside", np.nan)) else "–"
            flag = ", ".join(x["flags"])
            dcell = ""
            if dsum is not None and x["variable"] in dsum.index:
                ds = dsum.loc[x["variable"]]
                dcell = f"<td>{int(ds['domains_flagged'])} of {int(ds['domains'])}</td>"
            v = html.escape(x["variable"])
            pct = x.get("pct_diff", np.nan)
            box = (f'<input type="checkbox" class="form-check-input cmp-pick" value="{v}" title="In the covariate list" '
                   f'data-flag="{1 if flag else 0}" data-pct="{pct if np.isfinite(pct) else 1e9}"'
                   f'{" checked" if x["variable"] in current else ""}>')
            rows.append(f'<tr{" style=background:#fff6dc" if flag else ""}><td>{box}</td><td><b>{v}</b></td>'
                        f"<td>{x['kind']}</td><td>{f(x['mean_survey'])}</td><td>{f(x['mean_census'])}</td>"
                        f"<td>{f(x['std_diff'], 2)}</td><td>{'–' if not np.isfinite(pct) else f'{pct:.1f}'}</td>"
                        f"<td>{dist}</td><td>{out_}</td>{dcell}"
                        f"<td>{html.escape(flag) or '✓'}</td></tr>")
        dh = f"<th>Domains flagged</th>" if dsum is not None else ""
        table = (f'<table class="table table-sm wb-sum"><tr><th style="width:2.5rem">Use</th><th>Variable</th><th>Type</th><th>Survey mean</th>'
                 f"<th>Census mean</th><th>Std. diff.</th><th title='|census - survey| / census x 100, as in the Lao "
                 f"do-files; large for rare variables'>% diff.</th><th>Distribution</th><th title='Share of census households with values outside the range seen in the survey'>Outside survey range</th>"
                 f"{dh}<th>Flags</th></tr>{''.join(rows)}</table>")
        return ui.HTML(f'<div class="wb-scroll">{table}</div>')

    @reactive.effect
    @reactive.event(input.cmp_pick)
    def _cmp_pick():
        r = cmp_res()
        req(r is not None)
        ticked = list(input.cmp_pick().get("vars") or [])
        compared = set(r["nat"]["variable"])
        before = list(input.covariates() or [])
        new = [c for c in before if c not in compared] + [v for v in r["nat"]["variable"] if v in ticked]
        flagged = set(r["nat"]["variable"][r["nat"]["flags"].apply(len) > 0])
        ui.update_selectize("covariates", selected=new)
        added = [v for v in new if v not in before]
        removed = [v for v in before if v not in new]
        msg = f"Covariates: {len(new)}"
        if added:
            msg += f"; added {', '.join(added)}"
        if removed:
            msg += f"; removed {', '.join(removed)}"
        bad = [v for v in added if v in flagged]
        if bad:
            msg += f". Flagged in the comparison: {', '.join(bad)}; check their definitions."
        ui.notification_show(msg if (added or removed) else "No change to the covariates.",
                             type="warning" if bad else "message", duration=8)

    @render.ui
    def cmp_plot():
        from . import compare
        r = cmp_res()
        req(r, input.cmp_var())
        cfg = r["cfg"]
        try:
            svy, cen = prepared(cfg)
            dom = int(input.cmp_dom()) if input.cmp_dom() and r["level"] is not None else None
            return ui.HTML(compare.cdf_svg(cfg, svy, cen, input.cmp_var(), r["level"], dom))
        except Exception as e:  # noqa: BLE001
            return note("warn", f"No plot: {e}")

    # ---------------- step 3: model check ----------------
    @reactive.effect
    @reactive.event(input.fit_btn)
    async def _fit():
        from . import fitmodel
        cfg = work_cfg()
        fit_res.set(None)
        if not (cfg.welfare and cfg.area and cfg.covariates):
            ui.notification_show("Choose welfare, the area code and covariates in step 2 first.", type="warning")
            return
        try:
            with ui.Progress() as p:
                p.set(message="Fitting the welfare model …",
                      detail="Reading the data and fitting the model. Please wait.")
                result = await asyncio.to_thread(with_survey, fitmodel.fit, cfg)
                fit_res.set({"cfg": cfg, **result})
        except Exception as e:  # noqa: BLE001
            fit_res.set({"cfg": cfg, "error": str(e)})

    @render.ui
    def fit_view():
        r = fit_res()
        if r is None:
            return None
        if cfg_hash(r["cfg"]) != cfg_hash(work_cfg()):
            return note("warn", "Settings changed since this fit: press 'Fit model' to update the "
                               "coefficient table and full model output.")
        if "error" in r:
            return note("err", f"The model could not be fitted: {r['error']}")
        kp = [("OLS R²", f"{r['r2']:.3f}"), ("Adjusted OLS R²", f"{r['r2_adj']:.3f}"),
              ("Area effect share", f"{100 * r['area_share']:.1f}%"),
              ("Households", f"{r['n']:,}"), ("Survey areas", f"{r['n_areas']:,}"),
              ("Covariates: household + area", f"{r['k_household']} + {r['k_area']}")]
        cards = ui.div(*[ui.div(ui.div(v, class_="v", style="font-size:1.3rem"), ui.div(k, class_="l"), class_="wb-kpi")
                         for k, v in kp], class_="wb-kpis")
        c = r["coef"]
        rows = "".join(
            f'<tr><td>{html.escape(v)}</td><td>{b:.10g}</td><td>{s:.10g}</td>'
            f'<td{" style=color:#b3261e" if p > 0.15 else ""}>{p:.10g}</td>'
            f'<td{" style=color:#b3261e" if vif > 5 else ""}>{"" if not np.isfinite(vif) else f"{vif:.10g}"}</td></tr>'
            for v, b, s, p, vif in zip(c["variable"], c["coef"], c["se"], c["p"], c["vif"]))
        table = (f'<table class="table table-sm wb-sum"><tr><th>Variable</th><th>Coefficient (GLS)</th><th>SE</th>'
                 f"<th>p-value</th><th>VIF</th></tr>{rows}</table>")
        msg = (note("warn", ui.tags.ul(*[ui.tags.li(w) for w in r["warnings"]])) if r["warnings"]
               else note("ok", "No warning from the rules of thumb (R², number of covariates, VIF, p-values)."))
        return ui.div(msg, cards,
                      ui.p("With the same data and settings, coefficients, standard errors, p-values and VIFs "
                           "match the full workbook's Model sheet. The R² values above are from OLS.",
                           class_="text-muted", style="font-size:.8rem"),
                      ui.p("Area effect share: σ²(area) / (σ²(area) + σ²(household)). Area means of census "
                           "variables can reduce it, which lowers the MSE.", class_="text-muted",
                           style="font-size:.8rem"),
                      ui.HTML(f'<div class="wb-scroll">{table}</div>'),
                      ui.tags.details(ui.tags.summary("Full model output", style="font-size:.85rem"),
                                      ui.tags.pre(r["summary"], style="font-size:.75rem")),
                      diagnostics_block(r))

    def diagnostics_block(r):
        from . import diagnostics as dg
        g = r["diag"]
        tips = dg.hints(g, r["cfg"])
        head = (note("warn", ui.tags.ul(*[ui.tags.li(t) for t in tips])) if tips else
                note("ok", "Diagnostics: errors close to normal, no strong heteroskedasticity."))
        return ui.div(sec("Diagnostics"), head,
                      ui.layout_columns(ui.HTML(dg.area_effects_svg(g["eta"], g["eta_var"])),
                                        ui.HTML(dg.pred_actual_svg(g["yhat"], g["y"])), col_widths=(6, 6)),
                      ui.layout_columns(ui.HTML(dg.dist_svg(g["eta"], "Area effects: distribution")),
                                        ui.HTML(dg.dist_svg(g["eps"], "Household errors: distribution")),
                                        col_widths=(6, 6)),
                      ui.layout_columns(ui.HTML(dg.hetero_svg(g["yhat"], g["eps"])), ui.div(), col_widths=(6, 6)),
                      style="margin-top:.8rem")

    @reactive.effect
    @reactive.event(input.stab_btn)
    async def _stab():
        from . import stability
        cfg = work_cfg()
        if not (cfg.welfare and cfg.area and cfg.covariates):
            ui.notification_show("Choose welfare, the area code and covariates in step 2 first.", type="warning")
            return
        try:
            with ui.Progress() as p:
                p.set(message="Checking model stability …",
                      detail="Refitting on groups of survey areas. Please wait; this can take several minutes.")
                result = await asyncio.to_thread(with_survey, stability.check, cfg)
                stab_res.set({"cfg": cfg, **result})
        except Exception as e:  # noqa: BLE001
            stab_res.set({"error": str(e)})

    @render.ui
    def stab_view():
        from . import stability
        r = stab_res()
        if r is None:
            return None
        if "error" in r:
            return note("err", f"The stability check failed: {r['error']}")
        stale = cfg_hash(r["cfg"]) != cfg_hash(work_cfg())
        c = r["coef"]
        rows = "".join(
            f'<tr><td>{html.escape(v)}</td><td>{b:.4f}</td><td style="white-space:nowrap">{lo:.4f} to {hi:.4f}</td>'
            f'<td{" style=color:#b3261e" if (sh > 2 or sc) else ""}>{sh:.1f}{" (sign changes)" if sc else ""}</td></tr>'
            for v, b, lo, hi, sh, sc in zip(c["variable"], c["full"], c["min"], c["max"], c["max_shift_se"],
                                            c["sign_change"]))
        table = (f'<table class="table table-sm wb-sum"><tr><th>Variable</th><th>All areas</th>'
                 f"<th>Range over {r['k']} fits</th><th>Largest shift (in SE)</th></tr>{rows}</table>")
        msgs = [note("warn", ui.tags.b("Settings changed since this check: run it again."))] if stale else []
        msgs.append(note("warn", ui.tags.ul(*[ui.tags.li(w) for w in r["warnings"]])) if r["warnings"] else
                    note("ok", f"Stable: no coefficient changes sign or moves by more than 2 SE across {r['k']} fits, "
                               "and the left-out areas are predicted without systematic error."))
        s = r["summary"]
        lines = []

        def sg(x, d):
            v = f"{x:+.{d}f}"
            return v[1:] if float(v) == 0 else v
        if "mean" in s:
            m = s["mean"]
            lines.append(f"Mean welfare (model scale): difference predicted − actual {sg(m['bias'], 3)} (SE {m['se']:.3f}), "
                         f"correlation across areas {m['corr']:.2f}.")
        if "headcount" in s:
            h = s["headcount"]
            lines.append(f"Headcount: difference {sg(100 * h['bias'], 1)} points (SE {100 * h['se']:.1f}), correlation "
                         f"{h['corr']:.2f}.")
        a = r["areas"]
        plots = [ui.HTML(stability.heldout_svg(a, "actual", "predicted", "Left-out areas: mean welfare (model scale)"))]
        if r["has_headcount"]:
            plots.append(ui.HTML(stability.heldout_svg(a, "hc_actual", "hc_predicted", "Left-out areas: headcount",
                                                       share=True)))
        else:
            plots.append(ui.p("Headcount comparison: for log or untransformed welfare with a fixed poverty line.",
                              class_="text-muted", style="font-size:.8rem"))
        return ui.div(sec("Stability and out-of-sample prediction"), *msgs,
                      ui.p(" ".join(lines) + " Left-out areas are predicted without an area effect, as census areas "
                           "outside the survey are; each area's actual value carries survey sampling error.",
                           style="font-size:.85rem"),
                      ui.layout_columns(ui.HTML(f'<div class="wb-scroll">{table}</div>'), ui.div(*plots[:1]), col_widths=(6, 6)),
                      ui.p("Each survey area's headcount comes from a few households, so actual values sit on a "
                           "few steps (0, 1/10, 2/10, …).", class_="text-muted", style="font-size:.8rem") if r["has_headcount"] else None,
                      ui.layout_columns(ui.div(*plots[1:]), ui.div(), col_widths=(6, 6)),
                      style="margin-top:.8rem")

    @reactive.effect
    @reactive.event(input.select_btn)
    async def _select():
        from . import fitmodel
        cfg = work_cfg()
        if not (cfg.welfare and cfg.area and len(cfg.covariates) >= 2):
            ui.notification_show("Choose welfare, the area code and at least two candidate covariates in step 2.",
                                 type="warning")
            return
        method = input.sel_method()
        pr = float(input.sel_pr() or 5)
        vif = float(input.sel_vif() or 5)
        cfg.selection_method = method
        cfg.selection_pr = pr
        cfg.selection_vif = vif
        cfg.selection_metric = input.sel_metric()
        try:
            with ui.Progress() as p:
                p.set(message="Selecting covariates …",
                      detail="Screening and fitting candidate variables. Please wait.")
                a = await asyncio.to_thread(with_survey, fitmodel.select, cfg, method, pr, vif)
        except Exception as e:  # noqa: BLE001
            ui.notification_show(f"Selection failed: {e}", type="error", duration=10)
            return
        sel_res.set({"result": a, "config": cfg})
        dropped = [c for c in cfg.covariates if c not in a.xvarlist]
        body = [ui.p(ui.tags.b(f"Welfare model ({len(a.xvarlist)} of {len(cfg.covariates)}): "), ", ".join(a.xvarlist)),
                ui.p(ui.tags.b("Dropped: "), ", ".join(dropped) or "none"),
                ui.p(ui.tags.b("Alpha model: "), ", ".join(a.zvarlist) or "none", ui.br(),
                     ui.tags.b("… × prediction: "), ", ".join(a.yhatlist) or "none", ui.br(),
                     ui.tags.b("… × squared prediction: "), ", ".join(a.yhat2list) or "none"),
                ui.p("Apply replaces the covariates in step 2 and the alpha model in step 3. The candidates you "
                     "dropped stay available in the lists.", class_="text-muted", style="font-size:.85rem")]
        if getattr(a, "log", None):
            body.insert(2, ui.div(sec("Selection log"),
                                  ui.tags.ul(*[ui.tags.li(x) for x in a.log], style="font-size:.82rem")))
        if getattr(a, "capped", False):
            body.append(note("warn", "The candidate list was capped at 25 covariates for best-subset selection."))
        scores = getattr(a, "scores", None)
        if scores:
            rows = "".join(
                f"<tr><td>{r['size']}</td><td>{html.escape(', '.join(r['variables']))}</td>"
                f"<td>{r['aic']:.2f}</td><td>{r['aicc']:.2f}</td><td>{r['bic']:.2f}</td>"
                f"<td>{r['adj_r2']:.4f}</td></tr>"
                for r in scores
            )
            body.append(ui.HTML(
                '<div class="wb-scroll"><table class="table table-sm wb-sum"><tr><th>Size</th><th>Variables</th>'
                '<th>AIC</th><th>AICc</th><th>BIC</th><th>Adjusted R²</th></tr>' + rows + "</table></div>"
            ))
        if METHODS[cfg.method].zvar is False:
            body.append(note("info", "The chosen method has no alpha model: only the welfare model is applied."))
        ui.modal_show(ui.modal(*body, title="Selected model", easy_close=True,
                               footer=ui.div(ui.input_action_button("apply_sel", "Apply", class_="btn-primary"),
                                             ui.modal_button("Cancel"), style="display:flex;gap:.5rem")))

    @reactive.effect
    @reactive.event(input.apply_sel)
    def _apply_sel():
        selected = sel_res()
        if selected is None:
            return
        a, before = selected["result"], selected["config"]
        if work_cfg() != before:
            ui.modal_remove()
            ui.notification_show("Settings changed during selection. Run selection again before applying it.",
                                 type="warning")
            return
        snapshot = before.to_dict()
        snapshot["selection_history"] = None
        snapshot["models"] = []
        selection_history.set({"config": snapshot, "selected": list(a.xvarlist)})
        ui.update_selectize("covariates", selected=list(a.xvarlist))
        if METHODS[input.method()].zvar:
            ui.update_selectize("zvar", selected=list(a.zvarlist))
            ui.update_selectize("yhat", selected=list(a.yhatlist))
            ui.update_selectize("yhat2", selected=list(a.yhat2list))
        ui.modal_remove()
        fit_res.set(None)
        ui.notification_show("Selected model applied. Press 'Fit model' to see it.", type="message")

    # ---------------- step 3 ----------------
    @reactive.effect
    @reactive.event(input.method)
    def _method():
        m = METHODS[input.method()]
        cur = input.transform()
        ui.update_select("transform", choices={k: TRANSFORMS[k] for k in m.transforms},
                         selected=cur if cur in m.transforms else m.transforms[0])

    @render.ui
    def method_note():
        n = METHODS[input.method()].note
        return ui.p(n, class_="text-muted", style="font-size:.82rem") if n else None

    # ---------------- step 5: review ----------------
    @render.ui
    def summary():
        return ui.HTML(summary_html(state()[0]))

    @render.ui
    def files_status():
        cfg = state()[0]
        rows = []
        for label, p in (("Survey", cfg.survey_path), ("Census", cfg.census_path)):
            ok = bool(p) and Path(p.strip().strip('"')).is_file()
            name = Path(p).name if p else "(not selected)"
            rows.append(ui.div(ui.tags.b(label), f": {name} ",
                               ui.span("(found)" if ok else "(not found)", style=f"color:{'#1f7a3a' if ok else '#b3261e'}")))
        return ui.div(*rows, class_="wb-note info")

    @reactive.effect
    @reactive.event(input.check_btn)
    async def _check():
        cfg, problems, _ = state()
        with ui.Progress() as p:
            p.set(message="Checking data readiness …",
                  detail="Checking files, variables and settings. Please wait; large files may take longer.")
            found = await asyncio.to_thread(check, cfg)
        issues.set((found, problems))
        checked.set(cfg_hash(cfg) if not (has_errors(found) or problems) else None)

    @render.ui
    def readiness_status():
        res = issues()
        cfg = state()[0]
        if res is None:
            return ui.p("Check the data before running the model. Errors must be fixed; warnings and notes are for "
                        "review.", style="font-size:.85rem")
        found, problems = res
        n_err = sum(i.level == ERROR for i in found) + len(problems)
        n_warn = sum(i.level == WARNING for i in found)
        if checked() == cfg_hash(cfg):
            return note("ok", f"Data readiness checked: no blocking errors. Review the {n_warn} warning(s) below, "
                              "then go to step 6, Run.")
        if n_err:
            return note("err", f"{n_err} blocking error(s): fix them and check again.")
        return note("warn", "Settings changed since the last check: check again.")

    @render.ui
    def readiness_table():
        res = issues()
        if res is None:
            return None
        found, problems = res
        rows = [(ERROR, "Indicators & simulation", p) for p in problems] + [(i.level, i.step, i.message) for i in found]
        order = {ERROR: 0, WARNING: 1}
        rows.sort(key=lambda r: order.get(r[0], 2))
        body = "".join(f'<tr><td><span class="wb-badge {lv}">{lv}</span></td><td>{html.escape(st)}</td>'
                       f"<td>{html.escape(msg)}</td></tr>" for lv, st, msg in rows)
        return ui.div(sec("Readiness results"),
                      ui.HTML(f'<table class="table table-sm wb-sum"><tr><th style="width:7rem">Level</th>'
                              f'<th style="width:12rem">Fix in step</th><th>Message</th></tr>{body}</table>'))

    def _code(lang):
        from .groups import is_grouped
        cfg = state()[0]
        if not (cfg.welfare and cfg.area and (cfg.covariates or is_grouped(cfg))):
            return "Complete steps 1 to 4 first."
        try:
            level = int(input.cmp_level()) if input.cmp_level() else None
            return codegen.scripts(cfg, level)[lang]
        except Exception as e:  # noqa: BLE001
            return f"(script not available yet: {e})"

    def stage_code(stage, lang):
        from .groups import is_grouped
        base = STAGE_ALIASES.get(stage, stage)
        cfg = state()[0] if base == "simulation" else work_cfg()
        comment = "*" if lang == "stata" else "#"
        if not (cfg.survey_path and cfg.census_path):
            return f"{comment} Select the survey and census files first."
        if base != "files" and not cfg.area:
            return f"{comment} Select the area code first."
        if base in ("selection", "model", "checks", "simulation") and not (
                cfg.welfare and (cfg.covariates or (base == "simulation" and is_grouped(cfg)))):
            return f"{comment} Select welfare and covariates first."
        level = int(input.cmp_level()) if base == "comparison" and input.cmp_level() else None
        if base == "selection":
            cfg, historical = codegen.selection_code_config(cfg)
            if historical:
                return (f"{comment} Uses the candidates and settings from the applied selection.\n" +
                        codegen.stage_script(cfg, base, lang, level))
        return codegen.stage_script(cfg, base, lang, level)

    def register_stage_code(stage, lang, ext):
        id_ = f"{stage}_{lang}"

        @output(id=f"stage_code_{id_}")
        @render.code
        def _stage_view():
            return stage_code(stage, lang)

        @output(id=f"dl_stage_{id_}")
        @render.download(filename=f"{stage}.{ext}")
        def _stage_download():
            yield stage_code(stage, lang)

    for stage in ("files", "data", "means", "comparison", "model_settings", "selection", "model",
                  "checks", "simulation", "sim_options", "run_stage"):
        base = STAGE_ALIASES.get(stage, stage)
        for lang, ext in (("python", "py"), ("r", "R"), ("stata", "do")):
            if lang in STAGE_LANGUAGES[base]:
                register_stage_code(stage, lang, ext)

    @render.download(filename="run.py")
    def dl_code_python():
        yield _code("python")

    @render.download(filename="run.R")
    def dl_code_r():
        yield _code("r")

    @render.download(filename="run.do")
    def dl_code_stata():
        yield _code("stata")

    @render.code
    def code_python():
        return _code("python")

    @render.code
    def code_r():
        return _code("r")

    @render.code
    def code_stata():
        return _code("stata")

    @render.download(filename=lambda: f"config_{datetime.now():%Y%m%d_%H%M}.yml")
    def save_cfg():
        yield state()[0].to_yaml()

    # ---------------- step 6: run ----------------
    @render.ui
    def run_gate():
        cfg = state()[0]
        if checked() == cfg_hash(cfg):
            return note("ok", f"Ready to run. Results go to a new folder under {runner.runs_root()}.")
        return note("warn", "Check data readiness in step 5 first (the settings changed since the last check).")

    @reactive.effect
    @reactive.event(input.run_btn)
    def _run():
        cfg = state()[0]
        if checked() != cfg_hash(cfg):
            ui.notification_show("Check data readiness in step 5 first.", type="warning")
            return
        st = runner.status(current_run()) if current_run() else {}
        if st.get("state") in ("running", "queued"):
            ui.notification_show("A run is already in progress.", type="warning")
            return
        current_run.set(runner.launch(cfg))

    @reactive.effect
    @reactive.event(input.stop_btn)
    def _stop():
        if current_run():
            runner.stop(current_run())

    # Poll the run once a second, but pass a new status on only when something visible changed:
    # outputs that redraw every second make the page flicker and jump.
    run_status = reactive.value({})
    run_log_text = reactive.value("")
    poll_error = reactive.value("")
    _SHOWN = ("state", "phase", "error", "seconds", "started")

    @reactive.effect
    def _poll_run():
        rd = current_run()
        try:
            st = runner.status(rd) if rd is not None else {}
        except PermissionError as exc:
            poll_error.set(str(exc))
            reactive.invalidate_later(1)
            return
        poll_error.set("")
        if st.get("state") in ("running", "queued"):
            reactive.invalidate_later(1)
        with reactive.isolate():
            old = run_status()
            old_log = run_log_text()
        if {k: st.get(k) for k in _SHOWN} != {k: old.get(k) for k in _SHOWN} or (st and not old):
            run_status.set(st)
        log = runner.log_tail(rd, 60) if rd is not None else ""
        if log != old_log:
            run_log_text.set(log)

    @render.ui
    def run_poll_warning():
        error = poll_error()
        return note("warn", f"Could not read run status; retrying: {error}") if error else None

    @reactive.calc
    def run_state():
        return run_status()

    @render.ui
    def run_panel():
        st = run_state()
        if not st:
            return None
        s, phase = st.get("state"), st.get("phase", "")
        try:
            prof = bool(RunConfig.load(Path(current_run()) / "config.yml").profile_vars)
        except Exception:  # noqa: BLE001
            prof = False
        stg = [x for x in STAGES if prof or x[0] != "Poverty profiles"]
        idx = next((i for i, (p, _, _) in enumerate(stg) if phase.startswith(p)), -1)
        if s == "done":
            idx, pct = len(stg), 100
        else:
            pct = stg[idx][2] if idx >= 0 else 2
        stages = []
        for i, (_, label, _) in enumerate(stg):
            if i < idx or s == "done":
                stages.append(ui.span("✓ " + label, class_="d"))
            elif i == idx and s in ("running", "queued"):
                stages.append(ui.span("● " + label, class_="c"))
            else:
                stages.append(ui.span("○ " + label))
        started = (st.get("started") or "")[11:19]
        bar = ui.div(ui.div(f"{pct}%", class_="run" if s == "running" else "", style=f"width:{pct}%"), class_="wb-prog")
        if s in ("running", "queued"):
            return ui.div(ui.tags.b(f"Model run in progress: {phase}"), ui.span(f"  started {started}", class_="text-muted"),
                          bar, ui.div(*stages, class_="wb-stages"), class_="wb-card")
        if s == "done":
            return ui.div(ui.tags.b("Model run completed successfully", style="color:#1f7a3a"),
                          ui.span(f"  {st.get('seconds', '?')} s", class_="text-muted"), bar,
                          ui.div(*stages, class_="wb-stages"),
                          ui.div(ui.input_action_button("to_results", "See the results", class_="btn-primary btn-sm"),
                                 ui.input_action_button("open_folder2", "Open the run folder", class_="btn-sm")
                                 if LOCAL else None, style="display:flex;gap:.5rem;margin-top:.6rem"),
                          ui.p(ui.tags.small(f"Run folder: {current_run()}"), style="margin:.4rem 0 0"),
                          class_="wb-note ok")
        msg = "Stopped." if s == "stopped" else f"The run failed: {st.get('error', 'see the run log')}"
        return note("err" if s == "failed" else "warn", ui.tags.b(msg), ui.div(ui.tags.small(f"Run folder: {current_run()}")))

    @reactive.effect
    @reactive.event(input.to_results)
    def _tr():
        goto("results")

    def _open_folder():
        d = current_run()
        if not d:
            return
        if os.name == "nt":
            os.startfile(d)  # noqa: S606
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(d)])

    if LOCAL:
        @reactive.effect
        @reactive.event(input.open_folder)
        def _of():
            _open_folder()

        @reactive.effect
        @reactive.event(input.open_folder2)
        def _of2():
            _open_folder()

    @render.code
    def run_log():
        return run_log_text()

    # ---------------- step 7: results ----------------
    @reactive.calc
    def finished():
        st = run_state()
        if st.get("state") != "done":
            return None
        rd = current_run()
        return rd, results.load(rd)

    def bind_model_result(kind):
        @output(id=f"result_{kind}")
        @render.ui
        def _():
            f = finished()
            if not f:
                return note("info", "Run a model to see its final fitted results here.")
            path = Path(f[0]) / "model.txt"
            try:
                text = model_section(path.read_text(encoding="utf-8"), kind)
            except OSError as e:
                return note("err", f"Cannot read the run's model output: {e}")
            if not text:
                return note("info", f"No separate {kind.upper()} model was reported for this run. "
                                   "See the full model output under Table and downloads.")
            return ui.div(ui.p("Final fitted model from this run's model output.",
                               class_="text-muted", style="font-size:.85rem"),
                          ui.tags.pre(text, style="font-size:.8rem;overflow:auto"))

    for model_kind in ("ols", "gls", "alpha"):
        bind_model_result(model_kind)

    @reactive.effect
    def _res_choices():
        f = finished()
        if not f:
            return
        est = f[1]
        inds = results.indicator_columns(est)
        first = next((c for c in inds if c.startswith("avg_fgt0")), next(iter(inds)))
        ui.update_select("res_ind", choices=inds, selected=first)
        from . import areas
        try:
            rcfg = RunConfig.load(Path(f[0]) / "config.yml")
        except Exception:  # noqa: BLE001
            rcfg = None
        lv = {str(level): areas.level_label(rcfg, level) if rcfg else
              ("Areas" if level == 0 else f"Area code without last {level} digit(s)") for level in results.levels(est)}
        ui.update_select("res_level", choices=lv, selected=str(min(results.levels(est))))

    @render.ui
    def results_head():
        f = finished()
        if not f:
            return note("warn", "No finished run yet. Run the model in step 6.")
        cfg = RunConfig.load(Path(f[0]) / "config.yml")
        return ui.p(f"{cfg.title or 'Model run'} · {METHODS[cfg.method].label} · folder {Path(f[0]).name}",
                    class_="text-muted", style="font-size:.85rem")

    @render.ui
    def results_report():
        f = finished()
        return report_panel(f[0] if f else None)

    lao_res = reactive.value(None)
    sweep_res = reactive.value(None)

    @reactive.effect
    @reactive.event(input.lao_btn)
    async def _lao():
        cfg = work_cfg()
        if not (cfg.welfare and cfg.area and cfg.covariates):
            ui.notification_show("Choose welfare, the area code and covariates first.", type="warning")
            return
        with ui.Progress() as p:
            p.set(message="Checking model assumptions …",
                  detail="Fitting the model and running out-of-sample checks. Please wait; this can take time.")
            try:
                r = await asyncio.to_thread(run_checks, cfg)
            except Exception as e:  # noqa: BLE001
                ui.notification_show(f"Checks failed: {e}", type="error", duration=10)
                return
        lao_res.set({"cfg": cfg, "r": r})

    @render.ui
    def lao_view():
        x = lao_res()
        if not x:
            return None
        r = x["r"]
        stale = cfg_hash(x["cfg"]) != cfg_hash(work_cfg())
        nm = r["normality"]
        out = [note("warn", "Settings changed since these checks: run them again.")] if stale else []
        out.append(sec("Normality"))
        rows = [ui.tags.li(ui.tags.b(f"{v}: "), rd) for v, rd in zip(nm["variable"], nm["reading"])]
        out.append(ui.tags.ul(*rows, style="font-size:.86rem"))
        t = nm[["variable", "n", "skew", "kurt", "shapiro_w", "shapiro_p", "jb_p"]].copy()
        t.columns = ["", "n", "skewness", "excess kurtosis", "Shapiro-Wilk W", "p-value", "Jarque-Bera p"]
        f3 = lambda v: f"{v:.3f}"  # noqa: E731
        out.append(ui.HTML(_html_table(t, {"n": lambda v: f"{v:,}", "skewness": f3, "excess kurtosis": f3,
                                           "Shapiro-Wilk W": f3, "p-value": f3, "Jarque-Bera p": f3})))
        if nm["subsample"].any():
            out.append(ui.p("Shapiro-Wilk on a random subsample of 5,000 values (its limit).", class_="text-muted",
                            style="font-size:.8rem"))
        figs = r["figs"]
        grid = lambda *names: ui.div(*[ui.HTML(figs[n]) for n in names if n in figs],  # noqa: E731
                                      style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));"
                                            "gap:.6rem")
        out.append(grid("check_density_welfare.svg", "check_density_residuals.svg", "check_pp_residuals.svg",
                        "check_qq_residuals.svg"))
        if "xb" in r:
            out += [sec("Linear prediction: survey vs census"), ui.p(r["xb"]["summary"]["reading"],
                                                                     style="font-size:.86rem"),
                    grid("check_xb_by_quantile.svg")]
        out += [sec("Twentile check"), ui.p(r["twentile_summary"]["reading"], style="font-size:.86rem"),
                grid("check_twentile_pp.svg", "check_twentile_relative.svg")]
        return ui.div(*out)

    @reactive.effect
    @reactive.event(input.sweep_btn)
    async def _sweep():
        cfg = work_cfg()
        if not (cfg.welfare and cfg.area and cfg.covariates):
            ui.notification_show("Choose welfare, the area code and covariates first.", type="warning")
            return
        rows = []
        opts = [k for k in METHODS[cfg.method].transforms if not (k == "log" and cfg.welfare_log)]
        with ui.Progress(min=0, max=len(opts)) as p:
            for i, k in enumerate(opts):
                p.set(i, message=f"Transformation {i + 1} of {len(opts)}: {TRANSFORMS.get(k, k)} …",
                      detail="Fitting and checking the model. Please wait.")
                c = RunConfig.from_dict({**cfg.to_dict(), "transform": k})
                try:
                    r = await asyncio.to_thread(run_checks, c, reps=30)
                except Exception as e:  # noqa: BLE001
                    rows.append({"transformation": TRANSFORMS.get(k, k), "note": str(e)[:120]})
                    continue
                fr, nm = r["fit"], r["normality"].set_index("variable")
                ts = r["twentile_summary"]
                rows.append({"transformation": TRANSFORMS.get(k, k), "R2": fr["r2"], "area share": fr["area_share"],
                             "residual skewness": nm.loc["Household residuals", "skew"],
                             "residual kurtosis": nm.loc["Household residuals", "kurt"],
                             "Shapiro-Wilk p": nm.loc["Household residuals", "shapiro_p"],
                             "twentile gap in-sample (pts)": ts.get("in_sample_mean_abs_pp"),
                             "twentile gap out-of-sample (pts)": ts.get("out_of_sample_mean_abs_pp"),
                             "xb gap (SD)": r.get("xb", {}).get("summary", {}).get("max_abs_gap_sd"), "note": ""})
        sweep_res.set({"cfg": cfg, "t": pd.DataFrame(rows)})

    @render.ui
    def sweep_view():
        x = sweep_res()
        if not x:
            return None
        t = x["t"]
        f3 = lambda v: "" if v is None or v != v else f"{v:.3f}"  # noqa: E731
        f2 = lambda v: "" if v is None or v != v else f"{v:.2f}"  # noqa: E731
        fmt = {c: f3 for c in t.columns if c not in ("transformation", "note")}
        for c in ("twentile gap in-sample (pts)", "twentile gap out-of-sample (pts)", "xb gap (SD)"):
            fmt[c] = f2
        best = ""
        if "twentile gap out-of-sample (pts)" in t and t["twentile gap out-of-sample (pts)"].notna().any():
            i = t["twentile gap out-of-sample (pts)"].astype(float).idxmin()
            best = (f"Smallest out-of-sample twentile gap: {t.loc[i, 'transformation']}. Prefer residuals close to "
                    "normal and a small out-of-sample gap; for final estimates by transformation, save a run for "
                    "each and use Compare runs (results).")
        return ui.div(sec("Transformations compared"), ui.HTML(_html_table(t, fmt)),
                      ui.p(best, class_="text-muted", style="font-size:.82rem"))

    _rep_cache = {}

    @render.ui
    def rep_view():
        f = finished()
        req(f)
        run_dir, est = f[0], f[1]
        cfg = RunConfig.load(Path(run_dir) / "config.yml")
        key = str(run_dir)
        if key not in _rep_cache:
            try:
                _rep_cache[key] = results.rep_comparison(cfg, est)
            except Exception as e:  # noqa: BLE001
                return note("warn", f"Survey estimates not available: {e}")
        t = _rep_cache[key]
        if t.empty:
            return ui.p("No comparison: it needs mean welfare or a poverty measure with a fixed line.",
                        class_="text-muted")
        lines = results.rep_summary(t)
        out = [ui.tags.ul(*[ui.tags.li(x) for x in lines], style="font-size:.86rem")]
        col = input.res_ind() if input.res_ind() in set(t["column"]) else t["column"].iloc[0]
        for k in sorted(t["level"].unique()):
            g = t[(t["column"] == col) & (t["level"] == k)]
            if len(g) > 1:
                out.append(ui.HTML(results.rep_svg(t, col, k, results.indicator_columns(est).get(col, col))))
        g = t[t["column"] == col][["level_name", "Unit", "n_survey", "direct", "direct_lo", "direct_hi", "model",
                                   "model_lo", "model_hi", "inside"]].copy()
        share = results.is_share(col)
        f2 = (lambda v: f"{100 * v:.1f}") if share else (lambda v: f"{v:,.2f}")
        fmt = {c: f2 for c in ("direct", "direct_lo", "direct_hi", "model", "model_lo", "model_hi")}
        fmt["n_survey"] = lambda v: f"{v:,}"
        g["inside"] = g["inside"].map({True: "yes", False: "no"}).fillna("–")
        g.columns = [c.replace("_", " ") for c in g.columns]
        fmt = {k.replace("_", " "): v for k, v in fmt.items()}
        out.append(ui.HTML(f'<div class="wb-scroll" style="max-height:22rem">{_html_table(g, fmt)}</div>'))
        if share:
            out.append(ui.p("Percent.", class_="text-muted", style="font-size:.8rem"))
        return ui.div(*out)

    @render.ui
    def kpis():
        f = finished()
        req(f)
        est = f[1]
        inds = results.indicator_columns(est)
        show = [c for c in inds if c.startswith(("avg_fgt0", "avg_fgt1", "avg_gini"))][:3] + ["Mean"]
        cards = []
        h = None
        for c in show:
            if c not in est:
                continue
            h = results.headline(est, c)
            cards.append(ui.div(ui.div(results.fmt(h["value"], results.is_share(c)), class_="v"),
                                ui.div(inds[c] + " (population-weighted)", class_="l"), class_="wb-kpi"))
            if c.startswith("avg_fgt0"):
                cards.append(ui.div(ui.div(f"{h['value'] * h['population']:,.0f}", class_="v"),
                                    ui.div("poor people (" + inds[c].split(", ", 1)[-1] + ")", class_="l"),
                                    class_="wb-kpi"))
        if h:
            cards.append(ui.div(ui.div(f"{h['areas']:,}", class_="v"),
                                ui.div(f"areas · {h['population']:,.0f} people in the census", class_="l"),
                                class_="wb-kpi"))
        return ui.div(*cards, class_="wb-kpis")

    @render.ui
    def chart():
        f = finished()
        req(f, input.res_ind(), input.res_level())
        est = f[1]
        col, level = input.res_ind(), int(input.res_level())
        req(col in est)
        h = results.headline(est[est["level"] == level], col)
        cv = h["median_cv"]
        label = results.indicator_columns(est).get(col, col)
        return ui.div(ui.div(ui.tags.b(label), ui.span(f"  median coefficient of variation {100 * cv:.0f}%"
                                                       if cv == cv else "", class_="text-muted"),
                             style="font-size:.9rem"),
                      ui.HTML(results.caterpillar_svg(est, col, level, label)), class_="wb-card",
                      style="padding:.8rem 1rem")

    @reactive.calc
    def map_result():
        f = finished()
        req(f, input.res_ind(), input.res_level())
        est = f[1]
        req(input.res_ind() in est)
        run_cfg = RunConfig.load(Path(f[0]) / "config.yml")
        cur = state()[0]
        if cur.boundary_path and cur.boundary_id:      # boundaries chosen now override those of the run
            run_cfg.boundary_path, run_cfg.boundary_id = cur.boundary_path, cur.boundary_id
            run_cfg.boundary_level = cur.boundary_level
        label = results.indicator_columns(est).get(input.res_ind(), input.res_ind())
        try:
            return results.map_svg(est, run_cfg, input.res_ind(), int(input.res_level()), input.map_measure(),
                                   input.map_classes(), bool(input.map_oos()), label)
        except Exception as e:  # noqa: BLE001
            return None, str(e)

    @render.ui
    def map_view():
        svg, m = map_result()
        if svg is None:
            return note("info", f"No map: {m}.")
        msg = []
        if m["n_no_polygon"]:
            msg.append(note("warn", f"{m['n_no_polygon']:,} of {m['estimates']:,} units have no boundary "
                                    f"(e.g. {m['no_polygon']}); they are not on the map."))
        return ui.div(*msg, ui.HTML(svg),
                      ui.p("Hover over an area for its estimate, 95% interval and CV.", class_="text-muted",
                           style="font-size:.78rem;margin:0"))

    @render.ui
    def direct_view():
        f = finished()
        req(f, input.res_ind(), input.res_level())
        est = f[1]
        col, level = input.res_ind(), int(input.res_level())
        req(col in est)
        run_cfg = RunConfig.load(Path(f[0]) / "config.yml")
        try:
            d = results.direct_estimates(run_cfg, est, col, level)
        except Exception as e:  # noqa: BLE001
            return note("info", f"No comparison: {e}.")
        if d.empty:
            return note("info", "No survey households at this level.")
        s = results.direct_summary(d)
        share = results.is_share(col)
        label = results.indicator_columns(est).get(col, col)
        note_w = (note("info", "No survey household size given (step 2): the direct estimates weight households, "
                               "not people.") if run_cfg.census_rows == "household" and not run_cfg.survey_hhsize else None)
        d2 = d.sort_values("Unit")
        rows = "".join(
            f'<tr{"" if r.inside is not False else " style=background:#fdecea"}><td>{int(r.Unit)}</td>'
            f"<td>{int(r.n_survey)}</td><td>{results.fmt(r.direct, share)}</td>"
            + (f"<td>[{results.fmt(r.direct_lo, share)}, {results.fmt(r.direct_hi, share)}]</td>" if r.inside is not None
               else "<td>–</td>") + f"<td>{results.fmt(r.model, share)}</td>"
            f"<td>[{results.fmt(r.model_lo, share)}, {results.fmt(r.model_hi, share)}]</td>"
            f"<td>{'–' if r.inside is None else ('✓' if r.inside else 'outside')}</td></tr>" for r in d2.itertuples())
        table = (f'<div class="wb-scroll"><table class="table table-sm wb-sum"><tr><th>Unit</th>'
                 f"<th>Survey households</th><th>Direct</th><th>Direct 95%</th><th>Model</th><th>Model 95%</th>"
                 f"<th>Model in direct interval</th></tr>{rows}</table></div>")
        diff = f"{100 * s['mean_diff']:+.1f} points" if share else f"{s['mean_diff']:+,.2f}"
        msg = (f"{s['inside']} of {s['with_ci']} units have the model estimate inside the direct 95% interval "
               f"(about 95% expected if both are unbiased). Correlation {s['corr']:.2f}; population-weighted "
               f"mean difference (model − direct) {diff}.")
        kind = "ok" if s["with_ci"] and s["inside"] / s["with_ci"] >= 0.85 else "warn"
        if not s["with_ci"]:
            kind = "warn"
            msg = (f"Correlation {s['corr']:.2f}; population-weighted mean difference (model − direct) {diff}. "
                   "No direct intervals at this level: each unit has fewer than two survey clusters. "
                   + ("Choose a higher level." if run_cfg.survey_cluster else
                      "Set the survey clusters (PSU) in step 2, or choose a higher level."))
        return ui.div(note(kind, msg), note_w, ui.layout_columns(ui.HTML(results.direct_svg(d, share, label)),
                                                               ui.HTML(table), col_widths=(6, 6)))

    @reactive.calc
    def profiles_df():
        f = finished()
        if not f:
            return None
        p = Path(f[0]) / "profiles.csv"
        return pd.read_csv(p) if p.exists() else None

    @output(id="has_profiles", suspend_when_hidden=False)
    @render.text
    def _has_profiles():
        return "yes" if profiles_df() is not None else "no"

    @reactive.effect
    def _prof_choices():
        p = profiles_df()
        if p is None:
            return
        vs = list(dict.fromkeys(p["variable"]))
        ui.update_select("prof_var", choices={v: v for v in vs}, selected=vs[0])
        ls = [str(x) for x in dict.fromkeys(p["poverty_line"].astype(str))]
        ui.update_select("prof_line", choices={x: f"line {x}" for x in ls}, selected=ls[0])

    @render.ui
    def profile_view():
        p = profiles_df()
        req(p is not None, input.prof_var(), input.prof_line(), input.res_level())
        p = p[(p["variable"] == input.prof_var()) & (p["poverty_line"].astype(str) == input.prof_line())]
        nat = p[p["level"].astype(str) == "national"].sort_values("category")
        pct = lambda v: f"{100 * v:.1f}%"  # noqa: E731
        nrows = "".join(f"<tr><td>{r.category:g}</td><td>{pct(r.pop_share)}</td><td style=\"white-space:nowrap\">{pct(r.rate)} "
                        f"<span class=text-muted>± {100 * 1.96 * r.rate_sd:.1f}</span></td><td>{pct(r.poor_share)}</td></tr>"
                        for r in nat.itertuples())
        ntable = (f'<table class="table table-sm wb-sum"><tr><th>{html.escape(input.prof_var())}</th>'
                  f"<th>Share of population</th><th>Poverty rate</th><th>Share of the poor</th></tr>{nrows}</table>")
        lv = p[p["level"].astype(str) == str(input.res_level())]
        cats = sorted(lv["category"].unique())
        piv = lv.pivot_table(index="Unit", columns="category", values="rate")
        pop = lv.pivot_table(index="Unit", columns="category", values="pop_share")
        mx = float(np.nanmax(piv.to_numpy())) if piv.size else 1.0

        def cell(v, s):
            if not np.isfinite(v):
                return "<td></td>"
            a = 0.08 + 0.75 * (v / mx if mx > 0 else 0)
            fg = "#fff" if a > 0.5 else "#1c2530"
            return (f'<td style="background:rgba(18,58,122,{a:.2f});color:{fg}" '
                    f'title="{100 * s:.0f}% of the unit\'s population">{100 * v:.0f}%</td>')
        hrows = "".join(f"<tr><td>{int(u)}</td>" + "".join(cell(piv.loc[u].get(c, np.nan), pop.loc[u].get(c, 0))
                                                         for c in cats) + "</tr>" for u in piv.index)
        heat = (f'<div class="wb-scroll"><table class="table table-sm wb-sum"><tr><th>Unit</th>'
                + "".join(f"<th>{c:g}</th>" for c in cats) + f"</tr>{hrows}</table></div>")
        return ui.div(
            ui.p("From the simulated welfare: averages over the Monte Carlo draws; ± is 1.96 × their standard "
                 "deviation, which reflects the simulation only, not the model's parameter uncertainty (smaller "
                 "than the MSE).", class_="text-muted", style="font-size:.8rem;margin:.3rem 0"),
            ui.layout_columns(ui.div(sec("National"), ui.HTML(ntable)),
                              ui.div(sec("Poverty rate by unit and category (this level)"), ui.HTML(heat)),
                              col_widths=(5, 7)))

    @render.download(filename="profiles.csv")
    def dl_profiles():
        f = finished()
        req(f)
        return str(Path(f[0]) / "profiles.csv")

    @render.download(filename=lambda: f"map_{input.res_ind()}_level{input.res_level()}_{input.map_measure()}.svg")
    def dl_map():
        svg, _ = map_result()
        req(svg)
        yield svg

    @render.code
    def model_txt():
        f = finished()
        req(f)
        return (Path(f[0]) / "model.txt").read_text(encoding="utf-8")

    @render.data_frame
    def est_table():
        f = finished()
        req(f, input.res_level())
        est = f[1]
        d = est[est["level"] == int(input.res_level())].drop(columns=["level"])
        return render.DataGrid(d.round(4), filters=True, height="380px")

    def _file(name):
        f = finished()
        req(f and (Path(f[0]) / name).exists())
        return str(Path(f[0]) / name)

    @render.download(filename="estimates.csv")
    def dl_csv():
        return _file("estimates.csv")

    @render.download(filename="estimates.xlsx")
    def dl_xlsx():
        return _file("estimates.xlsx")

    @render.download(filename="report.html")
    def dl_report():
        return _file("report.html")

    @render.download(filename="report.docx")
    def dl_report_docx():
        return _file("report.docx")

    @render.download(filename="scripts_and_settings.zip")
    def dl_scripts():
        import io
        import zipfile
        f = finished()
        req(f)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for p in (Path(f[0]) / "scripts").iterdir():
                z.write(p, p.name)
            z.write(Path(f[0]) / "config.yml", "config.yml")
        yield buf.getvalue()


    @render.download(filename=lambda: f"{Path(finished()[0]).name}.zip" if finished() else "results.zip")
    async def dl_all():
        import tempfile
        from . import package
        f = finished()
        req(f)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.zip"
            with ui.Progress() as p:
                p.set(message="Collecting all results …", detail="Preparing the workbook and ZIP. Please wait.")
                await asyncio.to_thread(package.ensure, f[0])
                await asyncio.to_thread(package.zip_run, f[0], path)
            with path.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    yield chunk

    @render.download(filename="results_full.xlsx")
    async def dl_full():
        from . import package
        f = finished()
        req(f)
        with ui.Progress() as p:
            p.set(message="Preparing the workbook …", detail="Please wait while the results are collected.")
            path = await asyncio.to_thread(package.ensure, f[0])
        with Path(path).open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                yield chunk


    # ---------------- compare runs ----------------
    @reactive.calc
    def rc_list():
        finished()
        input.rc_refresh()
        from . import runs
        return runs.list_runs(runner.runs_root())

    @reactive.effect
    def _rc_choices():
        lst = rc_list()
        f = finished()
        choices = {r["dir"]: r["label"] for r in lst}
        sel = []
        if f:
            cur = next((r for r in lst if Path(r["dir"]) == Path(f[0])), None)
            if cur:
                sel = [cur["dir"]]
                prev = next((r for r in lst if r["dir"] != cur["dir"] and r["survey"] == cur["survey"]
                             and r["census"] == cur["census"]), None)
                if prev:
                    sel.append(prev["dir"])
        ui.update_selectize("rc_runs", choices=choices, selected=sel)

    @reactive.calc
    def rc_runs():
        from . import runs
        ds = list(input.rc_runs() or [])
        req(len(ds) >= 2)
        return [runs.load(d) for d in ds]

    @reactive.effect
    def _rc_ind():
        from . import runs
        try:
            rs = rc_runs()
        except Exception:  # noqa: BLE001  (fewer than two runs chosen)
            return
        inds = runs.common_indicators(rs)
        with reactive.isolate():
            cur_i, cur_l = input.rc_ind(), input.rc_level()
            res_i = input.res_ind()
        pick = cur_i if cur_i in inds else (res_i if res_i in inds else next(iter(inds), None))
        ui.update_select("rc_ind", choices=inds, selected=pick)
        from . import areas
        lv = {str(k): areas.level_label(rs[0]["cfg"], k) for k in runs.common_levels(rs)}
        ui.update_select("rc_level", choices=lv, selected=cur_l if cur_l in lv else next(iter(lv), None))

    def _html_table(df: pd.DataFrame, fmt=None, first_bold=True) -> str:
        fmt = fmt or {}
        head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
        body = []
        for _, r in df.iterrows():
            cells = []
            for j, c in enumerate(df.columns):
                v = r[c]
                f = fmt.get(c)
                if f is not None and isinstance(v, (int, float, np.floating, np.integer)):
                    s = "–" if not np.isfinite(v) else f(v)
                else:
                    s = "–" if v is None or (isinstance(v, float) and not np.isfinite(v)) else str(v)
                s = html.escape(s)
                cells.append(f"<td><b>{s}</b></td>" if (j == 0 and first_bold) else f"<td>{s}</td>")
            body.append("<tr>" + "".join(cells) + "</tr>")
        return f'<table class="table table-sm wb-sum"><tr>{head}</tr>{"".join(body)}</table>'

    @render.ui
    def rc_view():
        from . import runs
        ds = list(input.rc_runs() or [])
        if len(ds) < 2:
            return note("info", "Choose at least two finished runs. Each run's folder is kept under app_runs, so "
                                "change a setting, run again, and compare here.")
        rs = rc_runs()
        req(input.rc_ind(), input.rc_level())
        col, level = input.rc_ind(), int(input.rc_level())
        share = results.is_share(col)
        label = runs.common_indicators(rs).get(col, col)
        df = runs.side_by_side(rs, col, level)
        n = len(rs)
        out = []
        if not runs.same_data(rs):
            out.append(note("warn", "These runs use different survey or census files: differences reflect the "
                                    "data as well as the settings."))
        legend = ui.tags.ul(*[ui.tags.li(ui.tags.b(f"{runs.LETTERS[i]}: "), Path(r["dir"]).name)
                              for i, r in enumerate(rs)], style="font-size:.82rem;margin:.2rem 0 .6rem")
        sd = runs.settings_diff(rs)
        out += [legend, sec("Settings that differ"),
                ui.HTML(_html_table(sd)) if not sd.empty else
                note("info", "Same settings: the runs differ only by chance (seed) or by the data.")]
        mt = runs.model_table(rs)
        if any(r["model"] is None for r in rs):
            out.append(ui.p("Model statistics are saved with runs from version 0.8 on; older runs show –.",
                            class_="text-muted", style="font-size:.8rem"))
        out += [sec("Model"), ui.HTML(f'<div class="wb-scroll">{_html_table(mt)}</div>')]
        sm = runs.summary(df, n)
        vf = (lambda v: f"{100 * v:.1f}%") if share else (lambda v: f"{v:,.3g}")
        out += [sec(f"Estimates: {label}, this level"),
                ui.HTML(_html_table(sm, {"Population-weighted mean": vf, "Median CV %": lambda v: f"{v:.1f}",
                                         "Correlation with A": lambda v: f"{v:.3f}",
                                         "Mean difference from A": vf, "Mean absolute difference": vf,
                                         "Largest absolute difference": vf,
                                         "Units differing by more than 2 SE": lambda v: f"{int(v)}",
                                         "Units": lambda v: f"{int(v)}"})),
                ui.p("Differences larger than 2 SE are only indicative: the runs share the same data, so their "
                     "errors are not independent.", class_="text-muted", style="font-size:.8rem")]
        out.append(ui.layout_columns(*[ui.HTML(runs.scatter_svg(df, i, share, label)) for i in range(1, n)],
                                     col_widths=[12 // max(n - 1, 1)] * (n - 1)))
        show = {c: vf for c in df.columns if c in runs.LETTERS or c.endswith("−A")}
        show.update({c: (lambda v: f"{v:.1f}") for c in df.columns if c.endswith("_cv_%")})
        show.update({c: (lambda v: f"{v:.4g}") for c in df.columns if c.endswith("_se")})
        show["population"] = lambda v: f"{v:,.0f}"
        show["Unit"] = lambda v: f"{int(v)}"
        out += [sec("Side by side"), ui.HTML(f'<div class="wb-scroll">{_html_table(df, show)}</div>')]
        return ui.div(*out)

    @render.download(filename="run_comparison.xlsx")
    def dl_rc():
        import tempfile
        from . import runs
        rs = rc_runs()
        req(input.rc_ind(), input.rc_level())
        return str(runs.workbook(rs, input.rc_ind(), int(input.rc_level()), Path(tempfile.mkdtemp()) / "cmp.xlsx"))


app = App(app_ui, server, static_assets=Path(__file__).resolve().parent / "www")
