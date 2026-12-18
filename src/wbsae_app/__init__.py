"""wbsae-app: guided interface for unit-level small area estimation with wbsae."""
__version__ = "0.11.0"
APP_NAME = "Small Area Estimation Studio"


def wbsae_origin() -> str:
    """Where the wbsae actually imported comes from: 'source code at <folder>', 'bundled wheel',
    'wheel <url>', 'git <url> @ <commit>' or 'installed package'."""
    import json
    from importlib import metadata
    from pathlib import Path
    from urllib.parse import unquote, urlparse
    try:
        import wbsae
        here = Path(wbsae.__file__).resolve().parent
        pp = here.parent / "pyproject.toml"                       # a wbsae source folder, not site-packages
        if pp.exists() and 'name = "wbsae"' in pp.read_text(encoding="utf-8", errors="ignore"):
            return f"source code at {here.parent}"
        # the installed distribution that holds the imported files (several may be on sys.path)
        dist = next((d for d in metadata.distributions() if (d.metadata["Name"] or "").lower() == "wbsae"
                     and Path(d.locate_file("wbsae")).resolve() == here), None)
        info = json.loads(dist.read_text("direct_url.json") or "{}") if dist else {}
        url = info.get("url", "")
        if info.get("dir_info", {}).get("editable"):
            p = unquote(urlparse(url).path)
            return f"source code at {p[1:] if len(p) > 2 and p[0] == '/' and p[2] == ':' else p}"
        if "vcs_info" in info:
            return f"git {url} @ {info['vcs_info'].get('commit_id', '')[:10]}"
        if url.endswith(".whl"):
            return "bundled wheel" if "/vendor/" in url else f"wheel {url}"
        return "installed package"
    except Exception:  # noqa: BLE001
        return "unknown"
