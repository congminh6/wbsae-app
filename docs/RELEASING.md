# Releasing and publishing

## Every release

1. Pin the wbsae users will get. Now: `uv run python scripts/set_wbsae_source.py pypi` (wbsae from
   PyPI; set the version in `pyproject.toml` and `launch/requirements.txt`). Alternatives: `wheel`
   (rebuilds a bundled wheel from `..\sae_new\Python`), `url` or `git` (see the script). Never ship a
   `path` source pointing outside the app folder. Give wbsae a new version number whenever its code
   changes.
2. Bump `version` in `pyproject.toml` and `src/wbsae_app/__init__.py`; add the CHANGELOG entry;
   `uv lock`; `uv run pytest`.
3. Commit `pyproject.toml`, `uv.lock` (and `vendor/` in wheel mode) together (`wbsae_source.txt` stays out of git),
   then tag and push: `git tag v0.11.0 && git push --tags`.

`.github/workflows/release.yml` then runs the tests, builds the wheel, and attaches
`wbsae-app-<version>.zip` to a GitHub release: that zip is what users download. `ci.yml` runs the
tests on Windows and Linux (Python 3.10-3.13) and runs the real launchers on fresh Windows and macOS
machines on every push. The zip leaves out tests, screenshots, the workflows, developer scripts and
design notes (`export-ignore` in `.gitattributes`).

## GitHub setup (done once)

The workflows are in `.github/workflows/` and the repository is on GitHub. In the repository's
Settings, Actions, workflows must be allowed; the first push runs `ci.yml`: check the two launcher jobs.

## PyPI, so users can `pip install wbsae-app` (later)

1. wbsae 1.0.0 is on PyPI and the app takes it from there. For a new wbsae release: in the sae_new
   repository, `docs/publishing/wbsae-pypi.yml` from this folder (as `.github/workflows/`) publishes it
   with trusted publishing on a tag such as `py-v1.0.1`.
2. On pypi.org, add trusted publishing for this repository, workflow `release.yml`, environment
   `pypi`; in GitHub, set the repository variable `PUBLISH_PYPI` to `true`.
3. The next tag also publishes the app: users then run `pip install wbsae-app` or `uvx wbsae-app`.
