"""Convert standard ComfyUI IMAGE, VIDEO, and AUDIO objects into uploadable bytes."""

from __future__ import annotations

from collections.abc import Mapping
import io
from pathlib import Path
import tempfile
from typing import Any
import wave

import numpy as np
from PIL import Image


def extract_ordered_autogrow(group: Any) -> list[Any]:
    """Return Autogrow items in deterministic numeric slot order."""
    if group is None:
        return []
    if isinstance(group, Mapping):
        def _key(pair: tuple[str, Any]) -> tuple[int, int | str]:
            name = str(pair[0])
            suffix = name.rsplit("_", 1)[-1]
            return (0, int(suffix)) if suffix.isdigit() else (1, name)

        ordered = sorted(group.items(), key=_key)
        return [val for _k, val in ordered if val is not None]
    if isinstance(group, (list, tuple)):
        return [val for val in group if val is not None]
    return [group]


def _tensor_to_numpy(tensor: Any) -> np.ndarray:
    if hasattr(tensor, "detach"):
        t = tensor.detach().cpu()
        if hasattr(t, "float"):
            t = t.float()
        arr = t.numpy()
    else:
        arr = np.asarray(tensor)
    return arr


def image_tensor_to_png_list(image: Any) -> list[bytes]:
    """Encode a ComfyUI IMAGE tensor [B, H, W, C] (or [H, W, C]) into PNG byte buffers."""
    if image is None:
        return []
    arr = _tensor_to_numpy(image)
    if arr.ndim == 3:
        arr = arr[None, ...]
    if arr.ndim != 4:
        raise ValueError(f"Expected IMAGE tensor with 3 or 4 dims, got shape {arr.shape}.")
    out: list[bytes] = []
    for frame in arr:
        clipped = np.clip(frame, 0.0, 1.0)
        uint8 = (clipped * 255.0).round().astype(np.uint8)
        if uint8.shape[-1] == 4:
            pil = Image.fromarray(uint8, mode="RGBA")
        elif uint8.shape[-1] == 1:
            pil = Image.fromarray(uint8[..., 0], mode="L").convert("RGB")
        else:
            pil = Image.fromarray(uint8[..., :3], mode="RGB")
        buf = io.BytesIO()
        pil.save(buf, format="PNG")
        out.append(buf.getvalue())
    return out


def single_image_to_png(image: Any) -> bytes:
    frames = image_tensor_to_png_list(image)
    if not frames:
        raise ValueError("Image input is empty.")
    return frames[0]


def video_input_to_bytes(video: Any) -> tuple[bytes, str]:
    """Extract raw bytes and filename from a ComfyUI VIDEO input object or path."""
    if video is None:
        raise ValueError("Video input is required.")
    if isinstance(video, (str, Path)):
        p = Path(video)
        return p.read_bytes(), p.name or "input.mp4"
    has_trim = callable(getattr(video, "get_active_trim_window", None)) and any(
        v != 0 for v in (video.get_active_trim_window() or ())
    )
    has_crop = callable(getattr(video, "get_active_crop_rect", None)) and (
        video.get_active_crop_rect() is not None
    )
    if not (has_trim or has_crop) and hasattr(video, "get_stream_source"):
        src = video.get_stream_source()
        if isinstance(src, (str, Path)) and Path(src).is_file():
            p = Path(src)
            return p.read_bytes(), p.name or "input.mp4"
        if hasattr(src, "read"):
            pos = src.tell() if hasattr(src, "tell") else None
            if hasattr(src, "seek"):
                src.seek(0)
            data = src.read()
            if pos is not None and hasattr(src, "seek"):
                src.seek(pos)
            return data, "input.mp4"
    if hasattr(video, "save_to"):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "input.mp4"
            video.save_to(str(out_path))
            return out_path.read_bytes(), "input.mp4"
    raise ValueError(f"Unsupported VIDEO input type: {type(video).__name__}")


def audio_input_to_wav_bytes(audio: Any) -> tuple[bytes, str]:
    """Encode a standard ComfyUI AUDIO dict {'waveform': Tensor, 'sample_rate': int} to WAV bytes."""
    if audio is None:
        raise ValueError("Audio input is required.")
    if isinstance(audio, (str, Path)):
        p = Path(audio)
        return p.read_bytes(), p.name or "input.wav"
    if not isinstance(audio, Mapping) or "waveform" not in audio or "sample_rate" not in audio:
        raise ValueError("Expected ComfyUI AUDIO dict with 'waveform' and 'sample_rate'.")

    sr = int(audio["sample_rate"])
    wf = _tensor_to_numpy(audio["waveform"])
    # Standard ComfyUI AUDIO waveform shape is [batch, channels, samples]
    if wf.ndim == 3:
        wf = wf[0]
    if wf.ndim == 2:
        # [channels, samples] -> [samples, channels]
        channels = int(wf.shape[0])
        wf = wf.T
    else:
        channels = 1
    pcm = np.clip(wf, -1.0, 1.0)
    int16 = (pcm * 32767.0).round().astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf_out:
        wf_out.setnchannels(channels)
        wf_out.setsampwidth(2)
        wf_out.setframerate(sr)
        wf_out.writeframes(int16.tobytes())
    return buf.getvalue(), "input.wav"
