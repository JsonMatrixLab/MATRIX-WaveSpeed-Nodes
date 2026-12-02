"""MATRIX SEEDANCE 2.5 WaveSpeed — ByteDance Seedance 2.5 Standard & Flash ComfyUI V3 node (22 SFW endpoints)."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from comfy_api.latest import io

from .._core.client import WaveSpeedClient, video_from_file
from .._core.media import (
    audio_input_to_wav_bytes,
    extract_ordered_autogrow,
    image_tensor_to_png_list,
    single_image_to_png,
    video_input_to_bytes,
)
from .._core.schemas import (
    SEEDANCE_TURBO_MODES,
    SFW_ENDPOINTS,
    build_strict_payload,
    resolve_seedance_model_id,
    validate_before_upload,
)

LOGGER = logging.getLogger("matrix_wavespeed.seedance25")

_AR_6 = ["16:9", "9:16", "4:3", "3:4", "1:1", "21:9"]
_RES_4 = ["480p", "720p", "1080p", "4k"]
_FMT_2 = ["mp4", "mov"]


def _autogrow(io_type: Any, group_id: str, prefix: str, label: str, max_items: int) -> Any:
    return io.Autogrow.Input(
        group_id,
        template=io.Autogrow.TemplateNames(
            io_type.Input(f"{prefix}_slot", display_name=label, optional=True),
            names=[f"{prefix}_{i:02d}" for i in range(1, max_items + 1)],
            min=0,
        ),
        display_name=label,
    )


def _upload_ref_images(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    idx = 0
    for tensor in extract_ordered_autogrow(group):
        for png in image_tensor_to_png_list(tensor):
            idx += 1
            urls.append(client.upload_bytes(png, f"seedance_ref_{idx:02d}.png"))
    return urls


def _upload_ref_videos(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    for idx, vid in enumerate(extract_ordered_autogrow(group), start=1):
        raw, name = video_input_to_bytes(vid)
        urls.append(client.upload_bytes(raw, f"seedance_vid_{idx:02d}_{name}"))
    return urls


def _upload_ref_audios(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    for idx, aud in enumerate(extract_ordered_autogrow(group), start=1):
        raw, name = audio_input_to_wav_bytes(aud)
        urls.append(client.upload_bytes(raw, f"seedance_aud_{idx:02d}_{name}"))
    return urls


def _coerce_resolution(model_id: str, requested: str) -> str:
    spec = SFW_ENDPOINTS[model_id]
    allowed = spec.enums.get("resolution", ())
    if requested in allowed:
        return requested
    # Safe deterministic fallback: prefer 720p if valid, otherwise closest allowed
    if "720p" in allowed:
        LOGGER.info("%s does not support resolution %s; using 720p.", model_id, requested)
        return "720p"
    return allowed[0] if allowed else requested


class MATRIX_Seedance25_WaveSpeed(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id="MATRIX_Seedance25_WaveSpeed",
            display_name="MATRIX SEEDANCE 2.5 WaveSpeed",
            category="MATRIX LAB/Video/WaveSpeed",
            description="ByteDance Seedance 2.5 Standard & Flash (Normal & Turbo) via WaveSpeed API v3.",
            inputs=[
                io.Combo.Input(
                    "tier",
                    options=["standard", "flash"],
                    default="standard",
                    tooltip="Select Seedance 2.5 Standard or Flash tier.",
                ),
                io.Combo.Input(
                    "speed",
                    options=["normal", "turbo"],
                    default="normal",
                    tooltip="Turbo applies to text/image/reference/edit modes; extend/motion/avatar use normal.",
                ),
                io.DynamicCombo.Input(
                    "mode",
                    options=[
                        io.DynamicCombo.Option(
                            "text-to-video",
                            [
                                _autogrow(io.Image, "reference_images", "image", "image", 30),
                                _autogrow(io.Video, "reference_videos", "video", "video", 10),
                                _autogrow(io.Audio, "reference_audios", "audio", "audio", 10),
                                io.Combo.Input("aspect_ratio", options=_AR_6, default="16:9"),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "image-to-video",
                            [
                                io.Image.Input("image", display_name="image"),
                                io.Image.Input("last_image", display_name="last_image", optional=True),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "reference-to-video",
                            [
                                _autogrow(io.Image, "reference_images", "image", "image", 30),
                                _autogrow(io.Video, "reference_videos", "video", "video", 10),
                                _autogrow(io.Audio, "reference_audios", "audio", "audio", 10),
                                io.Combo.Input("aspect_ratio", options=_AR_6, default="16:9"),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "video-edit",
                            [
                                io.Video.Input("video", display_name="video"),
                                _autogrow(io.Image, "reference_images", "image", "image", 30),
                                _autogrow(io.Audio, "reference_audios", "audio", "audio", 10),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "video-extend",
                            [
                                io.Video.Input("video", display_name="video"),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "motion-control",
                            [
                                io.Video.Input("video", display_name="video"),
                                _autogrow(io.Image, "reference_images", "image", "image", 30),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "talking-avatar",
                            [
                                io.Image.Input("image", display_name="image"),
                                io.Audio.Input("audio", display_name="audio"),
                            ],
                        ),
                    ],
                    tooltip="Select Seedance 2.5 operation mode.",
                ),
                io.String.Input(
                    "prompt",
                    multiline=True,
                    default="",
                    tooltip="Describe scene, action, camera movement, and sound.",
                ),
                io.Combo.Input(
                    "resolution",
                    options=_RES_4,
                    default="720p",
                    tooltip="Output resolution (automatically constrained to supported tiers per mode/speed).",
                ),
                io.Int.Input(
                    "duration",
                    default=5,
                    min=4,
                    max=30,
                    step=1,
                    tooltip="Duration in seconds (4-30s; omitted automatically for motion-control & talking-avatar).",
                ),
                io.Boolean.Input(
                    "generate_audio",
                    default=True,
                    tooltip="Generate synchronized native audio.",
                ),
                io.Combo.Input(
                    "output_format",
                    options=_FMT_2,
                    default="mp4",
                    tooltip="Output container format (normal modes only; omitted automatically on turbo/extend/motion/avatar).",
                ),
            ],
            outputs=[
                io.Video.Output("video", display_name="video", tooltip="Generated video."),
            ],
        )

    @classmethod
    def execute(
        cls,
        tier: str,
        speed: str,
        mode: Mapping[str, Any],
        prompt: str,
        resolution: str,
        duration: int,
        generate_audio: bool,
        output_format: str,
    ) -> io.NodeOutput:
        selected_mode = str(mode.get("mode", "text-to-video"))
        if speed == "turbo" and selected_mode not in SEEDANCE_TURBO_MODES:
            LOGGER.info(
                "Seedance 2.5 '%s' has no turbo route; routing to normal endpoint.",
                selected_mode,
            )
        model_id = resolve_seedance_model_id(tier, selected_mode, speed)

        fields: dict[str, Any] = {
            "prompt": prompt,
            "resolution": _coerce_resolution(model_id, resolution),
            "duration": int(duration),
            "generate_audio": bool(generate_audio),
            "output_format": output_format,
            "aspect_ratio": mode.get("aspect_ratio"),
        }

        if selected_mode in ("text-to-video", "reference-to-video"):
            validate_before_upload(
                model_id,
                fields,
                {},
                {
                    "reference_images": len(extract_ordered_autogrow(mode.get("reference_images"))),
                    "reference_videos": len(extract_ordered_autogrow(mode.get("reference_videos"))),
                    "reference_audios": len(extract_ordered_autogrow(mode.get("reference_audios"))),
                },
            )
            client = WaveSpeedClient()
            fields["reference_images"] = _upload_ref_images(client, mode.get("reference_images"))
            fields["reference_videos"] = _upload_ref_videos(client, mode.get("reference_videos"))
            fields["reference_audios"] = _upload_ref_audios(client, mode.get("reference_audios"))
        elif selected_mode == "image-to-video":
            validate_before_upload(
                model_id,
                fields,
                {"image": mode.get("image") is not None, "last_image": mode.get("last_image") is not None},
            )
            client = WaveSpeedClient()
            if mode.get("image") is not None:
                fields["image"] = client.upload_bytes(single_image_to_png(mode["image"]), "seedance_first.png")
            if mode.get("last_image") is not None:
                fields["last_image"] = client.upload_bytes(single_image_to_png(mode["last_image"]), "seedance_last.png")
        elif selected_mode == "video-edit":
            validate_before_upload(
                model_id,
                fields,
                {"video": mode.get("video") is not None},
                {
                    "reference_images": len(extract_ordered_autogrow(mode.get("reference_images"))),
                    "reference_audios": len(extract_ordered_autogrow(mode.get("reference_audios"))),
                },
            )
            client = WaveSpeedClient()
            if mode.get("video") is not None:
                raw, name = video_input_to_bytes(mode["video"])
                fields["video"] = client.upload_bytes(raw, f"seedance_edit_{name}")
            fields["reference_images"] = _upload_ref_images(client, mode.get("reference_images"))
            fields["reference_audios"] = _upload_ref_audios(client, mode.get("reference_audios"))
        elif selected_mode == "video-extend":
            validate_before_upload(model_id, fields, {"video": mode.get("video") is not None})
            client = WaveSpeedClient()
            if mode.get("video") is not None:
                raw, name = video_input_to_bytes(mode["video"])
                fields["video"] = client.upload_bytes(raw, f"seedance_ext_{name}")
        elif selected_mode == "motion-control":
            validate_before_upload(
                model_id,
                fields,
                {"video": mode.get("video") is not None},
                {"reference_images": len(extract_ordered_autogrow(mode.get("reference_images")))},
            )
            client = WaveSpeedClient()
            if mode.get("video") is not None:
                raw, name = video_input_to_bytes(mode["video"])
                fields["video"] = client.upload_bytes(raw, f"seedance_motion_{name}")
            fields["reference_images"] = _upload_ref_images(client, mode.get("reference_images"))
        elif selected_mode == "talking-avatar":
            validate_before_upload(
                model_id,
                fields,
                {"image": mode.get("image") is not None, "audio": mode.get("audio") is not None},
            )
            client = WaveSpeedClient()
            if mode.get("image") is not None:
                fields["image"] = client.upload_bytes(single_image_to_png(mode["image"]), "seedance_avatar.png")
            if mode.get("audio") is not None:
                raw, name = audio_input_to_wav_bytes(mode["audio"])
                fields["audio"] = client.upload_bytes(raw, f"seedance_aud_{name}")
        else:
            validate_before_upload(model_id, fields, {})
            client = WaveSpeedClient()

        payload = build_strict_payload(model_id, fields)
        result = client.submit_and_poll(model_id, payload)
        video_url = str(result["outputs"][0])
        local_path = client.download_video_to_file(video_url, prefix="matrix_seedance25")
        return io.NodeOutput(video_from_file(local_path))
