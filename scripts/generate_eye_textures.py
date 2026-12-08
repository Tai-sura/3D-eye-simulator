"""Generate seamless, unlit 2K PBR texture maps for the 3D human eye model.

Executed via Blender 5.3 Python (`blender --background --factory-startup --python ...`)
so it relies solely on Blender's bundled NumPy and bpy.data.images PNG writer.
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
import numpy as np


OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "textures"


def save_png(path: Path, arr: np.ndarray, is_srgb: bool = True) -> None:
    """Save a (H, W, 3) float32 array in [0, 1] to PNG via Blender Image API."""
    h, w, c = arr.shape
    assert c == 3
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr, 0.0, 1.0)

    img = bpy.data.images.new(name=path.stem, width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"Saved {path.name} ({w}x{h}, sRGB={is_srgb})")


def periodic_noise_1d(theta: np.ndarray, freqs: list[tuple[int, float]], rng: np.random.Generator) -> np.ndarray:
    """Generate smooth periodic 1D noise over angle theta in [-pi, pi]."""
    out = np.zeros_like(theta, dtype=np.float32)
    for k, amp in freqs:
        phase = rng.uniform(0.0, 2.0 * math.pi)
        out += amp * np.sin(k * theta + phase).astype(np.float32)
    return out


def value_noise_2d(h: int, w: int, grid_y: int, grid_x: int, rng: np.random.Generator, wrap_x: bool = False) -> np.ndarray:
    """Bilinear value noise upsampled to (h, w), optionally periodic in X."""
    base = rng.uniform(0.0, 1.0, size=(grid_y, grid_x)).astype(np.float32)
    ys = np.linspace(0, grid_y - 1 if not wrap_x else grid_y - 1, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, grid_x if wrap_x else grid_x - 1, w, endpoint=False, dtype=np.float32)

    y0 = np.floor(ys).astype(np.int32)
    y1 = np.minimum(y0 + 1, grid_y - 1)
    fy = (ys - y0)[:, None]
    fy = fy * fy * (3.0 - 2.0 * fy)

    x0 = np.floor(xs).astype(np.int32) % grid_x
    x1 = (x0 + 1) % grid_x if wrap_x else np.minimum(x0 + 1, grid_x - 1)
    fx = (xs - np.floor(xs))[None, :]
    fx = fx * fx * (3.0 - 2.0 * fx)

    v00 = base[y0[:, None], x0[None, :]]
    v10 = base[y1[:, None], x0[None, :]]
    v01 = base[y0[:, None], x1[None, :]]
    v11 = base[y1[:, None], x1[None, :]]

    top = v00 * (1.0 - fx) + v01 * fx
    bot = v10 * (1.0 - fx) + v11 * fx
    return top * (1.0 - fy) + bot * fy


def fbm_2d(h: int, w: int, octaves: list[tuple[int, int, float]], rng: np.random.Generator, wrap_x: bool = False) -> np.ndarray:
    """Multi-octave 2D fBm noise normalized roughly to [0, 1]."""
    acc = np.zeros((h, w), dtype=np.float32)
    weight_sum = 0.0
    for gy, gx, amp in octaves:
        acc += amp * value_noise_2d(h, w, gy, gx, rng, wrap_x=wrap_x)
        weight_sum += amp
    return acc / max(weight_sum, 1e-6)


def height_to_normal(height: np.ndarray, strength: float, wrap_x: bool = False) -> np.ndarray:
    """Convert a [0, 1] height map to OpenGL tangent-space normal map (+Y up)."""
    if wrap_x:
        h_left = np.roll(height, 1, axis=1)
        h_right = np.roll(height, -1, axis=1)
    else:
        h_left = np.pad(height[:, :-1], ((0, 0), (1, 0)), mode="edge")
        h_right = np.pad(height[:, 1:], ((0, 0), (0, 1)), mode="edge")

    h_down = np.pad(height[:-1, :], ((1, 0), (0, 0)), mode="edge")
    h_up = np.pad(height[1:, :], ((0, 1), (0, 0)), mode="edge")

    dx = (h_right - h_left) * 0.5 * strength
    dy = (h_up - h_down) * 0.5 * strength

    nx = -dx
    ny = -dy
    nz = np.ones_like(height, dtype=np.float32)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    return np.stack([nx / norm * 0.5 + 0.5, ny / norm * 0.5 + 0.5, nz / norm * 0.5 + 0.5], axis=-1)


def generate_iris_maps(size: int = 2048) -> None:
    """Generate iris albedo, height, and OpenGL normal maps with zero baked highlights."""
    rng = np.random.default_rng(4201)
    coords = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(coords, coords)
    r = np.sqrt(x * x + y * y)
    theta = np.arctan2(y, x)

    # Organic fBm & angular warps
    noise_coarse = fbm_2d(size, size, [(10, 10, 0.55), (24, 24, 0.30), (56, 56, 0.15)], rng)
    noise_fine = fbm_2d(size, size, [(96, 96, 0.6), (220, 220, 0.4)], rng)

    # Wavy radial displacement so fibers curve organically instead of straight spokes
    ang_warp = (
        periodic_noise_1d(theta, [(7, 0.032), (13, 0.020), (23, 0.012), (41, 0.007)], rng)
        + 0.038 * np.sin(11.0 * r + 5.0 * theta + 3.0 * noise_coarse)
        + 0.032 * (noise_coarse - 0.5)
    )
    tw = theta + ang_warp

    # Multi-frequency radial stroma strands (sharp fibrous trabeculae)
    fibers = np.zeros_like(r)
    for freq, amp, sharpness in [(58, 0.24, 1.8), (118, 0.30, 2.2), (225, 0.28, 2.5), (380, 0.18, 2.6)]:
        phase = rng.uniform(0.0, 2.0 * math.pi)
        wave = 0.5 + 0.5 * np.cos(freq * tw + phase + 2.4 * np.sin(r * 13.0 + freq * 0.12))
        fibers += amp * (wave ** sharpness)

    # Secondary interwoven bright superficial fibers
    superficial = np.zeros_like(r)
    for freq, amp in [(37, 0.42), (79, 0.35), (157, 0.23)]:
        phase = rng.uniform(0.0, 2.0 * math.pi)
        tw2 = theta - 0.55 * ang_warp + 0.04 * np.cos(r * 16.0 + phase)
        superficial += amp * (0.5 + 0.5 * np.cos(freq * tw2 + phase)) ** 3.6

    # Collarette jagged organic ring around r ~ 0.36 (high-freq irregularity, not flower lobes)
    r_col = (
        0.365
        + periodic_noise_1d(theta, [(9, 0.014), (17, 0.014), (29, 0.012), (47, 0.009), (73, 0.006)], rng)
        + 0.025 * (noise_coarse - 0.5)
    )
    in_col = np.clip(1.0 - (r - r_col) / 0.055, 0.0, 1.0)
    in_col = in_col * in_col * (3.0 - 2.0 * in_col)
    col_ridge = np.exp(-((r - r_col) / 0.020) ** 2)

    # Fuchs' crypts (dark recessed diamond/oval pockets around mid-iris)
    crypts = np.zeros_like(r)
    for _ in range(38):
        c_th = rng.uniform(-math.pi, math.pi)
        c_r = rng.uniform(0.32, 0.72)
        w_th = rng.uniform(0.05, 0.13)
        w_r = rng.uniform(0.04, 0.10)
        dth = np.arctan2(np.sin(theta - c_th), np.cos(theta - c_th))
        dist = ((dth / w_th) ** 2 + ((r - c_r) / w_r) ** 2)
        crypts = np.maximum(crypts, np.exp(-dist * 1.8) * rng.uniform(0.55, 0.95))

    # Concentric outer contraction furrows
    furrows = np.zeros_like(r)
    for fr in [0.64, 0.72, 0.79, 0.85]:
        fr_wavy = fr + 0.010 * np.sin(7.0 * theta + fr * 20.0) + 0.012 * (noise_coarse - 0.5)
        furrows += 0.55 * np.exp(-((r - fr_wavy) / 0.011) ** 2)
    furrows = np.clip(furrows, 0.0, 1.0)

    # Limbal ring (dark outer border)
    limbus = np.clip((r - 0.85) / 0.12, 0.0, 1.0)
    limbus = limbus * limbus * (3.0 - 2.0 * limbus)

    # Pupillary dark ruff around r ~ 0.18
    ruff = np.exp(-((r - 0.182) / 0.016) ** 2)

    # Height field [0, 1]
    height = (
        0.46
        + 0.30 * fibers
        + 0.22 * superficial
        + 0.14 * col_ridge
        - 0.32 * crypts
        - 0.16 * furrows
        + 0.06 * (noise_fine - 0.5)
    )
    height = np.where(r < 0.175, 0.10, height)
    height = np.clip(height, 0.0, 1.0)

    # Color composition (Sapphire-teal outer stroma + warm amber-gold collarette)
    deep_blue = np.array([0.055, 0.165, 0.245], dtype=np.float32)
    mid_teal = np.array([0.165, 0.430, 0.545], dtype=np.float32)
    pale_ice = np.array([0.560, 0.770, 0.835], dtype=np.float32)
    amber_dark = np.array([0.380, 0.225, 0.085], dtype=np.float32)
    amber_bright = np.array([0.785, 0.555, 0.220], dtype=np.float32)
    limbal_col = np.array([0.055, 0.105, 0.155], dtype=np.float32)
    crypt_col = np.array([0.045, 0.075, 0.105], dtype=np.float32)
    pupil_col = np.array([0.012, 0.012, 0.015], dtype=np.float32)

    f_mix = np.clip(fibers * 0.85 + superficial * 0.65, 0.0, 1.0)[..., None]
    outer_col = deep_blue * (1.0 - f_mix) + mid_teal * f_mix
    hi_mask = np.clip((superficial - 0.35) / 0.55, 0.0, 1.0)[..., None]
    outer_col = outer_col * (1.0 - 0.65 * hi_mask) + pale_ice * (0.65 * hi_mask)

    inner_mix = np.clip(fibers * 0.9 + col_ridge * 0.5, 0.0, 1.0)[..., None]
    inner_col = amber_dark * (1.0 - inner_mix) + amber_bright * inner_mix

    albedo = outer_col * (1.0 - in_col[..., None]) + inner_col * in_col[..., None]
    # Add warm collarette rim glow
    albedo = albedo * (1.0 - 0.35 * col_ridge[..., None]) + amber_bright * (0.35 * col_ridge[..., None])
    # Darken crypts, furrows, ruff, and limbus
    albedo = albedo * (1.0 - 0.72 * crypts[..., None]) + crypt_col * (0.72 * crypts[..., None])
    albedo *= (1.0 - 0.38 * furrows[..., None])
    albedo *= (1.0 - 0.70 * ruff[..., None])
    albedo = albedo * (1.0 - 0.82 * limbus[..., None]) + limbal_col * (0.82 * limbus[..., None])
    # Subtle micro-grain
    albedo *= (0.93 + 0.14 * noise_fine[..., None])
    # Dark center inside pupil edge
    pupil_mask = np.clip((0.180 - r) / 0.010, 0.0, 1.0)[..., None]
    albedo = albedo * (1.0 - pupil_mask) + pupil_col * pupil_mask

    # Compute OpenGL tangent normal map
    normal = height_to_normal(height, strength=7.5, wrap_x=False)
    height_rgb = np.repeat(height[..., None], 3, axis=-1)

    save_png(OUT_DIR / "human_eye_iris_albedo.png", albedo, is_srgb=True)
    save_png(OUT_DIR / "human_eye_iris_height.png", height_rgb, is_srgb=False)
    save_png(OUT_DIR / "human_eye_iris_normal.png", normal, is_srgb=False)


def draw_segment_periodic(
    canvas: np.ndarray,
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    width_px: float,
    intensity: float,
) -> None:
    """Rasterize a smooth anti-aliased capsule segment on a periodic-U canvas."""
    h, w = canvas.shape
    du = ((u1 - u0 + 0.5) % 1.0) - 0.5
    x0, y0 = (u0 % 1.0) * w, v0 * (h - 1)
    x1, y1 = x0 + du * w, v1 * (h - 1)

    pad = int(math.ceil(width_px * 2.2)) + 1
    ymin = max(0, int(math.floor(min(y0, y1))) - pad)
    ymax = min(h - 1, int(math.ceil(max(y0, y1))) + pad)
    xmin = int(math.floor(min(x0, x1))) - pad
    xmax = int(math.ceil(max(x0, x1))) + pad

    ys = np.arange(ymin, ymax + 1, dtype=np.float32)[:, None]
    xs = np.arange(xmin, xmax + 1, dtype=np.float32)[None, :]
    vx, vy = x1 - x0, y1 - y0
    seg_len2 = vx * vx + vy * vy + 1e-8
    t = np.clip(((xs - x0) * vx + (ys - y0) * vy) / seg_len2, 0.0, 1.0)
    dist2 = (xs - (x0 + t * vx)) ** 2 + (ys - (y0 + t * vy)) ** 2
    vals = intensity * np.exp(-dist2 / (max(width_px, 0.45) ** 2 * 0.65))

    x_idx = np.arange(xmin, xmax + 1) % w
    patch = canvas[ymin : ymax + 1, x_idx]
    canvas[ymin : ymax + 1, x_idx] = np.maximum(patch, vals)


def draw_periodic_vessel(
    canvas: np.ndarray,
    u0: float,
    v0: float,
    angle: float,
    length_steps: int,
    step_v: float,
    width_px: float,
    intensity: float,
    depth: int,
    rng: np.random.Generator,
) -> None:
    """Rasterize an organic continuous branching capillary onto a polar UV canvas (wrap in U)."""
    u, v = u0, v0
    cur_ang = angle
    for i in range(length_steps):
        t = i / max(length_steps - 1, 1)
        cur_w = max(0.55, width_px * (1.0 - 0.78 * t))
        cur_int = intensity * (1.0 - 0.35 * t)

        cur_ang += rng.normal(0.0, 0.24)
        u_next = (u + math.sin(cur_ang) * step_v * 0.38) % 1.0
        v_next = v - abs(math.cos(cur_ang)) * step_v
        draw_segment_periodic(canvas, u, v, u_next, v_next, cur_w, cur_int)
        u, v = u_next, v_next
        if v < 0.032:
            break

        # Occasional bifurcation
        if depth > 0 and i > 4 and i % 10 == 0 and rng.random() < 0.70:
            branch_sign = 1.0 if rng.random() < 0.5 else -1.0
            draw_periodic_vessel(
                canvas,
                u,
                v,
                cur_ang + branch_sign * rng.uniform(0.35, 0.78),
                max(8, int((length_steps - i) * 0.74)),
                step_v * 0.88,
                cur_w * 0.72,
                cur_int * 0.88,
                depth - 1,
                rng,
            )


def generate_sclera_maps(size: int = 2048) -> None:
    """Generate polar-mapped sclera albedo, normal, and roughness maps (v=0 limbus, v=1 pole)."""
    rng = np.random.default_rng(7719)
    v_grid = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]

    # Periodic organic fBm
    n_coarse = fbm_2d(size, size, [(12, 24, 0.55), (28, 56, 0.30), (64, 128, 0.15)], rng, wrap_x=True)
    n_fine = fbm_2d(size, size, [(128, 256, 0.6), (256, 512, 0.4)], rng, wrap_x=True)

    # Base sclera tone: ivory-cream near limbus -> warm fleshy rose posteriorly
    ivory = np.array([0.935, 0.905, 0.885], dtype=np.float32)
    warm_sclera = np.array([0.875, 0.785, 0.750], dtype=np.float32)
    posterior_rose = np.array([0.765, 0.545, 0.505], dtype=np.float32)
    limbal_halo = np.array([0.695, 0.735, 0.775], dtype=np.float32)

    mid_t = np.clip((v_grid - 0.08) / 0.50, 0.0, 1.0)
    post_t = np.clip((v_grid - 0.52) / 0.45, 0.0, 1.0)
    base = ivory * (1.0 - mid_t[..., None]) + warm_sclera * mid_t[..., None]
    base = base * (1.0 - post_t[..., None]) + posterior_rose * post_t[..., None]

    # Subtle translucent blue-grey halo right at corneal limbus (v < 0.045)
    halo_w = np.exp(-((v_grid - 0.015) / 0.022) ** 2) * 0.35
    base = base * (1.0 - halo_w[..., None]) + limbal_halo * halo_w[..., None]

    # Organic branching episcleral capillaries
    vessel_mask = np.zeros((size, size), dtype=np.float32)
    for k in range(32):
        u0 = (k + rng.uniform(-0.35, 0.35)) / 32.0
        v0 = rng.uniform(0.38, 0.78)
        ang0 = rng.uniform(-0.35, 0.35)
        draw_periodic_vessel(
            vessel_mask,
            u0=u0,
            v0=v0,
            angle=ang0,
            length_steps=rng.integers(55, 110),
            step_v=0.0055,
            width_px=rng.uniform(2.2, 3.6),
            intensity=rng.uniform(0.55, 0.92),
            depth=2,
            rng=rng,
        )

    # Soften vessels near limbus & add fine capillaries
    limbus_fade = np.clip((v_grid - 0.022) / 0.055, 0.0, 1.0)
    vessel_mask *= limbus_fade

    vessel_col = np.array([0.620, 0.145, 0.165], dtype=np.float32)
    albedo = base * (1.0 - 0.78 * vessel_mask[..., None]) + vessel_col * (0.78 * vessel_mask[..., None])
    albedo *= (0.96 + 0.08 * n_coarse[..., None])

    # Sclera height & normal (subtle vessel bump + collagen micro-surface)
    sclera_height = 0.5 + 0.32 * vessel_mask + 0.14 * (n_coarse - 0.5) + 0.06 * (n_fine - 0.5)
    normal = height_to_normal(sclera_height, strength=3.0, wrap_x=True)

    # Wet tear-film roughness (glossier anteriorly near limbus, slightly softer posteriorly)
    rough = 0.13 + 0.14 * np.clip(v_grid, 0.0, 1.0) + 0.05 * (n_fine - 0.5) - 0.03 * vessel_mask
    rough_rgb = np.repeat(np.clip(rough, 0.08, 0.38)[..., None], 3, axis=-1)

    save_png(OUT_DIR / "human_eye_sclera_albedo.png", albedo, is_srgb=True)
    save_png(OUT_DIR / "human_eye_sclera_normal.png", normal, is_srgb=False)
    save_png(OUT_DIR / "human_eye_sclera_roughness.png", rough_rgb, is_srgb=False)


def generate_retina_map(size: int = 1024) -> None:
    """Generate fundus/retina albedo centered on fovea (0.5, 0.5) (3D Optic_Nerve provides the disc)."""
    rng = np.random.default_rng(9912)
    coords = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(coords, coords)
    r = np.sqrt(x * x + y * y)

    choroid_grain = fbm_2d(size, size, [(14, 14, 0.5), (36, 36, 0.3), (88, 88, 0.2)], rng)

    fundus_center = np.array([0.745, 0.290, 0.155], dtype=np.float32)
    fundus_periph = np.array([0.520, 0.165, 0.105], dtype=np.float32)
    macula_col = np.array([0.460, 0.150, 0.090], dtype=np.float32)

    rad_t = np.clip(r / 0.95, 0.0, 1.0)
    albedo = fundus_center * (1.0 - rad_t[..., None]) + fundus_periph * rad_t[..., None]
    albedo *= (0.86 + 0.28 * choroid_grain[..., None])

    # Macula & Fovea pit at center (0, 0)
    macula_w = np.exp(-((r / 0.15) ** 2)) * 0.65
    fovea_w = np.exp(-((r / 0.038) ** 2)) * 0.45
    albedo = albedo * (1.0 - macula_w[..., None]) + macula_col * macula_w[..., None]
    albedo *= (1.0 - fovea_w[..., None])

    save_png(OUT_DIR / "human_eye_retina_albedo.png", albedo, is_srgb=True)


def main() -> None:
    """Create output directory and generate all 7 PBR texture maps."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generate_iris_maps(2048)
    generate_sclera_maps(2048)
    generate_retina_map(1024)
    print("All eye PBR textures generated successfully.")


if __name__ == "__main__":
    main()
