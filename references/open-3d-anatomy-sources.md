# Open 3D Anatomy Sources & Interactive Science Benchmarks

Verified open-license 3D anatomical repositories, official Three.js technical examples, and UX benchmarks for interactive scientific education.

---

## 1. Open-Source 3D Human Eye & Anatomy Models

| Source | License | Format & Contents | Why Use It |
|---|---|---|---|
| **Z-Anatomy** (`github.com/Z-Anatomy/Z-Anatomy`) | **CC BY-SA 4.0** | Native `.blend` master atlas derived from BodyParts3D with standardized anatomical nomenclature & layers | Cleanest starting point in Blender for isolating the eyeball, extraocular muscles, orbital structures, and optic nerve (CN II) with medically accurate proportions |
| **NIH 3D** (`https://3d.nih.gov/`, e.g. *Visible Human Male: Skull and Eyes* `3DPX-020591`) | **CC-BY** (check individual entry) | Direct `.glb` downloads with embedded PBR textures and real-world scale | Government-curated biomedical accuracy; useful for verifying anatomical scale, lens nucleus proportions, and spatial relationships |
| **BodyParts3D / Anatomography** (`lifesciencedb.jp/bp3d/`) | **CC BY-SA** | Individual OBJ/STL meshes mapped to FMA ontology | Foundational segmented anatomical database when specific fine sub-structures are needed |

> **Licensing Reminder**: Always verify the exact attribution requirements (`CC BY` / `CC BY-SA 4.0`) before publishing derivative `.glb` assets in public or commercial educational deployments.

---

## 2. Official Three.js Technical References

- **Transmission & Glass Refraction (`MeshPhysicalMaterial`)**:
  - `threejs.org/examples/#webgl_materials_physical_transmission`
  - Reference for `transmission`, `ior`, `thickness`, and `RoomEnvironment` PMREM reflections (cornea, aqueous/vitreous chambers, corrective lenses).
- **Solid Cutaway Caps (`Stencil Clipping`)**:
  - `threejs.org/examples/#webgl_clipping_stencil`
  - Reference for `renderer.localClippingEnabled = true` and stencil-filled cutaway cross-sections so sliced walls never look hollow.
- **GLTF + Draco + KTX2 Compression**:
  - `threejs.org/examples/#webgl_loader_gltf_compressed`
  - Reference for wiring `DRACOLoader` + `KTX2Loader` with self-hosted decoder files.

---

## 3. Interactive Scientific Education Benchmarks

- **Bartosz Ciechanowski** (`https://ciechanow.ski/` — e.g., *Cameras and Lenses*, *Color Spaces*, *Sound*):
  - Gold standard for **progressive complexity**, synchronized diagrams + interactive 3D rigs, clean typography, and direct manipulation without dashboard clutter.
- **BioDigital Human** (`https://www.biodigital.com/`):
  - Industry benchmark for interactive medical anatomy: layer isolation, cross-section/cutaway views, physiological condition toggles, and non-obstructive anatomical callouts.
- **How Human Eye Works** (`https://human-eye.wasmer.app/`):
  - Exemplary single-page biology & optics integration combining a warm engineering-notebook aesthetic, sculpted PBR eye GLB, live optical ray tracing, 6 refractive/ocular defects with one-click fixes, real-time 2D POV simulation (Snellen / Scene / Ishihara), and wavelength-reactive 3D photoreceptors.
