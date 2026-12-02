# MATRIX WaveSpeed Nodes

Native ComfyUI V3 video generation nodes for WaveSpeed API v3, built with the MATRIX HALO interface for both Classic 1.0 and Nodes 2.0.

## Included Nodes

| Node | Models & Modes | Output |
|---|---|---|
| **MATRIX MAGI-2 WaveSpeed** | Sand AI MAGI-2 (480B): `reference-to-video`, `image-to-video`, `text-to-video` (3 endpoints) | `video` (`SaveVideo` compatible) |
| **MATRIX WAN 3.0 WaveSpeed** | Alibaba WAN 3.0 Standard & Prime: `text-to-video`, `image-to-video`, `reference-to-video`, `video-edit`, `video-extend` (10 endpoints) | `video` (`SaveVideo` compatible) |
| **MATRIX SEEDANCE 2.5 WaveSpeed** | ByteDance Seedance 2.5 Standard & Flash (Normal & Turbo): `text-to-video`, `image-to-video`, `reference-to-video`, `video-edit`, `video-extend`, `motion-control`, `talking-avatar` (22 endpoints) | `video` (`SaveVideo` compatible) |

## Features

- **Standard ComfyUI IO**: Accepts standard `IMAGE`, `VIDEO`, and `AUDIO` inputs (with V3 `Autogrow` multi-reference sockets) and returns a standard `VIDEO` output that plugs directly into `SaveVideo`.
- **Safe API Key Storage**: Enter your WaveSpeed API key in the masked top bar (`Save` / `Clear`). Keys are stored locally inside your ComfyUI user directory (`matrix_wavespeed_key.json`) and are never serialized into workflow JSON or PNG metadata. `WAVESPEED_API_KEY` environment fallback is also supported.
- **Strict Payload Validation**: Automatically enforces WaveSpeed v3 `additionalProperties: false` schemas across all 35 endpoints, uploading local media via the 2-step `/api/v3/media/uploads` flow.
- **MATRIX HALO UI**: Works seamlessly in both Classic 1.0 and Nodes 2.0 with click-and-slide duration scrubbing, fluid resizing prompt box, and toggleable motion (`Settings -> MATRIXLAB.HALO.Motion`).

## Installation

Clone into your ComfyUI `custom_nodes` directory and install requirements:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/JsonMatrixLab/MATRIX-WaveSpeed-Nodes.git
pip install -r MATRIX-WaveSpeed-Nodes/requirements.txt
```

Restart ComfyUI and search for `MATRIX MAGI-2 WaveSpeed`, `MATRIX WAN 3.0 WaveSpeed`, or `MATRIX SEEDANCE 2.5 WaveSpeed` under `MATRIX LAB/Video`.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
