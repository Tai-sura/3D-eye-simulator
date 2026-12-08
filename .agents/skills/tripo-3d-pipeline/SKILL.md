---
name: tripo-3d-pipeline
description: >-
  Generates raw 3D models and PBR textures via the Tripo3D API v3 Python SDK
  (.venv-3d), then hands them off to Blender 5.3 (via mcp-for-blender) and
  gltf-transform for anatomical multi-mesh splitting and web optimization.
  Use when generating 3D eye or anatomical base meshes from text prompts or
  reference images using TRIPO_API_KEY.
---

# Tripo3D to Blender & WebGL Asset Pipeline

Use this workflow when you want AI-generated 3D base meshes or organic ocular/anatomical components produced with your **Tripo3D API token** (`TRIPO_API_KEY`), refined in **Blender 5.3**, and compressed for **Three.js**.

## Prerequisites

1. **API Token**: Copy `.env.example` to `.env` in the workspace root and set `TRIPO_API_KEY=tsk_...` (or set `TRIPO_API_KEY` in your Windows user environment variables). Never commit `.env` or hardcode tokens in scripts.
2. **Isolated Python 3.12 Environment**: Already installed at `.venv-3d` with `tripo3d>=1.0.0` (API v3 SDK) and `python-dotenv`.
3. **Blender 5.3 + MCP**: Global `blender` MCP (`mcp-for-blender`) is configured in `~/.gemini/config/mcp_config.json`; enable **Interface: MCP for Blender** inside Blender Preferences → Add-ons and click **Start MCP Server** in the 3D Viewport `N` panel.

## Step 1: Verify Token Balance (Optional, Zero Credits)

```powershell
.\.venv-3d\Scripts\python.exe .agents\skills\tripo-3d-pipeline\scripts\generate_tripo_asset.py --check-balance
```

## Step 2: Generate a Raw GLB via Tripo3D API v3

All raw outputs go to `assets/raw/` (gitignored).

### Text-to-3D

```powershell
.\.venv-3d\Scripts\python.exe .agents\skills\tripo-3d-pipeline\scripts\generate_tripo_asset.py `
  --mode text `
  --prompt "anatomically accurate human eyeball cross-section showing sclera, iris, crystalline lens, ciliary body, retina, optic nerve, clean PBR textures, studio lighting" `
  --texture-quality detailed `
  --out assets/raw/eye_tripo.glb
```

### Image-to-3D (Recommended for Higher Structural Control)

```powershell
.\.venv-3d\Scripts\python.exe .agents\skills\tripo-3d-pipeline\scripts\generate_tripo_asset.py `
  --mode image `
  --image path/to/eye_reference.png `
  --texture-quality detailed `
  --out assets/raw/eye_from_ref.glb
```

Useful optional flags:
- `--model v3.1-20260211` (Tripo v3 model version)
- `--face-limit 30000` (cap polygon count before Blender retopology)
- `--quad` (request quad topology for cleaner subdivision/slicing in Blender)
- `--no-pbr` (disable PBR maps if only base geometry is needed)

## Step 3: Anatomical Splitting & Baking in Blender 5.3

Raw AI-generated meshes are single-shell approximations; **do not ship them directly** for optical eye simulations. Open or import `assets/raw/*.glb` in Blender 5.3 (or command Blender via the `blender` MCP):

1. **Separate Optical Meshes**: Split or rebuild the **Cornea** as an independent prolate dome (`R ≈ 7.72 mm`) separate from the **Sclera** and recessed **Iris/Pupil** plane (`ACD ≈ 3.05 mm`).
2. **Verify Scale & Origin**: Scale the globe to real-world proportions (`24.0 mm` AP diameter, e.g., `0.024` m or normalized `1.0` unit = `12 mm` radius) with the optical center or corneal apex aligned consistently along `+Z`.
3. **Bake / Author PBR Maps**: Ensure clean UVs and separate PBR textures for Iris (`albedo`, `normal`, `height`) and Sclera (`albedo`, `normal`, `roughness`).
4. **Export**: Export as `assets/build/human_eye_uncompressed.glb` (glTF 2.0 binary).

See [references/blender-tripo-asset-pipeline.md](../../../references/blender-tripo-asset-pipeline.md) for the full mesh architecture and baking checklist.

## Step 4: Compress for WebGL with `gltf-transform`

### Ready Immediately (Draco + WebP, Zero Extra Binary Required)

```powershell
gltf-transform optimize assets/build/human_eye_uncompressed.glb assets/human_eye.glb `
  --compress draco `
  --texture-compress webp `
  --texture-size 2048
```

### Maximum GPU VRAM Efficiency (Draco + KTX2, Requires `toktx` on PATH)

```powershell
gltf-transform optimize assets/build/human_eye_uncompressed.glb assets/human_eye.glb `
  --compress draco `
  --texture-compress ktx2 `
  --texture-size 2048
```

Then verify the resulting asset in Three.js using `threejs-loaders` and `site-check`.
