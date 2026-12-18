"""End-to-end browser test of the wbsae app: every step, button, output, results part and download,
for the demo (national model) and the Albania example (separate models by group, built area code,
settings round trip). Records failures and continues; exit code = number of failures."""
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = os.environ.get("APP_URL", "http://127.0.0.1:8765/")
SHOTS = Path(os.environ.get("SHOTS", "/tmp/e2e"))
SHOTS.mkdir(parents=True, exist_ok=True)
fails, notes, console = [], [], []


def ok(name, cond, detail=""):
    if cond:
        notes.append(f"ok   {name}")
    else:
        fails.append(f"FAIL {name}: {detail}")
        print(f"FAIL {name}: {detail}", flush=True)


def idle(pg, t=120):
    time.sleep(0.4)
    for _ in range(t * 4):
        busy = pg.evaluate("document.documentElement.classList.contains('shiny-busy') || "
                           "!!document.querySelector('.shiny-notification-progress, .progress-bar')")
        if not busy:
            break
        time.sleep(0.25)
    time.sleep(0.5)


def text(pg, id_):
    loc = pg.locator(f"#{id_}")
    return loc.inner_text() if loc.count() else ""


def errors_in(pg, id_):
    t = text(pg, id_)
    bad = [w for w in ("Traceback", "Error:", "error occurred", "KeyError", "TypeError", "ValueError",
                       "AttributeError", "NameError") if w in t]
    return bad, t


def check_out(pg, id_, must=None, name=None):
    bad, t = errors_in(pg, id_)
    ok(name or f"output {id_}", not bad and (must is None or must in t) and t.strip() != "",
       f"errors={bad} must={must!r} text={t[:300]!r}")
    return t


def shiny_errors(pg):
    return pg.evaluate("Array.from(document.querySelectorAll('.shiny-output-error')).filter(e => "
                       "!e.classList.contains('shiny-output-error-silent') && e.offsetParent !== null)"
                       ".map(e => e.id + ': ' + e.innerText.slice(0, 200))")


def go(pg, step):
    pg.click(f"#go_{step}")
    idle(pg)
    errs = shiny_errors(pg)
    ok(f"step {step}: no output errors", not errs, errs)


def download(pg, id_, minsize=50):
    try:
        with pg.expect_download(timeout=120000) as d:
            pg.click(f"#{id_}")
        p = SHOTS / f"dl_{id_}_{d.value.suggested_filename}"
        d.value.save_as(p)
        ok(f"download {id_}", p.stat().st_size >= minsize, f"{p.stat().st_size} bytes")
        return p
    except Exception as e:  # noqa: BLE001
        ok(f"download {id_}", False, str(e)[:200])


def setsel(pg, id_, v):
    pg.evaluate(f"(() => {{ const e = document.getElementById({id_!r}); if (e.selectize) e.selectize.setValue({v!r}); "
                f"else {{ e.value = {v!r}; e.dispatchEvent(new Event('change', {{bubbles: true}})); }} }})()")
    idle(pg)


def click(pg, id_, t=300):
    pg.locator(f"#{id_}").scroll_into_view_if_needed()
    pg.click(f"#{id_}")
    idle(pg, t)


def run_and_wait(pg, label):
    go(pg, "run")
    click(pg, "run_btn")
    t0 = time.time()
    while time.time() - t0 < 900:
        t = text(pg, "run_panel")
        if "completed" in t or "failed" in t.lower():
            break
        time.sleep(1)
    t = text(pg, "run_panel")
    ok(f"{label}: run finished", "completed" in t, t[:600])
    pg.screenshot(path=str(SHOTS / f"{label}_run.png"), full_page=True)
    return "completed" in t


def results_all(pg, label):
    go(pg, "results")
    time.sleep(2)
    idle(pg)
    for o, must in (("results_head", None), ("rep_view", "95%"), ("kpis", None), ("chart", None),
                    ("direct_view", None)):
        check_out(pg, o, must, f"{label}: results {o}")
    # every indicator x level for chart and map
    inds = pg.eval_on_selector_all("#res_ind option", "e => e.map(o => o.value)")
    lvls = pg.eval_on_selector_all("#res_level option", "e => e.map(o => o.value)")
    ok(f"{label}: indicators listed", len(inds) >= 2, inds)
    for ind in inds:
        for lv in lvls:
            setsel(pg, "res_ind", ind)
            setsel(pg, "res_level", lv)
            for meas in ("estimate", "cv", "number"):
                pg.check(f"input[name=map_measure][value={meas}]")
                idle(pg)
                errs = shiny_errors(pg)
                ok(f"{label}: {ind} L{lv} {meas} no errors", not errs, errs)
            check_out(pg, "chart", None, f"{label}: chart {ind} L{lv}")
    pg.screenshot(path=str(SHOTS / f"{label}_results.png"), full_page=True)
    for d in ("dl_csv", "dl_xlsx", "dl_full", "dl_report", "dl_report_docx", "dl_scripts", "dl_all", "dl_map"):
        if pg.locator(f"#{d}").count():
            download(pg, d)
    # compare runs
    if pg.locator("#rc_refresh").count():
        click(pg, "rc_refresh")
        runs = pg.eval_on_selector_all("#rc_runs option", "e => e.map(o => o.value)")
        if len(runs) >= 2:
            pg.evaluate(f"document.getElementById('rc_runs').selectize.setValue({runs[:2]!r})")
            idle(pg, 120)
            check_out(pg, "rc_view", None, f"{label}: compare runs")
            download(pg, "dl_rc")


def model_tools(pg, label):
    click(pg, "fit_btn", 300)
    check_out(pg, "fit_view", None, f"{label}: model check")
    if pg.locator("#select_btn").count():
        click(pg, "select_btn", 300)
        errs = shiny_errors(pg)
        ok(f"{label}: selection no errors", not errs, errs)
        if pg.locator("#apply_sel").count() and pg.locator("#apply_sel").is_visible():
            click(pg, "apply_sel")
        pg.keyboard.press("Escape")
        idle(pg)
    click(pg, "stab_btn", 300)
    check_out(pg, "stab_view", None, f"{label}: stability")
    click(pg, "lao_btn", 300)
    t = check_out(pg, "lao_view", "Twentile", f"{label}: assumption checks")
    ok(f"{label}: check figures", pg.locator("#lao_view svg").count() >= 6, pg.locator("#lao_view svg").count())
    click(pg, "sweep_btn", 600)
    check_out(pg, "sweep_view", "Box-Cox", f"{label}: compare transformations")


def review(pg, label):
    go(pg, "review")
    check_out(pg, "summary", None, f"{label}: summary")
    check_out(pg, "files_status", "(found)", f"{label}: files found")
    click(pg, "check_btn", 300)
    t = check_out(pg, "readiness_status", "no blocking errors", f"{label}: readiness")
    for lang in ("python", "r", "stata"):
        pg.click(f"a[data-value='{ {'python': 'Python', 'r': 'R', 'stata': 'Stata'}[lang] }']")
        time.sleep(0.4)
        code = text(pg, f"code_{lang}")
        ok(f"{label}: script {lang}", len(code) > 300 and "Traceback" not in code, code[:200])
        btn = pg.locator(f"#code_{lang}").locator("xpath=..").locator("button:has-text('Copy')")
        if btn.count():
            btn.first.click()
            time.sleep(0.3)
        download(pg, f"dl_code_{lang}", 200)
    pg.screenshot(path=str(SHOTS / f"{label}_review.png"), full_page=True)
    return "no blocking errors" in t


north_covs = []


def main():
    global north_covs
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1360, "height": 900}, accept_downloads=True)
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        pg = ctx.new_page()
        pg.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
        pg.goto(URL)
        pg.wait_for_selector("#demo_run", timeout=60000)
        time.sleep(1)
        # guides
        topics = pg.eval_on_selector_all("a[id^=help_]", "e => e.map(x => x.id)")
        for t in topics:
            pg.evaluate(f"document.getElementById('{t}').click()")
            time.sleep(0.6)
            ok(f"guide {t}", pg.locator(".modal-body").count() > 0 and len(pg.inner_text(".modal-body")) > 50)
            pg.keyboard.press("Escape")
            time.sleep(0.4)

        # ================= demo: national model, every tool =================
        L = "demo"
        click(pg, "demo_run")
        time.sleep(2)
        go(pg, "data")
        check_out(pg, "area_view", None, f"{L}: area code view")
        go(pg, "vars")
        check_out(pg, "area_cmp", "national", f"{L}: area codes survey vs census")
        check_out(pg, "groups_intro", "One national model", f"{L}: groups intro")
        click(pg, "cmp_btn", 300)
        check_out(pg, "cmp_view", "% diff", f"{L}: covariate comparison")
        for x in ("5%", "15%"):
            pg.locator("#cmp_view button", has_text=x).first.click()
            time.sleep(0.3)
        n = pg.evaluate("document.querySelectorAll('.cmp-pick:checked').length")
        ok(f"{L}: tick within 15%", n >= 1, n)
        go(pg, "model")
        pg.locator(".wb-layout [data-layout='tabs']").click()
        time.sleep(0.5)
        ok(f"{L}: model first sub-tab has Next label",
           pg.locator("#next_model").inner_text() == "Next: Model check",
           pg.locator("#next_model").inner_text())
        pg.locator("#next_model").click()
        time.sleep(0.5)
        ok(f"{L}: model Next visits second sub-tab",
           pg.locator("#next_model").inner_text() == "Next: Assumption checks",
           pg.locator("#next_model").inner_text())
        pg.locator("#next_model").click()
        time.sleep(0.5)
        ok(f"{L}: model last sub-tab Next goes to Indicators",
           pg.locator("#next_model").inner_text() == "Next: Indicators & simulation",
           pg.locator("#next_model").inner_text())
        pg.locator("#back_model").click()
        time.sleep(0.5)
        ok(f"{L}: model Back visits previous sub-tab",
           pg.locator("#back_model").inner_text() == "Back: Model check",
           pg.locator("#back_model").inner_text())
        pg.locator(".wb-layout [data-layout='long']").click()
        model_tools(pg, L)
        go(pg, "sim")
        pg.fill("#mcrep", "10")
        pg.fill("#bsrep", "5")
        pg.keyboard.press("Tab")
        idle(pg)
        if review(pg, L) and run_and_wait(pg, L):
            results_all(pg, L)
        download(pg, "save_cfg")

        # ================= Albania: groups, per-model settings =================
        L = "albania"
        go(pg, "start")
        click(pg, "albania_run")
        time.sleep(3)
        go(pg, "data")
        pg.select_option("#group_level", "2")
        idle(pg)
        go(pg, "vars")
        check_out(pg, "groups_view", None, f"{L}: groups table (one per unit)")
        pg.fill("#groups_text", "north: 101, 102, 103, 104\ncentre: 105, 106, 107, 108\nsouth: 109, 110, 111, 112")
        click(pg, "groups_apply")
        ok(f"{L}: 3 models", pg.eval_on_selector_all("#edit_model option", "e => e.length") == 4)
        check_out(pg, "groups_view", "census", f"{L}: groups table")
        pg.select_option("#edit_model", "0")
        idle(pg)
        covs = pg.evaluate("document.getElementById('covariates').selectize.getValue()")
        pg.evaluate(f"document.getElementById('covariates').selectize.setValue({covs[:7]!r})")
        idle(pg)
        check_out(pg, "edit_banner2", "Editing model north", f"{L}: banner")
        click(pg, "cmp_btn", 300)
        check_out(pg, "cmp_view", None, f"{L}: comparison for north")
        pg.select_option("#edit_model", "2")
        idle(pg)
        ok(f"{L}: south keeps own covariates",
           len(pg.evaluate("document.getElementById('covariates').selectize.getValue()")) == len(covs))
        pg.select_option("#edit_model", "0")
        idle(pg)
        ok(f"{L}: north kept its 7 covariates",
           len(pg.evaluate("document.getElementById('covariates').selectize.getValue()")) == 7)
        go(pg, "model")
        ok(f"{L}: step 3 shows north", pg.input_value("#edit_model3") == "0")
        pg.select_option("#transform", "bcox")
        idle(pg)
        model_tools(pg, L + "_north")
        north_covs = sorted(pg.evaluate("document.getElementById('covariates').selectize.getValue()"))
        pg.select_option("#edit_model3", "1")
        idle(pg)
        ok(f"{L}: step 2 follows step 3", pg.input_value("#edit_model") == "1")
        ok(f"{L}: centre transform unchanged", pg.input_value("#transform") != "bcox", pg.input_value("#transform"))
        go(pg, "sim")
        pg.fill("#mcrep", "10")
        pg.fill("#bsrep", "5")
        pg.keyboard.press("Tab")
        idle(pg)
        if review(pg, L):
            s = text(pg, "summary")
            ok(f"{L}: summary lists models", "north" in s and "south" in s and "Box-Cox" in s, s[-500:])
            py = text(pg, "code_python")
            ok(f"{L}: script has 3 model blocks", py.count("==== model ") == 3)
            if run_and_wait(pg, L):
                results_all(pg, L)
        cfgfile = download(pg, "save_cfg")

        # ================= load the saved grouped settings back =================
        L = "reload"
        if cfgfile:
            go(pg, "start")
            pg.fill("#load_path", str(cfgfile))
            click(pg, "load_cfg")
            time.sleep(2)
            go(pg, "vars")
            ok(f"{L}: groups restored", "north: 101, 102, 103, 104" in pg.input_value("#groups_text"),
               pg.input_value("#groups_text"))
            pg.select_option("#edit_model", "0")
            idle(pg)
            got = sorted(pg.evaluate("document.getElementById('covariates').selectize.getValue()"))
            ok(f"{L}: north covariates restored", got == north_covs, (got, north_covs))
            go(pg, "model")
            ok(f"{L}: north transform restored", pg.input_value("#transform") == "bcox", pg.input_value("#transform"))
            review(pg, L)

        # ================= built area code + one national model =================
        L = "built"
        go(pg, "data")
        pg.select_option("#group_level", "")
        idle(pg)
        pg.check("input[name=area_mode][value=build]")
        idle(pg)
        errs = shiny_errors(pg)
        ok(f"{L}: build mode shows without errors", not errs, errs)
        pg.check("input[name=area_mode][value=column]")
        idle(pg)

        # layouts
        for mode in ("tabs", "long"):
            loc = pg.locator(f".wb-layout [data-layout={mode}]")
            if loc.count():
                loc.first.click()
                time.sleep(0.8)
                ok(f"layout {mode}", not shiny_errors(pg))
        pg.screenshot(path=str(SHOTS / "end.png"), full_page=True)
        ok("browser console has no errors", not console, console[:5])
        b.close()
    print("\n".join(notes[-15:]))
    print(f"\n{len(notes)} ok, {len(fails)} failed")
    for f in fails:
        print(f)
    return len(fails)


if __name__ == "__main__":
    sys.exit(main())
