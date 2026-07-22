"""Environment-driven paths into the TIM archive tree.

All extractors resolve archive locations through TIM_GDRIVE — never hardcode
a user-specific filesystem path in this package.
"""
from __future__ import annotations

import os
from pathlib import Path


class MissingEnvVar(RuntimeError):
    pass


def tim_root() -> Path:
    val = os.environ.get("TIM_GDRIVE")
    if not val:
        raise MissingEnvVar(
            "TIM_GDRIVE is not set. Point it at the local TIM shared-drive root, e.g.\n"
            "  export TIM_GDRIVE=\"$HOME/Library/CloudStorage/"
            "GoogleDrive-<you>/.shortcut-targets-by-id/<id>/TIM\""
        )
    root = Path(val)
    if not root.is_dir():
        raise MissingEnvVar(f"TIM_GDRIVE points at a non-existent directory: {root}")
    return root


def raw_dir(*parts: str) -> Path:
    return tim_root() / "Research" / "Data" / "Raw" / "TIM_Archive" / Path(*parts)


def processed_dir(*parts: str) -> Path:
    return tim_root() / "Research" / "Data" / "Processed" / "TIM_Archive" / Path(*parts)
