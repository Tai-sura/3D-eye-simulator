# Interactive 3D Educational UX & Pedagogy Checklist

Design principles distilled from `human-eye.wasmer.app`, Bartosz Ciechanowski, and BioDigital Human to guide the UI/UX upgrade of [eye-spike.html](../eye-spike.html).

---

## 1. Visual Hierarchy ("Engineering Notebook" Aesthetic)

- [ ] **Viewport-First Canvas**: Full-screen transparent WebGL canvas (`alpha: true`) composited over a subtle light paper/vellum CSS grid (`#f6f3eb`) so the 3D eyeball feels like a living scientific plate rather than a dark video game.
- [ ] **Zero-Overlap Floating Cards**: Keep top mode switcher, bottom control deck, optional left POV card, and collapsible right Study Notes card compact and non-overlapping across `1440px`, `768px`, and `390px` phone widths (verify with `site-check`).
- [ ] **Discoverable Orbit Hint**: Auto-fading bottom pill (`Drag to orbit · Scroll to zoom · Double-click to reset`) that disappears once the user interacts.

---

## 2. Progressive Learning Modes

Structure complexity into 4 focused modes instead of dumping 20 sliders at once:

1. **`Anatomy`**:
   - Sub-views: `Intact` | `Cutaway` | `Macro` (smooth camera/target flight per view).
   - Live physiology: `Ambient Light` slider driving pupillary light reflex (`1.8–6.9+ mm`) + 5 Iris Melanin swatches (explaining Rayleigh scattering).
2. **`Optics`**:
   - `Object Dist (u)` slider (`20 cm` to `∞`) + `Corrective Lens` slider (`-6 D` to `+6 D`) morphing a 3D biconcave/biconvex lens in front of the cornea.
   - Inverted retinal image arrow + live status badge (`Sharp 20/20` vs `Front/Behind Focus`).
3. **`Defects` (6 Conditions with One-Click Fixes)**:
   - `Myopia`, `Hyperopia`, `Presbyopia` (age slider), `Astigmatism` (cyan/amber dual-meridian rays), `Cataract` (lens cloudiness + scatter cone), `Normal`.
   - Every condition offers **both** a manual corrective slider and a **1-click fix button** (`Fix Myopia`, `Add Bifocal`, `Fix Cylinder`, `Implant IOL`) so learners immediately feel cause and effect.
4. **`Color Vision` (5 Types + Spectral Slider)**:
   - `Normal`, `Protanopia` (L-blind), `Deuteranopia` (M-blind), `Tritanopia` (S-blind), `Achromatopsia` (Rods only).
   - Rainbow `390–690 nm` wavelength slider recoloring 3D rays, highlighting 3D rods/cones inside the retinal cup, and moving a live cursor on the Study Notes sensitivity curve.

---

## 3. Dual-Loop Feedback ("Through Their Eyes" + Study Notes)

- [ ] **2D POV Simulator Card**: Compact `<canvas>` switching between **Snellen Chart**, **Real-World Road/Traffic Scene**, and **Ishihara `"74"` Plate**, dynamically blurred/scattered/color-shifted from the exact 3D optical state and acuity readout (`20/20`, `20/209`, etc.).
- [ ] **3D Callouts & Biometric Inspector**: Projected HTML pills + SVG leader lines (`L` shortcut) that hide on narrow phones (falling back to tap-to-inspect caption) and open a concise biometric card on click.
- [ ] **Collapsible Study Notes (`N` shortcut)**: Mode-reactive highlighted heading, inline SVG ray/spectral diagram, key formula, and concise exam/biology takeaway.
- [ ] **Accessibility & Resilience**: Bilingual toggle (`中文 / English`), `prefers-reduced-motion` instant transitions, zero-error WebKit/Safari rendering, and clear `"Educational simulation — not for medical diagnosis"` notice.
