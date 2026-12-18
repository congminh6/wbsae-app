"""Exercise starting and jumping between walkthrough stages on an isolated Studio."""
import os

from playwright.sync_api import sync_playwright


URL = os.environ.get("APP_URL", "http://127.0.0.1:8765/")
STAGES = {
    "data": "Input data",
    "vars": "Variables section",
    "model": "Model settings section",
    "sim": "Indicators",
    "review": "Readiness section",
    "run": "Run model",
    "results": "Final report",
}


def title(page, value):
    page.locator("#wb-tour-title").get_by_text(value, exact=True).wait_for(timeout=120_000)


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 800})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(URL)
        assert page.locator("#wb-tour-stage").is_hidden()
        assert page.locator("#walkthrough_enabled").is_hidden()
        page.locator("#new_run").click()
        page.locator("#go_data.current").wait_for(timeout=120_000)
        assert page.locator("#wb-tour-stage").is_hidden()
        assert page.locator("#walkthrough_enabled").is_hidden()
        page.locator("#go_start").click()
        page.locator("#walkthrough_start").wait_for(state="visible", timeout=120_000)
        assert page.locator("#wb-tour-stage").is_hidden()
        page.locator("#walkthrough_start").click()
        title(page, STAGES["data"])
        page.locator("#wb-tour-stage").wait_for(state="visible", timeout=120_000)
        page.locator("#wb-tour-jump").select_option("model")
        title(page, STAGES["model"])
        page.locator("#go_model.current").wait_for(timeout=120_000)
        assert page.locator("#wb-tour-jump").input_value() == "model"

        page.locator("#go_vars").click()
        page.locator("#go_vars.current").wait_for(timeout=120_000)
        page.get_by_role("button", name="Find control").click()
        page.locator("#go_model.current").wait_for(timeout=120_000)
        title(page, STAGES["model"])
        page.locator(".wb-tour-highlight").get_by_text("Model settings", exact=True).wait_for()

        for stage, expected in STAGES.items():
            page.locator("#wb-tour-jump").select_option(stage)
            title(page, expected)
            page.locator("#go_" + stage + ".current").wait_for(timeout=120_000)
            assert page.locator("#wb-tour-stage").input_value() == stage

        assert page.locator("#run_panel").inner_text() == ""
        page.locator("#wb-tour-jump").select_option("data")
        title(page, STAGES["data"])
        page.locator("#title").fill("My practice settings")
        page.locator("#title").press("Tab")
        page.locator("#wb-tour-close").click()
        page.locator("#wb-tour-stage").select_option("review")
        page.get_by_role("button", name="Start pointing tour").click()
        title(page, STAGES["review"])
        assert page.locator("#title").input_value() == "My practice settings"
        assert page.locator("#run_panel").inner_text() == ""
        page.locator("#go_start").click()
        page.locator("#walkthrough_start").wait_for(state="visible", timeout=120_000)
        assert page.locator("#wb-tour").is_hidden()
        assert page.locator("#wb-tour-stage").is_hidden()
        assert page.locator("#walkthrough_enabled").is_hidden()
        page.locator("#new_run").click()
        page.locator("#go_data.current").wait_for(timeout=120_000)
        assert page.locator("#wb-tour-stage").is_hidden()
        assert page.locator("#walkthrough_enabled").is_hidden()
        assert page.locator(".wb-walkthrough:visible").count() == 0
        page.locator("#go_start").click()
        page.locator("#walkthrough_start").click()
        page.locator("#wb-tour").wait_for(state="visible", timeout=120_000)
        assert page.locator("#walkthrough_enabled").is_checked()
        assert page.locator("#wb-tour-stage").is_visible()
        assert not errors, errors
        browser.close()
    print("Tour stage selection, navigation, and settings preservation passed.")


if __name__ == "__main__":
    main()
