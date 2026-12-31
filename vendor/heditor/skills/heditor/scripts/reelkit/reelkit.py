"""Small path/timestamp compatibility layer used by CineFlux's vendored depthkit."""

import os
from pathlib import Path

HOME = Path(os.environ.get("HEDITOR_HOME", "~/.heditor")).expanduser()
ASSETS = HOME / "assets"
MODELS = ASSETS / "models"


def _stale(out: str | Path, src: str | Path) -> bool:
    """Return true when a derived file is missing or older than its source."""
    output, source = Path(out), Path(src)
    return not output.exists() or (source.exists() and output.stat().st_mtime < source.stat().st_mtime)
