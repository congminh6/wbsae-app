"""0.8: results package (workbook, model.json, figures, zip) and comparison of runs."""
import time
import zipfile

import numpy as np
import pandas as pd
import pytest

from wbsae_app import package, runner, runs
from wbsae_app.config import RunConfig
from wbsae_app.demo import make_demo


@pytest.fixture(scope="module")
def two_runs(tmp_path_factory):
    import os
    root = tmp_path_factory.mktemp("runs")
    os.environ["WBSAE_APP_RUNS"] = str(root)
    cfg = make_demo(tmp_path_factory.mktemp("d"))
    cfg.mcrep, cfg.bsrep = 10, 3
    out = []
    for cov in (cfg.covariates, [c for c in cfg.covariates if c != "rooms"]):
        c = RunConfig.from_dict({**cfg.to_dict(), "covariates": cov, "aggids": [0, 2]})
        rd = runner.launch(c)
        for _ in range(600):
            if runner.status(rd).get("state") in ("done", "failed", "stopped"):
                break
            time.sleep(0.25)
        assert runner.status(rd)["state"] == "done", runner.status(rd)
        out.append(rd)
        time.sleep(1.1)                      # distinct run folder names
    return root, out


def test_package_written_by_every_run(two_runs):
    _, (rd, _) = two_runs
    wb = pd.ExcelFile(rd / package.WORKBOOK)
    for s in ("Read me", "Area codes", "Area codes by unit", "Covariates (all)", "Covariates (model)", "Model",
              "Variance", "Assumptions", "Estimates L0", "Estimates L2"):
        assert s in wb.sheet_names, s
    areas = pd.read_excel(wb, "Area codes summary")
    assert areas.loc[areas["level"] == 0, "units_in_census"].iloc[0] == 400
    assert areas.loc[areas["level"] == 0, "units_in_survey"].iloc[0] == 280
    ac = pd.read_excel(wb, "Area codes").set_index("drop")
    assert ac.loc[0, "census_units"] == 400 and ac.loc[0, "in_both"] == 280 and ac.loc[0, "survey_only (code mismatch)"] == 0
    cov = pd.read_excel(wb, "Covariates (all)")
    assert cov.loc[cov["variable"] == "water", "flags"].iloc[0] == "shares"
    m = __import__("json").loads((rd / package.MODEL_JSON).read_text())
    assert 0.3 < m["r2"] < 0.6 and len(m["coef"]) == 6
    est0 = pd.read_excel(wb, "Estimates L0")
    c = next(x for x in est0 if x.startswith("avg_fgt0") and not x.endswith(("_se", "_lo95", "_hi95", "_cv_%")))
    assert (est0[f"{c}_lo95"] <= est0[c]).all() and (est0[f"{c}_lo95"] >= 0).all()
    wb.close()
    figs = [p.name for p in (rd / package.FIGURES).iterdir()]
    assert any(f.startswith("map_") for f in figs) and any(f.startswith("diagnostics_") for f in figs)
    assert all((rd / package.FIGURES / f).read_text(encoding="utf-8").startswith("<svg xmlns=") for f in figs if f.endswith(".svg"))


def test_model_sheet_matches_step3_fit(two_runs):
    from wbsae_app import fitmodel
    from wbsae_app.prep import prepare

    _, (rd, _) = two_runs
    cfg = RunConfig.load(rd / "config.yml")
    svy, _ = prepare(cfg, pd.read_csv(cfg.survey_path), pd.read_csv(cfg.census_path))
    expected = fitmodel.fit(cfg, svy)["coef"]
    actual = pd.read_excel(rd / package.WORKBOOK, sheet_name="Model")
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False, rtol=1e-12, atol=1e-14)


def test_final_model_sections_for_grouped_and_missing_alpha():
    from wbsae_app.app import model_section

    summary = (
        "==== Model 1: north ====\nOLS model:\nvar 1\n\nAlpha model:\na 2\n\n"
        "GLS model:\nvar 3\n\nModel settings\nother\n"
        "==== Model 2: south ====\nOLS model:\nvar 4\n\nGLS model:\nvar 5\n\nModel settings\n"
    )
    gls = model_section(summary, "gls")
    assert "north" in gls and "var 3" in gls and "south" in gls and "var 5" in gls
    assert "var 1" not in gls and "other" not in gls
    alpha = model_section(summary, "alpha")
    assert "a 2" in alpha and "south" in alpha and "No separate ALPHA model" in alpha
    assert model_section("Mixed-effects REML regression\n", "alpha") == ""


def test_zip_and_ensure(two_runs, tmp_path):
    _, (rd, _) = two_runs
    z = package.zip_run(rd, tmp_path / "r.zip")
    names = zipfile.ZipFile(z).namelist()
    assert any(n.endswith("results_full.xlsx") for n in names) and not any(n.endswith(".wbsae") for n in names)
    (rd / package.WORKBOOK).unlink()                       # an older run without the package
    assert package.ensure(rd).exists()


def test_compare_runs(two_runs):
    root, (a, b) = two_runs
    lst = runs.list_runs(root)
    assert len(lst) == 2 and lst[0]["dir"] == str(b)       # newest first
    rs = [runs.load(a), runs.load(b)]
    assert runs.same_data(rs)
    sd = runs.settings_diff(rs)
    assert list(sd["Setting"]) == ["Covariates"] and sd["B"].iloc[0] == "− rooms"
    mt = runs.model_table(rs).set_index("Model")
    assert mt.loc["Covariates", "A"] == "5" and mt.loc["Covariates", "B"] == "4"
    col = next(c for c in runs.common_indicators(rs) if c.startswith("avg_fgt0"))
    assert runs.common_levels(rs) == [0, 2]
    df = runs.side_by_side(rs, col, 0)
    assert len(df) == 400 and np.allclose(df["B−A"], df["B"] - df["A"])
    assert df["Unit"].dtype == "int64"
    s = runs.summary(df, 2).set_index("Run")
    assert s.loc["B", "Correlation with A"] > 0.8
    assert runs.scatter_svg(df, 1, True, "x").startswith("<svg")
    p = runs.workbook(rs, col, 2, root / "cmp.xlsx")
    assert pd.ExcelFile(p).sheet_names == ["Runs", "Settings that differ", "Model", "Summary", "Estimates L2"]


def test_release_keeps_app_files():
    """No .gitignore pattern may drop a file the app needs from the release zip (0.10.0 lost
    src/wbsae_app/examples/albania.zip to a pattern 'examples/')."""
    import fnmatch
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    pats = [p.strip() for p in (root / ".gitignore").read_text().splitlines() if p.strip() and not p.startswith("#")]
    need = [f for d in ("src", "vendor", "launch", "example_data", "example_data_albania")
            for f in (root / d).rglob("*") if f.is_file() and "__pycache__" not in f.parts
            and not f.name.endswith((".pyc", ".egg-info")) and ".egg-info" not in str(f)]
    assert any(f.name == "albania.zip" for f in need)
    for f in need:
        rel = f.relative_to(root).as_posix()
        for p in pats:
            anchored = p.startswith("/")
            pat = p.strip("/")
            if anchored:
                hit = rel == pat or rel.startswith(pat + "/")
            else:
                hit = any(fnmatch.fnmatch(part, pat) for part in rel.split("/"))
            assert not hit, f"{rel} is ignored by .gitignore pattern '{p}' and would be missing from the release"


def test_example_unpacked_again_when_changed(tmp_path):
    """An example unpacked by an older version is replaced, so its settings are the current ones."""
    from wbsae_app.config import RunConfig
    from wbsae_app.examples import STAMP, open_example
    p = open_example("albania", tmp_path)
    assert RunConfig.load(p).aggids == [0, 2, 4]
    p.write_text(p.read_text().replace("- 4\n", ""), encoding="utf-8")      # same version: kept as is
    assert open_example("albania", tmp_path) == p and RunConfig.load(p).aggids == [0, 2]
    (p.parent / STAMP).write_text("an older version", encoding="utf-8")      # older unpack: replaced
    assert RunConfig.load(open_example("albania", tmp_path)).aggids == [0, 2, 4]
