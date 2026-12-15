# Human Eye 3D Interactive Development — Technical Reference Pack

This folder holds curated offline specifications, rendering patterns, asset pipelines, and UX benchmarks for building a production-grade interactive 3D human eye biology & optics web application.

## Reference Index

| Document | Purpose |
|---|---|
| [3d-eye-simulator-playbook.md](./3d-eye-simulator-playbook.md) | **完整功能參考庫、31 項實戰踩坑 Postmortem 紀錄、3D 解剖拆解／X-Ray／Stage 7 淡化／手機影院導覽規格與雙階段發佈／技能索引**（對齊線上現行版本 `eye-v2.html`） |
| [ocular-anatomy-optics-spec.md](./ocular-anatomy-optics-spec.md) | Biometric constants (Navarro/Gullstrand), anatomical part hierarchy, refractive defects, photoreceptor spectral curves, and exact thin-lens / blur-circle formulas |
| [threejs-eye-rendering-guide.md](./threejs-eye-rendering-guide.md) | Three.js `MeshPhysicalMaterial` cornea/lens transmission, `RoomEnvironment` reflections, stencil clipping caps, GLSL pupil/melanin/cataract shaders, Draco/KTX2 loaders, and HTML+SVG callouts |
| [blender-tripo-asset-pipeline.md](./blender-tripo-asset-pipeline.md) | End-to-end Blender 5.3 + Tripo3D API v3 + `gltf-transform` asset workflow, multi-mesh eye structure, PBR map baking, and Windows `toktx` setup |
| [open-3d-anatomy-sources.md](./open-3d-anatomy-sources.md) | Open-license 3D anatomical repositories (Z-Anatomy, NIH 3D, BodyParts3D), Three.js official reference examples, and interactive science benchmarks |
| [ux-pedagogy-checklist.md](./ux-pedagogy-checklist.md) | Interactive 3D pedagogy patterns modeled on `human-eye.wasmer.app`, Bartosz Ciechanowski, and BioDigital Human |
| [s3-lens-imaging-spec.md](./s3-lens-imaging-spec.md) | Analysis of `S3-Physics-Lenses-Simulator`, 3-ray construction rules, $u$-distance regimes, image characteristics table, and reduced-eye vs. thin-lens math bridge |

## Installed Skills & Tools in This Environment

- **Global Blender 5.x & Three.js / QA Skills (`~/.gemini/config/skills/`)**:
  - **Blender 5.x**: `blender-core`, `blender-5-api`, `scripting-blender-scenes`, `blender-asset-qa`, `blender-lighting-lookdev`, `blender-rendering`, `capybala-bpy-qa`
  - **Three.js**: `threejs-fundamentals`, `threejs-geometry`, `threejs-materials`, `threejs-lighting`, `threejs-textures`, `threejs-animation`, `threejs-loaders`, `threejs-shaders`, `threejs-postprocessing`, `threejs-interaction`, `threejs-asset-pipeline`, `threejs-performance`, `threejs-react-three-fiber`, `threejs-scene`, `exploded-view`
  - **QA, UI & Voice**: `site-check`, `ui-ux-pro-max`, `a11y-debugging`, `canton-voice-agent`, `debugging-and-error-recovery`, `scroll-film`, `frame-capture`
- **Workspace Skill (`.agents/skills/`)**:
  - `tripo-3d-pipeline` — uses `.venv-3d` (`tripo3d==1.0.1` API v3 SDK) and [generate_tripo_asset.py](../.agents/skills/tripo-3d-pipeline/scripts/generate_tripo_asset.py)
- **Global MCP (`~/.gemini/config/mcp_config.json`)**:
  - `blender` (`uvx --python 3.12 mcp-for-blender`)
- **CLI Optimizer**:
  - `@gltf-transform/cli` (`gltf-transform --version` -> `4.5.1`)
- **Local Blender 5.3 Add-on Files (`tools/blender-addons/`)**:
  - `mcp-for-blender-addon.py` (also auto-installed into `%APPDATA%\Blender Foundation\Blender\5.3\scripts\addons\blender_mcp.py`)
  - `tripo-3d-for-blender.zip` (install via Blender `Edit > Preferences > Add-ons > Install from Disk`)

## Quick Start Checklist

1. **Configure Tripo Token**:
   ```powershell
   Copy-Item .env.example .env
   # Edit .env and set TRIPO_API_KEY=tsk_...
   .\.venv-3d\Scripts\python.exe .agents\skills\tripo-3d-pipeline\scripts\generate_tripo_asset.py --check-balance
   ```
2. **Enable Blender 5.3 Add-ons**:
   - Open Blender 5.3 → `Edit` → `Preferences` → `Add-ons` → enable **Interface: MCP for Blender**.
   - Optionally click `Install from Disk` and select `tools/blender-addons/tripo-3d-for-blender.zip` to generate inside Blender directly.
   - In the 3D Viewport press `N` → **MCP for Blender** tab → **Start MCP Server**.
3. **Restart Antigravity** so the newly installed global skills and `blender` MCP server are loaded into new sessions.
