"""Path safety for file-based connectors (CSV, Excel).

An entity name is a bare file name inside the connector's root directory.
Anything that resolves outside that directory (absolute paths, `..`,
symlinks pointing out, drive-relative paths) is treated as not found.
"""

from __future__ import annotations

from pathlib import Path


def resolve_in_root(root: Path, name: str) -> Path | None:
    """Return the resolved file path if `name` is a direct child of `root`, else None."""
    if not name or "\x00" in name:
        return None
    try:
        root_resolved = root.resolve()
        candidate = (root_resolved / name).resolve()
    except (OSError, ValueError):
        return None
    if candidate.parent != root_resolved:
        return None
    return candidate
