"""MATRIX WaveSpeed Nodes — ComfyUI V3 video generation pack (MAGI-2, WAN 3.0, Seedance 2.5)."""

from __future__ import annotations

WEB_DIRECTORY = "./web"

if __package__:
    from comfy_api.latest import ComfyExtension, io
    from ._core.key_store import register_key_routes
    from .nodes import (
        MATRIX_Magi2_WaveSpeed,
        MATRIX_Seedance25_WaveSpeed,
        MATRIX_Wan3_WaveSpeed,
    )

    class MatrixWaveSpeedExtension(ComfyExtension):
        async def on_load(self) -> None:
            register_key_routes()

        async def get_node_list(self) -> list[type[io.ComfyNode]]:
            return [
                MATRIX_Magi2_WaveSpeed,
                MATRIX_Wan3_WaveSpeed,
                MATRIX_Seedance25_WaveSpeed,
            ]

    async def comfy_entrypoint() -> ComfyExtension:
        return MatrixWaveSpeedExtension()
