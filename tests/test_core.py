"""Core tests: settings, readiness, scripts, background runs. Run with  uv run pytest"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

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


def test_status_read_and_write_retry_transient_permission_errors(tmp_path, monkeypatch):
    from wbsae_app import worker

    original_replace = worker.os.replace
    replace_calls = []

    def replace(src, dst):
        replace_calls.append(1)
        if len(replace_calls) < 3:
            raise PermissionError("temporarily locked")
        original_replace(src, dst)

    monkeypatch.setattr(worker.os, "replace", replace)
    monkeypatch.setattr(worker.time, "sleep", lambda seconds: None)
    worker.write_status(tmp_path, state="done")
    assert len(replace_calls) == 3
    original_read = Path.read_text
    read_calls = []

    def read(path, *args, **kwargs):
        read_calls.append(1)
        if len(read_calls) < 3:
            raise PermissionError("temporarily locked")
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert worker.read_status(tmp_path)["state"] == "done"
    assert len(read_calls) == 3


def test_status_read_reports_persistent_permission_errors(tmp_path, monkeypatch):
    from wbsae_app import worker

    def locked(*args, **kwargs):
        raise PermissionError("still locked")

    monkeypatch.setattr(Path, "read_text", locked)
    monkeypatch.setattr(worker.time, "sleep", lambda seconds: None)
    with pytest.raises(PermissionError, match="still locked"):
        worker.read_status(tmp_path)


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


def test_worker_import_is_available_outside_app_folder(demo, tmp_path, monkeypatch):
    import wbsae_app.runner as runner_module

    captured = {}

    class FakeProcess:
        pid = 12345

    def fake_popen(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return FakeProcess()

    monkeypatch.setattr(runner_module.subprocess, "Popen", fake_popen)
    rd = runner_module.launch(demo, tmp_path / "worker_env")

    env = captured["kwargs"]["env"]
    src = str(Path(runner_module.__file__).resolve().parents[1])
    assert env["PYTHONPATH"].split(os.pathsep)[0] == src
    assert captured["kwargs"]["cwd"] == str(rd)


def test_studio_name_in_ui_and_generated_scripts(demo):
    from wbsae_app import APP_NAME
    from wbsae_app.app import app_ui

    assert APP_NAME == "Small Area Estimation Studio"
    html = str(app_ui)
    assert APP_NAME in html
    assert "Guides" in html
    assert "Notes" in html
    assert "Guides and notes" not in html

    for code in codegen.scripts(demo).values():
        assert f"Generated by {APP_NAME}" in code


def test_recent_changes_menu_is_short_and_links_to_github():
    from pathlib import Path

    app = Path(__file__).resolve().parents[1] / "src" / "wbsae_app" / "app.py"
    layout = Path(__file__).resolve().parents[1] / "src" / "wbsae_app" / "ui_parts.py"
    src = app.read_text(encoding="utf-8")
    js = layout.read_text(encoding="utf-8")

    assert 'title="Recent changes"' in src
    assert "github.com/congminh6/wbsae-app/blob/main/CHANGELOG.md" in src
    assert "Changes" in src
    assert "card.wbActive < parts.length - 1" in js
    assert "Next: ' + parts[i + 1].dataset.title" in js
    assert "button.id.startsWith('back_')" in js


def test_selection_methods_and_stage_code(demo):
    from wbsae_app import codegen, fitmodel

    for method in (
        "sae_auto", "stepwise_backward", "stepwise_forward",
        "aic_backward", "aic_forward", "vselect_best",
        "vselect_forward", "vselect_backward",
    ):
        import pandas as pd
        from wbsae_app.prep import prepare
        svy = pd.read_csv(demo.survey_path)
        cen = pd.read_csv(demo.census_path)
        prepared = prepare(demo, svy, cen)[0]
        result = fitmodel.select(demo, prepared, method, 5.0, 5.0)
        assert result.xvarlist

    for stage in ("data", "comparison", "selection", "model", "checks", "simulation"):
        scripts = codegen.stage_scripts(demo, stage)
        assert set(scripts) == {"python", "r", "stata"}
        assert all(isinstance(code, str) and code for code in scripts.values())


def test_stata_checks_code_is_available_in_panel():
    from wbsae_app.app import stage_code_panel

    panel = str(stage_code_panel("checks", "Code: run assumption checks"))
    assert panel.startswith('<details class="wb-code-panel"')
    assert 'open=' not in panel
    assert "stage_code_checks_stata" in panel
    assert "Stata code for this operation is not available yet" not in panel
    assert "Package setup" not in panel


@pytest.mark.parametrize("stage", ["data", "comparison", "selection", "model"])
def test_python_interactive_stage_scripts(demo, stage, capsys):
    from wbsae_app import compare, fitmodel
    from wbsae_app.data import read_table
    from wbsae_app.prep import prepare

    cfg = RunConfig.from_dict({**demo.to_dict(), "selection_method": "stepwise_backward"})
    script = codegen.python_stage_script(cfg, stage, domain_level=2)
    namespace = {}
    exec(compile(script, f"{stage}.py", "exec"), namespace)
    capsys.readouterr()
    svy, cen = prepare(cfg, read_table(cfg.survey_path), read_table(cfg.census_path))
    pd.testing.assert_frame_equal(namespace["svy"], svy)
    pd.testing.assert_frame_equal(namespace["cen"], cen)
    if stage == "comparison":
        expected = compare.compare(cfg, svy, cen, namespace["candidates"], domain_level=2)
        pd.testing.assert_frame_equal(namespace["domains"], expected)
    elif stage == "selection":
        expected = fitmodel.select(cfg, svy, cfg.selection_method, cfg.selection_pr, cfg.selection_vif)
        assert namespace["result"].xvarlist == expected.xvarlist
    elif stage == "model":
        assert namespace["result"]["summary"] == fitmodel.fit(cfg, svy)["summary"]


def test_full_python_script_replays_comparison_and_selection(demo, tmp_path, monkeypatch, capsys):
    from wbsae_app import compare, fitmodel
    from wbsae_app.data import numeric_columns, read_table
    from wbsae_app.prep import derived_names, prepare

    cfg = RunConfig.from_dict({**demo.to_dict(), "selection_method": "stepwise_backward", "comparison_level": 2})
    cfg = RunConfig.load(cfg.save(tmp_path / "settings.yml"))
    assert cfg.comparison_level == 2
    raw_svy, raw_cen = read_table(cfg.survey_path), read_table(cfg.census_path)
    svy, cen = prepare(cfg, raw_svy, raw_cen)
    both = [c for c in numeric_columns(raw_svy) if c in set(numeric_columns(raw_cen))
            and c not in set(derived_names(cfg)) and c != cfg.area]
    candidates = [c for c in cfg.covariates if c in both] + [c for c in both if c not in cfg.covariates]
    candidates = [c for c in candidates if c not in
                  (cfg.uniqid, cfg.survey_weight, cfg.welfare, cfg.census_weight, cfg.survey_cluster)]
    expected = compare.compare(cfg, svy, cen, candidates, domain_level=2)
    selected = fitmodel.select(cfg, svy, cfg.selection_method, cfg.selection_pr, cfg.selection_vif).xvarlist
    script = codegen.scripts(cfg)["python"]
    monkeypatch.chdir(tmp_path)
    exec(compile(script, "run.py", "exec"), {})
    output = capsys.readouterr().out
    assert expected.to_string(index=False) in output
    assert f"Selected covariates: {selected}" in output
    assert (tmp_path / "estimates.csv").exists()


def test_full_scripts_include_stata_selection_and_checks(demo):
    cfg = RunConfig.from_dict({**demo.to_dict(), "selection_method": "sae_auto"})
    script = codegen.scripts(cfg)["stata"]
    assert "wb_auto_alpha" in script
    assert script.index("mata: wbck_start") < script.index("* 5. Estimation")
    assert "stata" in codegen.stage_scripts(cfg, "checks")


def test_grouped_full_stata_script_preserves_check_outputs(demo, tmp_path):
    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = RunConfig.from_dict({**demo.to_dict(), "group_level": 2,
                               "selection_method": "stepwise_forward", "mcrep": 2, "bsrep": 2, "rep": 2,
                               "models": [{"name": "First", "units": [101, 102]},
                                          {"name": "Second", "units": [103, 104]}]})
    (tmp_path / "workflow.do").write_text(
        codegen.scripts(cfg)["stata"] + '\ndisplay "STAGE_OK"\nexit, clear\n', encoding="utf-8")
    log_path = tmp_path / "workflow.log"
    try:
        subprocess.run([str(stata), "/e", "do", "workflow.do"], cwd=tmp_path, timeout=300, check=True)
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do workflow.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-2500:]
    for prefix in ("model_checks_m01_First", "model_checks_m02_Second"):
        assert (tmp_path / f"{prefix}_normality.csv").exists()
        assert (tmp_path / f"{prefix}_twentile.csv").exists()
        assert (tmp_path / f"{prefix}_predictions.gph").exists()
    assert (tmp_path / "estimates.csv").exists()


def test_native_r_data_and_model_sections(demo, tmp_path):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    rscript = shutil.which("Rscript")
    if not rscript:
        pytest.skip("Rscript is not installed")
    if subprocess.run([rscript, "-e", "quit(status=as.integer(!requireNamespace('wbsae', quietly=TRUE)))"],
                      capture_output=True).returncode:
        pytest.skip("R wbsae is not installed")
    census = pd.read_csv(demo.census_path)
    census["expf"] = np.where(census.index % 2, 2.0, 3.0)
    census.loc[0, "expf"] = np.nan
    census.loc[1, "elec"] = np.nan
    census_path = tmp_path / "census_weighted.csv"
    census.to_csv(census_path, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "census_path": str(census_path), "census_weight": "expf",
                               "area_means": ["elec"],
                               "covariates": demo.covariates + ["elec_m0"]})
    r_out = tmp_path / "r_model.csv"
    r_data = tmp_path / "r_data.csv"
    script = (codegen.stage_script(cfg, "model", "r") +
              f"\nwrite.csv(svy, {codegen._r(str(r_data))}, row.names=FALSE)\n" +
              f"write.csv(data.frame(variable=names(fit$b_gls), coef=unname(fit$b_gls)), "
              f"{codegen._r(str(r_out))}, row.names=FALSE)\n")
    completed = subprocess.run([rscript, "-"], input=script, text=True, capture_output=True, timeout=120)
    assert completed.returncode == 0, completed.stderr
    svy, cen = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    np.testing.assert_allclose(pd.read_csv(r_data)["elec_m0"], svy["elec_m0"])
    expected = fitmodel.fit(cfg, svy)["coef"].set_index("variable")["coef"]
    actual = pd.read_csv(r_out).set_index("variable")["coef"]
    np.testing.assert_allclose(actual.loc[expected.index], expected, rtol=1e-8, atol=1e-8)


def _comparison_fixture(tmp_path, weighted):
    rng = np.random.default_rng(42)
    n = 80
    svy = pd.DataFrame({
        "id": np.arange(n), "area": np.repeat([101, 102, 201, 202], n // 4),
        "psu": np.repeat(np.arange(8), n // 8), "weight": rng.uniform(0.5, 2, n),
        "welfare": rng.normal(3, 1, n), "continuous": rng.normal(size=n),
        "binary": rng.integers(0, 2, n), "category": rng.integers(0, 3, n),
    })
    cen = pd.DataFrame({
        "id": np.arange(120), "area": np.repeat([101, 102, 201, 202], 30),
        "cweight": rng.uniform(0.5, 3, 120), "continuous": rng.normal(0.2, 1, 120),
        "binary": rng.integers(0, 2, 120), "category": rng.integers(0, 4, 120),
    })
    svy.loc[0, "continuous"] = np.nan
    svy.loc[1, "weight"] = np.nan
    cen.loc[0, "binary"] = np.nan
    cen.loc[1, "cweight"] = np.nan
    svy["empty"], cen["empty"] = np.nan, np.nan
    sp, cp = tmp_path / "survey.csv", tmp_path / "census.csv"
    svy.to_csv(sp, index=False); cen.to_csv(cp, index=False)
    cfg = RunConfig(survey_path=str(sp), census_path=str(cp), census_rows="person",
                    welfare="welfare", area="area", uniqid="id", survey_weight="weight" if weighted else None,
                    census_weight="cweight" if weighted else None, survey_cluster="psu", covariates=["binary"])
    return cfg


@pytest.mark.parametrize("weighted", [True, False])
def test_native_r_comparison_matches_studio(tmp_path, weighted):
    from wbsae_app import compare
    from wbsae_app.prep import prepare

    rscript = shutil.which("Rscript")
    if not rscript:
        pytest.skip("Rscript is not installed")
    cfg = _comparison_fixture(tmp_path, weighted)
    national_path, domain_path = tmp_path / "national.csv", tmp_path / "domains.csv"
    script = (codegen.stage_script(cfg, "comparison", "r", domain_level=2)
              + f"\nwrite.csv(national, {codegen._r(str(national_path))}, row.names=FALSE)\n"
              + f"write.csv(domains, {codegen._r(str(domain_path))}, row.names=FALSE)\n")
    completed = subprocess.run([rscript, "-"], input=script, text=True, capture_output=True, timeout=120)
    assert completed.returncode == 0, completed.stderr
    svy, cen = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    for level, path in [(None, national_path), (2, domain_path)]:
        expected = compare.compare(cfg, svy, cen, ["binary", "continuous", "category", "empty"], domain_level=level)
        actual = pd.read_csv(path, keep_default_na=False, na_values=["NA"])
        assert actual["variable"].tolist() == expected["variable"].tolist()
        assert actual["domain"].astype(str).tolist() == expected["domain"].astype(str).tolist()
        assert actual["kind"].tolist() == expected["kind"].tolist()
        assert actual["flags"].tolist() == ["; ".join(flags) for flags in expected["flags"]]
        for col in ("n_eff", "mean_survey", "mean_census", "std_diff", "pct_diff", "z",
                    "missing_survey", "missing_census", "ks", "share_diff", "outside",
                    "n_cat", "z_share", "p1_survey", "p50_survey", "p99_survey",
                    "p1_census", "p50_census", "p99_census"):
            if col in expected:
                np.testing.assert_allclose(pd.to_numeric(actual[col]), expected[col], rtol=1e-9, atol=1e-9,
                                           equal_nan=True, err_msg=col)


@pytest.mark.parametrize("method,metric", [
    ("stepwise_backward", "aic"), ("stepwise_forward", "aic"),
    ("aic_backward", "aic"), ("aic_forward", "aic"),
    ("vselect_backward", "aic"), ("vselect_forward", "aic"),
    ("vselect_best", "aic"), ("vselect_best", "aicc"),
    ("vselect_best", "bic"), ("vselect_best", "adj_r2"),
    ("sae_auto", "aic"),
])
def test_native_r_selection_matches_studio(demo, tmp_path, method, metric):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    rscript = shutil.which("Rscript")
    if not rscript:
        pytest.skip("Rscript is not installed")
    if subprocess.run([rscript, "-e", "quit(status=as.integer(!requireNamespace('wbsae', quietly=TRUE)))"],
                      capture_output=True).returncode:
        pytest.skip("R wbsae is not installed")
    cfg = RunConfig.from_dict({**demo.to_dict(), "covariates": demo.covariates[:5],
                               "selection_method": method, "selection_metric": metric})
    out = tmp_path / "selection.txt"
    scores_out = tmp_path / "scores.csv"
    script = (codegen.stage_script(cfg, "selection", "r")
              + '\nlines <- c(sprintf("x:%s", result$xvarlist), sprintf("z:%s", result$zvarlist), '
                'sprintf("y:%s", result$yhatlist), sprintf("y2:%s", result$yhat2list))\n'
              + f'writeLines(lines, {codegen._r(str(out))})\n'
              + (f'write.csv(do.call(rbind, lapply(result$scores, function(x) x$scores)), '
                 f'{codegen._r(str(scores_out))}, row.names=FALSE)\n' if method == "vselect_best" else ""))
    completed = subprocess.run([rscript, "-"], input=script, text=True, capture_output=True, timeout=120)
    assert completed.returncode == 0, completed.stderr
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.select(cfg, svy, method, cfg.selection_pr, cfg.selection_vif)
    expected_lines = ([f"x:{v}" for v in expected.xvarlist] + [f"z:{v}" for v in expected.zvarlist]
                      + [f"y:{v}" for v in expected.yhatlist] + [f"y2:{v}" for v in expected.yhat2list])
    assert out.read_text().splitlines() == expected_lines
    if method == "vselect_best":
        actual_scores = pd.read_csv(scores_out)
        expected_scores = pd.DataFrame(expected.scores)
        for col in ("aic", "aicc", "bic", "adj_r2"):
            np.testing.assert_allclose(actual_scores[col], expected_scores[col], rtol=1e-10, atol=1e-10)


def test_applied_selection_candidates_survive_settings_and_groups(demo, tmp_path):
    from wbsae_app.groups import sub_config

    original = RunConfig.from_dict({**demo.to_dict(), "selection_method": "stepwise_backward"})
    selected = original.covariates[:2]
    snapshot = original.to_dict()
    snapshot["selection_history"] = None
    history = {"config": snapshot, "selected": selected}
    applied = RunConfig.from_dict({**original.to_dict(), "covariates": selected, "selection_history": history})
    restored = RunConfig.load(applied.save(tmp_path / "selection.yml"))
    generated, historical = codegen.selection_code_config(restored)
    assert historical and generated.covariates == original.covariates
    restored.selection_pr = 10
    assert codegen.selection_code_config(restored) == (restored, False)
    assert repr(original.covariates) not in codegen.python_stage_script(restored, "selection")
    restored.selection_pr = original.selection_pr
    restored.covariates = selected[:1]
    assert codegen.selection_code_config(restored) == (restored, False)

    group_original = RunConfig.from_dict({**original.to_dict(), "subset": {"level": 1, "units": [1]}})
    group_snapshot = group_original.to_dict()
    group_snapshot["selection_history"] = None
    group_history = {"config": group_snapshot, "selected": selected}
    grouped = RunConfig.from_dict({**applied.to_dict(), "group_level": 1,
                                   "models": [{"name": "one", "units": [1],
                                               "covariates": selected, "selection_history": group_history}]})
    group = sub_config(grouped, 0)
    generated, historical = codegen.selection_code_config(group)
    assert historical and generated.covariates == original.covariates
    full = codegen.scripts(grouped)["python"]
    assert "Uses the candidates from the applied selection" in full
    assert repr(original.covariates) in full


@pytest.mark.parametrize("weighted,transform", [(False, "none"), (True, "bcox")])
def test_native_r_selection_with_weight_and_transformation(demo, tmp_path, weighted, transform):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    rscript = shutil.which("Rscript")
    if not rscript:
        pytest.skip("Rscript is not installed")
    if subprocess.run([rscript, "-e", "quit(status=as.integer(!requireNamespace('wbsae', quietly=TRUE)))"],
                      capture_output=True).returncode:
        pytest.skip("R wbsae is not installed")
    cfg = RunConfig.from_dict({**demo.to_dict(), "covariates": demo.covariates[:5],
                               "survey_weight": demo.survey_weight if weighted else None,
                               "transform": transform, "selection_method": "stepwise_forward"})
    out = tmp_path / "selected.txt"
    script = codegen.stage_script(cfg, "selection", "r") + f'\nwriteLines(result$xvarlist, {codegen._r(str(out))})\n'
    completed = subprocess.run([rscript, "-"], input=script, text=True, capture_output=True, timeout=120)
    assert completed.returncode == 0, completed.stderr
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.select(cfg, svy, cfg.selection_method, cfg.selection_pr, cfg.selection_vif)
    assert out.read_text().splitlines() == expected.xvarlist


@pytest.mark.parametrize("method,metric", [
    ("sae_auto", "aic"),
    ("stepwise_backward", "aic"), ("stepwise_forward", "aic"),
    ("aic_backward", "aic"), ("aic_forward", "aic"),
    ("vselect_backward", "aic"), ("vselect_forward", "aic"),
    ("vselect_best", "aic"), ("vselect_best", "aicc"),
    ("vselect_best", "bic"), ("vselect_best", "adj_r2"),
])
def test_native_stata_selection_matches_studio(demo, tmp_path, method, metric):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = RunConfig.from_dict({**demo.to_dict(), "covariates": demo.covariates[:5],
                               "selection_method": method, "selection_metric": metric})
    script = (codegen.stage_script(cfg, "selection", "stata") +
              '\ndisplay "WB_RESULT:`r(xvarlist)\'|`r(zvarlist)\'|`r(yhatlist)\'|`r(yhat2list)\'"\n'
              'display "STAGE_OK"\nexit, clear\n')
    (tmp_path / "select.do").write_text(script, encoding="utf-8")
    log_path = tmp_path / "select.log"
    try:
        subprocess.run([str(stata), "/e", "do", "select.do"], cwd=tmp_path, timeout=120, check=True)
        assert log_path.exists(), "Stata did not produce a log"
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do select.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-1500:]
    line = next(line for line in body.splitlines() if line.startswith("WB_RESULT:"))
    actual = [part.split() for part in line.removeprefix("WB_RESULT:").split("|")]
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.select(cfg, svy, method, cfg.selection_pr, cfg.selection_vif)
    assert actual == [expected.xvarlist, expected.zvarlist, expected.yhatlist, expected.yhat2list]


@pytest.mark.parametrize("transform,method,weighted", [
    ("bcox", "h3", True), ("none", "elleb", False),
])
def test_native_stata_auto_with_model_options(demo, tmp_path, transform, method, weighted):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = RunConfig.from_dict({**demo.to_dict(), "transform": transform, "method": method,
                               "survey_weight": demo.survey_weight if weighted else None,
                               "selection_method": "sae_auto"})
    script = (codegen.stage_script(cfg, "selection", "stata") +
              '\nset linesize 255\ndisplay "WB_RESULT:`r(xvarlist)\'|`r(zvarlist)\'|`r(yhatlist)\'|`r(yhat2list)\'"\n'
              'display "STAGE_OK"\nexit, clear\n')
    (tmp_path / "auto.do").write_text(script, encoding="utf-8")
    log_path = tmp_path / "auto.log"
    try:
        subprocess.run([str(stata), "/e", "do", "auto.do"], cwd=tmp_path, timeout=180, check=True)
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do auto.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-2000:]
    line = next(line for line in body.splitlines() if line.startswith("WB_RESULT:"))
    actual = [part.split() for part in line.removeprefix("WB_RESULT:").split("|")]
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.select(cfg, svy, "sae_auto", cfg.selection_pr, cfg.selection_vif)
    assert actual == [expected.xvarlist, expected.zvarlist, expected.yhatlist, expected.yhat2list]


def test_stata_weighted_transformation_requires_weight(demo):
    cfg = RunConfig.from_dict({**demo.to_dict(), "selection_method": "stepwise_backward",
                               "transform": "lnskew_w", "survey_weight": None})
    assert "requires a survey weight" in codegen.stage_script(cfg, "selection", "stata")


@pytest.mark.parametrize("transform", ["bcox", "lnskew", "lnskew_w"])
def test_native_stata_transformed_model_and_selection(demo, tmp_path, transform):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = RunConfig.from_dict({**demo.to_dict(), "transform": transform, "selection_method": "stepwise_backward"})
    script = (codegen.stage_script(cfg, "selection", "stata") +
              '\ndisplay "WB_RESULT:`r(xvarlist)\'"\n'
              'preserve\nkeep hhid `wb_model_y\'\nrename `wb_model_y\' transformed\n'
              'export delimited using "transformed.csv", replace\nrestore\n'
              + codegen.stage_script(cfg, "model", "stata") +
              '\nmatrix fitted=e(b_gls)\nclear\nsvmat double fitted, names(coef)\n'
              'export delimited using "coefficients.csv", replace\n'
              'display "STAGE_OK"\nexit, clear\n')
    (tmp_path / "transformed.do").write_text(script, encoding="utf-8")
    log_path = tmp_path / "transformed.log"
    try:
        subprocess.run([str(stata), "/e", "do", "transformed.do"], cwd=tmp_path, timeout=180, check=True)
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do transformed.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-2000:]
    selected = next(line for line in body.splitlines() if line.startswith("WB_RESULT:")).split(":")[1].split()
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.select(cfg, svy, cfg.selection_method, cfg.selection_pr, cfg.selection_vif)
    assert selected == expected.xvarlist
    expected_y = pd.DataFrame({"hhid": svy["hhid"], "expected": fitmodel.model_y(cfg, svy)})
    actual_y = expected_y.merge(pd.read_csv(tmp_path / "transformed.csv"), on="hhid")
    np.testing.assert_allclose(actual_y["transformed"], actual_y["expected"], rtol=1e-7, atol=1e-7)
    expected_b = fitmodel.fit(cfg, svy)["coef"]["coef"].to_numpy()
    actual_b = pd.read_csv(tmp_path / "coefficients.csv").iloc[0].to_numpy()
    np.testing.assert_allclose(actual_b, expected_b, rtol=1e-6, atol=1e-6)


def test_native_r_checks_match_studio(demo, tmp_path):
    from wbsae_app import checks, fitmodel
    from wbsae_app.prep import prepare

    rscript = shutil.which("Rscript")
    if not rscript:
        pytest.skip("Rscript is not installed")
    if subprocess.run([rscript, "-e", "quit(status=as.integer(!requireNamespace('wbsae', quietly=TRUE)))"],
                      capture_output=True).returncode:
        pytest.skip("R wbsae is not installed")
    script = (codegen.stage_script(demo, "checks", "r")
              + '\nwrite.csv(normality, "normality.csv")\n'
                'write.csv(xb$table, "xb.csv", row.names=FALSE)\n'
                'write.csv(twentile, "twentile.csv", row.names=FALSE)\n')
    completed = subprocess.run([rscript, "-"], input=script, text=True, capture_output=True,
                               timeout=180, cwd=tmp_path)
    assert completed.returncode == 0, completed.stderr
    svy, cen = prepare(demo, pd.read_csv(demo.survey_path), pd.read_csv(demo.census_path))
    fit = fitmodel.fit(demo, svy)
    norm = checks.run_all(demo, svy, cen, fit=fit, reps=2)["normality"]
    actual_norm = pd.read_csv(tmp_path / "normality.csv")
    for col in ("n", "skew", "kurt", "jarque_bera", "jb_p"):
        np.testing.assert_allclose(actual_norm[col], norm[col], rtol=1e-8, atol=1e-8)
    expected_xb = checks.xb_check(demo, fit, cen)["table"]
    actual_xb = pd.read_csv(tmp_path / "xb.csv")
    for col in ("survey_mean", "survey_sd", "census_mean", "census_sd", "gap", "gap_in_sd"):
        np.testing.assert_allclose(actual_xb[col], expected_xb[col], rtol=1e-8, atol=1e-8, equal_nan=True)
    actual_tw = pd.read_csv(tmp_path / "twentile.csv")
    expected_tw = checks.twentile(demo, fit, reps=2, out_of_sample=False)
    np.testing.assert_allclose(actual_tw["line_model_scale"], expected_tw["line_model_scale"], rtol=1e-8)
    np.testing.assert_allclose(actual_tw["survey_pct"], expected_tw["survey_%"], rtol=1e-8)
    assert actual_tw["in_sample_pct"].between(0, 100).all()
    assert actual_tw["out_of_sample_pct"].between(0, 100).all()
    assert (tmp_path / "model_checks.pdf").exists()


def test_twentile_weighted_quantiles_are_independent_of_tie_order():
    from wbsae_app.checks import wquantiles

    x = np.array([1., 2., 2., 3.])
    w = np.array([1., 1., 5., 1.])
    order = [0, 2, 1, 3]
    np.testing.assert_array_equal(wquantiles(x, w, [0.2, 0.8]), wquantiles(x[order], w[order], [0.2, 0.8]))


@pytest.mark.parametrize("transform,method,zvar", [
    ("none", "h3", []), ("bcox", "h3", []), ("none", "elleb", ["hhsize"]),
])
def test_native_stata_checks_match_studio(demo, tmp_path, transform, method, zvar):
    from wbsae_app import checks, fitmodel
    from wbsae_app.prep import prepare

    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = RunConfig.from_dict({**demo.to_dict(), "transform": transform, "method": method, "zvar": zvar})
    script = (codegen.stage_script(cfg, "checks", "stata") +
              '\nframe wb_normality: export delimited using "normality.csv", replace\n'
              'frame wb_predictions: export delimited using "xb.csv", replace\n'
              'frame wb_twentile: export delimited using "twentile.csv", replace\n'
              'display "STAGE_OK"\nexit, clear\n')
    (tmp_path / "checks.do").write_text(script, encoding="utf-8")
    log_path = tmp_path / "checks.log"
    try:
        subprocess.run([str(stata), "/e", "do", "checks.do"], cwd=tmp_path, timeout=180, check=True)
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do checks.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-2000:]
    assert "Out-of-sample folds used: 10; failed: 0" in body
    svy, cen = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    fit = fitmodel.fit(cfg, svy)
    diag = fit["diag"]
    expected_norm = pd.DataFrame([checks.normality(diag[k]) for k in ("y", "eps", "eta")])
    actual_norm = pd.read_csv(tmp_path / "normality.csv")
    for col in ("n", "skew", "kurt", "jarque_bera", "jb_p", "shapiro_w", "shapiro_p"):
        np.testing.assert_allclose(actual_norm[col], expected_norm[col], rtol=2e-5, atol=2e-5)
    expected_xb = checks.xb_check(cfg, fit, cen)["table"]
    actual_xb = pd.read_csv(tmp_path / "xb.csv")
    for col in ("survey_mean", "survey_sd", "census_mean", "census_sd", "gap", "gap_in_sd"):
        np.testing.assert_allclose(actual_xb[col], expected_xb[col], rtol=2e-5, atol=2e-5, equal_nan=True)
    actual_tw = pd.read_csv(tmp_path / "twentile.csv")
    expected_tw = checks.twentile(cfg, fit, reps=2, out_of_sample=False)
    np.testing.assert_allclose(actual_tw["line_model_scale"], expected_tw["line_model_scale"], rtol=2e-5, atol=2e-5)
    np.testing.assert_allclose(actual_tw["survey_pct"], expected_tw["survey_%"], rtol=2e-5, atol=2e-5)
    assert actual_tw["in_sample_pct"].between(0, 100).all()
    assert actual_tw["out_of_sample_pct"].between(0, 100).all()
    assert (tmp_path / "model_checks_predictions.gph").exists()


def test_native_stata_checks_reject_invalid_census_weights(demo, tmp_path):
    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cen = pd.read_csv(demo.census_path)
    cen.loc[0, demo.hhsize] = 0
    path = tmp_path / "invalid_census.csv"
    cen.to_csv(path, index=False)
    cfg = RunConfig.from_dict({**demo.to_dict(), "census_path": str(path)})
    (tmp_path / "invalid.do").write_text(codegen.stage_script(cfg, "checks", "stata") +
                                         '\ndisplay "STAGE_OK"\nexit, clear\n', encoding="utf-8")
    log_path = tmp_path / "invalid.log"
    try:
        subprocess.run([str(stata), "/e", "do", "invalid.do"], cwd=tmp_path, timeout=120, check=True)
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do invalid.do")[2]
    assert "Prediction checks require census rows with finite, positive weights." in body
    assert "\nSTAGE_OK\n" not in body


@pytest.mark.parametrize("dataset", ["demo", "weighted", "unweighted"])
def test_native_stata_comparison_matches_studio(demo, tmp_path, dataset):
    from wbsae_app import compare
    from wbsae_app.data import numeric_columns
    from wbsae_app.prep import derived_names, prepare

    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = demo if dataset == "demo" else _comparison_fixture(tmp_path, dataset == "weighted")
    script = (codegen.stage_script(cfg, "comparison", "stata", domain_level=2)
              + '\nframe wb_comparison: export delimited using "comparison.csv", replace\n'
                'display "STAGE_OK"\nexit, clear\n')
    (tmp_path / "compare.do").write_text(script, encoding="utf-8")
    log_path = tmp_path / "compare.log"
    try:
        subprocess.run([str(stata), "/e", "do", "compare.do"], cwd=tmp_path, timeout=180, check=True)
        assert log_path.exists(), "Stata did not produce a log"
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do compare.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-2000:]
    raw_s, raw_c = pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path)
    both = [c for c in numeric_columns(raw_s) if c in numeric_columns(raw_c)
            and c not in derived_names(cfg) and c != cfg.area]
    candidates = [c for c in cfg.covariates if c in both] + [c for c in both if c not in cfg.covariates]
    candidates = [c for c in candidates if c not in (cfg.uniqid, cfg.survey_weight, cfg.welfare,
                                                        cfg.census_weight, cfg.survey_cluster)]
    svy, cen = prepare(cfg, raw_s, raw_c)
    actual = pd.read_csv(tmp_path / "comparison.csv", keep_default_na=False, na_values=["."])
    for level in (None, 2):
        expected = compare.compare(cfg, svy, cen, candidates, domain_level=level)
        rows = actual[actual["domain"].eq("All") if level is None else actual["domain"].ne("All")].reset_index(drop=True)
        assert rows["variable"].tolist() == expected["variable"].tolist()
        assert rows["domain"].astype(str).tolist() == expected["domain"].astype(str).tolist()
        assert rows["kind"].tolist() == expected["kind"].tolist()
        assert rows["flags"].tolist() == ["; ".join(flags) for flags in expected["flags"]]
        for col in ("n_eff", "mean_survey", "mean_census", "std_diff", "pct_diff", "z",
                    "missing_survey", "missing_census", "ks", "share_diff", "outside",
                    "n_cat", "z_share", "p1_survey", "p50_survey", "p99_survey",
                    "p1_census", "p50_census", "p99_census"):
            if col in expected:
                wanted = expected[col].replace([np.inf, -np.inf], np.nan)
                np.testing.assert_allclose(pd.to_numeric(rows[col], errors="coerce"), wanted,
                                           rtol=1e-8, atol=1e-8, equal_nan=True, err_msg=col)


def test_comparison_weighted_quantiles_do_not_depend_on_tie_order():
    from wbsae_app.compare import wquantile

    x = np.array([1.0, 2.0, 2.0, 3.0])
    w = np.array([1.0, 1.0, 5.0, 1.0])
    order = [0, 2, 1, 3]
    np.testing.assert_array_equal(wquantile(x, w, [0.2, 0.8]), wquantile(x[order], w[order], [0.2, 0.8]))


def test_stata_data_section_shares_run_preparation(demo):
    cfg = RunConfig.from_dict({**demo.to_dict(), "area_means": ["elec"]})
    section = codegen.stage_script(cfg, "data", "stata")
    run = codegen.stata_script(cfg)
    assert "bysort _u: egen double elec_m0 = mean(elec)" in section
    assert "bysort _u: egen double elec_m0 = mean(elec)" in run
    assert "sae sim" not in section and "sae sim" in run
    cfg.census_path = "census.parquet"
    assert "exit 459" in codegen.stage_script(cfg, "data", "stata")


def test_native_stata_model_section(demo, tmp_path):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    stata = Path(os.environ.get("STATA_EXE", r"C:\Program Files\StataNow19\StataMP-64.exe"))
    if os.name != "nt" or not stata.is_file():
        pytest.skip("Set STATA_EXE to an installed Stata executable on Windows")
    cfg = RunConfig.from_dict({**demo.to_dict(), "area_means": ["elec"],
                               "covariates": demo.covariates + ["elec_m0"]})
    script = (codegen.stage_script(cfg, "model", "stata") +
              '\nmatrix fitted=e(b_gls)\nclear\nsvmat double fitted, names(coef)\n'
              'export delimited using "coefficients.csv", replace\n'
              'display "STAGE_OK"\nexit, clear\n')
    (tmp_path / "model.do").write_text(script, encoding="utf-8")
    log_path = tmp_path / "model.log"
    try:
        subprocess.run([str(stata), "/e", "do", "model.do"], cwd=tmp_path, timeout=120, check=True)
        assert log_path.exists(), "Stata did not produce a log"
        log = log_path.read_text(encoding="utf-8", errors="replace")
    finally:
        log_path.unlink(missing_ok=True)
    body = log.partition(". do model.do")[2]
    assert "\nSTAGE_OK\n" in body, body[-1500:]
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.fit(cfg, svy)["coef"]["coef"].to_numpy()
    actual = pd.read_csv(tmp_path / "coefficients.csv").iloc[0].to_numpy()
    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-8)


def test_lao_report_outline_and_walkthrough(tmp_path):
    from wbsae_app.report import build

    app = Path(__file__).resolve().parents[1]
    comparison = app / "docs" / "REPORT_COMPARISON.md"
    walkthrough = app / "scripts" / "make_walkthrough.py"
    assert comparison.exists()
    text = comparison.read_text(encoding="utf-8")
    assert "Appendix 1" in text
    assert "Agreed outline" in text
    assert walkthrough.exists()
    script = walkthrough.read_text(encoding="utf-8")
    assert "--video" in script
    assert "walkthrough.md" in script
    assert "every model sub-tab" not in script or "Model check" in script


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
    assert out.startswith(("wbsae = {", "wbsae from PyPI")) and "../" not in out    # never a path outside the app folder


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


def test_smoke_environment_script():
    import subprocess
    import sys
    app = Path(__file__).resolve().parents[1]
    out = subprocess.run(
        [sys.executable, str(app / "scripts" / "smoke_test_environment.py"), "--json", "--python-only"],
        cwd=app,
        env={**os.environ, "PYTHONPATH": str(app / "src")},
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert '"python_ok": true' in out.stdout.lower()
    assert '"r"' in out.stdout.lower()
    assert '"stata"' in out.stdout.lower()


def test_environment_python_reports_missing_import(monkeypatch):
    from wbsae_app import environment

    original = environment.importlib.import_module

    def missing(name):
        if name == "wbsae":
            raise ImportError("test missing package")
        return original(name)

    monkeypatch.setattr(environment.importlib, "import_module", missing)
    result = environment.python_check()
    assert not result["python_ok"]
    assert "test missing package" in result["imports"]["wbsae"]


@pytest.mark.parametrize("answer,returncode,expected", [
    ("TRUE", 0, "installed"), ("FALSE", 0, "not installed"),
    ("", 1, "check failed"), ("unexpected", 0, "check failed"),
])
def test_environment_r_probe(monkeypatch, answer, returncode, expected):
    from types import SimpleNamespace
    from wbsae_app import environment

    monkeypatch.setattr(environment.shutil, "which", lambda name: "Rscript")
    monkeypatch.setattr(environment, "command_version", lambda *args: "R test")
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs:
                        SimpleNamespace(stdout=answer, stderr="probe error", returncode=returncode))
    result = environment.r_check()
    assert result["wbsae"] == expected
    if expected == "check failed":
        assert result["error"]


def test_environment_optional_program_detection(monkeypatch, tmp_path):
    from wbsae_app import environment

    monkeypatch.setattr(environment.shutil, "which", lambda name: None)
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    assert not environment.r_check()["found"]
    assert not environment.stata_check()["found"]
    install = tmp_path / "StataNow19"
    install.mkdir()
    executable = install / "StataMP-64.exe"
    executable.touch()
    result = environment.stata_check()
    assert result["found"] and result["executable"] == str(executable)
    assert "check" in result["sae"]


def test_environment_summary_and_report_availability(tmp_path):
    from wbsae_app.app import environment_summary, report_panel

    report = {"python": {"version": "3.12", "python_ok": False,
                         "imports": {"wbsae": "MISSING: ImportError"}},
              "r": {"found": True, "wbsae": "check failed", "error": "probe failed"},
              "stata": {"found": True}}
    summary = str(environment_summary(report))
    assert "not ready" in summary and "MISSING" in summary and "probe failed" in summary
    assert "sae package has not been checked" in summary
    assert "Complete a run" in str(report_panel(None))
    assert "incomplete or unavailable" in str(report_panel(tmp_path))
    (tmp_path / "report.html").touch()
    partial = str(report_panel(tmp_path))
    assert 'id="dl_report"' in partial and 'id="dl_report_docx"' not in partial
    assert "incomplete or unavailable" in partial
    (tmp_path / "report.docx").touch()
    complete = str(report_panel(tmp_path))
    assert 'id="dl_report"' in complete and 'id="dl_report_docx"' in complete
    assert "incomplete or unavailable" not in complete


def test_install_docs_do_not_require_software_center():
    app = Path(__file__).resolve().parents[1]
    for p in (
        app / "docs" / "INSTALL.md",
        app / "README.md",
        app / "launch" / "Start_App.bat",
        app / "launch" / "Start_App_Python.bat",
    ):
        text = p.read_text(encoding="utf-8", errors="replace")
        assert "approved source" in text or "approved Python" in text or "existing Python" in text, p


def test_requirements_txt_matches_pyproject():
    """launch/requirements.txt (pip launcher) lists the same packages as pyproject.toml."""
    import re
    from pathlib import Path
    app = Path(__file__).resolve().parents[1]
    block = re.search(r"^dependencies = \[(.*?)^\]", (app / "pyproject.toml").read_text(encoding="utf-8"), re.S | re.M)
    deps = re.findall(r'^\s*"([^"]+)"', block.group(1), re.M)
    req = [ln.strip() for ln in (app / "launch" / "requirements.txt").read_text().splitlines()
           if ln.strip() and not ln.startswith("#")]
    assert sorted(deps) == sorted(req)


def test_windows_launcher_jump_targets_exist():
    """Every goto/call :label in the .bat launchers has its label (a missing one stops cmd with an error)."""
    import re
    from pathlib import Path
    for bat in (Path(__file__).resolve().parents[1] / "launch").glob("*.bat"):
        text = bat.read_text(encoding="utf-8")
        labels = {m.lower() for m in re.findall(r"^:(\w+)", text, re.M)}
        targets = {m.lower() for m in re.findall(r"\b(?:goto|call)\s+:(\w+)", text, re.I)} - {"eof"}
        assert targets <= labels, f"{bat.name}: missing labels {sorted(targets - labels)}"
