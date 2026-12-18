"""0.9: area codes built from parts (as lid2b in the Lao do-files), levels, survey-census comparison."""
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from wbsae_app import areas, codegen, runner
from wbsae_app.config import RunConfig
from wbsae_app.data import load_census, load_survey
from wbsae_app.readiness import ERROR, check

ALB = Path(__file__).resolve().parents[1] / "example_data_albania"


@pytest.fixture(scope="module")
def split(tmp_path_factory):
    """The Albania example with the code split into parts, named differently in the two files."""
    if not ALB.exists():
        pytest.skip("example_data_albania not present")
    d = tmp_path_factory.mktemp("split")
    s = pd.read_csv(ALB / "survey.csv")
    c = pd.read_csv(ALB / "census.csv")
    s["prov"], s["mun"] = (s["HID"] // 100) % 100, s["HID"] % 100
    c["province"], c["district"] = (c["HID"] // 100) % 100, c["HID"] % 100
    truth = (s["HID"].copy(), c["HID"].copy())
    s.drop(columns="HID").to_csv(d / "survey.csv", index=False)
    c.drop(columns="HID").to_csv(d / "census.csv", index=False)
    base = RunConfig.load(ALB / "albania_settings.yml")
    cfg = RunConfig.from_dict({**base.to_dict(), "survey_path": str(d / "survey.csv"),
                               "census_path": str(d / "census.csv"), "boundary_path": None, "boundary_id": None,
                               "area": "lid2b", "mcrep": 10, "bsrep": 3, "profile_vars": [],
                               "area_build": {"name": "lid2b", "prefix": 1, "parts": [
                                   {"label": "province", "digits": 2, "survey": "prov", "census": "province"},
                                   {"label": "district", "digits": 2, "survey": "mun", "census": "district"}]},
                               "area_levels": [], "rep_level": 2})
    return cfg, truth


def test_build_equals_original_code(split):
    cfg, (ts, tc) = split
    assert (load_survey(cfg)["lid2b"].to_numpy() == ts.to_numpy()).all()
    assert (load_census(cfg)["lid2b"].to_numpy() == tc.to_numpy()).all()
    lv = areas.levels(cfg)
    assert [(x["name"], x["drop"]) for x in lv] == [("district", 0), ("province", 2), ("national", 4)]
    assert areas.level_label(cfg, 2) == "province"
    assert not [i for i in check(cfg) if i.level == ERROR]


def test_crosswalk_does_not_evict_survey_and_census(tmp_path, monkeypatch):
    from wbsae_app import data

    data._CACHE.clear()
    for name in ("survey", "census", "crosswalk"):
        pd.DataFrame({"old": [1], "new": [2]}).to_csv(tmp_path / f"{name}.csv", index=False)
    cfg = RunConfig(crosswalk_path=str(tmp_path / "crosswalk.csv"), crosswalk_from="old", crosswalk_to="new")
    calls = []
    original = pd.read_csv

    def read_csv(path, *args, **kwargs):
        calls.append(Path(path).name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_csv", read_csv)
    for _ in range(2):
        data.read_table(tmp_path / "survey.csv")
        data.read_table(tmp_path / "census.csv")
        areas.crosswalk_map(cfg)
    assert calls.count("survey.csv") == calls.count("census.csv") == 1
    assert calls.count("crosswalk.csv") == 2
    data._CACHE.clear()


def test_build_problems_are_errors(split):
    cfg, _ = split
    bad = RunConfig.from_dict({**cfg.to_dict(), "area_build": {**cfg.area_build, "parts": [
        {"label": "province", "digits": 1, "survey": "prov", "census": "province"},
        {"label": "district", "digits": 2, "survey": "mun", "census": "district"}]}})
    errs = [i.message for i in check(bad) if i.level == ERROR]
    assert any("more than 1 digit" in m for m in errs)


def test_explain_and_compare(split):
    from wbsae_app.prep import prepare
    cfg, _ = split
    svy, cen = load_survey(cfg), load_census(cfg)
    info = areas.explain(cfg, svy, cen)
    assert info["length"] == 5 and info["lengths"] == [5]
    t = info["table"].set_index("drop")
    assert t.loc[2, "census_units"] == t.loc[2, "survey_units"] == 12 and t.loc[4, "census_units"] == 1
    assert areas.digits_svg(cfg, info).startswith("<svg")
    r = areas.compare(cfg, *prepare(cfg, svy, cen))
    tab = r["table"].set_index("drop")
    assert tab.loc[0, "census_units"] == 61 and tab.loc[0, "survey_only (code mismatch)"] == 0
    assert tab.loc[0, "census_only (not sampled)"] == 61 - tab.loc[0, "survey_units"]
    # location effects: provinces explain part, districts add to it, national explains nothing
    assert tab.loc[4, "welfare_variance_between_units_%"] == pytest.approx(0, abs=1e-9)
    assert 0 < tab.loc[2, "welfare_variance_between_units_%"] < tab.loc[0, "welfare_variance_between_units_%"] < 60
    assert r["parent"] == 2 and r["child"] == 0 and len(r["per_parent"]) == 12
    assert any(k == "ok" and "province" in m for k, m in r["notes"])
    # a survey code missing from the census is reported
    svy2 = svy.copy()
    svy2.loc[svy2.index[:5], "mun"] = 99                    # a district code the census does not have
    r2 = areas.compare(cfg, *prepare(cfg, svy2, cen))
    bad = int(svy2["prov"].iloc[0]) * 100 + 10099
    assert any(k == "err" for k, _ in r2["notes"]) and (r2["mismatch"]["unit"] == bad).any()


def test_built_code_run_and_scripts(split, tmp_path, monkeypatch):
    monkeypatch.setenv("WBSAE_APP_RUNS", str(tmp_path / "runs"))
    cfg, _ = split
    rd = runner.launch(cfg)
    for _ in range(600):
        if runner.status(rd).get("state") in ("done", "failed", "stopped"):
            break
        time.sleep(0.25)
    assert runner.status(rd)["state"] == "done", runner.status(rd)
    py = codegen.python_script(cfg)
    assert "svy['lid2b'] = (10000 + svy['prov'] * 100 + svy['mun']).astype('int64')" in py
    assert 'cen[["lid2b"]] <- 10000 + cen[["province"]] * 100 + cen[["district"]]' in codegen.r_script(cfg)
    assert "gen double lid2b = 10000 + province*100 + district" in codegen.stata_script(cfg)
    work = tmp_path / "w"
    work.mkdir()
    subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=work, check=True, capture_output=True)
    pd.testing.assert_frame_equal(pd.read_csv(rd / "estimates.csv"), pd.read_csv(work / "estimates.csv"))
    wb = pd.ExcelFile(rd / "results_full.xlsx")
    assert "Area codes per parent" in wb.sheet_names
