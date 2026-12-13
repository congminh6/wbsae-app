"""Example data sets shipped inside the package (work after a plain `pip install`)."""
from __future__ import annotations

import hashlib
import zipfile
from importlib import resources
from pathlib import Path

EXAMPLES = {"albania": ("albania.zip", "albania_settings.yml")}
STAMP = ".example_source"        # which archive the folder was unpacked from


def open_example(name: str, folder: Path) -> Path:
    """Unpack example `name` into folder/name and return its settings file. The folder is unpacked again
    when the app ships a different version of the example (an older unpack would keep old settings)."""
    archive, settings = EXAMPLES[name]
    dest = Path(folder) / name
    with resources.as_file(resources.files("wbsae_app") / "examples" / archive) as z:
        digest = hashlib.sha256(Path(z).read_bytes()).hexdigest()
        stamp = dest / STAMP
        current = stamp.read_text(encoding="utf-8").strip() if stamp.exists() else ""
        if current != digest or not (dest / settings).exists():
            dest.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(z) as zf:
                zf.extractall(dest)
            stamp.write_text(digest, encoding="utf-8")
    return dest / settings
