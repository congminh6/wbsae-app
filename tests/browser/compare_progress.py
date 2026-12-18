"""Verify that the comparison displays progress while it is still running."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SERVER = """
import time
import uvicorn
from wbsae_app import compare
original = compare.compare
def slow(*args, **kwargs):
    time.sleep(4)
    return original(*args, **kwargs)
compare.compare = slow
uvicorn.run('wbsae_app.app:app', host='127.0.0.1', port=int(__import__('os').environ['TEST_PORT']),
            log_level='warning')
"""

with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
url = f"http://127.0.0.1:{port}/"

with tempfile.TemporaryDirectory() as tmp:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["WBSAE_APP_RUNS"] = str(Path(tmp) / "runs")
    env["TEST_PORT"] = str(port)
    server = subprocess.Popen([sys.executable, "-c", SERVER], cwd=ROOT, env=env)
    try:
        for _ in range(120):
            if server.poll() is not None:
                raise RuntimeError("Test server exited before starting")
            try:
                with urllib.request.urlopen(url, timeout=1):
                    break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(0.25)
        else:
            raise RuntimeError("Test server did not start")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.goto(url)
            page.locator("#demo_run").click()
            page.wait_for_function("() => document.querySelector('#area').selectize?.getValue() === 'HID'")
            page.locator("#go_vars").click()
            page.locator("#clear_covariates").click()
            page.wait_for_function("() => document.querySelector('#covariates').selectize.getValue().length === 0")
            page.get_by_text("Paste a covariate list", exact=True).click()
            page.locator("#covariates_text").fill("educ, elec; rooms\nmissing_name educ")
            page.locator("#match_covariates").click()
            page.locator("#match_covariates_result").get_by_text("Matched 3 of 4", exact=False).wait_for()
            assert "missing_name" in page.locator("#match_covariates_result").inner_text()
            assert page.locator("#covariates").evaluate("el => el.selectize.getValue()") == ["educ", "elec", "rooms"]
            page.locator("#covariates").evaluate(
                "el => el.selectize.setValue(['educ', 'elec', 'rooms', 'hhsize', 'urban'])"
            )
            page.wait_for_timeout(1000)
            page.locator("#cmp_btn").click()
            page.locator(".shiny-progress-notification .progress-message").filter(
                has_text="Comparing survey and census"
            ).wait_for(timeout=2000)
            assert "Please wait" in page.locator(".shiny-progress-notification .progress-detail").inner_text()
            assert not page.locator("#cmp_view").inner_text().strip()
            page.locator("#cmp_view").get_by_text("Compared:", exact=False).wait_for(timeout=30000)
            page.locator(".shiny-progress-notification").wait_for(state="hidden", timeout=10000)

            page.locator("#go_data").click()
            page.locator("#area").evaluate("el => el.selectize.setValue('hhid')")
            page.wait_for_timeout(1000)
            page.locator("#go_model").click()
            page.locator("#fit_btn").click()
            page.locator("#fit_view").get_by_text("each survey area has fewer than 3", exact=False).wait_for()
            page.locator("#stab_btn").click()
            page.locator("#stab_view").get_by_text("each survey area has fewer than 3", exact=False).wait_for()

            page.locator("#go_data").click()
            page.locator("#area").evaluate("el => el.selectize.setValue('HID')")
            page.wait_for_timeout(1000)
            page.locator("#go_model").click()
            page.locator("#zvar").evaluate("el => el.selectize.setValue(['elec'])")
            page.locator("#clear_alpha").click()
            page.wait_for_function("() => document.querySelector('#zvar').selectize.getValue().length === 0")
            page.locator("#zvar").evaluate("el => el.selectize.setValue(['elec'])")
            page.wait_for_timeout(1000)
            page.locator("#fit_btn").click()
            page.locator("#fit_view").get_by_text("Coefficient (GLS)", exact=False).wait_for(timeout=90000)
            page.locator("#go_vars").click()
            page.locator("#covariates").evaluate(
                "el => el.selectize.setValue(['educ', 'elec', 'rooms'])"
            )
            page.locator("#go_model").click()
            page.locator("#fit_view").get_by_text("Settings changed", exact=False).wait_for()
            assert page.locator("#fit_view pre").count() == 0
            assert page.locator("#fit_view table").count() == 0
            page.locator("#fit_btn").click()
            page.locator("#fit_view").get_by_text("Coefficient (GLS)", exact=False).wait_for(timeout=90000)
            page.locator("#fit_view details summary").click()
            summary = page.locator("#fit_view details pre").inner_text()
            assert "hhsize" not in summary and "urban" not in summary
            rows = page.locator("#fit_view table").first.locator("tr")
            gls = {}
            for row in rows.all()[1:]:
                cells = row.locator("td").all_inner_texts()
                gls[cells[0]] = float(cells[1])
            summary_gls = summary.split("GLS model:", 1)[1].split("Model settings", 1)[0]
            for line in summary_gls.strip().splitlines()[1:]:
                values = line.split()
                if values and values[0] in gls:
                    assert abs(float(values[1]) - gls[values[0]]) < 1e-6

            page.locator("#go_sim").click()
            page.locator("#mcrep").fill("3")
            page.locator("#bsrep").fill("3")
            page.locator("#go_review").click()
            page.wait_for_timeout(1000)
            page.locator("#check_btn").click()
            page.locator("#readiness_status").get_by_text("no blocking errors", exact=False).wait_for(timeout=90000)
            page.locator("#go_run").click()
            page.locator("#run_btn").click()
            page.locator("#run_panel").get_by_text("completed successfully", exact=False).wait_for(timeout=180000)
            page.locator("#go_results").click()
            for kind in ("ols", "gls", "alpha"):
                page.locator(f"#result_{kind}").get_by_text("elec", exact=False).wait_for(timeout=30000)
            with page.expect_download(timeout=90000) as downloaded:
                page.locator("#dl_full").click()
            workbook = pd.read_excel(downloaded.value.path(), sheet_name="Model").set_index("variable")
            assert abs(gls["educ"] - workbook.loc["educ", "coef"]) < 1e-10
            assert abs(gls["elec"] - workbook.loc["elec", "coef"]) < 1e-10
            with page.expect_download(timeout=90000) as archive:
                page.locator("#dl_all").click()
            with zipfile.ZipFile(archive.value.path()) as result_zip:
                assert any(name.endswith("results_full.xlsx") for name in result_zip.namelist())
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=15)

print("Comparison progress passed")
