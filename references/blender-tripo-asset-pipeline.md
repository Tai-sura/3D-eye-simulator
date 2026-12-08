# Blender 5.3 + Tripo3D + gltf-transform Asset Pipeline

How to move from AI-generated or open-source anatomical base models to a lightweight, museum-grade `.glb` ready for Three.js.

---

## 1. Required Multi-Mesh Eye Architecture

Never export a single merged eyeball sphere. Separate the model into named sub-meshes/groups so Three.js can assign distinct optical materials, cutaway states, and raycast anchors:

| Mesh / Group Name | Geometry Notes | Material & Maps |
|---|---|---|
| `Cornea` | Prolate dome bulging forward over iris (`R ≈ 7.72 mm`, `ACD ≈ 3.05 mm`) | `MeshPhysicalMaterial` (`transmission: 1`, `ior: 1.376`) |
| `Iris` | Slightly anterior-convex disc recessed behind cornea, UV-mapped radially | Albedo + Normal + Height (for radial crypt depth & pupil warp) |
| `Sclera` | Outer collagen shell with limbal transition & subtle anterior flattening | Albedo (fine veins) + Normal + Roughness (wet tear-film sheen) |
| `Lens` | Biconvex ellipsoid (`9.1 × 3.8 mm`) centered behind pupil; morph/scale on `Z` for accommodation | `MeshPhysicalMaterial` (`ior: 1.41`) |
| `Ciliary_Zonules` | Scalloped ciliary ring + radial suspensory fibers (visible in Cutaway) | Standard PBR / semi-translucent fibers |
| `Retina_Choroid` | Inner posterior cup with macular/foveal pit and converging retinal vasculature | Albedo + Normal (branching vessels) + Emissive accents |
| `Optic_Nerve` | Pale optic disc (`15.5°` nasal offset) + posterior nerve sheath | Standard PBR |
| `Extraocular_Muscles` | Rectus muscle bands attaching to sclera (optional anatomical context) | Standard PBR matte-wet muscle |

---

## 2. Tripo3D → Blender 5.3 Workflow

1. **Generate Raw Mesh (`tripo-3d-pipeline` skill)**:
   - Use `.venv-3d\Scripts\python.exe .agents\skills\tripo-3d-pipeline\scripts\generate_tripo_asset.py` (with `TRIPO_API_KEY` in `.env`) OR use **Tripo 3D Blender Add-on** (`tools/blender-addons/tripo-3d-for-blender.zip`).
   - Prefer `--mode image` with a clean medical illustration/orthographic diagram when generating complex cutaway internal structures.
2. **Import & Inspect via Blender MCP (`mcp-for-blender`)**:
   - Open Blender 5.3, enable **Interface: MCP for Blender**, and start the MCP server in the Viewport `N` panel.
   - Ask Antigravity (via `blender` MCP) to inspect mesh hierarchy, re-center the globe origin to `[0, 0, 0]`, orient the optical axis along `+Z`, and split/remodel clean optical surfaces (`Cornea`, `Iris`, `Lens`).
3. **Bake High-Resolution Iris & Sclera Maps**:
   - Sculpt or procedurally generate iris trabeculae/crypts/collarette on a high-poly ring, then bake **Tangent Normal** and **Height** maps (`1024×1024` or `2048×2048`) onto the low-poly `Iris` UV disc.
   - Keep `Sclera` vein albedo + roughness maps clean at `1024×1024` or `2048×2048` (do not use `4096×4096` for web delivery).
4. **Export glTF 2.0 Binary (`.glb`)**:
   - `File > Export > glTF 2.0 (.glb/.gltf)`
   - Enable `+Y Up`, `Apply Modifiers`, `UVs`, `Normals`, and `Materials: Export`.

---

## 3. Web Optimization with `gltf-transform` (`v4.5.1` Installed)

Raw Blender exports and PNG textures easily exceed `10–15 MiB` (for comparison, `human-eye.wasmer.app` loads ~`11.77 MiB` of uncompressed `.glb` + `.png` files). Shrink payload size by **70–90%** before shipping:

### Option A: Immediate Ready Pipeline (Draco Geometry + WebP Textures)

Works out-of-the-box right now with zero extra system dependencies:

```powershell
gltf-transform optimize assets/build/eye_raw.glb assets/human_eye.glb `
  --compress draco `
  --texture-compress webp `
  --texture-size 2048
```

### Option B: Maximum VRAM Efficiency (Draco + KTX2 / Basis Universal)

KTX2 keeps textures compressed inside GPU VRAM (preventing mobile Safari/Android crashes). Requires Khronos **`toktx.exe`** on Windows `PATH`:

1. Download and install the official Windows release (latest verified release `v4.4.2`):
   - [KTX-Software-4.4.2-Windows-x64.exe](https://github.com/KhronosGroup/KTX-Software/releases/download/v4.4.2/KTX-Software-4.4.2-Windows-x64.exe)
2. Ensure `toktx --version` runs cleanly in PowerShell.
3. Run:
   ```powershell
   # All-in-one Draco + KTX2
   gltf-transform optimize assets/build/eye_raw.glb assets/human_eye.glb `
     --compress draco `
     --texture-compress ktx2 `
     --texture-size 2048

   # Or fine-grained: UASTC for sharp Iris/Sclera normal maps, ETC1S for albedo
   gltf-transform uastc assets/build/eye_draco.glb assets/human_eye.glb --slots "*normal*" --level 4 --rdo --zstd 18
   ```

### Inspection & Validation

```powershell
gltf-transform inspect assets/human_eye.glb
```
Check triangle counts, texture VRAM footprint, and draw-call node count before integrating into Three.js.
