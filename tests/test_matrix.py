"""Every method x transformation x welfare scale, as one national model and as separate models by group:
readiness has no errors, the run finishes, the workbook and report are written, the checks run, and the
generated Python script reproduces the estimates exactly. (About 5 minutes.)"""
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from wbsae_app import checks, groups, worker
from wbsae_app.config import RunConfig
from wbsae_app.data import load_census, read_table
from wbsae_app.demo import make_demo
from wbsae_app.methods import METHODS
from wbsae_app.prep import prepare
from wbsae_app.readiness import ERROR, check


@pytest.fixture(scope="module")
def demos(tmp_path_factory):
    d = tmp_path_factory.mktemp("matrix")
    log_cfg = make_demo(d / "log", n_obs=3000)
    # the same data with welfare in levels
    lev = d / "lev"
    lev.mkdir()
    s = read_table(log_cfg.survey_path).copy()
    s[log_cfg.welfare] = np.exp(s[log_cfg.welfare])
    s.to_csv(lev / "survey.csv", index=False)
    lev_cfg = RunConfig.from_dict({**_d(log_cfg), "survey_path": str(lev / "survey.csv"), "welfare_log": False,
                                   "plines": [float(np.exp(p)) if p < 30 else p for p in log_cfg.plines]})
    return {"log": log_cfg, "levels": lev_cfg}


def _d(cfg):
    d = cfg.to_dict()
    d.pop("schema", None)
    d.pop("app_version", None)
    return d


CASES = []
for mid, m in METHODS.items():
    for scale in ("log", "levels"):
        for tr in m.transforms:
            if scale == "log" and tr == "log":
                continue                      # welfare already in logs: no second log (readiness error)
            if scale == "levels" and tr == "none":
                continue                      # levels without a transformation: valid but slow to converge
            CASES.append((mid, scale, tr))


def make_cfg(base, mid, tr, grouped):
    m = METHODS[mid]
    d = _d(base)
    d.update(method=mid, transform=tr, mcrep=4, bsrep=2, rep=4, aggids=[0, 2, 4], seed=7,
             zvar=[] if not m.zvar else d.get("zvar", []), yhat=[], yhat2=[])
    if m.twofold:
        d["reml2_area_digits"] = 2
    if not m.ydump:
        d.update(profile_vars=[], save_draws=False)
    cfg = RunConfig.from_dict(d)
    if grouped:
        cen = load_census(cfg)
        regs = sorted(set((cen[cfg.area] // 100).astype(int)))
        start = groups.model_settings(cfg)
        cfg.group_level = 2
        cfg.models = [{"name": "a", "units": regs[: len(regs) // 2], **start},
                      {"name": "b", "units": regs[len(regs) // 2:], **start,
                       "covariates": cfg.covariates[: max(2, len(cfg.covariates) - 2)]}]
        cfg.normalize()
    return cfg


@pytest.mark.parametrize("grouped", [False, True], ids=["national", "grouped"])
@pytest.mark.parametrize("mid,scale,tr", CASES, ids=[f"{a}-{b}-{c}" for a, b, c in CASES])
def test_case(demos, tmp_path, mid, scale, tr, grouped):
    cfg = make_cfg(demos[scale], mid, tr, grouped)
    errs = [i.message for i in check(cfg) if i.level == ERROR]
    assert not errs, errs
    rd = tmp_path / "run"
    rd.mkdir()
    cfg.save(rd / "config.yml")
    assert worker.run(rd) == 0, (rd / "run.log").read_text()[-3000:]
    est = pd.read_csv(rd / "estimates.csv")
    assert len(est) > 40 and est["Mean"].notna().all()
    for f in ("results_full.xlsx", "report.html", "report.docx", "scripts/run.py", "scripts/run.R", "scripts/run.do"):
        assert (rd / f).exists(), f
    log = (rd / "run.log").read_text()
    assert "skipped" not in log and "not written" not in log, log[-2000:]
    w = tmp_path / "w"
    w.mkdir()
    r = subprocess.run([sys.executable, str(rd / "scripts" / "run.py")], cwd=w, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    pd.testing.assert_frame_equal(est, pd.read_csv(w / "estimates.csv"))


@pytest.mark.parametrize("mid", list(METHODS))
def test_checks_each_method(demos, mid):
    cfg = make_cfg(demos["log"], mid, "none", False)
    svy, cen = prepare(cfg, read_table(cfg.survey_path), read_table(cfg.census_path))
    r = checks.run_all(cfg, svy, cen, reps=5, folds=4)
    assert np.isfinite(r["twentile"]["out_of_sample_diff_pp"]).all()
    assert "xb" in r and len(r["figs"]) >= 7
