"""Verify all 35 SFW endpoints against strict WaveSpeed v3 schemas."""

from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import pytest

schemas = importlib.import_module("matrix_wavespeed_nodes._core.schemas")
SFW_ENDPOINTS = schemas.SFW_ENDPOINTS
build_strict_payload = schemas.build_strict_payload
SchemaValidationError = schemas.SchemaValidationError
resolve_magi2_model_id = schemas.resolve_magi2_model_id
resolve_wan_model_id = schemas.resolve_wan_model_id
resolve_seedance_model_id = schemas.resolve_seedance_model_id


DEFAULT_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "wavespeed_sfw_schemas.json"


def _load_raw_models() -> dict[str, dict] | None:
    raw_path = os.environ.get("WAVESPEED_RAW_SCHEMA_JSON", "").strip()
    p = Path(raw_path) if raw_path else DEFAULT_FIXTURE
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    if isinstance(data, dict):
        if isinstance(data.get("data"), list):
            for m in data["data"]:
                if isinstance(m, dict) and "model_id" in m:
                    out[m["model_id"]] = m
        else:
            for val in data.values():
                if isinstance(val, list):
                    for m in val:
                        if isinstance(m, dict) and "model_id" in m:
                            out[m["model_id"]] = m
    elif isinstance(data, list):
        for m in data:
            if isinstance(m, dict) and "model_id" in m:
                out[m["model_id"]] = m
    return out


def _sample_valid_fields(spec) -> dict:
    fields: dict = {}
    if "prompt" in spec.allowed:
        fields["prompt"] = "Cinematic dolly shot in rain at dusk."
    if "image" in spec.allowed:
        fields["image"] = "https://cdn.example.com/first.png"
    if "last_image" in spec.allowed:
        fields["last_image"] = "https://cdn.example.com/last.png"
    if "video" in spec.allowed:
        fields["video"] = "https://cdn.example.com/source.mp4"
    if "audio" in spec.allowed:
        fields["audio"] = "https://cdn.example.com/voice.wav"
    if "images" in spec.allowed:
        fields["images"] = ["https://cdn.example.com/r1.png"]
    if "videos" in spec.allowed:
        fields["videos"] = ["https://cdn.example.com/v1.mp4"]
    if "audios" in spec.allowed:
        fields["audios"] = ["https://cdn.example.com/a1.wav"]
    if "reference_images" in spec.allowed:
        fields["reference_images"] = ["https://cdn.example.com/r1.png"]
    if "reference_videos" in spec.allowed:
        fields["reference_videos"] = ["https://cdn.example.com/v1.mp4"]
    if "reference_audios" in spec.allowed:
        fields["reference_audios"] = ["https://cdn.example.com/a1.wav"]
    for k, vals in spec.enums.items():
        fields[k] = vals[0]
    for k, (lo, _hi) in spec.int_ranges.items():
        fields[k] = lo
    if "generate_audio" in spec.allowed:
        fields["generate_audio"] = True
    if "enable_prompt_expansion" in spec.allowed:
        fields["enable_prompt_expansion"] = False
    if "seed" in spec.allowed:
        fields["seed"] = -1
    # Inject extraneous disallowed keys to verify strict stripping
    fields["unknown_extra_field"] = "must_be_stripped"
    fields["safe_mode"] = True
    return fields


def test_exact_35_permanent_sfw_endpoints():
    assert len(SFW_ENDPOINTS) == 35
    disallowed_tag = "".join(["spi", "cy"])
    for mid in SFW_ENDPOINTS:
        assert "black-friday" not in mid.lower()
        assert disallowed_tag not in mid.lower()


def test_every_endpoint_builds_strict_payload():
    for model_id, spec in SFW_ENDPOINTS.items():
        payload = build_strict_payload(model_id, _sample_valid_fields(spec))
        assert set(payload.keys()).issubset(spec.allowed)
        assert spec.required.issubset(set(payload.keys()))
        assert "unknown_extra_field" not in payload
        assert "safe_mode" not in payload


def test_auto_aspect_ratio_is_omitted():
    payload = build_strict_payload(
        "sand-ai/magi-2/image-to-video",
        {
            "prompt": "test",
            "image": "https://cdn.example.com/i.png",
            "aspect_ratio": "auto",
            "duration": 4,
        },
    )
    assert "aspect_ratio" not in payload


def test_missing_required_raises():
    with pytest.raises(SchemaValidationError):
        build_strict_payload("sand-ai/magi-2/image-to-video", {"prompt": "no image"})


def test_duration_bounds_enforced():
    with pytest.raises(SchemaValidationError):
        build_strict_payload(
            "alibaba/wan-3.0/video-edit",
            {"prompt": "edit", "video": "https://cdn.example.com/v.mp4", "duration": 20},
        )
    ok = build_strict_payload(
        "alibaba/wan-3.0/video-edit",
        {"prompt": "edit", "video": "https://cdn.example.com/v.mp4", "duration": 15},
    )
    assert ok["duration"] == 15


def test_resolvers_and_turbo_fallback():
    assert resolve_magi2_model_id("text-to-video") == "sand-ai/magi-2/text-to-video"
    assert resolve_wan_model_id("prime", "video-extend") == "alibaba/wan-3.0-prime/video-extend"
    assert resolve_seedance_model_id("flash", "text-to-video", "turbo") == "bytedance/seedance-2.5-flash/text-to-video-turbo"
    # Non-turbo modes gracefully fall back to normal endpoint
    assert resolve_seedance_model_id("flash", "video-extend", "turbo") == "bytedance/seedance-2.5-flash/video-extend"
    assert resolve_seedance_model_id("standard", "motion-control", "turbo") == "bytedance/seedance-2.5/motion-control"
    assert resolve_seedance_model_id("standard", "talking-avatar", "turbo") == "bytedance/seedance-2.5/talking-avatar"


def test_all_35_endpoints_match_live_raw_wavespeed_json():
    raw_models = _load_raw_models()
    if raw_models is None:
        pytest.skip("Set WAVESPEED_RAW_SCHEMA_JSON to run live-dump parity check.")

    for model_id, spec in SFW_ENDPOINTS.items():
        assert model_id in raw_models, f"Missing from raw WaveSpeed dump: {model_id}"
        raw = raw_models[model_id]
        req_schema = raw["api_schema"]["api_schemas"][0]["request_schema"]
        props = req_schema.get("properties", {})
        raw_required = set(req_schema.get("required", []))
        raw_allowed = set(props.keys())

        assert spec.required == raw_required, f"{model_id}: required mismatch {spec.required} != {raw_required}"
        assert spec.allowed.issubset(raw_allowed), f"{model_id}: unknown keys {spec.allowed - raw_allowed}"

        for key, allowed_vals in spec.enums.items():
            raw_enum = tuple(props[key].get("enum", []))
            assert set(allowed_vals) == set(raw_enum), f"{model_id}.{key}: enum mismatch {allowed_vals} vs {raw_enum}"

        for key, (lo, hi) in spec.int_ranges.items():
            p = props[key]
            if "enum" in p:
                assert list(p["enum"]) == list(range(lo, hi + 1)), f"{model_id}.{key}: int enum mismatch {p['enum']}"
            else:
                assert p.get("minimum") == lo, f"{model_id}.{key}: min mismatch"
                assert p.get("maximum") == hi, f"{model_id}.{key}: max mismatch"

        for key, max_n in spec.max_items.items():
            assert props[key].get("maxItems") == max_n, f"{model_id}.{key}: maxItems mismatch"

        # Validate generated payload directly against raw schema rules
        payload = build_strict_payload(model_id, _sample_valid_fields(spec))
        assert set(payload.keys()).issubset(raw_allowed)
        assert raw_required.issubset(set(payload.keys()))
