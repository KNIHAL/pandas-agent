"""Where the desktop runtime keeps its local data (settings DB, catalogs, chosen data folder).

The app was renamed from Panda Agent to Causly Analyst, so the folder moved from
~/.panda-agent to ~/.causly-analyst. On first start after the rename the old folder is
moved over, so saved providers (and their API keys), the chosen data folder and the
artifact records survive.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger("desktop_runtime")

APP_DIR_NAME = ".causly-analyst"
LEGACY_DIR_NAME = ".panda-agent"
#: Full override of the app data folder (used by tests and for portable setups).
ENV_OVERRIDE = "CAUSLY_APP_DIR"

_DATA_DIR_FILE = "data_dir.txt"


def _rebase_saved_data_folder(new_dir: Path, old_dir: Path) -> None:
    """If the chosen data folder lived inside the old app folder, point it at the new location."""
    marker = new_dir / _DATA_DIR_FILE
    try:
        saved = Path(marker.read_text(encoding="utf-8").strip())
        relative = saved.relative_to(old_dir)
    except (OSError, ValueError):
        return  # no saved folder, or it lives elsewhere: nothing to fix
    marker.write_text(str(new_dir / relative), encoding="utf-8")


def resolve_app_data_dir(base: Path | None = None) -> Path:
    """The app data folder, created if needed; moves a pre-rename folder over first.

    `base` replaces the home directory (for tests). Without it, $CAUSLY_APP_DIR wins if set.
    """
    if base is None:
        override = os.environ.get(ENV_OVERRIDE)
        if override:
            path = Path(override).expanduser()
            path.mkdir(parents=True, exist_ok=True)
            return path
        base = Path.home()

    new_dir = base / APP_DIR_NAME
    old_dir = base / LEGACY_DIR_NAME

    if not new_dir.exists() and old_dir.is_dir():
        try:
            old_dir.rename(new_dir)  # same parent, so same volume: one atomic step
        except OSError:
            # Typically a file in use (an older copy of the app is still running). Keep
            # working from the old folder rather than lose or half-copy anything; the
            # move is retried on the next start.
            logger.warning(
                "Could not move %s to %s; using the old folder for now.", old_dir, new_dir, exc_info=True
            )
            return old_dir
        logger.info("Moved app data from %s to %s (the app was renamed).", old_dir, new_dir)
        _rebase_saved_data_folder(new_dir, old_dir)

    new_dir.mkdir(parents=True, exist_ok=True)
    return new_dir
