# Three.js Eye Rendering & Shader Reference Guide

Implementation patterns for achieving photorealistic, 60 FPS interactive 3D eye visuals in Three.js (`r168+`). Combine this guide with the installed global skills: `threejs-materials`, `threejs-shaders`, `threejs-lighting`, `threejs-loaders`, and `threejs-performance`.

---

## 1. Cornea & Crystalline Lens (`MeshPhysicalMaterial`)

A single sphere with painted gloss looks plastic. Real corneal depth comes from rendering an **outer transmissive dome** over a **recessed iris mesh**, illuminated by a clean studio environment map.

```js
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

// 1. Essential studio softbox reflections (PMREM)
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;

// 2. Cornea material (refraction + wet specular)
const corneaMat = new THREE.MeshPhysicalMaterial({
  color: 0xffffff,
  transmission: 1.0,
  ior: 1.376,           // Human cornea IOR
  thickness: 0.5,
  roughness: 0.04,      // Sharp studio softbox catchlight
  metalness: 0.0,
  transparent: true,
  opacity: 1.0,
  depthWrite: false,    // Prevents sorting glitches over recessed iris
  envMapIntensity: 1.2,
});

// 3. Crystalline lens material (modulate roughness/attenuation for cataract)
const lensMat = new THREE.MeshPhysicalMaterial({
  color: 0xf7fbff,
  transmission: 0.96,
  ior: 1.41,            // Human crystalline lens IOR
  thickness: 1.2,
  roughness: 0.06,
  attenuationColor: new THREE.Color(0xfff3d6),
  attenuationDistance: 10.0,
});
```

**Important Notes:**
- `MeshPhysicalMaterial` transmission uses an internal transmission render pass; keep `corneaMat` (`depthWrite: false`) and avoid nesting multiple expensive transmissive objects unnecessarily on mobile—prefer alpha/Fresnel glass on peripheral corrective lenses if FPS drops.
- Cap pixel ratio: `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))`.

---

## 2. Clean Cutaway Views (Stencil Clipping vs. Pre-Sliced Mesh)

Two production approaches:
1. **Dual-State GLB Sub-Groups** (recommended for complex multi-layered ocular walls like choroid + scalloped ciliary ridges + retinal vessels): author `Intact` and `Cutaway` geometry groups in Blender and cross-fade/toggle cleanly.
2. **Dynamic Hardware Clipping Planes + Stencil Cap** (reference: Three.js `webgl_clipping_stencil` example):
   - Set `renderer.localClippingEnabled = true`.
   - Assign `clippingPlanes = [cutPlane]` and `side = THREE.DoubleSide` on shell materials.
   - Use stencil front/back passes to cap solid cross-sections (sclera/choroid thickness) so the cutaway never appears paper-thin.
   - For custom `ShaderMaterial`, always include `#include <clipping_planes_pars_fragment>` and `#include <clipping_planes_fragment>` and set `clipping: true`.

---

## 3. Custom GLSL / `onBeforeCompile` Effects

Use `onBeforeCompile` on `MeshStandardMaterial` / `MeshPhysicalMaterial` so you keep PBR lighting, shadows, and normal maps for free while adding biological dynamics:

1. **Dynamic Pupil Dilation (Radial UV Warp on Iris)**:
   - Pass uniform `uPupilScale` (mapping `1.8 mm` constricted to `7.5 mm` dilated).
   - In the fragment shader (or vertex radial displacement), remap polar radius $r \in [r_{\text{pupil}}, r_{\text{limbus}}]$ smoothly from the iris texture's rest pupil radius to `uPupilScale` so iris crypts and radial fibers physically compress and stretch instead of hiding behind a black disc.
2. **Melanin & Rayleigh Scattering Tint**:
   - Pass `uMelanin` (`0.06` Ice Blue → `0.98` Deep Brown) and blend stromal color cleanly while preserving the dark limbal ring and collarette highlights from the albedo/height maps.
3. **Cataract Clouding**:
   - Interpolate `lensMat.roughness` (`0.06 → 0.55`), shift `color`/`attenuationColor` toward milky amber, and drive an additive volumetric scatter cone mesh inside the vitreous cavity.

---

## 4. Optimized GLB Loader Setup (Draco + KTX2)

Always self-host decoder binaries from `node_modules/three/examples/jsm/libs/` (`draco/` and `basis/`) rather than relying on external Google/CDN paths:

```js
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';

const dracoLoader = new DRACOLoader().setDecoderPath('./vendor/three/libs/draco/');
const ktx2Loader = new KTX2Loader()
  .setTranscoderPath('./vendor/three/libs/basis/')
  .detectSupport(renderer);

const gltfLoader = new GLTFLoader();
gltfLoader.setDRACOLoader(dracoLoader);
gltfLoader.setKTX2Loader(ktx2Loader);
```

*(If optimizing with `--texture-compress webp` instead of `ktx2`, `GLTFLoader` + `DRACOLoader` alone is sufficient.)*

---

## 5. 3D-to-2D Projected Callout Labels (HTML + SVG Leader Lines)

Instead of `CSS2DRenderer` (which can look blurry or overlap easily), project 3D local anchors each frame:

1. Transform each anchor `worldPos` into NDC via `worldPos.clone().project(camera)`.
2. Hide pins behind the camera (`ndc.z > 1`) or belonging to hidden cutaway parts.
3. Clamp/de-overlap label pill positions in screen space (see installed `exploded-view` skill's `Labels` helper for automatic left/right column sorting and overlap pushing).
4. Draw crisp `<line>` / `<path>` elements inside an overlay `<svg>` connecting each label pill to its projected 3D anchor dot.
