"""Local non-serialized WaveSpeed API key store with environment fallback."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_KEY_FILENAME = "matrix_wavespeed_key.json"
_ROUTES_REGISTERED = False


def _user_dir() -> Path:
    try:
        import folder_paths  # type: ignore

        base = Path(folder_paths.get_user_directory())
    except Exception:
        base = Path.cwd() / ".matrix_wavespeed_user"
    base.mkdir(parents=True, exist_ok=True)
    return base


def key_file_path(override_dir: Path | None = None) -> Path:
    base = override_dir if override_dir is not None else _user_dir()
    base.mkdir(parents=True, exist_ok=True)
    return base / _KEY_FILENAME


def mask_key(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    tail = cleaned[-4:] if len(cleaned) >= 8 else ""
    return f"••••••••{tail}"


def resolve_wavespeed_key(override_dir: Path | None = None) -> tuple[str, str]:
    """Return (raw_key, source) from local user store first, then WAVESPEED_API_KEY env."""
    path = key_file_path(override_dir)
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            stored = str(data.get("api_key", "")).strip()
            if stored:
                return stored, "local"
        except (OSError, json.JSONDecodeError):
            pass
    env_key = os.environ.get("WAVESPEED_API_KEY", "").strip()
    if env_key:
        return env_key, "env"
    return "", "none"


def save_local_key(api_key: str, override_dir: Path | None = None) -> dict[str, Any]:
    cleaned = api_key.strip()
    if not cleaned:
        raise ValueError("API key cannot be empty.")
    path = key_file_path(override_dir)
    path.write_text(
        json.dumps({"provider": "wavespeed", "api_key": cleaned}, indent=2),
        encoding="utf-8",
    )
    return key_status_payload(override_dir)


def clear_local_key(override_dir: Path | None = None) -> dict[str, Any]:
    path = key_file_path(override_dir)
    if path.is_file():
        path.unlink()
    return key_status_payload(override_dir)


def key_status_payload(override_dir: Path | None = None) -> dict[str, Any]:
    raw, source = resolve_wavespeed_key(override_dir)
    return {
        "configured": bool(raw),
        "source": source,
        "masked": mask_key(raw),
    }


def register_key_routes(route_path: str = "/matrix-wavespeed/key") -> None:
    """Register local ComfyUI PromptServer endpoints for masked key management."""
    global _ROUTES_REGISTERED
    if _ROUTES_REGISTERED:
        return
    try:
        from aiohttp import web  # type: ignore
        from server import PromptServer  # type: ignore
    except Exception:
        return

    routes = PromptServer.instance.routes

    # Avoid duplicate aiohttp route registration if another MATRIX WaveSpeed pack registered it
    for route in list(routes):
        if getattr(route, "path", None) == route_path:
            _ROUTES_REGISTERED = True
            return

    @routes.get(route_path)
    async def _get_key(_request: Any) -> Any:
        return web.json_response(key_status_payload())

    @routes.post(route_path)
    async def _post_key(request: Any) -> Any:
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "Invalid JSON body."}, status=400)
        if not isinstance(body, dict) or not isinstance(body.get("api_key"), str):
            return web.json_response({"error": "'api_key' must be a non-empty string."}, status=400)
        try:
            payload = save_local_key(body["api_key"])
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)
        return web.json_response(payload)

    @routes.delete(route_path)
    async def _delete_key(_request: Any) -> Any:
        return web.json_response(clear_local_key())

    _ROUTES_REGISTERED = True
