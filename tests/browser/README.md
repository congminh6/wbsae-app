# Browser tests (not run by pytest)

Need `pip install playwright` and `playwright install chromium`. Start the app first, e.g.
`set WBSAE_APP_RUNS=%TEMP%\wbsae_runs` and `uv run shiny run --port 8765 wbsae_app.app:app`.

* `e2e_full.py`: every step, button, results part (each indicator and level) and download, for the demo
  and for the Albania example with separate models; saving and reloading settings. Exit code = failures.
* `settings_roundtrip.py demo albania <settings.yml> ...`: loads settings (the Demo and Albania buttons, or
  files), saves them from the app and compares every field with the source. Set WBSAE_APP_RUNS to the
  app's value. Exit code = number of differences.
