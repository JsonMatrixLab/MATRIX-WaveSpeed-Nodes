"""Strict WaveSpeed v3 SFW endpoint registry and additionalProperties:false payload builder.

Covers all 35 permanent SFW endpoints across MAGI-2 (3), WAN 3.0 (10), and Seedance 2.5 (22).
Deliberately excludes temporary Black Friday promo routes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class SchemaValidationError(ValueError):
    """Raised when inputs violate an endpoint's strict WaveSpeed v3 request schema."""


@dataclass(frozen=True)
class EndpointSpec:
    model_id: str
    required: frozenset[str]
    allowed: frozenset[str]
    enums: dict[str, tuple[str, ...]]
    int_ranges: dict[str, tuple[int, int]]
    max_items: dict[str, int]
    base_price: float


_AR_5 = ("16:9", "9:16", "1:1", "4:3", "3:4")
_AR_6 = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")
_RES_3 = ("480p", "720p", "1080p")
_RES_4 = ("480p", "720p", "1080p", "4k")
_RES_TURBO = ("720p", "1080p")
_RES_AVATAR = ("480p", "720p")
_FMT_2 = ("mp4", "mov")


def _wan_specs(prefix: str, price_base: float, price_r2v: float) -> dict[str, EndpointSpec]:
    return {
        f"{prefix}/text-to-video": EndpointSpec(
            model_id=f"{prefix}/text-to-video",
            required=frozenset({"prompt"}),
            allowed=frozenset({
                "prompt", "resolution", "aspect_ratio", "duration",
                "enable_prompt_expansion", "generate_audio", "seed",
            }),
            enums={"resolution": _RES_3, "aspect_ratio": _AR_5},
            int_ranges={"duration": (2, 30)},
            max_items={},
            base_price=price_base,
        ),
        f"{prefix}/image-to-video": EndpointSpec(
            model_id=f"{prefix}/image-to-video",
            required=frozenset({"prompt", "image"}),
            allowed=frozenset({
                "prompt", "image", "last_image", "resolution", "aspect_ratio",
                "duration", "enable_prompt_expansion", "generate_audio", "seed",
            }),
            enums={"resolution": _RES_3, "aspect_ratio": _AR_5},
            int_ranges={"duration": (2, 30)},
            max_items={},
            base_price=price_base,
        ),
        f"{prefix}/reference-to-video": EndpointSpec(
            model_id=f"{prefix}/reference-to-video",
            required=frozenset({"prompt"}),
            allowed=frozenset({
                "prompt", "reference_images", "reference_videos", "reference_audios",
                "resolution", "aspect_ratio", "duration",
                "enable_prompt_expansion", "generate_audio", "seed",
            }),
            enums={"resolution": _RES_3, "aspect_ratio": _AR_5},
            int_ranges={"duration": (2, 30)},
            max_items={"reference_images": 10, "reference_videos": 5, "reference_audios": 5},
            base_price=price_r2v,
        ),
        f"{prefix}/video-edit": EndpointSpec(
            model_id=f"{prefix}/video-edit",
            required=frozenset({"prompt", "video"}),
            allowed=frozenset({
                "prompt", "video", "reference_images", "reference_audios",
                "resolution", "duration", "generate_audio",
                "enable_prompt_expansion", "seed",
            }),
            enums={"resolution": _RES_3},
            int_ranges={"duration": (2, 15)},
            max_items={"reference_images": 10, "reference_audios": 5},
            base_price=price_base,
        ),
        f"{prefix}/video-extend": EndpointSpec(
            model_id=f"{prefix}/video-extend",
            required=frozenset({"prompt", "video"}),
            allowed=frozenset({
                "prompt", "video", "last_image", "resolution", "duration",
                "enable_prompt_expansion", "generate_audio", "seed",
            }),
            enums={"resolution": _RES_3},
            int_ranges={"duration": (2, 30)},
            max_items={},
            base_price=price_base,
        ),
    }


def _seedance_specs(
    prefix: str,
    *,
    max_img: int,
    max_vid: int,
    max_aud: int,
    p_norm: float,
    p_turbo: float,
    p_edit: float,
    p_edit_turbo: float,
) -> dict[str, EndpointSpec]:
    refs_all = {"reference_images": max_img, "reference_videos": max_vid, "reference_audios": max_aud}
    refs_edit = {"reference_images": max_img, "reference_audios": max_aud}
    return {
        f"{prefix}/text-to-video": EndpointSpec(
            model_id=f"{prefix}/text-to-video",
            required=frozenset({"prompt"}),
            allowed=frozenset({
                "prompt", "reference_images", "reference_videos", "reference_audios",
                "aspect_ratio", "resolution", "duration", "generate_audio", "output_format",
            }),
            enums={"aspect_ratio": _AR_6, "resolution": _RES_4, "output_format": _FMT_2},
            int_ranges={"duration": (4, 30)},
            max_items=refs_all,
            base_price=p_norm,
        ),
        f"{prefix}/text-to-video-turbo": EndpointSpec(
            model_id=f"{prefix}/text-to-video-turbo",
            required=frozenset({"prompt"}),
            allowed=frozenset({
                "prompt", "reference_images", "reference_videos", "reference_audios",
                "aspect_ratio", "resolution", "duration", "generate_audio",
            }),
            enums={"aspect_ratio": _AR_6, "resolution": _RES_TURBO},
            int_ranges={"duration": (4, 30)},
            max_items=refs_all,
            base_price=p_turbo,
        ),
        f"{prefix}/image-to-video": EndpointSpec(
            model_id=f"{prefix}/image-to-video",
            required=frozenset({"prompt", "image"}),
            allowed=frozenset({
                "prompt", "image", "last_image", "resolution",
                "duration", "generate_audio", "output_format",
            }),
            enums={"resolution": _RES_4, "output_format": _FMT_2},
            int_ranges={"duration": (4, 30)},
            max_items={},
            base_price=p_norm,
        ),
        f"{prefix}/image-to-video-turbo": EndpointSpec(
            model_id=f"{prefix}/image-to-video-turbo",
            required=frozenset({"prompt", "image"}),
            allowed=frozenset({
                "prompt", "image", "last_image", "resolution", "duration", "generate_audio",
            }),
            enums={"resolution": _RES_TURBO},
            int_ranges={"duration": (4, 30)},
            max_items={},
            base_price=p_turbo,
        ),
        f"{prefix}/reference-to-video": EndpointSpec(
            model_id=f"{prefix}/reference-to-video",
            required=frozenset({"prompt"}),
            allowed=frozenset({
                "prompt", "reference_images", "reference_videos", "reference_audios",
                "aspect_ratio", "resolution", "duration", "generate_audio", "output_format",
            }),
            enums={"aspect_ratio": _AR_6, "resolution": _RES_4, "output_format": _FMT_2},
            int_ranges={"duration": (4, 30)},
            max_items=refs_all,
            base_price=p_norm,
        ),
        f"{prefix}/reference-to-video-turbo": EndpointSpec(
            model_id=f"{prefix}/reference-to-video-turbo",
            required=frozenset({"prompt"}),
            allowed=frozenset({
                "prompt", "reference_images", "reference_videos", "reference_audios",
                "aspect_ratio", "resolution", "duration", "generate_audio",
            }),
            enums={"aspect_ratio": _AR_6, "resolution": _RES_TURBO},
            int_ranges={"duration": (4, 30)},
            max_items=refs_all,
            base_price=p_turbo,
        ),
        f"{prefix}/video-edit": EndpointSpec(
            model_id=f"{prefix}/video-edit",
            required=frozenset({"prompt", "video"}),
            allowed=frozenset({
                "prompt", "video", "reference_images", "reference_audios",
                "resolution", "generate_audio", "output_format",
            }),
            enums={"resolution": _RES_4, "output_format": _FMT_2},
            int_ranges={},
            max_items=refs_edit,
            base_price=p_edit,
        ),
        f"{prefix}/video-edit-turbo": EndpointSpec(
            model_id=f"{prefix}/video-edit-turbo",
            required=frozenset({"prompt", "video"}),
            allowed=frozenset({
                "prompt", "video", "reference_images", "reference_audios",
                "resolution", "generate_audio",
            }),
            enums={"resolution": _RES_TURBO},
            int_ranges={},
            max_items=refs_edit,
            base_price=p_edit_turbo,
        ),
        f"{prefix}/video-extend": EndpointSpec(
            model_id=f"{prefix}/video-extend",
            required=frozenset({"prompt", "video"}),
            allowed=frozenset({
                "prompt", "video", "resolution", "duration", "generate_audio",
            }),
            enums={"resolution": _RES_4},
            int_ranges={"duration": (4, 30)},
            max_items={},
            base_price=p_edit,
        ),
        f"{prefix}/motion-control": EndpointSpec(
            model_id=f"{prefix}/motion-control",
            required=frozenset({"video"}),
            allowed=frozenset({
                "video", "reference_images", "prompt", "resolution", "generate_audio",
            }),
            enums={"resolution": _RES_3},
            int_ranges={},
            max_items={"reference_images": max_img},
            base_price=p_edit,
        ),
        f"{prefix}/talking-avatar": EndpointSpec(
            model_id=f"{prefix}/talking-avatar",
            required=frozenset({"image", "audio"}),
            allowed=frozenset({"image", "audio", "prompt", "resolution"}),
            enums={"resolution": _RES_AVATAR},
            int_ranges={},
            max_items={},
            base_price=p_edit,
        ),
    }


SFW_ENDPOINTS: dict[str, EndpointSpec] = {
    # MAGI-2 (3 endpoints)
    "sand-ai/magi-2/text-to-video": EndpointSpec(
        model_id="sand-ai/magi-2/text-to-video",
        required=frozenset({"prompt"}),
        allowed=frozenset({"prompt", "aspect_ratio", "duration", "generate_audio"}),
        enums={"aspect_ratio": _AR_6},
        int_ranges={"duration": (4, 30)},
        max_items={},
        base_price=0.08,
    ),
    "sand-ai/magi-2/image-to-video": EndpointSpec(
        model_id="sand-ai/magi-2/image-to-video",
        required=frozenset({"prompt", "image"}),
        allowed=frozenset({"prompt", "image", "last_image", "aspect_ratio", "duration", "generate_audio"}),
        enums={"aspect_ratio": _AR_5},
        int_ranges={"duration": (4, 30)},
        max_items={},
        base_price=0.08,
    ),
    "sand-ai/magi-2/reference-to-video": EndpointSpec(
        model_id="sand-ai/magi-2/reference-to-video",
        required=frozenset({"prompt"}),
        allowed=frozenset({
            "prompt", "images", "videos", "audios", "aspect_ratio", "duration", "generate_audio",
        }),
        enums={"aspect_ratio": _AR_6},
        int_ranges={"duration": (4, 30)},
        max_items={"images": 10, "videos": 5, "audios": 5},
        base_price=0.08,
    ),
    # WAN 3.0 (10 SFW endpoints)
    **_wan_specs("alibaba/wan-3.0", price_base=0.10, price_r2v=0.30),
    **_wan_specs("alibaba/wan-3.0-prime", price_base=0.15, price_r2v=0.45),
    # Seedance 2.5 (22 permanent SFW endpoints)
    **_seedance_specs(
        "bytedance/seedance-2.5",
        max_img=30, max_vid=10, max_aud=10,
        p_norm=0.36, p_turbo=0.20, p_edit=0.44, p_edit_turbo=0.24,
    ),
    **_seedance_specs(
        "bytedance/seedance-2.5-flash",
        max_img=10, max_vid=5, max_aud=5,
        p_norm=0.24, p_turbo=0.14, p_edit=0.30, p_edit_turbo=0.17,
    ),
}

SEEDANCE_TURBO_MODES = frozenset({
    "text-to-video",
    "image-to-video",
    "reference-to-video",
    "video-edit",
})


def resolve_seedance_model_id(tier: str, mode: str, speed: str) -> str:
    prefix = "bytedance/seedance-2.5-flash" if tier == "flash" else "bytedance/seedance-2.5"
    if speed == "turbo" and mode in SEEDANCE_TURBO_MODES:
        return f"{prefix}/{mode}-turbo"
    return f"{prefix}/{mode}"


def resolve_wan_model_id(tier: str, mode: str) -> str:
    prefix = "alibaba/wan-3.0-prime" if tier == "prime" else "alibaba/wan-3.0"
    return f"{prefix}/{mode}"


def resolve_magi2_model_id(mode: str) -> str:
    return f"sand-ai/magi-2/{mode}"


def build_strict_payload(model_id: str, raw_fields: dict[str, Any]) -> dict[str, Any]:
    """Filter, coerce, and strictly validate a WaveSpeed v3 payload (additionalProperties: false)."""
    spec = SFW_ENDPOINTS.get(model_id)
    if spec is None:
        raise SchemaValidationError(f"Unknown SFW WaveSpeed endpoint: {model_id}")

    payload: dict[str, Any] = {}
    for key, val in raw_fields.items():
        if key not in spec.allowed:
            continue
        if val is None:
            continue
        if key == "duration":
            val = int(val)
            lo, hi = spec.int_ranges["duration"]
            if not (lo <= val <= hi):
                raise SchemaValidationError(
                    f"{model_id}: 'duration' must be between {lo} and {hi} (got {val})."
                )
        elif key == "seed":
            val = int(val)
        elif isinstance(val, str):
            cleaned = val.strip()
            if not cleaned:
                continue
            if key == "aspect_ratio" and cleaned.lower() == "auto":
                continue
            val = cleaned
        elif isinstance(val, list):
            if not val:
                continue
            max_n = spec.max_items.get(key)
            if max_n is not None and len(val) > max_n:
                raise SchemaValidationError(
                    f"{model_id}: '{key}' accepts at most {max_n} items (got {len(val)})."
                )

        if key in spec.enums:
            allowed_vals = spec.enums[key]
            if val not in allowed_vals:
                raise SchemaValidationError(
                    f"{model_id}: '{key}' must be one of {allowed_vals} (got {val!r})."
                )
        payload[key] = val

    missing = [req for req in sorted(spec.required) if req not in payload]
    if missing:
        raise SchemaValidationError(
            f"{model_id}: missing required input(s): {', '.join(missing)}."
        )
    return payload


def validate_before_upload(
    model_id: str,
    scalar_fields: dict[str, Any],
    media_presence: dict[str, bool],
    media_counts: dict[str, int] | None = None,
) -> None:
    """Fail fast before uploading media if required fields, bounds, or item limits are violated."""
    spec = SFW_ENDPOINTS.get(model_id)
    if spec is None:
        raise SchemaValidationError(f"Unknown SFW WaveSpeed endpoint: {model_id}")
    synthetic: dict[str, Any] = dict(scalar_fields)
    for k, present in media_presence.items():
        if present:
            synthetic[k] = "https://example.invalid/media"
    for k, count in (media_counts or {}).items():
        if count > 0:
            synthetic[k] = ["https://example.invalid/media"] * count
    build_strict_payload(model_id, synthetic)
