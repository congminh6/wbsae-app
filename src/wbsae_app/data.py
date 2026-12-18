"""Reading survey and census files (.csv, .dta, .parquet) with a small cache."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import pandas as pd

SUPPORTED = (".csv", ".dta", ".parquet")
_CACHE: Dict[Tuple[str, float, int], pd.DataFrame] = {}


def clear_cache() -> None:
    _CACHE.clear()


def read_table(path, *, cache: bool = True) -> pd.DataFrame:
    p = Path(str(path).strip().strip('"'))
    if not p.is_file():
        raise FileNotFoundError(f"file not found: {p}")
    ext = p.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"{p.name}: unsupported format {ext or '(none)'}; use {', '.join(SUPPORTED)}")
    st = p.stat()
    key = (str(p.resolve()), st.st_mtime, st.st_size)
    if not cache or key not in _CACHE:
        if ext == ".csv":
            df = pd.read_csv(p)
        elif ext == ".dta":
            df = pd.read_stata(p, convert_categoricals=False)
        else:
            try:
                df = pd.read_parquet(p)
            except ImportError as e:  # pyarrow is optional
                raise ImportError("reading .parquet needs pyarrow: install wbsae-app[parquet]") from e
        if not cache:
            return df
        for k in [k for k in _CACHE if k[0] == key[0]]:   # older version of the same file
            del _CACHE[k]
        while len(_CACHE) >= 2:                              # survey + census of one run
            del _CACHE[next(iter(_CACHE))]
        _CACHE[key] = df
    return _CACHE[key]


def load_survey(cfg) -> pd.DataFrame:
    """The survey file, with the built area code when the settings build one."""
    from .areas import with_area
    return with_area(cfg, read_table(cfg.survey_path), "survey")


def load_census(cfg) -> pd.DataFrame:
    from .areas import with_area
    return with_area(cfg, read_table(cfg.census_path), "census")


def numeric_columns(df: pd.DataFrame) -> list:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
