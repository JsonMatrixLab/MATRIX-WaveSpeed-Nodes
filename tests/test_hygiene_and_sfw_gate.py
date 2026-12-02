"""Verify SFW pack hygiene: zero restricted-pack leaks, zero middots, zero personal/local paths, valid V3 schemas."""

from __future__ import annotations

import importlib
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
TEXT_EXTS = {".py", ".js", ".mjs", ".md", ".txt", ".json"}
_RESTRICTED_WORD = "".join(["spi", "cy"])
FORBIDDEN_PATTERNS = [
    ("restricted_pack_leak", re.compile(_RESTRICTED_WORD, re.IGNORECASE)),
    ("middot_slop", re.compile(r"\u00b7")),
    ("local_win_user_path", re.compile(r"[A-Za-z]:\\Users\\", re.IGNORECASE)),
    ("local_drive_path", re.compile(r"\b[DEF]:\\", re.IGNORECASE)),
]


def _iter_repo_text_files():
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file():
            continue
        if ".git" in p.parts or "__pycache__" in p.parts or ".pytest_cache" in p.parts:
            continue
        if p.name == "test_hygiene_and_sfw_gate.py":
            continue
        if p.suffix.lower() in TEXT_EXTS or p.name in {"LICENSE", "NOTICE"}:
            yield p


def test_sfw_pack_has_zero_forbidden_strings():
    violations: list[str] = []
    for path in _iter_repo_text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, rx in FORBIDDEN_PATTERNS:
            if rx.search(text):
                violations.append(f"{label} in {path.relative_to(REPO_ROOT)}")
    assert not violations, "Hygiene violations:\n" + "\n".join(violations)


def test_license_and_notice_present():
    assert (REPO_ROOT / "LICENSE").is_file()
    assert (REPO_ROOT / "NOTICE").is_file()
    assert "Apache License" in (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MATRIX LAB" in (REPO_ROOT / "NOTICE").read_text(encoding="utf-8")


def test_v3_node_schemas_and_naming_contract():
    magi2 = importlib.import_module("matrix_wavespeed_nodes.nodes.magi2").MATRIX_Magi2_WaveSpeed
    wan3 = importlib.import_module("matrix_wavespeed_nodes.nodes.wan3").MATRIX_Wan3_WaveSpeed
    seedance = importlib.import_module("matrix_wavespeed_nodes.nodes.seedance25").MATRIX_Seedance25_WaveSpeed

    expected = [
        (magi2, "MATRIX_Magi2_WaveSpeed", "MATRIX MAGI-2 WaveSpeed"),
        (wan3, "MATRIX_Wan3_WaveSpeed", "MATRIX WAN 3.0 WaveSpeed"),
        (seedance, "MATRIX_Seedance25_WaveSpeed", "MATRIX SEEDANCE 2.5 WaveSpeed"),
    ]
    for cls, node_id, display_name in expected:
        schema = cls.define_schema()
        assert schema.node_id == node_id
        assert schema.display_name == display_name
        assert schema.category == "MATRIX LAB/Video/WaveSpeed"
        assert "\u00b7" not in schema.display_name
        # Standard VIDEO output only (SaveVideo compatible)
        assert len(schema.outputs) == 1
        assert schema.outputs[0].id == "video"
        assert schema.outputs[0].display_name == "video"
