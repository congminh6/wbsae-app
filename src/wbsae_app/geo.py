"""Area boundaries and choropleth maps, drawn as SVG (no GIS libraries).

Boundary files: GeoJSON (.geojson / .json), shapefile (.shp, or a .zip holding one). Coordinates
may be longitude/latitude or projected (metres); both are drawn as is, with longitudes scaled by
cos(latitude) so that maps in degrees keep their shape.

Codes in the boundary file can be at any level of the area code ("digits dropped"); finer
estimates cannot be mapped on coarser boundaries, coarser estimates are drawn on finer
boundaries by giving every polygon the value of its parent (which looks like a dissolved map).
"""
from __future__ import annotations

import html
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

Ring = List[Tuple[float, float]]

# ColorBrewer sequential schemes (5 classes)
PALETTES = {
    "estimate": ["#eff3ff", "#bdd7e7", "#6baed6", "#3182bd", "#08519c"],
    "cv": ["#feedde", "#fdbe85", "#fd8d3c", "#e6550d", "#a63603"],
}
MISSING = "#d9d9d9"


@dataclass
class Feature:
    props: dict
    polygons: List[List[Ring]]     # polygons -> rings (first = outer) -> points


_CACHE: Dict[Tuple[str, float], List[Feature]] = {}


def read_boundaries(path) -> List[Feature]:
    p = Path(str(path).strip().strip('"'))
    if not p.is_file():
        raise FileNotFoundError(f"boundary file not found: {p}")
    key = (str(p.resolve()), p.stat().st_mtime)
    if key in _CACHE:
        return _CACHE[key]
    ext = p.suffix.lower()
    if ext in (".geojson", ".json"):
        feats = _read_geojson(p)
    elif ext in (".shp", ".zip"):
        feats = _read_shapefile(p)
    else:
        raise ValueError(f"{p.name}: use a GeoJSON (.geojson) or shapefile (.shp or .zip) boundary file")
    if not feats:
        raise ValueError(f"{p.name}: no polygons found")
    _CACHE.clear()
    _CACHE[key] = feats
    return feats


def _geom_polygons(g: dict) -> List[List[Ring]]:
    if not g:
        return []
    t, c = g.get("type"), g.get("coordinates")
    if t == "Polygon":
        return [[[(float(x), float(y)) for x, y, *_ in ring] for ring in c]]
    if t == "MultiPolygon":
        return [[[(float(x), float(y)) for x, y, *_ in ring] for ring in poly] for poly in c]
    if t == "GeometryCollection":
        return [p for gg in g.get("geometries", []) for p in _geom_polygons(gg)]
    return []


def _read_geojson(p: Path) -> List[Feature]:
    d = json.loads(p.read_text(encoding="utf-8"))
    feats = d.get("features", []) if d.get("type") == "FeatureCollection" else [d]
    out = []
    for f in feats:
        polys = _geom_polygons(f.get("geometry") or {})
        if polys:
            out.append(Feature(dict(f.get("properties") or {}), polys))
    return out


def _read_shapefile(p: Path) -> List[Feature]:
    import shapefile  # pyshp
    out = []
    with shapefile.Reader(str(p)) as r:
        names = [f[0] for f in r.fields[1:]]
        for sr in r.iterShapeRecords():
            polys = _geom_polygons(sr.shape.__geo_interface__)
            if polys:
                out.append(Feature(dict(zip(names, list(sr.record))), polys))
    return out


def id_columns(feats: Sequence[Feature]) -> List[str]:
    """Properties that could hold a numeric area code (whole numbers in every feature)."""
    if not feats:
        return []
    out = []
    for k in feats[0].props:
        try:
            vals = [float(f.props.get(k)) for f in feats]
        except (TypeError, ValueError):
            continue
        if all(math.isfinite(v) and v == int(v) for v in vals):
            out.append(k)
    return out


def codes(feats: Sequence[Feature], id_col: str) -> List[Optional[int]]:
    out = []
    for f in feats:
        try:
            out.append(int(float(f.props.get(id_col))))
        except (TypeError, ValueError):
            out.append(None)
    return out


def to_level(code: Optional[int], boundary_level: int, level: int) -> Optional[int]:
    """Code of a boundary polygon at estimate `level` (digits dropped), or None if impossible."""
    if code is None or level < boundary_level:
        return None
    return code // (10 ** (level - boundary_level))


def match(feats, id_col: str, boundary_level: int, level: int, units: Sequence[int]) -> dict:
    """How estimates at `level` and boundary polygons match."""
    poly = {to_level(c, boundary_level, level) for c in codes(feats, id_col)} - {None}
    est = {int(u) for u in units}
    return {"matched": len(est & poly), "estimates": len(est), "polygons": len(poly),
            "no_polygon": sorted(est - poly)[:5], "n_no_polygon": len(est - poly),
            "no_estimate": sorted(poly - est)[:5], "n_no_estimate": len(poly - est)}


def breaks(values: Sequence[float], method: str = "quantile", k: int = 5) -> List[float]:
    v = np.asarray([x for x in values if x is not None and np.isfinite(x)], dtype=float)
    if v.size == 0:
        return []
    lo, hi = float(v.min()), float(v.max())
    if hi <= lo:
        return [lo, hi]
    if method == "equal":
        b = list(np.linspace(lo, hi, k + 1))
    else:
        b = list(np.unique(np.quantile(v, np.linspace(0, 1, k + 1))))
    return [float(x) for x in b]


def classify(v: float, b: List[float]) -> int:
    if len(b) < 2:
        return 0
    i = int(np.searchsorted(b, v, side="right")) - 1
    return min(max(i, 0), len(b) - 2)


def _project(feats: Sequence[Feature]):
    xs = [x for f in feats for poly in f.polygons for ring in poly for x, _ in ring]
    ys = [y for f in feats for poly in f.polygons for ring in poly for _, y in ring]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    geographic = -181 <= x0 and x1 <= 181 and -91 <= y0 and y1 <= 91
    k = math.cos(math.radians((y0 + y1) / 2)) if geographic else 1.0
    return x0, x1, y0, y1, k


def choropleth_svg(feats: Sequence[Feature], id_col: str, boundary_level: int, level: int,
                   values: Dict[int, float], fmt, title: str, measure: str = "estimate",
                   method: str = "quantile", tips: Optional[Dict[int, str]] = None,
                   out_of_sample: Optional[set] = None, width: int = 900) -> str:
    """SVG choropleth: polygons coloured by the value of their code at `level`."""
    x0, x1, y0, y1, k = _project(feats)
    w_geo, h_geo = max((x1 - x0) * k, 1e-12), max(y1 - y0, 1e-12)
    map_w = width - 190                                   # legend on the right
    s = map_w / w_geo
    map_h = h_geo * s
    if map_h > 640:                                       # tall countries: limit the height
        s *= 640 / map_h
        map_h = 640
    H = max(int(map_h) + 50, 260)
    pal = PALETTES.get(measure, PALETTES["estimate"])
    b = breaks(list(values.values()), method)
    tips = tips or {}
    out_of_sample = out_of_sample or set()

    def path(poly: List[Ring]) -> str:
        parts = []
        for ring in poly:
            pts, last = [], None
            for x, y in ring:
                p = (round((x - x0) * k * s, 1), round((y1 - y) * s + 30, 1))
                if p != last:                             # drop points closer than 0.1 px
                    pts.append(p)
                    last = p
            if len(pts) >= 3:
                parts.append("M" + "L".join(f"{a},{c}" for a, c in pts) + "Z")
        return "".join(parts)

    shapes, hatch = [], []
    for f, c in zip(feats, codes(feats, id_col)):
        u = to_level(c, boundary_level, level)
        v = values.get(u) if u is not None else None
        has = v is not None and np.isfinite(v)
        fill = pal[classify(v, b)] if has and len(b) >= 2 else (pal[2] if has else MISSING)
        d = "".join(path(poly) for poly in f.polygons)
        if not d:
            continue
        stroke = fill if level > boundary_level else "#ffffff"   # parents look dissolved
        tip = html.escape(tips.get(u, f"Unit {u}: {fmt(v) if has else 'no estimate'}"))
        shapes.append(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="0.6" '
                      f'fill-rule="evenodd"><title>{tip}</title></path>')
        if u in out_of_sample:
            hatch.append(f'<path d="{d}" fill="url(#oos)" stroke="none" pointer-events="none"/>')

    leg_x, leg = width - 175, []
    leg.append(f'<text x="{leg_x}" y="44" font-size="12" font-weight="600" fill="#1c2530">'
               f'{html.escape({"cv": "Coefficient of variation", "number": "Number of people"}.get(measure, "Estimate"))}</text>')
    for i in range(len(b) - 1):
        y = 56 + i * 24
        leg.append(f'<rect x="{leg_x}" y="{y}" width="18" height="16" fill="{pal[i]}" stroke="#bbb" stroke-width=".5"/>'
                   f'<text x="{leg_x + 26}" y="{y + 12}" font-size="11" fill="#333">'
                   f'{html.escape(fmt(b[i]))} – {html.escape(fmt(b[i + 1]))}</text>')
    y = 56 + max(len(b) - 1, 0) * 24
    leg.append(f'<rect x="{leg_x}" y="{y}" width="18" height="16" fill="{MISSING}"/>'
               f'<text x="{leg_x + 26}" y="{y + 12}" font-size="11" fill="#333">No estimate</text>')
    if out_of_sample:
        y += 24
        leg.append(f'<rect x="{leg_x}" y="{y}" width="18" height="16" fill="#fff" stroke="#bbb" stroke-width=".5"/>'
                   f'<rect x="{leg_x}" y="{y}" width="18" height="16" fill="url(#oos)"/>'
                   f'<text x="{leg_x + 26}" y="{y + 12}" font-size="11" fill="#333">Not in the survey</text>')
    leg.append(f'<text x="{leg_x}" y="{y + 40}" font-size="10" fill="#5f6b7a">'
               f'{"Quantile" if method == "quantile" else "Equal-interval"} classes</text>')
    defs = ('<defs><pattern id="oos" width="6" height="6" patternUnits="userSpaceOnUse" '
            'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#333" '
            'stroke-width="1" stroke-opacity=".45"/></pattern></defs>')
    head = f'<text x="0" y="18" font-size="14" font-weight="600" fill="#1c2530">{html.escape(title)}</text>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {H}" width="100%" role="img" '
            f'aria-label="{html.escape(title)}" style="background:#fff">{defs}{head}'
            f'<g>{"".join(shapes)}</g><g>{"".join(hatch)}</g>{"".join(leg)}</svg>')


def demo_boundaries(path, seed: int = 11) -> Path:
    """GeoJSON with 400 irregular areas matching the demo codes 1RRAA (40 regions x 10 areas)."""
    rng = np.random.default_rng(seed)
    nx, ny = 25, 16                                       # 5 x 8 regions of 5 x 2 areas
    lon0, lat0, step = 30.0, -4.0, 0.12
    node = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            edge = i in (0, nx) or j in (0, ny)
            jx, jy = (0, 0) if edge else rng.uniform(-0.3, 0.3, 2) * step
            node[i, j] = (lon0 + i * step + jx, lat0 + j * step + jy)
    mid = {}

    def m(a, b):
        key = (min(a, b), max(a, b))
        if key not in mid:
            (xa, ya), (xb, yb) = node[a], node[b]
            border = (a[0] == b[0] and a[0] in (0, nx)) or (a[1] == b[1] and a[1] in (0, ny))
            off = 0 if border else rng.uniform(-0.15, 0.15) * step
            mid[key] = ((xa + xb) / 2 + off * (yb - ya) / step, (ya + yb) / 2 + off * (xa - xb) / step)
        return mid[key]

    feats = []
    for r in range(40):
        rx, ry = r % 5, r // 5
        for a in range(10):
            i, j = rx * 5 + a % 5, ry * 2 + a // 5
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            ring = []
            for p, q in zip(c, c[1:] + c[:1]):
                ring += [node[p], m(p, q)]
            ring.append(ring[0])
            code = 10000 + (r + 1) * 100 + (a + 1)
            feats.append({"type": "Feature", "properties": {"HID": code, "region": 100 + r + 1},
                          "geometry": {"type": "Polygon", "coordinates": [[list(map(lambda v: round(v, 5), pt))
                                                                          for pt in ring]]}})
    p = Path(path)
    p.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    return p
