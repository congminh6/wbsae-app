"""Core tests: settings, readiness, scripts, background runs. Run with  uv run pytest"""
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import pytest

from wbsae_app import codegen, runner
from wbsae_app.config import RunConfig, parse_numbers
from wbsae_app.demo import make_demo
from wbsae_app.methods import METHODS, call_spec
from wbsae_app.readiness import ERROR, check, has_errors


@pytest.fixture(scope="session")
def demo(tmp_path_factory):
    d = tmp_path_factory.mktemp("demo")
    cfg = make_demo(d, n_obs=5000)
    cfg.mcrep = cfg.bsrep = cfg.rep = 5
    return cfg


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setenv("WBSAE_APP_RUNS", str(tmp_path / "runs"))
    return tmp_path / "runs"


def wait(rd, secs=120):
    for _ in range(secs * 4):
        st = runner.status(rd)
        if st.get("state") in ("done", "failed", "stopped"):
            return st
        time.sleep(0.25)
    raise TimeoutError(runner.log_tail(rd))


def test_config_roundtrip(demo, tmp_path):
    p = demo.save(tmp_path / "config.yml")
    assert RunConfig.load(p) == demo


def test_config_rejects_unknown_and_newer(demo):
    d = demo.to_dict()
    with pytest.raises(ValueError, match="unknown"):
        RunConfig.from_dict({**d, "typo": 1})
    with pytest.raises(ValueError, match="newer"):
        RunConfig.from_dict({**d, "schema": 99})


def test_parse_numbers():
    assert parse_numbers("16, 24.5;30") == [16.0, 24.5, 30.0]
    assert parse_numbers("0 2", int) == [0, 2]
    with pytest.raises(ValueError):
        parse_numbers("16, abc")


def test_demo_is_ready(demo):
    issues = check(demo)
    assert not has_errors(issues), [i.message for i in issues if i.level == ERROR]


@pytest.mark.parametrize("change, fragment", [
    (dict(welfare="nope"), "Welfare variable 'nope'"),
    (dict(hhsize=None), "Household size not selected"),
    (dict(aggids=[0, 9]), "remove every digit"),
    (dict(method="reml", transform="lnskew_w"), "not available"),
    (dict(plines=[]), "poverty line"),
    (dict(covariates=[]), "No covariates"),
    (dict(uniqid="HID"), "not unique"),
])
def test_readiness_errors(demo, change, fragment):
    cfg = RunConfig.from_dict({**demo.to_dict(), **change})
    msgs = [i.message for i in check(cfg) if i.level == ERROR]
    assert any(fragment.lower() in m.lower() for m in msgs), msgs


@pytest.mark.parametrize("problem, message", [
    ("missing", "No complete survey rows"),
    ("small_areas", "each survey area has fewer than 3"),
])
def test_readiness_blocks_empty_model_sample(demo, tmp_path, problem, message):
    svy = pd.read_csv(demo.survey_path)
    if problem == "missing":
        svy.loc[svy.index[::2], demo.covariates[0]] = np.nan
        svy.loc[svy.index[1::2], demo.covariates[1]] = np.nan
    else:
        svy[demo.area] = np.arange(100000, 100000 + len(svy))
    path = tmp_path / "survey.csv"
    svy.to_csv(path, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "survey_path": str(path)})
    assert any(message in i.message for i in check(cfg) if i.level == ERROR)


@pytest.mark.parametrize("method", ["reml", "reml2"])
def test_reml_readiness_does_not_apply_lmm_area_size_rule(demo, tmp_path, method):
    svy = pd.read_csv(demo.survey_path)
    svy[demo.area] = np.arange(100000, 100000 + len(svy))
    path = tmp_path / "survey.csv"
    svy.to_csv(path, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "survey_path": str(path), "method": method})
    assert not any("each survey area has fewer than 3" in i.message for i in check(cfg))


def test_person_rows_warning(demo):
    cfg = RunConfig.from_dict({**demo.to_dict(), "census_rows": "person"})
    assert any("population totals are wrong" in i.message for i in check(cfg))


@pytest.mark.parametrize("method", list(METHODS))
def test_call_spec_and_scripts_for_every_method(demo, method):
    m = METHODS[method]
    cfg = RunConfig.from_dict({**demo.to_dict(), "method": method, "transform": "lny"})
    mid, args, kw = call_spec(cfg)
    assert ("rep" in kw) == (m.reps == "rep")
    assert ("pwsurvey" in kw) == (m.weight_kw == "pwsurvey")
    for lang, code in codegen.scripts(cfg).items():
        assert (m.py if lang == "python" else m.r if lang == "r" else m.stata) in code
    compile(codegen.python_script(cfg), "run.py", "exec")


def test_background_run_and_python_script_match(demo, runs, tmp_path):
    rd = runner.launch(demo)
    st = wait(rd)
    assert st["state"] == "done", runner.log_tail(rd)
    for f in ("estimates.csv", "estimates.xlsx", "model.txt", "report.html", "run_info.json",
              "scripts/run.py", "scripts/run.R", "scripts/run.do", "config.yml"):
        assert (rd / f).exists(), f
    # the generated Python script reproduces the app's estimates exactly (same seed, same call)
    work = tmp_path / "script"
    work.mkdir()
    subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, check=True, capture_output=True)
    a = pd.read_csv(rd / "estimates.csv")
    b = pd.read_csv(work / "estimates.csv")
    pd.testing.assert_frame_equal(a, b)


def test_stop_and_failure(demo, runs):
    bad = RunConfig.from_dict({**demo.to_dict(), "census_path": demo.census_path + ".missing"})
    st = wait(runner.launch(bad))
    assert st["state"] == "failed" and "not found" in st["error"]
    big = RunConfig.from_dict({**demo.to_dict(), "mcrep": 2000, "bsrep": 2000})
    rd = runner.launch(big)
    time.sleep(1.5)
    runner.stop(rd)
    assert wait(rd)["state"] == "stopped"


def test_app_starts():
    from shiny import App

    from wbsae_app.app import app
    assert isinstance(app, App)


def test_lny_on_levels_is_blocked(demo):
    cfg = RunConfig.from_dict({**demo.to_dict(), "welfare": "E_Y", "transform": "lny"})
    assert any("already in logs" in i.message for i in check(cfg) if i.level == ERROR)
    cfg = RunConfig.from_dict({**demo.to_dict(), "welfare": "Y", "welfare_log": False, "transform": "none"})
    assert any("looks like log welfare" in i.message for i in check(cfg))


def test_welfare_scale_and_transformation(demo, runs, tmp_path):
    """0.9: 'in logs' is separate from the transformation; old 'lny' settings still load."""
    import subprocess
    import sys
    from wbsae_app.methods import LNY, call_spec, model_var
    old = RunConfig.from_dict({**demo.to_dict(), "welfare_log": False, "transform": "lny"})
    assert old.welfare_log and old.transform == "none"
    both = RunConfig.from_dict({**demo.to_dict(), "transform": "bcox"})          # Y in logs + Box-Cox (Lao)
    _, args, kw = call_spec(both)
    assert args[0] == "Y" and kw["lny"] and kw["bcox"]
    lg = RunConfig.from_dict({**demo.to_dict(), "welfare": "E_Y", "welfare_log": False, "transform": "log"})
    assert model_var(lg) == LNY and call_spec(lg)[2]["lny"] and not [i for i in check(lg) if i.level == ERROR]
    twice = RunConfig.from_dict({**demo.to_dict(), "transform": "log"})
    assert any("log twice" in i.message for i in check(twice) if i.level == ERROR)
    # ln(E_Y) with "log" gives the same estimates as Y "in logs"
    ests = []
    for c in (lg, demo):
        st = wait(runner.launch(c))
        assert st["state"] == "done", st
        rd = sorted(runner.runs_root().iterdir())[-1]
        ests.append(pd.read_csv(rd / "estimates.csv"))
        time.sleep(1.1)
    fg = [c for c in ests[0] if c.startswith("avg_fgt0")][0]
    assert np.allclose(ests[0][fg], ests[1][fg], atol=1e-6)
    # the Python script reproduces the "log" run
    rd = sorted(runner.runs_root().iterdir())[-2]
    work = tmp_path / "w"
    work.mkdir()
    subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, check=True, capture_output=True)
    pd.testing.assert_frame_equal(pd.read_csv(rd / "estimates.csv"), pd.read_csv(work / "estimates.csv"))


def test_demo_estimates_are_plausible(demo, runs):
    st = wait(runner.launch(demo))
    assert st["state"] == "done"
    rd = runner.runs_root() / sorted(p.name for p in runner.runs_root().iterdir())[-1]
    est = pd.read_csv(rd / "estimates.csv")
    fgt0 = [c for c in est.columns if c.startswith("avg_fgt0")][0]
    # demo poverty line = 25th percentile of the population: national headcount about 0.25
    w = est["nIndividuals"]
    assert 0.15 < float((est[fgt0] * w).sum() / w.sum()) < 0.35
    assert est["Mean"].between(5, 100).all()


def test_results_summary_and_chart(demo, runs):
    from wbsae_app import results
    rd = runner.launch(demo)
    assert wait(rd)["state"] == "done"
    est = results.load(rd)
    assert results.levels(est) == [0, 2, 4]                    # demo aggids
    cols = results.indicator_columns(est)
    fgt0 = next(c for c in cols if c.startswith("avg_fgt0"))
    assert cols[fgt0].startswith("Poverty headcount, line")
    h = results.headline(est, fgt0)
    assert 0.15 < h["value"] < 0.35 and h["areas"] == (est["level"] == 0).sum() and h["median_cv"] > 0
    # population at each level is the same census
    tot = est.groupby("level")["nIndividuals"].sum()
    assert tot.nunique() == 1
    svg = results.caterpillar_svg(est, fgt0, 2, "x")
    assert svg.startswith("<svg") and svg.count("<title>") == (est["level"] == 2).sum()


def test_area_codes_with_different_lengths_are_blocked(demo, tmp_path):
    cen = pd.read_csv(demo.census_path)
    cen.loc[0, "HID"] = 999
    p = tmp_path / "census_bad.csv"
    cen.to_csv(p, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "census_path": str(p)})
    assert any("same number of digits" in i.message for i in check(cfg) if i.level == ERROR)


def test_wbsae_origin_and_source_script():
    """The app reports where wbsae comes from; the switch script reads the pinned source."""
    import subprocess
    import sys
    from pathlib import Path
    from wbsae_app import wbsae_origin
    o = wbsae_origin()
    assert o == "bundled wheel" or o.startswith(("source code at ", "wheel ", "git ", "installed package"))
    app = Path(__file__).resolve().parents[1]
    out = subprocess.run([sys.executable, str(app / "scripts" / "set_wbsae_source.py"), "show"],
                         capture_output=True, text=True, check=True).stdout
    assert out.startswith("wbsae = {") and "../" not in out    # never a path outside the app folder


def test_bundled_albania_example(tmp_path):
    """The Albania example ships inside the package and is ready to run after unpacking."""
    from wbsae_app.config import RunConfig
    from wbsae_app.examples import open_example
    from wbsae_app.readiness import ERROR, check
    s = open_example("albania", tmp_path)
    assert s.exists() and (s.parent / "municipalities.shp").exists()
    cfg = RunConfig.load(s)
    assert not [i for i in check(cfg) if i.level == ERROR]
    assert open_example("albania", tmp_path) == s          # second call reuses the files


def test_requirements_txt_matches_pyproject():
    """launch/requirements.txt (pip launcher) lists the same packages as pyproject.toml."""
    import re
    from pathlib import Path
    app = Path(__file__).resolve().parents[1]
    block = re.search(r"^dependencies = \[(.*?)^\]", (app / "pyproject.toml").read_text(encoding="utf-8"), re.S | re.M)
    deps = re.findall(r'^\s*"([^"]+)"', block.group(1), re.M)
    req = [ln.strip() for ln in (app / "launch" / "requirements.txt").read_text().splitlines()
           if ln.strip() and not ln.startswith("#")]
    assert sorted(d for d in deps if not d.startswith("wbsae")) == sorted(req)
