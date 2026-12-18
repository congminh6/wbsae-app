"""Background worker for one model run:  python -m wbsae_app.worker <run_dir>

Reads <run_dir>/config.yml and writes, in the same folder:
    status.json          state (queued / running / done / failed / stopped), phase, times, error
    run.log              messages
    estimates.csv/.xlsx  point estimates and MSE (or SE for ELL) by area and aggregation level
    model.txt            first-stage model summary (all models when there are several)
    models/mNN_<name>/   separate models by group: each with its own config, estimates, workbook, scripts
    report.html          one-page report
    scripts/             run.py, run.R, run.do reproducing the run
    results_full.xlsx    everything in one workbook (see package.py); figures/ maps and plots (SVG)
    model.json           the fitted model (coefficients, variance components, checks)
    run_info.json        versions of the app, wbsae, Python, numpy, pandas

The app polls status.json and run.log. Stop writes <run_dir>/STOP; the worker checks it between
phases and the app ends the process if a phase is still running.
"""
from __future__ import annotations

import html
import json
import os
import platform
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

STATUS, LOG, STOP, CONFIG = "status.json", "run.log", "STOP", "config.yml"
# (start of the phase message, label shown in the app, share of the progress bar when it starts)
STAGES = [("Reading", "Read data", 5), ("Writing the census", "Census file", 15),
          ("Fitting", "Fit and simulate", 25), ("Poverty profiles", "Poverty profiles", 80),
          ("Writing results", "Results and report", 88), ("Results package", "Results package", 94)]


class Stopped(Exception):
    pass


def write_status(run_dir: Path, **fields) -> None:
    p = Path(run_dir) / STATUS
    cur = read_status(run_dir)
    cur.update(fields, updated=datetime.now().isoformat(timespec="seconds"))
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    for attempt in range(10):
        try:
            os.replace(tmp, p)
            break
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.02)


def read_status(run_dir: Path) -> dict:
    p = Path(run_dir) / STATUS
    for attempt in range(10):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.02)


def run(run_dir) -> int:
    run_dir = Path(run_dir).resolve()
    log_path = run_dir / LOG

    def log(msg: str) -> None:
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)

    def phase(name: str) -> None:
        if (run_dir / STOP).exists():
            raise Stopped()
        write_status(run_dir, state="running", phase=name)
        log(name)

    t0 = time.time()
    write_status(run_dir, state="running", phase="Starting", started=datetime.now().isoformat(timespec="seconds"),
                 pid=os.getpid())
    try:
        import numpy as np  # noqa: F401
        import pandas as pd
        import wbsae

        from . import __version__, codegen
        from .config import RunConfig
        from .data import clear_cache, read_table
        from .methods import METHODS, call_spec, census_varlist
        from .prep import completeness, prepare

        cfg = RunConfig.load(run_dir / CONFIG)
        m = METHODS[cfg.method]
        from . import wbsae_origin
        from . import APP_NAME
        info = {"app": __version__, "app_name": APP_NAME, "wbsae": wbsae.__version__, "wbsae_from": wbsae_origin(), "python": platform.python_version(),
                "numpy": np.__version__, "pandas": pd.__version__, "engine": cfg.engine, "method": m.label}
        (run_dir / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        log(f"wbsae {wbsae.__version__} ({info['wbsae_from']}), Python {platform.python_version()}; method: {m.label}")

        from . import groups, package
        from . import results as _res
        grouped = groups.is_grouped(cfg)
        phase("Reading the survey and census")
        raw_svy, raw_cen = read_table(cfg.survey_path), read_table(cfg.census_path)
        clear_cache()

        def estimate(d: Path, c, tag: str = ""):
            """Fit and simulate one model (all data, or one group's) into folder d."""
            svy, cen = prepare(c, raw_svy, raw_cen)
            log(f"{tag}survey: {len(svy):,} rows; census: {len(cen):,} rows")
            comp = completeness(c, svy, cen)
            for k in ("survey", "census"):
                if comp[k]["kept"] < comp[k]["n"]:
                    log(f"{tag}{k}: {comp[k]['n'] - comp[k]['kept']:,} rows have a missing model variable and are "
                        "left out")
            pre = package.prepare(c, svy, cen, log)     # parts of the results package that need the census
            sfx = f" ({tag.strip(': ')})" if tag else ""
            phase("Writing the census file (sae data import)" + sfx)
            census_file = str(d / "census.wbsae")
            areas_of_model = cen[c.area].to_numpy(dtype=float)
            wbsae.data_import(cen, census_varlist(c), area=c.area, uniqid=c.uniqid, dataout=census_file,
                              verbose=False)
            del cen
            reps = f"{c.mcrep} Monte Carlo x {c.bsrep} bootstrap" if m.reps == "mcbs" else f"{c.rep} simulations"
            phase(f"Fitting the model and simulating ({reps})" + sfx)
            _, args, kw = call_spec(c, census_file, str(d / "draws.wbsae"))
            res = getattr(wbsae, m.py)(svy, *args, **kw)
            if "ydump" in kw:
                log(f"{tag}simulated welfare saved: draws.wbsae "
                    f"({(d / 'draws.wbsae').stat().st_size / 1e6:,.0f} MB)")
                if c.profile_vars:
                    phase("Poverty profiles" + sfx)
                    from .profiles import write as write_profiles
                    write_profiles(d, c, log)
            try:
                os.remove(census_file)  # large and re-creatable from the census and config.yml
            except OSError:
                pass
            if (d / "draws.wbsae").exists() and not c.save_draws:
                os.remove(d / "draws.wbsae")   # only needed for the profiles, which are written
            est = res.estimates
            if c.subset:                      # one of several models: sae numbers single-unit levels 0
                est = groups.label_units(est, areas_of_model, c.aggids)
            est.to_csv(d / "estimates.csv", index=False)
            summary = res.model.summary()
            (d / "model.txt").write_text(summary, encoding="utf-8")
            return est, summary, svy, pre

        def write_scripts(d: Path, c) -> None:
            sd = d / "scripts"
            sd.mkdir(exist_ok=True)
            for name, text in codegen.scripts(c).items():
                (sd / codegen.SCRIPT_FILES[name]).write_text(text, encoding="utf-8")

        if not grouped:
            est, summary, svy, pre = estimate(run_dir, cfg)
        else:
            ests, sums = [], []
            subs = groups.sub_configs(cfg)
            for i, (name, sc) in enumerate(subs):
                d = run_dir / "models" / groups.slug(name, i)
                d.mkdir(parents=True, exist_ok=True)
                sc.save(d / CONFIG)
                try:
                    e, s, svy_i, pre_i = estimate(d, sc, f"model {i + 1} of {len(subs)} ({name}): ")
                except Stopped:
                    raise
                except Exception as ex:  # noqa: BLE001
                    raise RuntimeError(f"model {name}: {ex}") from ex
                ests.append((name, e))
                sums.append(f"==== Model {i + 1}: {name} (units {', '.join(map(str, sc.subset['units']))}) ====\n{s}")
                write_scripts(d, sc)
                try:
                    sc_nomap = groups.sub_config(cfg, i)
                    sc_nomap.boundary_path = None                     # maps: for the recombined results
                    package.build(d, sc_nomap, svy_i, _res.load(d), pre_i, log)
                except Exception as ex:  # noqa: BLE001
                    log(f"model {name}: results package not written: {ex}")
                del svy_i, pre_i
            phase("Writing results: recombining the models")
            est = groups.recombine(cfg, ests)
            summary = "\n\n".join(sums)
            (run_dir / "model.txt").write_text(summary, encoding="utf-8")
            nc = groups.not_combined(est)
            if nc:
                log("not combined above the group level (not additive across groups): " + ", ".join(nc))
            svy, cen = prepare(cfg, raw_svy, raw_cen)
            pre = package.prepare(cfg, svy, cen, log, grouped=True)
            del cen

        phase("Writing results")
        del raw_cen
        est.to_csv(run_dir / "estimates.csv", index=False)
        try:
            with pd.ExcelWriter(run_dir / "estimates.xlsx") as xw:
                est.to_excel(xw, sheet_name="estimates", index=False)
                pd.DataFrame(sorted(info.items()), columns=["item", "value"]).to_excel(xw, sheet_name="run_info", index=False)
        except ImportError:
            log("openpyxl not installed: Excel file skipped")
        if not grouped:
            (run_dir / "model.txt").write_text(summary, encoding="utf-8")
        write_scripts(run_dir, cfg)
        map_html = ""
        if cfg.boundary_path and cfg.boundary_id:
            try:
                from . import results
                e2 = results.load(run_dir)
                cols = results.indicator_columns(e2)
                col = next((c for c in cols if c.startswith("avg_fgt0")), next(iter(cols)))
                lv = max(min(results.levels(e2)), cfg.boundary_level)
                if lv in results.levels(e2):
                    map_html = results.map_svg(e2, cfg, col, lv, label=cols[col])[0]
            except Exception as e:  # noqa: BLE001  (a map problem must not fail the run)
                log(f"map not drawn: {e}")
        _report(run_dir, cfg, m, info, summary, est, time.time() - t0, map_html)
        phase("Results package (workbook and figures)")
        try:
            package.build(run_dir, cfg, svy, _res.load(run_dir), pre, log)
        except Exception as e:  # noqa: BLE001  (the package must not fail the run)
            log(f"results package not written: {e}")
        secs = round(time.time() - t0, 1)
        write_status(run_dir, state="done", phase="Finished", seconds=secs,
                     finished=datetime.now().isoformat(timespec="seconds"))
        log(f"finished in {secs} s")
        return 0
    except Stopped:
        write_status(run_dir, state="stopped", phase="Stopped by user")
        log("stopped by user")
        return 2
    except Exception as e:  # noqa: BLE001
        log("ERROR: " + "".join(traceback.format_exception_only(type(e), e)).strip())
        with open(log_path, "a", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        write_status(run_dir, state="failed", phase="Failed", error=str(e))
        return 1


def _report(run_dir, cfg, m, info, summary, est, secs, map_html: str = "") -> None:
    esc = html.escape
    rows = est.head(200)
    table = rows.to_html(index=False, float_format=lambda v: f"{v:.4f}", border=0, classes="t")
    more = f"<p>First 200 of {len(est):,} rows; all rows are in estimates.csv / estimates.xlsx.</p>" if len(est) > 200 else ""
    meta = "".join(f"<tr><th>{esc(k)}</th><td>{esc(str(v))}</td></tr>" for k, v in info.items())
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{esc(cfg.title or 'wbsae run')}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#222}}
pre{{background:#f6f6f6;padding:1rem;overflow:auto}} table.t{{border-collapse:collapse;font-size:.85rem}}
table.t td,table.t th{{padding:.2rem .5rem;border-bottom:1px solid #ddd;text-align:right}} th{{text-align:left}}</style>
</head><body><h1>{esc(cfg.title or 'Small area estimates')}</h1>
<p>{esc(m.label)}. Run time {secs:.0f} s. Settings: config.yml in this folder.</p>
<table>{meta}</table>{('<h2>Map</h2>' + map_html) if map_html else ''}<h2>Model</h2><pre>{esc(summary)}</pre><h2>Estimates</h2>{more}{table}
<p>Simulated estimates differ between Python, R and Stata by Monte Carlo error only.</p></body></html>"""
    (Path(run_dir) / "report.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        sys.exit("usage: python -m wbsae_app.worker <run_dir>")
    sys.exit(run(sys.argv[1]))
