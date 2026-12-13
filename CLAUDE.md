# wbsae-app

Guided Shiny for Python interface for the `wbsae` small area estimation package.

* Sibling folders: `D:\Minh\sae_new` (the wbsae package source) and `D:\Minh\sae_sj_paper`
  (Stata Journal paper; not needed here). Users get wbsae pinned in `uv.lock` (now the wheel in `vendor/`);
  change it with `scripts/set_wbsae_source.py`. Minh's own runs use the source via `wbsae_source.txt`
  (git-ignored). Test against the source with `PYTHONPATH=../sae_new/Python uv run pytest`
  (not `--with-editable`, which still imports the pinned wheel).
* Read `docs/DESIGN.md` before changing anything. Key rules: no estimation code in the app;
  `methods.call_spec` is the single settings-to-call translation; steps are a hidden navset; runs
  are background processes; `uv.lock` pins versions.
* `lny` = the welfare variable is already in logs.
* Commands: `uv sync`, `uv run pytest`, `uv run wbsae-app --no-browser`.
* Add a test for every readiness check and for every new method (see `tests/test_core.py`).
