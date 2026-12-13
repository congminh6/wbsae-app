"""Load settings into the app (a file, or the Demo / Albania buttons), save them back, compare every field."""
import os, sys, time, yaml
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from wbsae_app.config import RunConfig
URL = os.environ.get("APP_URL", "http://127.0.0.1:8765/")
RUNS = Path(os.environ["WBSAE_APP_RUNS"])
SKIP = {"schema", "app_version"}
def idle(pg, t=120):
    time.sleep(0.5)
    for _ in range(t * 4):
        if not pg.evaluate("document.documentElement.classList.contains('shiny-busy')"): break
        time.sleep(0.25)
    time.sleep(0.8)
def norm(v):
    if isinstance(v, float) and v.is_integer(): return int(v)
    if isinstance(v, list): return [norm(x) for x in v]
    if isinstance(v, dict): return {k: norm(x) for k, x in v.items()}
    return v
def as_dict(path):
    return {k: norm(v) for k, v in RunConfig.load(path).to_dict().items() if k not in SKIP}
total = 0
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1360, "height": 900}, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(URL); pg.wait_for_selector("#load_cfg"); time.sleep(1)
    for item in sys.argv[1:]:
        pg.click("#go_start"); idle(pg)
        if item == "demo":
            pg.click("#demo_run"); idle(pg); time.sleep(2); idle(pg)
            from wbsae_app.demo import make_demo
            src = Path("/tmp/demo_src.yml"); make_demo(RUNS.parent / "demo_data").save(src)
        elif item == "albania":
            pg.click("#albania_run"); idle(pg); time.sleep(2); idle(pg)
            src = RUNS.parent / "examples" / "albania" / "albania_settings.yml"
        else:
            pg.fill("#load_path", item); pg.click("#load_cfg"); idle(pg); time.sleep(2); idle(pg)
            src = Path(item)
        for st in ("data", "vars", "model", "sim", "review"):
            pg.click(f"#go_{st}"); idle(pg)
        pg.click("#check_btn"); idle(pg, 300)
        status = pg.inner_text("#readiness_status")
        with pg.expect_download() as d: pg.click("#save_cfg")
        out = Path(os.environ.get("OUT", ".")) / Path(f"saved_{Path(str(item)).stem}.yml"); d.value.save_as(out)
        a, s = as_dict(src), as_dict(out)
        diffs = [(k, a.get(k), s.get(k)) for k in sorted(set(a) | set(s)) if a.get(k) != s.get(k)]
        print(f"== {item}: {len(a)} settings, {len(diffs)} differences; readiness: {status[:70]!r}")
        for k, x, y in diffs: print(f"   {k}: source={x!r}\n   {' ' * len(k)}  app   ={y!r}")
        total += len(diffs)
    print("console errors:", errs[:3])
sys.exit(total)
