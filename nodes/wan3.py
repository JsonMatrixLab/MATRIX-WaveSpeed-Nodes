"""MATRIX WAN 3.0 WaveSpeed — Alibaba WAN 3.0 Standard & Prime ComfyUI V3 node (10 SFW endpoints)."""

from __future__ import annotations

from collections.abc import Mapping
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
from .._core.schemas import build_strict_payload, resolve_wan_model_id, validate_before_upload

_AR_5 = ["16:9", "9:16", "1:1", "4:3", "3:4"]
_AR_I2V = ["auto", "16:9", "9:16", "1:1", "4:3", "3:4"]
_RES_3 = ["480p", "720p", "1080p"]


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
            urls.append(client.upload_bytes(png, f"wan3_ref_{idx:02d}.png"))
    return urls


def _upload_ref_videos(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    for idx, vid in enumerate(extract_ordered_autogrow(group), start=1):
        raw, name = video_input_to_bytes(vid)
        urls.append(client.upload_bytes(raw, f"wan3_vid_{idx:02d}_{name}"))
    return urls


def _upload_ref_audios(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    for idx, aud in enumerate(extract_ordered_autogrow(group), start=1):
        raw, name = audio_input_to_wav_bytes(aud)
        urls.append(client.upload_bytes(raw, f"wan3_aud_{idx:02d}_{name}"))
    return urls


class MATRIX_Wan3_WaveSpeed(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id="MATRIX_Wan3_WaveSpeed",
            display_name="MATRIX WAN 3.0 WaveSpeed",
            category="MATRIX LAB/Video/WaveSpeed",
            description="Alibaba WAN 3.0 Standard & Prime video generation via WaveSpeed API v3.",
            inputs=[
                io.Combo.Input(
                    "tier",
                    options=["standard", "prime"],
                    default="standard",
                    tooltip="Select WAN 3.0 Standard or Prime tier.",
                ),
                io.DynamicCombo.Input(
                    "mode",
                    options=[
                        io.DynamicCombo.Option(
                            "text-to-video",
                            [
                                io.Combo.Input("aspect_ratio", options=_AR_5, default="16:9"),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "image-to-video",
                            [
                                io.Image.Input("image", display_name="image"),
                                io.Image.Input("last_image", display_name="last_image", optional=True),
                                io.Combo.Input("aspect_ratio", options=_AR_I2V, default="auto"),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "reference-to-video",
                            [
                                _autogrow(io.Image, "reference_images", "image", "image", 10),
                                _autogrow(io.Video, "reference_videos", "video", "video", 5),
                                _autogrow(io.Audio, "reference_audios", "audio", "audio", 5),
                                io.Combo.Input("aspect_ratio", options=_AR_5, default="16:9"),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "video-edit",
                            [
                                io.Video.Input("video", display_name="video"),
                                _autogrow(io.Image, "reference_images", "image", "image", 10),
                                _autogrow(io.Audio, "reference_audios", "audio", "audio", 5),
                            ],
                        ),
                        io.DynamicCombo.Option(
                            "video-extend",
                            [
                                io.Video.Input("video", display_name="video"),
                                io.Image.Input("last_image", display_name="last_image", optional=True),
                            ],
                        ),
                    ],
                    tooltip="Select WAN 3.0 operation mode.",
                ),
                io.String.Input(
                    "prompt",
                    multiline=True,
                    default="",
                    tooltip="Describe scene, motion, camera, and audio.",
                ),
                io.Combo.Input(
                    "resolution",
                    options=_RES_3,
                    default="720p",
                    tooltip="Output video resolution.",
                ),
                io.Int.Input(
                    "duration",
                    default=5,
                    min=2,
                    max=30,
                    step=1,
                    tooltip="Duration in seconds (2-30s; clamped to 2-15s in video-edit).",
                ),
                io.Boolean.Input(
                    "generate_audio",
                    default=True,
                    tooltip="Include generated audio (in video-edit, false preserves source audio).",
                ),
                io.Boolean.Input(
                    "enable_prompt_expansion",
                    default=False,
                    tooltip="Enable WAN 3.0 prompt optimizer.",
                ),
                io.Int.Input(
                    "seed",
                    default=-1,
                    min=-1,
                    max=2147483647,
                    step=1,
                    control_after_generate=False,
                    tooltip="Random seed (-1 uses a random seed).",
                ),
            ],
            outputs=[
                io.Video.Output("video", display_name="video", tooltip="Generated MP4 video."),
            ],
        )

    @classmethod
    def execute(
        cls,
        tier: str,
        mode: Mapping[str, Any],
        prompt: str,
        resolution: str,
        duration: int,
        generate_audio: bool,
        enable_prompt_expansion: bool,
        seed: int,
    ) -> io.NodeOutput:
        selected_mode = str(mode.get("mode", "text-to-video"))
        model_id = resolve_wan_model_id(tier, selected_mode)

        effective_duration = int(duration)
        if selected_mode == "video-edit" and effective_duration > 15:
            effective_duration = 15

        fields: dict[str, Any] = {
            "prompt": prompt,
            "resolution": resolution,
            "duration": effective_duration,
            "generate_audio": bool(generate_audio),
            "enable_prompt_expansion": bool(enable_prompt_expansion),
            "seed": int(seed),
            "aspect_ratio": mode.get("aspect_ratio"),
        }

        if selected_mode == "image-to-video":
            validate_before_upload(
                model_id,
                fields,
                {"image": mode.get("image") is not None, "last_image": mode.get("last_image") is not None},
            )
            client = WaveSpeedClient()
            if mode.get("image") is not None:
                fields["image"] = client.upload_bytes(single_image_to_png(mode["image"]), "wan3_first.png")
            if mode.get("last_image") is not None:
                fields["last_image"] = client.upload_bytes(single_image_to_png(mode["last_image"]), "wan3_last.png")
        elif selected_mode == "reference-to-video":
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
                fields["video"] = client.upload_bytes(raw, f"wan3_src_{name}")
            fields["reference_images"] = _upload_ref_images(client, mode.get("reference_images"))
            fields["reference_audios"] = _upload_ref_audios(client, mode.get("reference_audios"))
        elif selected_mode == "video-extend":
            validate_before_upload(
                model_id,
                fields,
                {"video": mode.get("video") is not None, "last_image": mode.get("last_image") is not None},
            )
            client = WaveSpeedClient()
            if mode.get("video") is not None:
                raw, name = video_input_to_bytes(mode["video"])
                fields["video"] = client.upload_bytes(raw, f"wan3_ext_{name}")
            if mode.get("last_image") is not None:
                fields["last_image"] = client.upload_bytes(single_image_to_png(mode["last_image"]), "wan3_last.png")
        else:
            validate_before_upload(model_id, fields, {})
            client = WaveSpeedClient()

        payload = build_strict_payload(model_id, fields)
        result = client.submit_and_poll(model_id, payload)
        video_url = str(result["outputs"][0])
        local_path = client.download_video_to_file(video_url, prefix="matrix_wan3")
        return io.NodeOutput(video_from_file(local_path))
