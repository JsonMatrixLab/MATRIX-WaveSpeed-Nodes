"""Shared WaveSpeed API v3 client: 2-step direct-to-storage upload, async submit, poll, download."""

from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import time
from typing import Any

import requests

from .key_store import resolve_wavespeed_key

BASE_URL = "https://api.wavespeed.ai"
DEFAULT_POLL_INTERVAL = 2.0
DEFAULT_TIMEOUT_SEC = 900.0


class WaveSpeedError(RuntimeError):
    """Raised when a WaveSpeed v3 request fails or returns a failed prediction."""


class WaveSpeedClient:
    """Thin, testable WaveSpeed API v3 client with in-memory SHA-256 upload cache."""

    def __init__(
        self,
        api_key: str | None = None,
        session: requests.Session | None = None,
        base_url: str = BASE_URL,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout_sec: float = DEFAULT_TIMEOUT_SEC,
    ) -> None:
        if api_key is None:
            resolved, _src = resolve_wavespeed_key()
            api_key = resolved
        if not api_key or not api_key.strip():
            raise WaveSpeedError(
                "WaveSpeed API key is missing. Enter your key in the node's API Key field or set WAVESPEED_API_KEY."
            )
        self._api_key = api_key.strip()
        self._session = session or requests.Session()
        self._base_url = base_url.rstrip("/")
        self._poll_interval = float(poll_interval)
        self._timeout_sec = float(timeout_sec)
        self._upload_cache: dict[str, str] = {}

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def get_balance(self) -> float:
        resp = self._session.get(
            f"{self._base_url}/api/v3/balance",
            headers=self._auth_headers(),
            timeout=20,
        )
        if resp.status_code != 200:
            raise WaveSpeedError(f"Balance check failed ({resp.status_code}): {resp.text[:300]}")
        body = resp.json()
        return float(body.get("data", {}).get("balance", 0.0))

    def upload_bytes(self, data: bytes, filename: str) -> str:
        """2-step direct-to-storage upload. PUT sends storage headers only (NO Authorization header)."""
        if not data:
            raise WaveSpeedError(f"Cannot upload empty media payload ({filename}).")
        digest = hashlib.sha256(data).hexdigest()
        cache_key = f"{digest}:{Path(filename).suffix.lower()}"
        if cache_key in self._upload_cache:
            return self._upload_cache[cache_key]

        step1 = self._session.post(
            f"{self._base_url}/api/v3/media/uploads",
            headers=self._auth_headers(),
            json={"filename": filename, "size": len(data)},
            timeout=30,
        )
        if step1.status_code not in (200, 201):
            raise WaveSpeedError(
                f"WaveSpeed media upload init failed ({step1.status_code}): {step1.text[:300]}"
            )
        payload = step1.json().get("data") or {}
        upload_info = payload.get("upload") or {}
        upload_url = upload_info.get("url")
        upload_headers = dict(upload_info.get("headers") or {})
        download_url = payload.get("download_url")
        if not upload_url or not download_url:
            raise WaveSpeedError(f"WaveSpeed media upload init returned incomplete URLs: {payload}")

        # Strip any Authorization header before direct PUT to object storage
        clean_headers = {
            k: v for k, v in upload_headers.items() if k.lower() != "authorization"
        }
        step2 = self._session.put(
            upload_url,
            headers=clean_headers,
            data=data,
            timeout=120,
        )
        if step2.status_code not in (200, 201, 204):
            raise WaveSpeedError(
                f"WaveSpeed media storage PUT failed ({step2.status_code}): {step2.text[:300]}"
            )
        self._upload_cache[cache_key] = str(download_url)
        return str(download_url)

    def submit_and_poll(self, model_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit prediction to POST /api/v3/{model_id} and poll until completed or failed."""
        submit_url = f"{self._base_url}/api/v3/{model_id.lstrip('/')}"
        resp = self._session.post(
            submit_url,
            headers=self._auth_headers(),
            json=payload,
            timeout=60,
        )
        if resp.status_code not in (200, 201, 202):
            raise WaveSpeedError(
                f"WaveSpeed submit failed for {model_id} ({resp.status_code}): {resp.text[:500]}"
            )
        body = resp.json()
        data = body.get("data") or {}
        pred_id = data.get("id")
        poll_url = (data.get("urls") or {}).get("get") or (
            f"{self._base_url}/api/v3/predictions/{pred_id}/result" if pred_id else None
        )
        if not poll_url:
            if data.get("status") == "completed" and data.get("outputs"):
                return data
            raise WaveSpeedError(f"WaveSpeed submit returned no prediction ID or poll URL: {body}")

        deadline = time.monotonic() + self._timeout_sec
        consecutive_errors = 0
        max_transient_errors = 5
        transient_codes = {429, 500, 502, 503, 504}

        def _check_interrupt() -> None:
            try:
                import comfy.model_management as mm  # type: ignore

                mm.throw_exception_if_processing_interrupted()
            except ImportError:
                pass

        while True:
            _check_interrupt()
            status = str(data.get("status", "")).lower()
            if status == "completed":
                outputs = data.get("outputs") or []
                if not outputs:
                    raise WaveSpeedError(f"WaveSpeed prediction {pred_id} completed with no outputs.")
                return data
            if status in ("failed", "canceled", "cancelled", "error"):
                err = data.get("error") or data.get("message") or "Unknown provider error"
                raise WaveSpeedError(f"WaveSpeed prediction {pred_id} failed: {err}")
            if time.monotonic() >= deadline:
                raise WaveSpeedError(f"WaveSpeed prediction {pred_id} timed out after {self._timeout_sec:.0f}s.")

            sleep_sec = self._poll_interval if consecutive_errors == 0 else min(10.0, self._poll_interval * (consecutive_errors + 1))
            time.sleep(sleep_sec)
            _check_interrupt()
            try:
                poll = self._session.get(
                    poll_url,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    timeout=30,
                )
            except requests.RequestException as exc:
                consecutive_errors += 1
                if consecutive_errors >= max_transient_errors:
                    raise WaveSpeedError(
                        f"WaveSpeed poll network error for {pred_id} after {consecutive_errors} retries: {exc}"
                    ) from exc
                continue

            if poll.status_code in transient_codes:
                consecutive_errors += 1
                if consecutive_errors >= max_transient_errors:
                    raise WaveSpeedError(
                        f"WaveSpeed poll failed for {pred_id} ({poll.status_code}) after {consecutive_errors} retries: {poll.text[:300]}"
                    )
                continue

            if poll.status_code != 200:
                raise WaveSpeedError(
                    f"WaveSpeed poll failed for {pred_id} ({poll.status_code}): {poll.text[:300]}"
                )
            try:
                parsed = poll.json()
            except ValueError as exc:
                consecutive_errors += 1
                if consecutive_errors >= max_transient_errors:
                    raise WaveSpeedError(
                        f"WaveSpeed poll returned invalid JSON for {pred_id} after {consecutive_errors} retries."
                    ) from exc
                continue

            consecutive_errors = 0
            data = parsed.get("data") or {}

    def download_video_to_file(self, video_url: str, output_dir: Path | None = None, prefix: str = "wavespeed") -> Path:
        """Download finished video URL to a local file inside ComfyUI temp directory."""
        if output_dir is None:
            try:
                import folder_paths  # type: ignore

                output_dir = Path(folder_paths.get_temp_directory())
            except Exception:
                output_dir = Path(tempfile.gettempdir())
        output_dir.mkdir(parents=True, exist_ok=True)

        ext = ".mov" if video_url.lower().split("?", 1)[0].endswith(".mov") else ".mp4"
        digest = hashlib.sha256(f"{video_url}:{time.time_ns()}".encode("utf-8")).hexdigest()[:12]
        target = output_dir / f"{prefix}_{digest}{ext}"

        try:
            with self._session.get(video_url, stream=True, timeout=180) as resp:
                if resp.status_code != 200:
                    raise WaveSpeedError(f"Video download failed ({resp.status_code}): {video_url}")
                with target.open("wb") as handle:
                    for chunk in resp.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            handle.write(chunk)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return target


def video_from_file(path: Path) -> Any:
    """Wrap a downloaded MP4/MOV path into ComfyUI's native VideoFromFile output."""
    from comfy_api.latest import InputImpl  # type: ignore

    return InputImpl.VideoFromFile(str(path))
