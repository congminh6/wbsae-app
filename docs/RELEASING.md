# Releasing and publishing

## Every release

1. Pin the wbsae users will get: `uv run python scripts/set_wbsae_source.py wheel` (rebuilds the
   bundled wheel from `..\sae_new\Python`), or `url` / `git` / `pypi` (see the script). Never ship a
   `path` source pointing outside the app folder. Give wbsae a new version number whenever its code
   changes.
2. Bump `version` in `pyproject.toml` and `src/wbsae_app/__init__.py`; add the CHANGELOG entry;
   `uv lock`; `uv run pytest`.
3. Commit `vendor/`, `pyproject.toml` and `uv.lock` together (`wbsae_source.txt` stays out of git),
   then tag and push: `git tag v0.7.0 && git push --tags`.

`.github/workflows/release.yml` then runs the tests, builds the wheel, and attaches
`wbsae-app-<version>.zip` to a GitHub release: that zip is what users download. `ci.yml` runs the
tests on Windows and Linux (Python 3.10-3.13) and runs the real launchers on fresh Windows and macOS
machines on every push.

## Going to GitHub (once)

1. Move the two workflows into place (they could not be written there remotely):
   `mkdir .github\workflows` then move `docs\publishing\ci.yml` and `docs\publishing\release.yml`
   into it. Then create the repository and push this folder (`git init`, add, commit, push). The zip leaves out
   tests, screenshots, the workflows, developer scripts and design notes (`export-ignore` in `.gitattributes`).
2. Settings, Actions: allow workflows. The first push runs `ci.yml`; check the two launcher jobs.

## PyPI, so users can `pip install wbsae-app` (later)

1. Publish **wbsae** first (the app depends on it): in the sae_new repository, add
   `docs/publishing/wbsae-pypi.yml` from this folder as `.github/workflows/`, set up trusted
   publishing on pypi.org for that repository and workflow, and push a tag `py-v1.0.1`.
   Both names, `wbsae` and `wbsae-app`, were free on PyPI on 2026-12-04.
2. Here: `uv run python scripts/set_wbsae_source.py pypi`, so the app takes wbsae from PyPI.
3. On pypi.org, add trusted publishing for this repository, workflow `release.yml`, environment
   `pypi`; in GitHub, set the repository variable `PUBLISH_PYPI` to `true`.
4. The next tag also publishes the app: users then run `pip install wbsae-app` or `uvx wbsae-app`.
