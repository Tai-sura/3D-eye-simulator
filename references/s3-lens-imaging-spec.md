# S3 Physics Lens Imaging & Ray Construction Specification

Comprehensive analysis of the reference simulator [透鏡光學模擬器 | Lens Simulator](https://tai-sura.github.io/S3-Physics-Lenses-Simulator/) (GitHub repo: [`Tai-sura/S3-Physics-Lenses-Simulator`](https://github.com/Tai-sura/S3-Physics-Lenses-Simulator)) and the mathematical/pedagogical specification used to integrate object distance ($u$), image distance ($v$), magnification ($m$), image characteristics, and principal construction rays into [eye-spike.html](../eye-spike.html).

---

## 1. Reference Simulator Analysis (`S3-Physics-Lenses-Simulator`)

### Architecture & UI Highlights
- **Technology**: Pure Vanilla HTML5 + CSS3 + JavaScript using HTML5 Canvas 2D (`1020×850` main diagram + expandable `#uvGraphCanvas`).
- **Simultaneous Bilingual Labels**: Traditional Chinese + English rendered side-by-side (`物距 Object Distance`, `像距 Image Distance`, `焦距 Focal Length`, `放大率 Magnification`).
- **Interactive Controls & Presets**:
  - Top parameter bar: Object Distance $u$ (`-30` to `30 cm`), Object Height $h_o$ (`0.1` to `9 cm`), Focal Length $f$ (`3` to `15 cm`), and Lens Position (`-15` to `+15 cm`).
  - Left collapsible sidebar: Lens Type (`凸透鏡 Convex` / `凹透鏡 Concave`), Object shape (`學生 Student` / `箭頭 Arrow`), independent checkboxes for the 3 principal construction rays, and Display Options (`網格 Grid`, `測量 Measurements`, `像 Image`, `螢幕 Screen`, `光束 Bundle of Light Rays`).
  - **Presets 1 & 2 (Conjugate Foci / Bessel's Principle)**: Preset 1 ($u = 30.0\text{ cm}$, $v = 10.0\text{ cm}$, `lensPos = +8.0 cm`) and Preset 2 ($u = 10.0\text{ cm}$, $v = 30.0\text{ cm}$, `lensPos = -12.0 cm`) keep $u + v = 40.0\text{ cm}$ constant so the real image remains fixed on the screen at `+18.0 cm`.
  - **Expandable Measurements Card**: Displays $u$, $v$, $m$, $u+v$, `像的特性 Image Nature` (`倒立/正立`, `放大/等大/縮小`, `實像/虛像`) with color-coded status dot (red = Real, purple = Virtual), plus a live $v\text{–}u$ hyperbolic curve with dashed asymptotes at $u = f$ and $v = f$.

### Color-Coded Principal Ray Construction Rules
1. **Rule 1 (Red)**: Incident ray parallel to the principal axis $\rightarrow$ refracts through $F'$ (convex) or diverges as if originating from $F$ (concave, with red dashed backward extension).
2. **Rule 2 (Green)**: Passes undeviated through the optical center $O$ (or **Nodal Point $N$** in the asymmetric reduced-eye medium).
3. **Rule 3 (Orange)**: Passes through $F$ (convex) / aims toward $F'$ (concave, orange dashed forward extension) $\rightarrow$ emerges parallel to the principal axis.
4. **Virtual Backward Extensions**: Whenever $u < f$ (convex) or for any $u > 0$ (concave), all refracted rays extend backward as **dashed lines** converging at the erect dashed blue virtual image tip.

### Identified Gaps & Optimization/Fix Recommendations for the Reference Repo
1. **Parallel Rays at $u = f$**: The reference simulator clears all rays from the canvas when $u = f$ (and $u = 0$), leaving students with a blank optical bench; explicitly render the **parallel emergent rays** (Rule 1 + Rule 2 + bundle) while displaying `不成像（光線平行）`.
2. **Initial UI Sync (`#focalLengthValue`)**: On first page load, the bottom `#focalLengthValue` pill reads `5.0 cm` while the top slider is initialized to `7.5 cm` until the user drags a control or clicks a preset; synchronize all initial badge labels in `init()`.
3. **Consistent Traditional Chinese Terminology**: Canvas drag handles (`拖动`) and screen label (`屏幕/Screen`) mix Simplified Chinese with Traditional UI (`螢幕 Screen`, `物距`); unify to `拖動` and `螢幕/Screen`.
4. **Signed vs. Unsigned $v$ Clarity**: For virtual images ($u < f$ convex or concave), the canvas badge shows signed $v = -15.0\text{ cm}$ while the Measurements card displays unsigned $|v| = 15.0\text{ cm}$; label `|v|` or show signed `(同側虛像)` explicitly to prevent S3 exam sign confusion.
5. **Concave `v–u` Graph & $u = \infty$ + Optical Applications**: Extend the expandable `v–u` graph to plot the bounded concave curve $|v| = \frac{u|f|}{u+|f|}$ in Concave mode, and add $u = \infty$ plus real-world optical application mappings (`人眼 / 照相機`, `影印機`, `投影機`, `探照燈`, `放大鏡`, `近視凹透鏡矯正`).
6. **Consistent Traditional Chinese & Offline Execution**: Keep everything 100% offline (`file://`, zero external CDN requests) in `eye-spike.html`.

---

## 2. Object Distance Regimes & Image Characteristics

| Lens | Object Distance ($u$) | Image Distance ($v$) | Magnification ($m$) | Image Characteristics (Orientation · Size · Nature) | Ray Behavior | Optical Application |
|---|---|---|---|---|---|---|
| **Convex** | $u = \infty$ | $v = f'$ (focal plane) | $m \to 0$ (point) | Point focus · Real | Parallel rays converge to $F'$ | Distant target / Emmetropic relaxed eye |
| **Convex** | $u > 2f$ | $f' < v < 2f'$ | $m < 1$ | **倒立 · 縮小 · 實像** (Inverted · Diminished · Real) | 3 solid rays converge between $F'$ and $2F'$ | **人眼視網膜成像 / 照相機** (Human eye / Camera) |
| **Convex** | $u = 2f$ | $v = 2f'$ | $m = 1$ | **倒立 · 等大 · 實像** (Inverted · Same Size · Real) | Symmetric convergence at $2F'$ | **影印機 1:1 複製** (Photocopier) |
| **Convex** | $f < u < 2f$ | $v > 2f'$ | $m > 1$ | **倒立 · 放大 · 實像** (Inverted · Magnified · Real) | Converges far beyond $2F'$ | **投影機** (Projector) |
| **Convex** | $u = f$ | $v = \infty$ | $m \to \infty$ | **不成像（光線平行）** (No Image · Parallel Rays) | Emergent rays leave strictly parallel | **探照燈 / 平行光準直** (Searchlight) |
| **Convex** | $u < f$ | $v < 0$ ($\|v\| > u$, same side) | $m > 1$ | **正立 · 放大 · 虛像** (Erect · Magnified · Virtual) | Diverging rays + dashed backward convergence | **放大鏡 / 老花閱讀近看** (Magnifying glass) |
| **Concave** | Any $u > 0$ | $-\|f\| < v < 0$ (same side, within $F$) | $m < 1$ | **正立 · 縮小 · 虛像** (Erect · Diminished · Virtual) | Diverging rays + dashed backward convergence inside $F$ | **近視凹透鏡矯正 / 門鏡** (Myopia spectacles / Peephole) |

---

## 3. Mathematical Bridge: Air Thin Lens vs. Reduced Eye

1. **Air Thin Lens** ($n = n' = 1$, symmetric focal length $f = \frac{1}{P}$):
   $$\frac{1}{u} + \frac{1}{v} = \frac{1}{f}, \qquad v = \frac{u f}{u - f}, \qquad m = -\frac{v}{u} = -\frac{f}{u - f}$$
   - Optical center $O$ coincides with the lens principal plane ($z_{\text{apex}}$).

2. **Reduced Eye** (air $n = 1 \to$ aqueous/vitreous $n' = 1.336$, power $P = D_0 + A$):
   $$\frac{n'}{v} = P - \frac{1}{u}, \qquad f = \frac{1}{P}\text{ (front/air)}, \qquad f' = \frac{n'}{P}\text{ (back/eye)}$$
   - Because $n' \neq 1$, the **Nodal Point $N$** (through which Rule 2 passes undeviated in the small-angle paraxial model) sits behind the corneal principal plane by:
     $$\overline{HN} = f' - f = \frac{n' - 1}{P} \implies z_N = z_{\text{apex}} - (f' - f)$$
   - Checking collinearity with Rule 1 (parallel height $h_o \to$ refracts through $F'$ at $z_{\text{apex}} - f'$) gives the exact image height and magnification:
     $$m_{\text{signed}} = -\frac{v}{n' u} = -\frac{f}{u - f} = -\frac{f'}{n' u - f'}$$
   - Notice that **every S3 regime boundary ($u = f, 2f$)** holds identically in terms of the front focal length $f = 1/P$! (For $P_0 = 55.667\text{ D}$, $f = 17.96\text{ mm}$, $2f = 35.93\text{ mm}$, $f' = 24.00\text{ mm}$.)
