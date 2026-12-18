"""Check that file reads and wizard navigation preserve compatible selections."""
import os
import tempfile
import time
from pathlib import Path

import pandas as pd
import yaml
from playwright.sync_api import sync_playwright

URL = os.environ.get("APP_URL", "http://127.0.0.1:8765/")


def idle(page):
    time.sleep(0.5)
    page.wait_for_function(
        "() => !document.documentElement.classList.contains('shiny-busy')", timeout=120000
    )
    time.sleep(1)


def set_select(page, key, value):
    page.locator(f"#{key}").evaluate("(el, value) => el.selectize.setValue(value)", value)
    idle(page)


def selection(page, key):
    return page.locator(f"#{key}").evaluate("el => el.selectize.getValue()")


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(accept_downloads=True)
    page.goto(URL)
    page.locator("#demo_run").click()
    idle(page)

    set_select(page, "area", "urban")
    set_select(page, "boundary_id", "region")
    set_select(page, "area_means", ["educ"])
    set_select(page, "covariates", ["educ", "educ_m0"])
    set_select(page, "survey_hhsize", "")
    page.locator(".wb-layout [data-layout='tabs']").click()
    page.get_by_role("button", name="Area code", exact=True).click()
    page.get_by_role("button", name="Files", exact=True).click()
    page.get_by_role("button", name="Area code", exact=True).click()
    assert selection(page, "area") == "urban"
    page.locator(".wb-layout [data-layout='long']").click()
    page.locator("#next_data").click()
    idle(page)
    assert selection(page, "area") == "urban"
    assert selection(page, "boundary_id") == "region"
    assert selection(page, "area_means") == ["educ"]
    assert selection(page, "covariates") == ["educ", "educ_m0"]
    assert selection(page, "survey_hhsize") == ""

    page.locator("#go_data").click()
    idle(page)
    page.locator("#read_files").click()
    idle(page)
    assert selection(page, "area") == "urban"
    assert selection(page, "covariates") == ["educ", "educ_m0"]
    page.locator("#area_mode input[value='build']").check()
    page.locator("#ab_name").fill("location")
    page.locator("#ab_label_1").fill("first")
    page.locator("#ab_digits_1").fill("2")
    set_select(page, "ab_svy_1", "HID")
    set_select(page, "ab_cen_1", "HID")
    set_select(page, "ab_svy_2", "urban")
    page.locator("#next_data").click()
    idle(page)
    assert selection(page, "ab_svy_1") == "HID"
    assert selection(page, "ab_cen_1") == "HID"
    assert selection(page, "ab_svy_2") == "urban"
    page.locator("#go_data").click()
    idle(page)
    page.locator("#area_mode input[value='column']").check()
    idle(page)
    assert selection(page, "area") == "urban"
    with page.expect_download() as download:
        page.locator("#save_cfg").click()
    settings = yaml.safe_load(Path(download.value.path()).read_text(encoding="utf-8"))
    assert settings["area"] == "urban"
    assert settings["covariates"] == ["educ", "educ_m0"]

    census = Path(page.locator("#census_path").input_value())
    page.locator("#census_path").fill(str(Path(tmp) / "missing.csv"))
    page.locator("#read_files").click()
    idle(page)
    assert selection(page, "area") == "urban"
    assert selection(page, "covariates") == ["educ", "educ_m0"]
    assert "Previous column selections have been kept" in " ".join(
        page.locator(".shiny-notification").all_text_contents()
    )
    changed = Path(tmp) / "census.csv"
    pd.read_csv(census).drop(columns=["urban"]).to_csv(changed, index=False)
    page.locator("#census_path").fill(str(changed))
    page.locator("#read_files").click()
    idle(page)
    assert selection(page, "area") == ""
    assert selection(page, "covariates") == ["educ", "educ_m0"]
    assert "area: urban" in page.locator(".shiny-notification").all_text_contents()[-1]
    browser.close()

print("Step selection preservation passed")
