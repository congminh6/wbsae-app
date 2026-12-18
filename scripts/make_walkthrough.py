"""Generate a screen-by-screen walkthrough of the app using the Albania example.

Example:
    python scripts/make_walkthrough.py
    python scripts/make_walkthrough.py --video
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path


def idle(page, seconds: float = 0.8) -> None:
    time.sleep(seconds)
    page.wait_for_function(
        "() => !document.documentElement.classList.contains('shiny-busy')",
        timeout=120_000,
    )


def shot(page, shots: Path, name: str, label: str, instructions: str, check: str) -> dict:
    path = shots / f"{name}.png"
    page.screenshot(path=str(path), full_page=True)
    return {
        "name": label,
        "image": path.name,
        "instructions": instructions,
        "check": check,
    }


def markdown(rows: list[dict]) -> str:
    lines = [
        "# Small Area Estimation Studio walkthrough",
        "",
        "This guide follows the **Albania example** from data setup to results.",
        "",
    ]
    for i, row in enumerate(rows, 1):
        lines += [
            f"## {i}. {row['name']}",
            "",
            f"![{row['name']}](screenshots/{row['image']})",
            "",
            f"**Fill in or click:** {row['instructions']}",
            "",
            f"**Check before continuing:** {row['check']}",
            "",
        ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=os.environ.get("APP_URL", "http://127.0.0.1:8765"))
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parents[1] / "docs" / "walkthrough")
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed. Use the project dev environment:")
        print("  uv sync")
        print("  uv run python -m playwright install chromium")
        return 2

    shots = args.output / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    rows = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            accept_downloads=True,
            viewport={"width": 1360, "height": 900},
            record_video_dir=str(args.output) if args.video else None,
        )
        page = context.new_page()
        page.goto(args.url)
        page.wait_for_selector("#albania_run", timeout=120_000)

        rows.append(shot(page, shots, "01_start", "Start",
                         "Choose **Albania example**.",
                         "The landing page shows the Small Area Estimation Studio title and the example button."))
        page.locator("#albania_run").click()
        idle(page, 2)
        page.locator(".wb-layout [data-layout='tabs']").click()
        idle(page)

        page.locator("#go_data").click()
        idle(page)
        rows.append(shot(page, shots, "02_data_files", "Step 1 - Files",
                         "Confirm the survey, census and optional boundaries; press **Read the files**.",
                         "Both file names are found and the data row counts are shown."))

        page.get_by_role("button", name="Area code", exact=True).click()
        idle(page)
        rows.append(shot(page, shots, "03_area_code", "Step 1 - Area code",
                         "Confirm the area code and level names.",
                         "Survey and census units match and the level table is complete."))

        page.locator("#go_vars").click()
        idle(page)
        rows.append(shot(page, shots, "04_variables", "Step 2 - Variables",
                         "Confirm welfare, weights and covariates.",
                         "Welfare, area code and required weight selections are filled."))

        page.get_by_role("button", name="Compare survey and census", exact=True).click()
        idle(page)
        rows.append(shot(page, shots, "05_covariate_comparison", "Step 2 - Covariate comparison",
                         "Press **Compare covariates** and review flags.",
                         "The comparison table shows survey and census values."))

        page.locator("#go_model").click()
        idle(page)
        rows.append(shot(page, shots, "06_model_settings", "Step 3 - Model settings",
                         "Choose the method and welfare transformation.",
                         "The selected method is valid for the example data."))

        page.get_by_role("button", name="Model check", exact=True).click()
        idle(page)
        rows.append(shot(page, shots, "07_model_check", "Step 3 - Model check",
                         "Press **Fit model** and review coefficients and diagnostics.",
                         "A fitted model is shown without stale-model warnings."))

        page.get_by_role("button", name="Assumption checks", exact=True).click()
        idle(page)
        rows.append(shot(page, shots, "08_assumption_checks", "Step 3 - Assumption checks",
                         "Run normality, x'b and twentile checks.",
                         "The figures and readings load."))

        page.locator("#go_sim").click()
        idle(page)
        page.locator("#mcrep").fill("10")
        page.locator("#bsrep").fill("5")
        page.keyboard.press("Tab")
        idle(page)
        rows.append(shot(page, shots, "09_indicators", "Step 4 - Indicators and simulation",
                         "Confirm indicators, poverty lines and aggregation levels.",
                         "At least one poverty line and one aggregation level are selected."))

        page.locator("#go_review").click()
        idle(page)
        page.locator("#check_btn").click()
        idle(page, 2)
        rows.append(shot(page, shots, "10_review", "Step 5 - Review and readiness",
                         "Press **Check data readiness**.",
                         "The readiness screen has no blocking errors."))

        page.locator("#go_run").click()
        idle(page)
        page.locator("#run_btn").click()
        idle(page, 2)
        for _ in range(900):
            text = page.locator("#run_panel").inner_text() if page.locator("#run_panel").count() else ""
            if "completed" in text.lower() or "failed" in text.lower():
                break
            time.sleep(1)
        rows.append(shot(page, shots, "11_run", "Step 6 - Run",
                         "Press **Run model** and wait for completion.",
                         "The run finishes and no worker error is shown."))

        page.locator("#go_results").click()
        idle(page, 2)
        rows.append(shot(page, shots, "12_results", "Step 7 - Results",
                         "Review the headline, estimates, maps and downloads.",
                         "The headline card and estimates table are populated."))

        if args.video:
            page.close()
            context.close()
            browser.close()
            video = next(args.output.glob("*.webm"), None)
            if video:
                video.rename(args.output / "walkthrough.webm")
        else:
            context.close()
            browser.close()

    (args.output / "walkthrough.md").write_text(markdown(rows), encoding="utf-8")
    print(f"Wrote walkthrough to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
