"""Exercise every pointing-tour stop against an isolated running Studio."""
import os
import time

from playwright.sync_api import sync_playwright


URL = os.environ.get("APP_URL", "http://127.0.0.1:8765/")
STOPS = [
    ("Input data", "go_data"), ("Survey file", "survey_path"), ("Census file", "census_path"),
    ("What is a census row?", "census_rows"), ("Read the files", "read_files"),
    ("Area code section", "section:Area code"), ("Area codes", "area_mode"),
    ("Matching area code", "area"), ("Map variables", "go_vars"),
    ("Variables section", "section:Variables"),
    ("Welfare variable", "welfare"), ("Already in logs", "welfare_log"),
    ("Survey weights", "survey_weight"), ("Census household ID", "uniqid"),
    ("Area means", "area_means"), ("Covariates", "covariates"),
    ("Comparison section", "section:Compare survey and census"), ("Compare survey and census", "cmp_btn"),
    ("Model", "go_model"), ("Model settings section", "section:Model settings"),
    ("Estimation method", "method"), ("Model transformation", "transform"),
    ("Model check section", "section:Model check"), ("Fit model", "fit_btn"),
    ("Select covariates", "select_btn"), ("Assumption checks section", "section:Assumption checks"),
    ("Assumption checks", "lao_btn"), ("Indicators and simulation", "go_sim"),
    ("Indicators", "indicators"), ("Poverty line", "plines"), ("Aggregation levels", "aggids"),
    ("Monte Carlo replications", "mcrep"), ("Bootstrap replications", "bsrep"),
    ("Review and check", "go_review"), ("Readiness section", "section:Summary and readiness"),
    ("Check data readiness", "check_btn"), ("Readiness details section", "section:Readiness details"),
    ("Readiness details", "readiness_table"), ("Run", "go_run"), ("Run model", "run_btn"),
    ("Results", "go_results"), ("Final report", "report_area"),
    ("Result indicator", "res_ind"), ("Result level", "res_level"), ("Map section", "section:Map"),
    ("Table and downloads section", "section:Table and downloads"),
    ("Workbook and downloads", "dl_full"),
]


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 800})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(URL)
        page.locator("#walkthrough_start").click()
        page.locator("#wb-tour-title").get_by_text("Input data", exact=True).wait_for(timeout=120_000)
        page.locator(".wb-layout [data-layout='tabs']").click()
        page.locator("#wb-tour-next").click()
        page.locator("#wb-tour-title").get_by_text("Survey file", exact=True).wait_for()
        page.locator("#wb-tour-back").click()
        page.locator("#wb-tour-title").get_by_text("Input data", exact=True).wait_for()
        original_title = page.locator("#title").input_value()
        page.locator("#wb-tour-close").click()
        assert page.locator(".wb-tour-highlight").count() == 0
        assert page.locator("#title").input_value() == original_title
        page.locator("#walkthrough_enabled").uncheck()
        assert page.locator("#wb-tour").is_hidden()
        page.locator("#walkthrough_enabled").check()
        page.get_by_role("button", name="Start pointing tour").click()

        for title, target in STOPS:
            print(f"Checking {title}", flush=True)
            page.locator("#wb-tour-title").get_by_text(title, exact=True).wait_for(timeout=120_000)
            page.wait_for_function(
                """id => {
                    const target = id.startsWith('section:')
                        ? Array.from(document.querySelectorAll('.wb-subtabs button'))
                            .find(b => b.getClientRects().length && b.textContent === id.slice(8))
                        : document.getElementById(id);
                    const highlight = document.querySelector('.wb-tour-highlight');
                    return target && highlight && (highlight === target || highlight.contains(target));
                }""", arg=target, timeout=30_000,
            )
            assert page.locator("#wb-tour-description").inner_text()
            if target.startswith("section:") or target.startswith("go_"):
                page.locator(".wb-tour-highlight").click()
            elif target == "read_files":
                page.locator("#read_files").click()
            elif target == "cmp_btn":
                page.locator("#cmp_btn").click()
                page.wait_for_function("document.querySelector('#cmp_view table') !== null", timeout=180_000)
            elif target == "fit_btn":
                page.locator("#fit_btn").click()
                page.wait_for_function("document.querySelector('#fit_view').innerText.includes('coefficients')",
                                       timeout=180_000)
            elif target == "lao_btn":
                page.locator("#lao_btn").click()
                page.wait_for_function("document.querySelector('#lao_view').innerText.length > 100", timeout=300_000)
            elif target in ("mcrep", "bsrep"):
                page.locator("#" + target).fill("10")
                page.locator("#" + target).press("Tab")
            elif target == "check_btn":
                page.locator("#check_btn").click()
                page.get_by_text("Data readiness checked: no blocking errors", exact=False).wait_for(timeout=180_000)
            elif target == "run_btn":
                page.locator("#run_btn").click()
                deadline = time.monotonic() + 900
                while time.monotonic() < deadline:
                    status = page.locator("#run_panel").inner_text()
                    if "completed successfully" in status:
                        break
                    if "The run failed" in status or "Stopped." in status:
                        raise AssertionError(status)
                    time.sleep(1)
                else:
                    raise TimeoutError("The example run did not finish in 15 minutes")
            elif target == "report_area":
                for button in ("#dl_report", "#dl_report_docx"):
                    with page.expect_download(timeout=120_000) as download:
                        page.locator(button).click()
                    assert download.value.failure() is None
                    assert download.value.path().stat().st_size > 0
            page.locator("#wb-tour-next").click()
        assert page.locator("#wb-tour").is_hidden()
        assert page.locator(".wb-tour-highlight").count() == 0
        assert not errors, errors
        browser.close()
    print("All pointing-tour stops, user actions, and report downloads passed.")


if __name__ == "__main__":
    main()
