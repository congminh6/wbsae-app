"""Exercise the Albania walkthrough against an isolated running Studio."""
import os
import time

from playwright.sync_api import sync_playwright


URL = os.environ.get("APP_URL", "http://127.0.0.1:8765/")


def guidance(page, text):
    page.get_by_text(text, exact=False).first.wait_for(state="visible", timeout=120_000)


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL)
        assert not page.locator("#walkthrough_enabled").is_checked()
        page.locator("#walkthrough_start").click()
        page.locator("#walkthrough_enabled").wait_for(state="attached")
        page.wait_for_function("document.getElementById('walkthrough_enabled').checked", timeout=120_000)
        page.locator("#wb-tour-close").click()
        guidance(page, "simulated households and real municipal boundaries")
        page.locator(".wb-layout [data-layout='tabs']").click()
        assert page.locator("#survey_path").input_value().endswith("survey.csv")
        assert page.locator("#census_path").input_value().endswith("census.csv")
        page.locator("#next_data").click()
        guidance(page, "Review the preloaded area code")
        page.locator("#next_data").click()
        guidance(page, "Review welfare, weights")
        page.locator("#walkthrough_enabled").uncheck()
        page.get_by_text("Review welfare, weights", exact=False).first.wait_for(state="hidden")
        page.locator("#walkthrough_enabled").check()
        guidance(page, "Review welfare, weights")

        page.get_by_role("button", name="Compare survey and census", exact=True).click()
        guidance(page, "Click Compare covariates")
        page.locator("#cmp_btn").click()
        page.wait_for_function("document.querySelector('#cmp_view table') !== null", timeout=180_000)
        page.locator("#go_model").click()
        guidance(page, "Review the method and welfare transformation")
        page.get_by_role("button", name="Model check", exact=True).click()
        guidance(page, "Click Fit model")
        page.locator("#fit_btn").click()
        page.wait_for_function("document.querySelector('#fit_view').innerText.includes('coefficients')",
                               timeout=180_000)
        page.get_by_role("button", name="Assumption checks", exact=True).click()
        guidance(page, "Click Run the checks")
        page.locator("#lao_btn").click()
        page.wait_for_function("document.querySelector('#lao_view').innerText.length > 100", timeout=300_000)

        page.locator("#go_sim").click()
        guidance(page, "For a quick practice run")
        page.locator("#mcrep").fill("10")
        page.locator("#bsrep").fill("10")
        page.locator("#bsrep").press("Tab")
        page.locator("#go_review").click()
        guidance(page, "click Check data readiness")
        page.locator("#check_btn").click()
        page.get_by_text("Data readiness checked: no blocking errors", exact=False).wait_for(timeout=180_000)
        page.locator("#go_run").click()
        guidance(page, "Click Run model and wait for completion")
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
        page.locator("#to_results").click()
        guidance(page, "download the final report at the top")
        page.get_by_text("Final report", exact=True).wait_for(timeout=120_000)
        for button, suffix in (("#dl_report", ".html"), ("#dl_report_docx", ".docx")):
            with page.expect_download(timeout=120_000) as download:
                page.locator(button).click()
            assert download.value.failure() is None
            assert download.value.suggested_filename.endswith(suffix)
            assert download.value.path().stat().st_size > 0
        browser.close()
    print("Albania walkthrough passed through both report downloads.")


if __name__ == "__main__":
    main()
