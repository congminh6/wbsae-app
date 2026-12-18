"""Area codes: building them, naming their levels, and comparing them between survey and census.

The area code is a numeric hierarchical code, the same in both files, e.g. 10203 = prefix 1, province 02,
district 03. A level is the code without its last k digits ("digits dropped"): 0 = the areas themselves,
2 = provinces, 4 = the nation (one unit when the prefix is the same everywhere).

* Build: when the files hold the parts (province, district ...) in separate columns, the code is
  prefix * 10^D + part1 * 10^(D - d1) + ... + last part, the same arithmetic in both files and in the
  Python / R / Stata scripts (it equals zero-padding the parts and joining them as text).
* Levels: names and digits dropped (cfg.area_levels), the survey-representative level (cfg.rep_level) and
  the level of model groups (cfg.group_level).
* explain(): what the digits mean, units per level in census and survey (step 1).
* compare(): survey vs census level by level, children per parent unit, mismatched codes, and how much of
  the survey's welfare variance lies between units at each level (step 2, "Area codes").
"""
from __future__ import annotations

import html
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

MAX_PARTS = 4


# ---------------------------------------------------------------- building the code
def build_parts(build: Optional[dict]) -> List[dict]:
    if not build:
        return []
    return [p for p in build.get("parts", []) if p.get("survey") and p.get("census") and int(p.get("digits") or 0) > 0]


def build_digits(build: dict) -> int:
    return sum(int(p["digits"]) for p in build_parts(build))


def build_series(df: pd.DataFrame, build: dict, side: str) -> pd.Series:
    """The area code from the part columns of one file (side = "survey" or "census"); NA if a part is
    missing or does not fit its digits."""
    parts = build_parts(build)
    D = build_digits(build)
    prefix = int(build.get("prefix") or 0)
    code = pd.Series(prefix * 10 ** D, index=df.index, dtype="float64")
    bad = pd.Series(False, index=df.index)
    left = D
    for p in parts:
        d = int(p["digits"])
        left -= d
        v = pd.to_numeric(df[p[side]], errors="coerce")
        bad |= v.isna() | (v < 0) | (v >= 10 ** d) | (v != np.floor(v))
        code = code + v.fillna(0) * 10 ** left
    return code.where(~bad).round().astype("Int64")


def with_area(cfg, df: pd.DataFrame, side: str) -> pd.DataFrame:
    """The table as the model sees it: the built area code (cfg.area_build), survey codes translated by the
    crosswalk (cfg.crosswalk_path) and, for one of several separate models, only that model's units."""
    if getattr(cfg, "area_build", None) and build_parts(cfg.area_build) and \
            all(p[side] in df for p in build_parts(cfg.area_build)):
        df = df.copy()
        df[cfg.area] = build_series(df, cfg.area_build, side)
    if side == "survey" and getattr(cfg, "crosswalk_path", None) and cfg.area in df:
        m = crosswalk_map(cfg)
        df = df.copy()
        a = pd.to_numeric(df[cfg.area], errors="coerce")
        b = a.map(m).fillna(a)
        df[cfg.area] = b.astype("int64") if b.notna().all() else b
    sub = getattr(cfg, "subset", None)
    if sub and cfg.area in df:
        u = np.floor(pd.to_numeric(df[cfg.area], errors="coerce") / 10 ** int(sub["level"]))
        df = df[u.isin([float(x) for x in sub["units"]])].reset_index(drop=True)
    return df


def crosswalk_map(cfg) -> pd.Series:
    """{survey code: census code} from the crosswalk file."""
    from .data import read_table
    cw = read_table(cfg.crosswalk_path, cache=False)
    for c in (cfg.crosswalk_from, cfg.crosswalk_to):
        if not c or c not in cw:
            raise KeyError(f"crosswalk: column '{c}' not found in {cfg.crosswalk_path}")
    cw = cw[[cfg.crosswalk_from, cfg.crosswalk_to]].apply(pd.to_numeric, errors="coerce").dropna()
    dup = cw[cfg.crosswalk_from].duplicated(keep=False)
    if dup.any():
        raise ValueError(f"crosswalk: survey code {int(cw.loc[dup, cfg.crosswalk_from].iloc[0])} has more than one "
                         "census code")
    return pd.Series(cw[cfg.crosswalk_to].to_numpy(), index=cw[cfg.crosswalk_from].to_numpy())


def build_problems(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> List[str]:
    out = []
    b = cfg.area_build
    for side, df in (("survey", svy), ("census", cen)):
        for p in build_parts(b):
            if p[side] not in df:
                out.append(f"{side}: column '{p[side]}' ({p.get('label') or 'part'}) not found")
                continue
            v = pd.to_numeric(df[p[side]], errors="coerce")
            n_big = int((v >= 10 ** int(p["digits"])).sum())
            if n_big:
                out.append(f"{side}: '{p[side]}' ({p.get('label') or 'part'}) has {n_big:,} values with more than "
                           f"{p['digits']} digit(s), e.g. {int(v[v >= 10 ** int(p['digits'])].iloc[0])}")
            n_na = int(v.isna().sum())
            if n_na:
                out.append(f"{side}: '{p[side]}' has {n_na:,} missing or non-numeric values (no area code)")
    return out


# ---------------------------------------------------------------- levels
def levels(cfg) -> List[dict]:
    """[{"name", "drop"}] from fine to coarse; defaults from the built code or the aggregation levels."""
    lv = [dict(name=str(x.get("name") or ""), drop=int(x["drop"])) for x in (cfg.area_levels or [])]
    if not lv and build_parts(cfg.area_build):
        parts = build_parts(cfg.area_build)
        drop = 0
        for p in reversed(parts):
            lv.append({"name": p.get("label") or f"part {len(lv) + 1}", "drop": drop})
            drop += int(p["digits"])
        lv.append({"name": "national", "drop": drop})
    if not lv:
        lv = [{"name": "", "drop": int(a)} for a in sorted(set([0] + list(cfg.aggids)))]
    lv = sorted({x["drop"]: x for x in lv}.values(), key=lambda x: x["drop"])
    return lv


def level_label(cfg, k: int, plural: bool = True) -> str:
    """'district' for a named level, else the generic description."""
    for x in levels(cfg) if cfg is not None else []:
        if x["drop"] == int(k) and x["name"]:
            return x["name"]
    if int(k) == 0:
        return "Areas" if plural else "Area"
    return f"Area code without last {int(k)} digit(s)"


def level_choices(cfg, ks=None) -> Dict[str, str]:
    ks = [x["drop"] for x in levels(cfg)] if ks is None else ks
    return {str(k): (f"{level_label(cfg, k)} (code without last {k} digit(s))" if k and level_label(cfg, k)
                     != f"Area code without last {int(k)} digit(s)" else level_label(cfg, k)) for k in ks}


def unit(code: pd.Series, k: int) -> pd.Series:
    return (code.astype("float64") // 10 ** int(k))


# ---------------------------------------------------------------- explain (step 1)
def code_length(codes: pd.Series) -> Optional[int]:
    c = pd.to_numeric(codes, errors="coerce").dropna()
    if c.empty:
        return None
    n = c.astype("int64").astype(str).str.len()
    return int(n.mode().iloc[0])


def explain(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> dict:
    """Digit layout, an example code, and units per level in census and survey."""
    sa = pd.to_numeric(svy[cfg.area], errors="coerce") if cfg.area in svy else pd.Series(dtype=float)
    ca = pd.to_numeric(cen[cfg.area], errors="coerce") if cfg.area in cen else pd.Series(dtype=float)
    L = code_length(ca) or code_length(sa) or 0
    lens = pd.concat([sa.dropna(), ca.dropna()]).astype("int64").astype(str).str.len()
    lv = levels(cfg)
    rows = []
    for x in lv:
        k = x["drop"]
        cu, su = set(unit(ca.dropna(), k)), set(unit(sa.dropna(), k))
        rows.append({"level": x["name"] or level_label(cfg, k), "drop": k, "census_units": len(cu),
                     "survey_units": len(su), "in_both": len(cu & su), "survey_only": len(su - cu),
                     "census_only": len(cu - su),
                     "survey_households_per_unit": float(pd.Series(unit(sa.dropna(), k)).value_counts().median())
                     if len(su) else np.nan})
    example = int(ca.dropna().iloc[0]) if len(ca.dropna()) else (int(sa.dropna().iloc[0]) if len(sa.dropna()) else None)
    return {"length": L, "lengths": sorted(lens.unique().tolist()) if len(lens) else [], "example": example,
            "levels": lv, "table": pd.DataFrame(rows),
            "missing": {"survey": int(sa.isna().sum()), "census": int(ca.isna().sum())}}


def digits_svg(cfg, info: dict) -> str:
    """The example code as digit boxes, coloured by level, with the unit at each level."""
    ex, L = info["example"], info["length"]
    if ex is None or not L:
        return ""
    s = str(ex).zfill(L)
    lv = [x for x in info["levels"] if x["drop"] <= L]
    drops = sorted({x["drop"] for x in lv} | {L})
    # segment i covers the digits removed between drop[i] and drop[i+1] (counted from the right)
    palette = ["#123a7a", "#2f6db3", "#5aa0d8", "#8cc3e8", "#b9dcf2", "#d9ecf7"]
    seg_of = {}
    for i in range(len(drops) - 1):
        for pos in range(L - drops[i + 1], L - drops[i]):
            seg_of[pos] = i
    name_of = {x["drop"]: (x["name"] or level_label(cfg, x["drop"])) for x in lv}
    bw, gap, top = 34, 4, 18
    W = max(420, L * (bw + gap) + 260)
    p = []
    for pos, ch in enumerate(s):
        i = seg_of.get(pos, len(drops) - 1)
        col = palette[i % len(palette)] if pos in seg_of else "#9aa4b0"
        x = 10 + pos * (bw + gap)
        p.append(f'<rect x="{x}" y="{top}" width="{bw}" height="{bw}" rx="4" fill="{col}"/>'
                 f'<text x="{x + bw / 2}" y="{top + 23}" font-size="17" font-weight="600" fill="#fff" '
                 f'text-anchor="middle">{ch}</text>')
    # brackets: which digits identify each level's units
    y = top + bw + 14
    for j, k in enumerate(sorted(name_of)):
        keep = L - k
        if keep <= 0:
            continue
        x1, x2 = 10, 10 + keep * (bw + gap) - gap
        yy = y + j * 18
        unitv = s[:keep]
        p.append(f'<line x1="{x1}" y1="{yy}" x2="{x2}" y2="{yy}" stroke="#5f6b7a"/>'
                 f'<line x1="{x2}" y1="{yy - 4}" x2="{x2}" y2="{yy}" stroke="#5f6b7a"/>'
                 f'<text x="{x2 + 8}" y="{yy + 4}" font-size="11.5" fill="#1c2530">'
                 f'{html.escape(name_of[k])}: <tspan font-weight="600">{unitv}</tspan>'
                 f'{"" if k == 0 else f" (code without last {k} digit(s))"}</text>')
    H = y + 18 * len(name_of) + 6
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px" '
            f'role="img" aria-label="Area code digits">' + "".join(p) + "</svg>")


# ---------------------------------------------------------------- compare (step 2)
def _wvar_share(y: np.ndarray, w: np.ndarray, g: np.ndarray) -> float:
    """Weighted share of the variance of y between groups g (ANOVA R2)."""
    ok = np.isfinite(y) & np.isfinite(w) & pd.notna(g)
    y, w, g = y[ok], w[ok], g[ok]
    if y.size < 3 or w.sum() <= 0:
        return np.nan
    m = np.average(y, weights=w)
    tot = float(np.sum(w * (y - m) ** 2))
    df = pd.DataFrame({"g": g, "w": w, "wy": w * y})
    s = df.groupby("g").agg(w=("w", "sum"), wy=("wy", "sum"))
    between = float(np.sum(s["w"] * (s["wy"] / s["w"] - m) ** 2))
    return between / tot if tot > 0 else np.nan


def compare(cfg, svy: pd.DataFrame, cen: pd.DataFrame) -> dict:
    """Survey vs census area codes at every level, children per parent unit, location effects."""
    from .methods import on_log_scale
    sa = pd.to_numeric(svy[cfg.area], errors="coerce")
    ca = pd.to_numeric(cen[cfg.area], errors="coerce")
    cw = cen["_wbsae_pw"].astype(float) if "_wbsae_pw" in cen else pd.Series(1.0, index=cen.index)
    sw = svy[cfg.survey_weight].astype(float) if cfg.survey_weight and cfg.survey_weight in svy \
        else pd.Series(1.0, index=svy.index)
    psu = svy[cfg.survey_cluster] if cfg.survey_cluster and cfg.survey_cluster in svy else None
    y = None
    if cfg.welfare in svy:
        y = svy[cfg.welfare].astype(float)
        if not (cfg.welfare_log or on_log_scale(cfg)):
            y = np.log(y.where(y > 0))
    lv = levels(cfg)
    rows, mism = [], []
    prev_share = 0.0
    for x in sorted(lv, key=lambda v: -v["drop"]):          # coarse to fine, for "within the level above"
        k = x["drop"]
        cu, su = unit(ca, k), unit(sa, k)
        cs, ss = set(cu.dropna()), set(su.dropna())
        share = _wvar_share(y.to_numpy(), sw.to_numpy(), su.to_numpy()) if y is not None else np.nan
        r = {"level": x["name"] or level_label(cfg, k), "drop": k, "census_units": len(cs), "survey_units": len(ss),
             "in_both": len(cs & ss), "survey_only (code mismatch)": len(ss - cs),
             "census_only (not sampled)": len(cs - ss),
             "survey_households_per_unit (median)": float(su.value_counts().median()) if ss else np.nan,
             "welfare_variance_between_units_%": 100 * share if np.isfinite(share) else np.nan,
             "added_by_this_level_%": 100 * (share - prev_share) if np.isfinite(share) else np.nan}
        if psu is not None and ss:
            r["survey_psus_per_unit (median)"] = float(pd.DataFrame({"u": su, "p": psu}).groupby("u")["p"]
                                                       .nunique().median())
        rows.append(r)
        prev_share = share if np.isfinite(share) else prev_share
        for u in sorted(ss - cs)[:50]:
            mism.append({"level": r["level"], "drop": k, "unit": int(u),
                         "survey_households": int((su == u).sum())})
    table = pd.DataFrame(rows).sort_values("drop").reset_index(drop=True)
    # children per parent: the representative level (or the next level up) against the level below it
    drops = sorted(x["drop"] for x in lv)
    parent = cfg.rep_level if cfg.rep_level in drops and cfg.rep_level != drops[0] else \
        (drops[1] if len(drops) > 1 else None)
    child = max([d for d in drops if d < parent], default=None) if parent is not None else None
    per = pd.DataFrame()
    if parent is not None and child is not None:
        c = pd.DataFrame({"parent": unit(ca, parent), "child": unit(ca, child), "pop": cw})
        s = pd.DataFrame({"parent": unit(sa, parent), "child": unit(sa, child)})
        cc = c.groupby("parent").agg(census_units=("child", "nunique"), census_population=("pop", "sum"))
        sc = s.groupby("parent").agg(survey_units=("child", "nunique"), survey_households=("child", "size"))
        per = cc.join(sc, how="outer").fillna(0).reset_index()
        per["parent"] = per["parent"].astype("int64")
        per["survey_units_%_of_census"] = np.where(per["census_units"] > 0,
                                                   100 * per["survey_units"] / per["census_units"], np.nan)
        per = per.rename(columns={"parent": level_label(cfg, parent, False)})
    notes = []
    if not table.empty:
        coarse = table[table["drop"] == table["drop"].max()]
        top = table[table["drop"] == max([d for d in drops if d > 0], default=0)]
        if (table["survey_only (code mismatch)"] > 0).any():
            bad = table[table["survey_only (code mismatch)"] > 0]
            notes.append(("err", "Survey codes not found in the census at: " + ", ".join(
                f"{r.level} ({int(r['survey_only (code mismatch)'])})" for _, r in bad.iterrows()) +
                ". Codes must mean the same in both files: check how the codes were built."))
        first_admin = table[table["drop"] == max([d for d in drops if d > 0 and
                                                   table.loc[table['drop'] == d, 'census_units'].iloc[0] > 1],
                                                  default=-1)]
        if not first_admin.empty:
            r = first_admin.iloc[0]
            if r["census_units"] == r["survey_units"] == r["in_both"]:
                notes.append(("ok", f"{r['level']}: the same {int(r['census_units'])} units in both files."))
            else:
                notes.append(("warn", f"{r['level']}: {int(r['census_units'])} units in the census, "
                                      f"{int(r['survey_units'])} in the survey. The top administrative level is "
                                      "usually identical in both sources."))
        fine = table[table["drop"] == 0].iloc[0]
        if fine["census_only (not sampled)"] > 0:
            notes.append(("info", f"{fine['level']}: {int(fine['census_only (not sampled)'])} of "
                                  f"{int(fine['census_units'])} census units have no survey households; their "
                                  "estimates come from the census covariates alone (no area effect)."))
        del coarse, top
    return {"table": table, "per_parent": per, "mismatch": pd.DataFrame(mism), "notes": notes,
            "parent": parent, "child": child}
