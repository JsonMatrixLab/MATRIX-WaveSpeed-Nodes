"""MATRIX MAGI-2 WaveSpeed — Sand AI MAGI-2 (480B) ComfyUI V3 node (3 endpoints)."""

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
from .._core.schemas import build_strict_payload, resolve_magi2_model_id, validate_before_upload

_AR_ALL = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"]
_AR_I2V = ["auto", "16:9", "9:16", "1:1", "4:3", "3:4"]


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


def _upload_image_group(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    idx = 0
    for tensor in extract_ordered_autogrow(group):
        for png in image_tensor_to_png_list(tensor):
            idx += 1
            urls.append(client.upload_bytes(png, f"magi2_ref_{idx:02d}.png"))
    return urls


def _upload_video_group(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    for idx, vid in enumerate(extract_ordered_autogrow(group), start=1):
        raw, name = video_input_to_bytes(vid)
        urls.append(client.upload_bytes(raw, f"magi2_vid_{idx:02d}_{name}"))
    return urls


def _upload_audio_group(client: WaveSpeedClient, group: Any) -> list[str]:
    urls: list[str] = []
    for idx, aud in enumerate(extract_ordered_autogrow(group), start=1):
        raw, name = audio_input_to_wav_bytes(aud)
        urls.append(client.upload_bytes(raw, f"magi2_aud_{idx:02d}_{name}"))
    return urls


class MATRIX_Magi2_WaveSpeed(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id="MATRIX_Magi2_WaveSpeed",
            display_name="MATRIX MAGI-2 WaveSpeed",
            category="MATRIX LAB/Video/WaveSpeed",
            description="Sand AI MAGI-2 (480B) video generation with native sound via WaveSpeed API v3.",
            inputs=[
                io.DynamicCombo.Input(
                    "mode",
                    options=[
                        io.DynamicCombo.Option(
                            "reference-to-video",
                            [
                                _autogrow(io.Image, "images", "image", "image", 10),
                                _autogrow(io.Video, "videos", "video", "video", 5),
                                _autogrow(io.Audio, "audios", "audio", "audio", 5),
                                io.Combo.Input("aspect_ratio", options=_AR_ALL, default="16:9"),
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
                            "text-to-video",
                            [
                                io.Combo.Input("aspect_ratio", options=_AR_ALL, default="16:9"),
                            ],
                        ),
                    ],
                    tooltip="Select MAGI-2 generation mode.",
                ),
                io.String.Input(
                    "prompt",
                    multiline=True,
                    default="",
                    tooltip="Describe scene, motion, camera, and sound (max 15,000 characters).",
                ),
                io.Int.Input(
                    "duration",
                    default=5,
                    min=4,
                    max=30,
                    step=1,
                    tooltip="Video duration in whole seconds (4-30s, $0.08/s).",
                ),
                io.Boolean.Input(
                    "generate_audio",
                    default=True,
                    tooltip="Generate synchronized native audio (included in price).",
                ),
            ],
            outputs=[
                io.Video.Output("video", display_name="video", tooltip="Generated MP4 video."),
            ],
        )

    @classmethod
    def execute(
        cls,
        mode: Mapping[str, Any],
        prompt: str,
        duration: int,
        generate_audio: bool,
    ) -> io.NodeOutput:
        selected_mode = str(mode.get("mode", "reference-to-video"))
        model_id = resolve_magi2_model_id(selected_mode)

        fields: dict[str, Any] = {
            "prompt": prompt,
            "duration": int(duration),
            "generate_audio": bool(generate_audio),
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
                fields["image"] = client.upload_bytes(single_image_to_png(mode["image"]), "magi2_first.png")
            if mode.get("last_image") is not None:
                fields["last_image"] = client.upload_bytes(single_image_to_png(mode["last_image"]), "magi2_last.png")
        elif selected_mode == "reference-to-video":
            img_items = extract_ordered_autogrow(mode.get("images"))
            vid_items = extract_ordered_autogrow(mode.get("videos"))
            aud_items = extract_ordered_autogrow(mode.get("audios"))
            validate_before_upload(
                model_id,
                fields,
                {},
                {"images": len(img_items), "videos": len(vid_items), "audios": len(aud_items)},
            )
            client = WaveSpeedClient()
            fields["images"] = _upload_image_group(client, mode.get("images"))
            fields["videos"] = _upload_video_group(client, mode.get("videos"))
            fields["audios"] = _upload_audio_group(client, mode.get("audios"))
        else:
            validate_before_upload(model_id, fields, {})
            client = WaveSpeedClient()

        payload = build_strict_payload(model_id, fields)
        result = client.submit_and_poll(model_id, payload)
        video_url = str(result["outputs"][0])
        local_path = client.download_video_to_file(video_url, prefix="matrix_magi2")
        return io.NodeOutput(video_from_file(local_path))
