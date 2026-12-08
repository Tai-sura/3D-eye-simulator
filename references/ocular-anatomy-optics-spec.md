# Ocular Anatomy & Optical Simulation Specification

Reference biometric constants and mathematical formulas for building an authentic 3D human eye biology & optics simulator (extending the reduced-eye foundation already prototyped in [README.md](../README.md) and [eye-spike.html](../eye-spike.html)).

---

## 1. Biometric Constants (Navarro / Gullstrand Benchmark)

| Structure | Key Dimensions & Optical Constants | Notes for 3D Modeling & Callouts |
|---|---|---|
| **Whole Eyeball (Globe)** | `24.0 mm` AP × `23.9 mm` H × `23.1 mm` V | Variable-thickness collagen sclera; axial length scales in axial myopia (>24 mm) / hyperopia (<24 mm) |
| **Cornea & Tear Film** | Prolate dome `R ≈ 7.72 mm`, `n = 1.376`, `11.7 mm H × 10.6 mm V`, ACD `= 3.05 mm` | Contributes ~`+43 D` (~2/3 of total refractive power); model as separate bulging transparent mesh |
| **Aqueous & Vitreous Humor** | `n' = 1.336` (Gullstrand / Navarro) | Aqueous fills anterior chamber (`3.05 mm`); vitreous fills posterior cavity |
| **Iris & Pupil** | Aperture `1.8–7.5 mm` diameter, Angle Kappa `~0.3 mm` nasal offset | Anterior-convex profile recessed behind cornea; radial stroma fibers stretch/compress with pupillary light reflex |
| **Crystalline Lens** | `9.1 mm` equator × `3.8 mm` thickness, `n ≈ 1.406–1.42`, `+17–27 D` | Helmholtz accommodation: ciliary muscle contraction slackens zonular fibers, increasing anterior curvature & thickness |
| **Retina & Fovea Centralis** | `~120M` rods + `~6M` cones; scalloped *ora serrata* | Avascular high-acuity foveal pit along visual axis; layered inner wall with choroid & sclera |
| **Optic Disc & Nerve (CN II)** | `1.5 × 1.7 mm` disc, `15.5°` nasal offset | Physiological blind spot; retinal vessels converge here and exit posteriorly through optic nerve sheath |
| **Corrective Lens (Optional)** | BK7 Crown Glass `n = 1.52`, `P (D) = 1 / f (m)` | Biconcave (`P < 0`) for myopia, biconvex (`P > 0`) for hyperopia/presbyopia, toric/cylindrical for astigmatism |

---

## 2. Core Optical & Blur-Circle Equations

Use consistent sign conventions measured along the optical axis from the corneal apex (or principal plane `H'`):

### Reduced-Eye & Thin-Lens Imaging

$$\frac{1}{f} = \frac{1}{v} - \frac{1}{u} \quad (\text{or in optical power: } P = D_0 + A)$$

- **Vergence & Image Distance** (in ocular medium $n' = 1.336$, distances in metres):
  $$v = \frac{n'}{P - \frac{1}{u}}$$
  where $u = \infty \implies \frac{1}{u} = 0$, $f_{\text{air}} = \frac{1}{P}$, and $f'_{\text{eye}} = \frac{n'}{P}$.
- **Refractive Error ($R$)** and **Defocus ($\Delta$)**:
  $$R = \frac{n'}{L} - D_0, \qquad \Delta = v - L$$
  - $\Delta = 0$: Emmetropia (sharp focus on retina).
  - $\Delta < 0$: Myopia / front focus (converges anterior to retina; $R < 0$).
  - $\Delta > 0$: Hyperopia / behind focus (converges posterior to retina; $R > 0$).
- **Accommodation Needed**:
  $$A_{\text{need}} = \frac{1}{u} + R$$
  - Presbyopia caps maximum $A$ dynamically by age (e.g., from ~`14 D` in youth down toward `< 1–2 D` around age `60+`).
- **Retinal Blur Circle Diameter ($b$)** with pupil diameter $P_{\text{pupil}}$ at distance $p$ from principal plane ($p \approx 3.15\text{ mm}$):
  $$b = \frac{P_{\text{pupil}} \cdot |\Delta|}{v - p}$$
  (Notice how ambient light → pupil constriction reduces $P_{\text{pupil}}$, directly shrinking $b$ via pinhole/depth-of-field effect!)

### Defect & Condition Models

1. **Myopia / Hyperopia**: Vary axial length $L$ (anatomical fidelity) or baseline power $D_0$, corrected by negative/positive spherical lens $P_{\text{rx}}$.
2. **Presbyopia**: Cap available accommodation $A_{\max}(\text{age})$ so near objects ($u = 25\text{–}40\text{ cm}$) focus behind the retina; corrected via reading add / bifocal segment.
3. **Astigmatism**: Compute two orthogonal meridional powers $P_x$ and $P_y$ (e.g., vertical vs. horizontal meridians) producing two focal lines ($v_x \neq v_y$) — visualize as dual-colored orthogonal ray fans converging at distinct depths; corrected with cylindrical power.
4. **Cataract**: Increase crystalline lens scattering/cloudiness coefficient $\sigma \in [0, 1]$ (amber-milky opacity + forward scatter glare cone in vitreous) and reduce contrast/acuity; `Implant IOL` resets lens clarity to an acrylic intraocular lens.

---

## 3. Color Vision & Photoreceptor Spectral Model

| Receptor | Peak Sensitivity ($\lambda_{\max}$) | Deficiency Mode | Biological / Genetic Note |
|---|---|---|---|
| **S-Cone (Blue)** | `~420 nm` | **Tritanopia** (Blue-blind, missing S-cone) | Autosomal (Chromosome 7), affects blue-yellow discrimination |
| **M-Cone (Green)** | `~534 nm` | **Deuteranopia** (Green-blind, missing M-cone) | X-linked recessive red-green deficiency |
| **L-Cone (Red)** | `~564 nm` | **Protanopia** (Red-blind, missing L-cone) | X-linked recessive red-green deficiency |
| **Rods** | `~498 nm` | **Achromatopsia** (Monochromat, rods only) | Scotopic luminance vision only; severe photophobia in bright light |

- **Wavelength Mapping (`390–690 nm`)**: Map $\lambda$ smoothly to visible RGB for 3D incident rays and SVG spectral cursor, and evaluate normalized Gaussian/Stockman-like sensitivity curves $S(\lambda), M(\lambda), L(\lambda), R(\lambda)$ to drive:
  1. 3D photoreceptor mosaic emissive brightness per receptor class inside the retinal cup.
  2. Live response percentage bars (`S-Blue`, `M-Grn`, `L-Red`, `Rods`).
  3. 2D POV color-deficiency matrices (Brettel / Viénot / Machado-style LMS projection) on the Snellen, Road/Traffic-Light, and Ishihara `"74"` canvases.
