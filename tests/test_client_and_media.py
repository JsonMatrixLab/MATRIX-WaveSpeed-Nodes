"""Verify WaveSpeed client 2-step upload (no auth on PUT), polling, media encoding, and key store."""

from __future__ import annotations

import importlib
import io as pyio
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import pytest

key_store = importlib.import_module("matrix_wavespeed_nodes._core.key_store")
media = importlib.import_module("matrix_wavespeed_nodes._core.media")
client_mod = importlib.import_module("matrix_wavespeed_nodes._core.client")


class _FakeResp:
    def __init__(self, status_code: int = 200, json_data: Any = None, content: bytes = b""):
        self.status_code = status_code
        self._json = json_data
        self.content = content
        self.text = str(json_data)

    def json(self) -> Any:
        return self._json

    def iter_content(self, chunk_size: int = 65536):
        yield self.content


def test_key_store_save_mask_and_clear(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("WAVESPEED_API_KEY", raising=False)
    st0 = key_store.key_status_payload(tmp_path)
    assert st0 == {"configured": False, "source": "none", "masked": ""}

    st1 = key_store.save_local_key("ws_test_secret_9876", tmp_path)
    assert st1["configured"] is True
    assert st1["source"] == "local"
    assert st1["masked"].endswith("9876")
    assert "ws_test_secret" not in st1["masked"]

    raw, src = key_store.resolve_wavespeed_key(tmp_path)
    assert raw == "ws_test_secret_9876"
    assert src == "local"

    st2 = key_store.clear_local_key(tmp_path)
    assert st2["configured"] is False


def test_two_step_upload_put_has_no_authorization_header():
    calls: list[tuple[str, str, dict]] = []

    class FakeSession:
        def post(self, url, headers=None, json=None, timeout=None):
            calls.append(("POST", url, dict(headers or {})))
            return _FakeResp(
                200,
                {
                    "data": {
                        "upload": {
                            "url": "https://storage.example.com/presigned",
                            "headers": {"Content-Type": "image/png", "x-amz-acl": "private"},
                        },
                        "download_url": "https://cdn.example.com/uploaded.png",
                    }
                },
            )

        def put(self, url, data=None, headers=None, timeout=None):
            calls.append(("PUT", url, dict(headers or {})))
            return _FakeResp(200)

    c = client_mod.WaveSpeedClient(api_key="ws_dummy_key", session=FakeSession())
    download_url = c.upload_bytes(b"\x89PNG\r\n\x1a\n", "frame.png")
    assert download_url == "https://cdn.example.com/uploaded.png"
    assert len(calls) == 2
    assert calls[0][0] == "POST"
    assert "Authorization" in calls[0][2]
    assert calls[1][0] == "PUT"
    # Critical WaveSpeed v3 invariant: storage PUT MUST NOT send Authorization header
    assert not any(k.lower() == "authorization" for k in calls[1][2])


def test_submit_and_poll_happy_path():
    poll_count = {"n": 0}

    class FakeSession:
        def post(self, url, headers=None, json=None, timeout=None):
            return _FakeResp(200, {"data": {"id": "pred_123", "status": "processing"}})

        def get(self, url, headers=None, timeout=None):
            poll_count["n"] += 1
            if poll_count["n"] == 1:
                return _FakeResp(200, {"data": {"id": "pred_123", "status": "processing"}})
            return _FakeResp(
                200,
                {"data": {"id": "pred_123", "status": "completed", "outputs": ["https://cdn.example.com/out.mp4"]}},
            )

    c = client_mod.WaveSpeedClient(api_key="ws_dummy_key", session=FakeSession(), poll_interval=0.01)
    result = c.submit_and_poll("sand-ai/magi-2/text-to-video", {"prompt": "hi", "duration": 4})
    assert result["status"] == "completed"
    assert result["outputs"] == ["https://cdn.example.com/out.mp4"]
    assert poll_count["n"] == 2


def test_media_encoders_and_autogrow_ordering():
    arr = np.zeros((2, 16, 16, 3), dtype=np.float32)
    arr[0, :, :, 0] = 1.0
    pngs = media.image_tensor_to_png_list(arr)
    assert len(pngs) == 2
    im = Image.open(pyio.BytesIO(pngs[0]))
    assert im.size == (16, 16)

    wav_bytes, fname = media.audio_input_to_wav_bytes(
        {"waveform": np.zeros((1, 2, 1600), dtype=np.float32), "sample_rate": 16000}
    )
    assert fname.endswith(".wav")
    with wave.open(pyio.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getframerate() == 16000

    ordered = media.extract_ordered_autogrow({"image_02": "B", "image_01": "A", "image_03": None})
    assert ordered == ["A", "B"]


def test_poll_retries_transient_502_before_succeeding():
    calls = {"n": 0}

    class FlakySession:
        def post(self, url, headers=None, json=None, timeout=None):
            return _FakeResp(200, {"data": {"id": "pred_flaky", "status": "processing"}})

        def get(self, url, headers=None, timeout=None):
            calls["n"] += 1
            if calls["n"] <= 2:
                return _FakeResp(502, {"error": "bad gateway"})
            return _FakeResp(
                200,
                {"data": {"id": "pred_flaky", "status": "completed", "outputs": ["https://cdn.example.com/ok.mp4"]}},
            )

    c = client_mod.WaveSpeedClient(api_key="ws_dummy_key", session=FlakySession(), poll_interval=0.001)
    result = c.submit_and_poll("sand-ai/magi-2/text-to-video", {"prompt": "hi", "duration": 4})
    assert result["status"] == "completed"
    assert calls["n"] == 3


def test_download_cleans_up_partial_file_on_stream_error(tmp_path: Path):
    class BrokenStreamResp:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def iter_content(self, chunk_size: int = 65536):
            yield b"partial_mp4_bytes"
            raise RuntimeError("connection reset")

    class BrokenSession:
        def get(self, url, stream=True, timeout=None):
            return BrokenStreamResp()

    c = client_mod.WaveSpeedClient(api_key="ws_dummy_key", session=BrokenSession())
    with pytest.raises(RuntimeError, match="connection reset"):
        c.download_video_to_file("https://cdn.example.com/v.mp4", output_dir=tmp_path)
    assert list(tmp_path.glob("*")) == []


def test_trimmed_video_materializes_via_save_to():
    class TrimmedVideo:
        def get_active_trim_window(self):
            return (1.0, 3.0)

        def get_active_crop_rect(self):
            return None

        def get_stream_source(self):
            raise AssertionError("Must not read raw untrimmed source")

        def save_to(self, path: str):
            Path(path).write_bytes(b"trimmed_mp4")

    data, name = media.video_input_to_bytes(TrimmedVideo())
    assert data == b"trimmed_mp4"
    assert name == "input.mp4"
