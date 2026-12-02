"""Pytest package loader for hyphenated ComfyUI custom node directory."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types

REPO_ROOT = Path(__file__).resolve().parent.parent


def _ensure_comfy_on_path() -> None:
    if importlib.util.find_spec("comfy_api") is not None:
        return
    candidates = [
        REPO_ROOT.parent.parent / "app",
        REPO_ROOT.parent.parent,
    ]
    for cand in candidates:
        if (cand / "comfy_api").is_dir():
            s = str(cand)
            if s not in sys.path:
                sys.path.insert(0, s)
            return


_ensure_comfy_on_path()


def load_pack_package(alias: str = "matrix_wavespeed_nodes") -> types.ModuleType:
    if alias in sys.modules:
        return sys.modules[alias]
    # Register package stub first so relative imports resolve without triggering ComfyUI runtime if absent
    pkg = types.ModuleType(alias)
    pkg.__path__ = [str(REPO_ROOT)]
    pkg.__file__ = str(REPO_ROOT / "__init__.py")
    pkg.__package__ = alias
    sys.modules[alias] = pkg
    return pkg


load_pack_package()
