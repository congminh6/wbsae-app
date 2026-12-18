"""The run report, structured as the Lao poverty map report, with readings written from the results.

1. Summary  2. Data  3. Comparability of survey and census  4. Model  5. Validation  6. Results
7. Appendix. Written as report.html (figures inline; print to PDF from the browser) and report.docx (the
same text and tables, without the figures, to edit in Word). Built by package.build from the same
tables as the workbook.
"""
from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

E = html.escape


def _pct(v, d=1):
    return "–" if v is None or not np.isfinite(v) else f"{100 * v:.{d}f}%"


def _num(v, d=2):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    if isinstance(v, float) and abs(v) < 1e-9:
        return "0"
    if isinstance(v, (int, np.integer)) or (isinstance(v, float) and float(v).is_integer() and abs(v) >= 100):
        return f"{v:,.0f}"
    return f"{v:,.{d}f}" if abs(v) >= 1 else f"{v:.{d + 1}g}"


class Doc:
    """Collects the report as blocks, written to HTML and to a minimal .docx."""

    def __init__(self, title: str):
        self.title = title
        self.blocks: List[tuple] = []

    def h(self, text, level=1):
        self.blocks.append(("h", level, text))

    def p(self, text, muted=False):
        self.blocks.append(("p", muted, text))

    def ul(self, items):
        items = [i for i in items if i]
        if items:
            self.blocks.append(("ul", items))

    def table(self, df: pd.DataFrame, fmt: Optional[Dict] = None, caption: str = "", max_rows: int = 60):
        if df is None or df.empty:
            return
        d = df.head(max_rows).copy()
        fmt = fmt or {}
        cells = [[str(c).replace("_%", " (%)").replace("_", " ") for c in d.columns]]
        for _, r in d.iterrows():
            row = []
            for c in d.columns:
                v = r[c]
                f = fmt.get(c)
                if f is not None:
                    try:
                        row.append(f(v))
                        continue
                    except Exception:  # noqa: BLE001
                        pass
                if isinstance(v, (float, np.floating)):
                    row.append(_num(float(v)))
                elif isinstance(v, (list, tuple)):
                    row.append(", ".join(map(str, v)))
                else:
                    row.append("" if v is None or (isinstance(v, float) and v != v) else str(v))
            cells.append(row)
        more = f"First {max_rows} of {len(df):,} rows; all in the workbook." if len(df) > max_rows else ""
        self.blocks.append(("table", cells, caption, more))

    def fig(self, svg: str, caption: str = ""):
        if svg:
            self.blocks.append(("fig", svg, caption))

    # ---- html
    def html(self, meta: str = "") -> str:
        out, n_t, n_f = [], 0, 0
        for b in self.blocks:
            if b[0] == "h":
                out.append(f"<h{b[1] + 1}>{E(b[2])}</h{b[1] + 1}>")
            elif b[0] == "p":
                out.append(f'<p{" class=m" if b[1] else ""}>{E(b[2])}</p>')
            elif b[0] == "ul":
                out.append("<ul>" + "".join(f"<li>{E(i)}</li>" for i in b[1]) + "</ul>")
            elif b[0] == "table":
                n_t += 1
                cells, cap, more = b[1], b[2], b[3]
                head = "".join(f"<th>{E(c)}</th>" for c in cells[0])
                body = "".join("<tr>" + "".join(f"<td>{E(c)}</td>" for c in r) + "</tr>" for r in cells[1:])
                out.append(f'<figure class="t">{f"<figcaption>Table {n_t}. {E(cap)}</figcaption>" if cap else ""}'
                           f"<table><tr>{head}</tr>{body}</table>{f'<p class=m>{E(more)}</p>' if more else ''}</figure>")
            elif b[0] == "fig":
                n_f += 1
                out.append(f'<figure class="f">{b[1]}{f"<figcaption>Figure {n_f}. {E(b[2])}</figcaption>" if b[2] else ""}'
                           "</figure>")
        css = ("body{font-family:system-ui,Segoe UI,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;"
               "color:#1c2530;line-height:1.45}h1{color:#123a7a}h2{color:#123a7a;border-bottom:2px solid #dde4ee;"
               "padding-bottom:.2rem;margin-top:2rem}h3{color:#1c2530;margin-top:1.4rem}p.m{color:#5f6b7a;"
               "font-size:.88rem}table{border-collapse:collapse;font-size:.82rem;margin:.3rem 0}td,th{padding:"
               ".25rem .5rem;border-bottom:1px solid #e5e9f0;text-align:left;vertical-align:top}th{background:"
               "#f3f6fb}figure{margin:1rem 0}figcaption{font-size:.85rem;color:#5f6b7a;margin:.3rem 0}"
               "figure.f svg{max-width:100%;height:auto}figure.t{overflow-x:auto}"
               "@media print{body{margin:0;max-width:none}h2{page-break-before:always}h2:first-of-type"
               "{page-break-before:auto}figure{page-break-inside:avoid}}")
        return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{E(self.title)}</title>'
                f"<style>{css}</style></head><body><h1>{E(self.title)}</h1>{meta}{''.join(out)}</body></html>")

    # ---- docx (text and tables; figures are in the HTML report and in figures/)
    def docx(self, path: Path) -> Path:
        x = lambda s: (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))  # noqa: E731

        def para(text, style=None, bold=False, size=None):
            ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
            rpr = ("<w:rPr>" + ("<w:b/>" if bold else "") + (f'<w:sz w:val="{size}"/>' if size else "")
                   + "</w:rPr>") if (bold or size) else ""
            return f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{x(text)}</w:t></w:r></w:p>'

        body = [para(self.title, "Title")]
        n_t, n_f = 0, 0
        for b in self.blocks:
            if b[0] == "h":
                body.append(para(b[2], f"Heading{b[1]}"))
            elif b[0] == "p":
                body.append(para(b[2], size=18 if b[1] else None))
            elif b[0] == "ul":
                body += [para("• " + i) for i in b[1]]
            elif b[0] == "table":
                n_t += 1
                cells, cap, more = b[1], b[2], b[3]
                if cap:
                    body.append(para(f"Table {n_t}. {cap}", bold=True, size=18))
                rows = []
                for i, r in enumerate(cells):
                    tcs = "".join(f'<w:tc><w:p><w:r><w:rPr>{"<w:b/>" if i == 0 else ""}<w:sz w:val="16"/></w:rPr>'
                                  f'<w:t xml:space="preserve">{x(c)}</w:t></w:r></w:p></w:tc>' for c in r)
                    rows.append(f"<w:tr>{tcs}</w:tr>")
                borders = "".join(f'<w:{s} w:val="single" w:sz="4" w:color="D0D7E2"/>'
                                  for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
                body.append(f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/>'
                            f"<w:tblBorders>{borders}</w:tblBorders></w:tblPr>{''.join(rows)}</w:tbl>")
                if more:
                    body.append(para(more, size=16))
            elif b[0] == "fig":
                n_f += 1
                body.append(para(f"[Figure {n_f}: {b[2]} – see report.html or the figures folder]", size=18))
        doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
               + "".join(body) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" '
               'w:bottom="1134" w:left="1134"/></w:sectPr></w:body></w:document>')
        styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                  '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                  '<w:sz w:val="21"/></w:rPr></w:rPrDefault></w:docDefaults>'
                  '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:b/>'
                  '<w:color w:val="123A7A"/><w:sz w:val="36"/></w:rPr></w:style>'
                  + "".join(f'<w:style w:type="paragraph" w:styleId="Heading{i}"><w:name w:val="heading {i}"/>'
                            f'<w:pPr><w:keepNext/><w:spacing w:before="{240 if i == 1 else 160}"/><w:outlineLvl '
                            f'w:val="{i - 1}"/></w:pPr><w:rPr><w:b/><w:color w:val="123A7A"/><w:sz w:val='
                            f'"{30 if i == 1 else 24}"/></w:rPr></w:style>' for i in (1, 2))
                  + '<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/></w:style></w:styles>')
        ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
              'wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/'
              'vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                'officeDocument" Target="word/document.xml"/></Relationships>')
        drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                 'styles" Target="styles.xml"/></Relationships>')
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", ct)
            z.writestr("_rels/.rels", rels)
            z.writestr("word/document.xml", doc)
            z.writestr("word/_rels/document.xml.rels", drels)
            z.writestr("word/styles.xml", styles)
        return path


# ---------------------------------------------------------------- readings
def _extremes(t: pd.DataFrame, col: str, share: bool, label_of) -> str:
    if t.empty or col not in t or len(t) < 3:
        return ""
    s = t.sort_values(col)
    lo, hi = s.iloc[0], s.iloc[-1]
    f = (lambda v: f"{100 * v:.1f}%") if share else (lambda v: f"{v:,.2f}")
    return (f"highest in {label_of(hi['Unit'])} ({f(hi[col])}) and lowest in {label_of(lo['Unit'])} "
            f"({f(lo[col])})")


def build(run_dir, cfg, est: pd.DataFrame, pre: dict, mp: dict, figs: Dict[str, str],
          rep: Optional[pd.DataFrame] = None, info: Optional[dict] = None) -> List[Path]:
    """Write report.html and report.docx into the run folder."""
    from . import areas, groups, results
    from .methods import METHODS, TRANSFORMS
    run_dir = Path(run_dir)
    lab = lambda k, plural=True: areas.level_label(cfg, k, plural)  # noqa: E731
    cols = results.indicator_columns(est)
    lv = results.levels(est)
    grouped = groups.is_grouped(cfg)
    fgt0 = next((c for c in cols if c.startswith("avg_fgt0")), None)
    main = fgt0 or ("Mean" if "Mean" in cols else next(iter(cols)))
    share = results.is_share(main)
    d = Doc(cfg.title or f"{APP_NAME} report")
    m = METHODS[cfg.method]
    from . import APP_NAME
    meta = (f'<p class="m">Produced with {E(APP_NAME)} {E(str((info or {}).get("app", "")))} '
            f'using wbsae {E(str((info or {}).get("wbsae", "")))}. Method: {E(m.label)}. '
            f'Generated from the run in {E(run_dir.name)}.</p>')
    d.p(f"Produced with {APP_NAME} {(info or {}).get('app', '')} using wbsae "
        f"{(info or {}).get('wbsae', '')}. Method: {m.label}.", muted=True)
    rep_k = cfg.rep_level if (cfg.rep_level is not None and cfg.rep_level in lv) else None
    top = max(lv)

    # 1. summary
    d.h("1. Summary")
    bullets = []
    h = results.headline(est, main)
    if share:
        bullets.append(f"{cols[main]}: {100 * h['value']:.1f}% of the {h['population']:,.0f} people in the census, "
                       f"about {h['value'] * h['population']:,.0f} poor people.")
    else:
        bullets.append(f"{cols[main]}: {h['value']:,.2f}.")
    if "Mean" in cols and main != "Mean":
        bullets.append(f"Mean welfare: {results.headline(est, 'Mean')['value']:,.2f}.")
    for k in ([rep_k] if rep_k is not None else []) + [min(lv)]:
        t = est[est["level"] == k]
        ex = _extremes(t, main, share, lambda u: f"{lab(k, False)} {int(u)}")
        if ex:
            bullets.append(f"By {lab(k, False)}: {ex}.")
    fine = est[est["level"] == min(lv)]
    s = results.se(fine, main)
    if s is not None:
        cv = s / fine[main].where(fine[main] != 0)
        bullets.append(f"Precision at the finest level ({lab(min(lv))}): median coefficient of variation "
                       f"{100 * cv.median():.0f}%; {int((cv > 0.3).sum())} of {len(fine)} units above 30%.")
    if rep is not None and not rep.empty:
        bullets += results.rep_summary(rep[rep["column"] == main]) if main in set(rep["column"]) else []
    bullets.append("One national model." if not grouped else
                   f"{len(cfg.models)} separate models by {lab(cfg.group_level, False)}, recombined.")
    d.ul(bullets)

    # 2. introduction
    d.h("2. Introduction")
    d.p("This report summarizes a small area estimation (SAE) analysis that combines a household survey "
        "with a census to produce poverty and welfare estimates for local areas. SAE uses the survey to "
        "model welfare and the census to distribute predictions across people and places.")

    # 3. data
    d.h("3. Data")
    ac = pre.get("area_cmp")
    d.p(f"Survey: {cfg.survey_path}. Census: {cfg.census_path} (one row per {cfg.census_rows}). Welfare: "
        f"{cfg.welfare}{' (in logs)' if cfg.welfare_log else ''}. Area code: {cfg.area}"
        + (" built from " + " + ".join(p["label"] or "part" for p in areas.build_parts(cfg.area_build))
           if cfg.area_build else "") + ".")
    if ac:
        d.ul([n for _, n in ac.get("notes", [])])
        t = ac["table"].copy()
        d.table(t, caption="Area codes by level: units in the census and the survey, and the share of the variance "
                           "of log welfare between units (location effects)")
        if "welfare_variance_between_units_%" in t and len(t) > 1:
            rows = t[t["census_units"] > 1].sort_values("drop", ascending=False)
            parts = []
            for i, (_, r) in enumerate(rows.iterrows()):
                if i == 0:
                    parts.append(f"{r['welfare_variance_between_units_%']:.1f}% lies between {r['level']} units")
                else:
                    parts.append(f"{r['level']} units within them add {r['added_by_this_level_%']:.1f} points "
                                 f"({r['welfare_variance_between_units_%']:.1f}% in all)")
            if parts:
                d.p("Location effects: of the variance of log welfare in the survey, " + "; ".join(parts) + ". "
                    "The larger the share at a level, the more area means or separate models at that level help.")
    if grouped and "groups" in pre:
        d.table(pre["groups"], caption="Models: units, survey households and census population",
                fmt={"census_population": lambda v: f"{v:,.0f}"})

    # 4. comparability
    d.h("4. Comparability of survey and census")
    cmp = pre.get("cmp", {})
    if "all" in cmp:
        a = cmp["all"]
        a = a[a["domain"] == "All"] if "domain" in a else a
        flagged = a[a["flags"].astype(str).str.len() > 0] if "flags" in a else a.iloc[0:0]
        d.p(f"{len(a)} variables in both files were compared (means, distributions, census values outside the "
            f"survey's range). {len(flagged)} differ more than survey sampling error explains"
            + (": " + ", ".join(flagged["variable"].head(25)) + "." if len(flagged) else "."))
    if "model" in cmp:
        mm = cmp["model"]
        mm = mm[mm["domain"] == "All"] if "domain" in mm else mm
        keep = [c for c in ("variable", "kind", "mean_survey", "mean_census", "pct_diff", "std_diff", "flags")
                if c in mm]
        d.table(mm[keep], caption="Model covariates: survey and census means (Lao Appendix 1)",
                fmt={"flags": lambda v: v if isinstance(v, str) else ", ".join(v or [])})
    elif grouped:
        d.p("Each model compared its covariates on its own data: see models/<model>/results_full.xlsx.")

    # 5. method
    d.h("5. Method")
    d.p(f"Method: {m.label}. Welfare {'in logs' if cfg.welfare_log else 'in levels'}; transformation: "
        f"{TRANSFORMS.get(cfg.transform, cfg.transform) if not grouped else 'per model'}.")
    if mp:
        js = mp["json"]
        d.ul([f"R² {js['r2']:.2f} with {js['k']} covariates on {js['n']:,} households in {js['n_areas']} areas"
              + (" (below about 0.35 estimates tend to be poor)." if js["r2"] < 0.35 else "."),
              f"Area effects hold {100 * js['area_share']:.1f}% of the residual variance"
              + (" (large: area means of census variables would reduce it)." if js["area_share"] > 0.1 else "."),
              js.get("normality_reading", ""), js.get("xb_reading", ""), js.get("twentile_reading", "")]
             + list(mp.get("hints", [])) + list(mp.get("warnings", [])))
        d.table(mp["coef"], caption="Coefficients of the welfare model (GLS) (Lao Appendix 2)",
                fmt={"p": lambda v: f"{v:.3f}", "vif": lambda v: "" if v != v else f"{v:.1f}"})
        d.table(mp["assumptions"].drop(columns=[c for c in ("jarque_bera",) if c in mp["assumptions"]]),
                caption="Assumptions")
        if "stability_summary" in mp:
            d.table(mp["stability_summary"], caption="Stability: refits without a tenth of the areas at a time")
    if "checks" in pre:
        ck = pre["checks"]
        d.h("Model checks", 2)
        d.table(ck["normality"][["variable", "n", "skew", "kurt", "shapiro_w", "shapiro_p", "reading"]],
                caption="Normality (Shapiro-Wilk on at most 5,000 values)")
        for name, cap in (("check_density_welfare.svg", "Welfare on the model scale: density with the normal curve"),
                          ("check_density_residuals.svg", "Household residuals: density with the normal curve"),
                          ("check_pp_residuals.svg", "Household residuals: P-P plot"),
                          ("check_qq_residuals.svg", "Household residuals: Q-Q plot")):
            d.fig(figs.get(name, ""), cap)
        if "xb" in ck:
            d.p(ck["xb"]["summary"]["reading"])
            d.fig(figs.get("check_xb_by_quantile.svg", ""), "Linear prediction by 100 quantiles, survey vs census")
        d.p(ck["twentile_summary"]["reading"])
        d.fig(figs.get("check_twentile_pp.svg", ""), "Twentile check, percentage points")
    if grouped:
        rows = []
        import json
        for i, mdl in enumerate(cfg.models):
            p = run_dir / "models" / groups.slug(mdl["name"], i) / "model.json"
            if p.exists():
                js = json.loads(p.read_text(encoding="utf-8"))
                rows.append({"model": mdl["name"], "transformation": TRANSFORMS.get(mdl.get("transform", "none")),
                             "households": js.get("n"), "areas": js.get("n_areas"), "covariates": js.get("k"),
                             "R2": js.get("r2"), "area share": js.get("area_share"),
                             "twentile gap (pts)": js.get("twentile_mean_abs_pp"),
                             "reading": " ".join(x for x in (js.get("normality_reading", ""),
                                                             js.get("twentile_reading", "")) if x)})
        if rows:
            d.table(pd.DataFrame(rows), caption="Models: fit and checks (each model's workbook and report have the "
                                                "details)", fmt={"R2": lambda v: f"{v:.2f}",
                                                                 "area share": lambda v: f"{100 * v:.1f}%",
                                                                 "twentile gap (pts)": lambda v: f"{v:.1f}"})

    # 6. validation
    d.h("6. Validation")
    if rep is not None and not rep.empty:
        d.p("The model takes its welfare distribution from the survey; where the survey is representative its own "
            "estimates are reliable, so the model should agree with them there.")
        d.ul(results.rep_summary(rep))
        g = rep[rep["column"] == main]
        keep = ["level_name", "Unit", "n_survey", "direct", "direct_lo", "direct_hi", "model", "inside"]
        fm = (lambda v: f"{100 * v:.1f}") if share else (lambda v: f"{v:,.2f}")
        d.table(g[keep], caption=f"{cols[main]}: survey (direct, 95% interval) and model"
                                 + (" (percent)" if share else ""),
                fmt={c: fm for c in ("direct", "direct_lo", "direct_hi", "model")} | {
                    "inside": lambda v: {True: "yes", False: "no"}.get(v, "–")})
        if rep_k is not None:
            d.fig(figs.get(f"survey_vs_model_{main}_L{rep_k}.svg", ""), f"{cols[main]} by {lab(rep_k, False)}: "
                  "survey and model")

    # 7. results
    d.h("7. Results")
    for k in lv:
        t = est[est["level"] == k]
        show = ["Unit"] + [c for c in ("nIndividuals",) if c in t] + [c for c in cols if c in t and not
                                                                     c.startswith("bm_")][:4]
        tt = t[show].copy()
        if fgt0:
            tt["number of poor"] = results.number_poor(t, fgt0)
            s = results.se(t, fgt0)
            if s is not None:
                tt["CV of poverty rate"] = (s / t[fgt0].where(t[fgt0] != 0)).to_numpy()
        tt = tt.sort_values(fgt0 or main, ascending=False) if len(tt) > 1 else tt
        fm = {c: (lambda v: f"{100 * v:.1f}") for c in show if results.is_share(c)}
        fm |= {"nIndividuals": lambda v: f"{v:,.0f}", "number of poor": lambda v: f"{v:,.0f}",
               "CV of poverty rate": lambda v: f"{100 * v:.0f}%"}
        d.h(f"{lab(k).capitalize() if not lab(k).startswith('Area') else lab(k)}", 2)
        d.table(tt, fmt=fm, max_rows=40 if k == min(lv) else 80,
                caption=f"Estimates by {lab(k, False)} (poverty measures in percent; sorted by "
                        f"{'the poverty rate' if fgt0 else cols[main]})")
        for meas, cap in (("estimate", ""), ("number", " – number of poor"), ("cv", " – coefficient of variation")):
            f = figs.get(f"map_{main}_L{k}_{meas}.svg")
            if f:
                d.fig(f, f"{cols[main]}{cap}, by {lab(k, False)}")

    # 8. conclusions
    d.h("8. Conclusions and recommendations")
    d.ul([
        "Prioritize further analysis and policy targeting in areas with high poverty rates and large numbers of poor people.",
        "Use coefficient-of-variation measures to distinguish relatively precise estimates from estimates that need caution.",
        "Repeat the model after improving covariates or data coverage if model checks identify instability or poor fit.",
    ])

    # 9. limitations
    d.h("9. Limitations")
    d.p("Results depend on the survey and census years, welfare definitions, area coverage, selected covariates "
        "and model assumptions. Model-based estimates do not replace the need for representative survey data "
        "and independent validation.")

    # 10. appendix
    d.h("10. Appendices")
    d.p("All tables are in results_full.xlsx (estimates at every level with standard errors, CVs and 95% intervals, "
        "covariate comparisons, model, checks); figures in figures/; Python, R and Stata scripts that reproduce the "
        "run in scripts/." + (" Each model's own workbook, report and scripts are in models/." if grouped else ""))
    d.p(f"Produced with {APP_NAME} {(info or {}).get('app', '')}.")

    d.h("11. References")
    d.ul([
        "World Bank/PovMap and small area estimation methodology.",
        "Corral, Molina and Nguyen (2021), poverty mapping methods implemented by wbsae.",
        "Elbers, Lanjouw and Lanjouw (2003); Molina and Rao (2010); Marhuenda et al. (2017).",
    ])
    out = [run_dir / "report.html", run_dir / "report.docx"]
    out[0].write_text(d.html(meta), encoding="utf-8")
    d.docx(out[1])
    return out
