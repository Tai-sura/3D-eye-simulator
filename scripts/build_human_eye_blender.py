"""Build the production multi-mesh 3D Human Eye in Blender 5.3.

Scale: 1.0 Blender unit = 10.0 mm (24.0 mm AP globe = 2.40 units).
Orientation: Facing -Y (Front), +Z Up, +X Temporal (cutaway open on +X).
When exported with glTF export_yup=True, maps to Three.js +Z Anterior, +Y Up, +X Temporal.
"""

from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import mathutils
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / "assets" / "textures"
TRIPO_GLB = ROOT / "assets" / "raw" / "tripo-out" / "eye-h31-cutaway-9d4c89cb" / "model.glb"
BUILD_DIR = ROOT / "assets" / "build"
RENDER_DIR = BUILD_DIR / "renders"

# Anatomical globe radii (1 unit = 10 mm -> 23.9 x 24.0 x 23.1 mm)
RX = 1.195
RY = 1.200
RZ = 1.155
PHI_LIMBUS = 0.495  # ~28.4 deg half-angle -> ~11.4 mm corneal diameter


def clear_scene() -> None:
    """Reset scene to completely empty."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    """Return existing collection or create and link it."""
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def link_object(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    """Link object exclusively to the specified collection."""
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def load_image(filename: str, is_srgb: bool) -> bpy.types.Image:
    """Load an image from assets/textures with explicit colorspace."""
    path = TEX_DIR / filename
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    return img


def make_principled_material(
    name: str,
    base_color: tuple[float, float, float, float] = (0.8, 0.8, 0.8, 1.0),
    roughness: float = 0.4,
    metallic: float = 0.0,
    transmission: float = 0.0,
    ior: float = 1.45,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.05,
    subsurface: float = 0.0,
    specular: float = 0.5,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    albedo_img: bpy.types.Image | None = None,
    normal_img: bpy.types.Image | None = None,
    normal_strength: float = 0.6,
    roughness_img: bpy.types.Image | None = None,
) -> bpy.types.Material:
    """Create a Blender 5.3 PBR material looking up Principled BSDF by node type."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    bsdf.inputs["Subsurface Weight"].default_value = subsurface
    bsdf.inputs["Specular IOR Level"].default_value = specular

    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    if albedo_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = albedo_img
        tex.location = (-420, 260)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if roughness_img is not None:
        rtex = nt.nodes.new("ShaderNodeTexImage")
        rtex.image = roughness_img
        rtex.location = (-420, 0)
        nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = normal_img
        ntex.location = (-640, -260)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-280, -260)
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def finalize_mesh(bm: bmesh.types.BMesh, name: str, mat: bpy.types.Material, col: bpy.types.Collection, smooth: bool = True) -> bpy.types.Object:
    """Recalculate normals, create mesh object, assign material, and smooth shade."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_object(obj, col)
    return obj


def globe_pt(phi: float, theta: float, inset: float = 0.0) -> mathutils.Vector:
    """Point on anatomical eye wall facing -Y, inset inward by `inset` units."""
    rx = max(0.05, RX - inset)
    ry = max(0.05, RY - inset)
    rz = max(0.05, RZ - inset)
    sp = math.sin(phi)
    return mathutils.Vector((rx * sp * math.cos(theta), -ry * math.cos(phi), rz * sp * math.sin(theta)))


def cornea_pt(alpha: float, theta: float, inset: float = 0.0) -> mathutils.Vector:
    """Point on prolate anterior cornea dome smoothly joining sclera at limbus."""
    # Sphere of radius R_c=0.772 centered at y=-0.548 gives apex y=-1.320,
    # matching sclera limbus at alpha_max=0.8268 (r_x=0.568, y=-1.070).
    rc = 0.772 - inset
    yc = -0.548
    sa = math.sin(alpha)
    ca = math.cos(alpha)
    z_scale = RZ / RX
    return mathutils.Vector((rc * sa * math.cos(theta), yc - rc * ca, rc * sa * math.sin(theta) * z_scale))


def build_sclera_intact(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build intact sclera outer globe with tucked limbal rim."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_u = 72
    n_v = 44
    # Add 2 inner rim rings to tuck cleanly behind limbus
    phis = [PHI_LIMBUS - 0.015] + [PHI_LIMBUS + (math.pi - PHI_LIMBUS) * (i / n_v) for i in range(n_v + 1)]
    rings: list[list[tuple[bmesh.types.BMVert, float, float]]] = []

    for ri, phi in enumerate(phis):
        inset = 0.045 if ri == 0 else 0.0
        v_uv = max(0.0, (phi - PHI_LIMBUS) / (math.pi - PHI_LIMBUS))
        row = []
        if ri == len(phis) - 1:
            v_pole = bm.verts.new(globe_pt(math.pi, 0.0, 0.0))
            rings.append([(v_pole, 0.5, 1.0)])
            break
        for j in range(n_u):
            u_uv = j / n_u
            theta = u_uv * 2.0 * math.pi
            v = bm.verts.new(globe_pt(phi, theta, inset))
            row.append((v, u_uv, v_uv))
        rings.append(row)

    for ri in range(len(rings) - 1):
        r0 = rings[ri]
        r1 = rings[ri + 1]
        if len(r1) == 1:
            vp, _, vp_v = r1[0]
            for j in range(n_u):
                jn = (j + 1) % n_u
                v0, u0, v0_uv = r0[j]
                v1, u1, v1_uv = r0[jn]
                if jn == 0:
                    u1 = 1.0
                f = bm.faces.new((v0, v1, vp))
                f.loops[0][uv_layer].uv = (u0, v0_uv)
                f.loops[1][uv_layer].uv = (u1, v1_uv)
                f.loops[2][uv_layer].uv = (0.5 * (u0 + u1), vp_v)
        else:
            for j in range(n_u):
                jn = (j + 1) % n_u
                va, ua, va_uv = r0[j]
                vb, ub, vb_uv = r0[jn]
                vc, uc, vc_uv = r1[jn]
                vd, ud, vd_uv = r1[j]
                if jn == 0:
                    ub = 1.0
                    uc = 1.0
                f = bm.faces.new((va, vb, vc, vd))
                f.loops[0][uv_layer].uv = (ua, va_uv)
                f.loops[1][uv_layer].uv = (ub, vb_uv)
                f.loops[2][uv_layer].uv = (uc, vc_uv)
                f.loops[3][uv_layer].uv = (ud, vd_uv)

    return finalize_mesh(bm, "Sclera_Intact", mat, col)


def build_cornea_intact(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build smooth prolate transparent cornea dome."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_u = 72
    n_a = 20
    alpha_max = 0.855  # slightly tucks into sclera limbus

    apex = bm.verts.new(cornea_pt(0.0, 0.0, 0.0))
    rings: list[list[bmesh.types.BMVert]] = []
    for i in range(1, n_a + 1):
        a = alpha_max * (i / n_a)
        row = []
        for j in range(n_u):
            th = (j / n_u) * 2.0 * math.pi
            row.append(bm.verts.new(cornea_pt(a, th, 0.0)))
        rings.append(row)

    for j in range(n_u):
        jn = (j + 1) % n_u
        f = bm.faces.new((apex, rings[0][jn], rings[0][j]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (0.5 + co.x * 0.45, 0.5 + co.z * 0.45)

    for i in range(len(rings) - 1):
        for j in range(n_u):
            jn = (j + 1) % n_u
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_layer].uv = (0.5 + co.x * 0.45, 0.5 + co.z * 0.45)

    return finalize_mesh(bm, "Cornea_Intact", mat, col)


def build_iris(col: bpy.types.Collection, mat: bpy.types.Material, cutaway: bool) -> bpy.types.Object:
    """Build anterior-convex iris disc with centered planar UV mapping for pupil dilation."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    r_inner = 0.180  # 3.6 mm pupil diameter
    r_outer = 0.580
    n_r = 12

    if cutaway:
        n_u = 36
        th_start, th_end = math.pi * 0.5, math.pi * 1.5
        thetas = [th_start + (th_end - th_start) * (j / n_u) for j in range(n_u + 1)]
    else:
        n_u = 72
        thetas = [(j / n_u) * 2.0 * math.pi for j in range(n_u)]

    z_scale = RZ / RX
    front_rings: list[list[bmesh.types.BMVert]] = []
    back_rings: list[list[bmesh.types.BMVert]] = []

    for i in range(n_r + 1):
        t = i / n_r
        r = r_inner + (r_outer - r_inner) * t
        # Gentle anterior-convex profile
        y_front = -1.030 + 0.042 * (t ** 1.35)
        y_back = y_front + 0.032
        f_row = []
        b_row = []
        for th in thetas:
            vx = r * math.cos(th)
            vz = r * math.sin(th) * z_scale
            f_row.append(bm.verts.new((vx, y_front, vz)))
            if cutaway:
                b_row.append(bm.verts.new((vx, y_back, vz)))
        front_rings.append(f_row)
        if cutaway:
            back_rings.append(b_row)

    def set_iris_uv(face: bmesh.types.BMFace) -> None:
        for lp in face.loops:
            co = lp.vert.co
            rad = math.sqrt(co.x * co.x + (co.z / z_scale) ** 2)
            t_rad = (rad - r_inner) / (r_outer - r_inner)
            uv_r = 0.090 + t_rad * (0.455 - 0.090)
            ang = math.atan2(co.z / z_scale, co.x)
            lp[uv_layer].uv = (0.5 + uv_r * math.cos(ang), 0.5 + uv_r * math.sin(ang))

    col_count = len(thetas) - (1 if cutaway else 0)
    for i in range(n_r):
        for j in range(col_count):
            jn = j + 1 if cutaway else (j + 1) % n_u
            f1 = bm.faces.new((front_rings[i][j], front_rings[i][jn], front_rings[i + 1][jn], front_rings[i + 1][j]))
            set_iris_uv(f1)
            if cutaway:
                f2 = bm.faces.new((back_rings[i][jn], back_rings[i][j], back_rings[i + 1][j], back_rings[i + 1][jn]))
                set_iris_uv(f2)

    if cutaway:
        # Close inner pupil rim, outer rim, and x=0 sagittal cut caps
        for j in range(col_count):
            jn = j + 1
            f_in = bm.faces.new((front_rings[0][jn], front_rings[0][j], back_rings[0][j], back_rings[0][jn]))
            set_iris_uv(f_in)
            f_out = bm.faces.new((front_rings[-1][j], front_rings[-1][jn], back_rings[-1][jn], back_rings[-1][j]))
            set_iris_uv(f_out)
        for i in range(n_r):
            f_s1 = bm.faces.new((front_rings[i][0], front_rings[i + 1][0], back_rings[i + 1][0], back_rings[i][0]))
            set_iris_uv(f_s1)
            f_s2 = bm.faces.new((front_rings[i + 1][-1], front_rings[i][-1], back_rings[i][-1], back_rings[i + 1][-1]))
            set_iris_uv(f_s2)

    name = "Iris_Cutaway" if cutaway else "Iris_Intact"
    return finalize_mesh(bm, name, mat, col)


def build_pupil_backplate(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build velvety black pupil cavity backplate for intact mode."""
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=0.25, segments=36)
    for v in bm.verts:
        v.co = mathutils.Vector((v.co.x, -0.955, v.co.y))
    return finalize_mesh(bm, "Pupil_Backplate", mat, col)


def build_solid_cutaway_shell(
    name: str,
    col: bpy.types.Collection,
    mat: bpy.types.Material,
    phi_start: float,
    phi_end: float,
    inset_outer: float,
    inset_inner: float,
    n_phi: int,
    n_theta: int = 36,
    ora_serrata_scallop: float = 0.0,
    uv_mode: str = "polar",
) -> bpy.types.Object:
    """Build a watertight 180-deg (-X) sagittal cutaway wall shell."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    thetas = [math.pi * 0.5 + math.pi * (j / n_theta) for j in range(n_theta + 1)]

    outer_grid: list[list[bmesh.types.BMVert]] = []
    inner_grid: list[list[bmesh.types.BMVert]] = []

    for i in range(n_phi + 1):
        t_p = i / n_phi
        o_row = []
        i_row = []
        for j, th in enumerate(thetas):
            # Optional scalloped anterior ora serrata for Retina
            scallop = 0.0
            if ora_serrata_scallop > 0.0 and t_p < 0.25:
                scallop = ora_serrata_scallop * (1.0 - t_p / 0.25) * (0.5 + 0.5 * math.cos(24.0 * th))
            phi = (phi_start + scallop) + (phi_end - (phi_start + scallop)) * t_p
            o_row.append(bm.verts.new(globe_pt(phi, th, inset_outer)))
            i_row.append(bm.verts.new(globe_pt(phi, th, inset_inner)))
        outer_grid.append(o_row)
        inner_grid.append(i_row)

    def assign_uv(face: bmesh.types.BMFace) -> None:
        for lp in face.loops:
            co = lp.vert.co
            if uv_mode == "retina":
                lp[uv_layer].uv = (0.5 + (co.x / RX) * 0.44, 0.5 + (co.z / RZ) * 0.44)
            else:
                ang = math.atan2(co.z / RZ, co.x / RX) % (2.0 * math.pi)
                phi_est = math.acos(max(-1.0, min(1.0, -co.y / RY)))
                v_uv = max(0.0, min(1.0, (phi_est - PHI_LIMBUS) / (math.pi - PHI_LIMBUS)))
                lp[uv_layer].uv = (ang / (2.0 * math.pi), v_uv)

    for i in range(n_phi):
        for j in range(n_theta):
            f_out = bm.faces.new((outer_grid[i][j], outer_grid[i][j + 1], outer_grid[i + 1][j + 1], outer_grid[i + 1][j]))
            assign_uv(f_out)
            f_in = bm.faces.new((inner_grid[i][j + 1], inner_grid[i][j], inner_grid[i + 1][j], inner_grid[i + 1][j + 1]))
            assign_uv(f_in)

    # Anterior & posterior caps
    for j in range(n_theta):
        f_ant = bm.faces.new((outer_grid[0][j + 1], outer_grid[0][j], inner_grid[0][j], inner_grid[0][j + 1]))
        assign_uv(f_ant)
        f_post = bm.faces.new((outer_grid[-1][j], outer_grid[-1][j + 1], inner_grid[-1][j + 1], inner_grid[-1][j]))
        assign_uv(f_post)

    # Sagittal x=0 cut wall caps (j=0 superior, j=-1 inferior)
    for i in range(n_phi):
        f_s0 = bm.faces.new((outer_grid[i][0], outer_grid[i + 1][0], inner_grid[i + 1][0], inner_grid[i][0]))
        assign_uv(f_s0)
        f_s1 = bm.faces.new((outer_grid[i + 1][-1], outer_grid[i][-1], inner_grid[i][-1], inner_grid[i + 1][-1]))
        assign_uv(f_s1)

    return finalize_mesh(bm, name, mat, col)


def build_cornea_cutaway(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build solid-walled 180-deg (-X) sagittal cutaway cornea dome."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_a = 18
    n_t = 36
    alpha_max = 0.845
    thickness = 0.055
    thetas = [math.pi * 0.5 + math.pi * (j / n_t) for j in range(n_t + 1)]

    outer_grid: list[list[bmesh.types.BMVert]] = []
    inner_grid: list[list[bmesh.types.BMVert]] = []
    for i in range(n_a + 1):
        a = alpha_max * (i / n_a)
        o_row = []
        i_row = []
        for th in thetas:
            o_row.append(bm.verts.new(cornea_pt(a, th, 0.0)))
            i_row.append(bm.verts.new(cornea_pt(a, th, thickness)))
        outer_grid.append(o_row)
        inner_grid.append(i_row)

    for i in range(n_a):
        for j in range(n_t):
            bm.faces.new((outer_grid[i][j], outer_grid[i][j + 1], outer_grid[i + 1][j + 1], outer_grid[i + 1][j]))
            bm.faces.new((inner_grid[i][j + 1], inner_grid[i][j], inner_grid[i + 1][j], inner_grid[i + 1][j + 1]))

    for j in range(n_t):
        bm.faces.new((outer_grid[-1][j], outer_grid[-1][j + 1], inner_grid[-1][j + 1], inner_grid[-1][j]))
    for i in range(n_a):
        bm.faces.new((outer_grid[i][0], outer_grid[i + 1][0], inner_grid[i + 1][0], inner_grid[i][0]))
        bm.faces.new((outer_grid[i + 1][-1], outer_grid[i][-1], inner_grid[i][-1], inner_grid[i + 1][-1]))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 + lp.vert.co.x * 0.45, 0.5 + lp.vert.co.z * 0.45)
    return finalize_mesh(bm, "Cornea_Cutaway", mat, col)


def build_crystalline_lens(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build asymmetric biconvex crystalline lens centered at (0, -0.71, 0)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=1.0)
    r_eq = 0.455  # 9.1 mm equator diameter
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Anterior (-Y) slightly flatter (0.15), posterior (+Y) steeper (0.23) -> total 3.8 mm
        y_scale = 0.15 if ny < 0.0 else 0.23
        v.co = mathutils.Vector((nx * r_eq, ny * y_scale, nz * r_eq))
    obj = finalize_mesh(bm, "Lens", mat, col)
    obj.location = (0.0, -0.71, 0.0)
    return obj


def build_ciliary_body(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build sculpted scalloped ciliary body ring on cutaway (-X) hemisphere."""
    bm = bmesh.new()
    n_t = 48
    n_p = 8
    thetas = [math.pi * 0.5 + math.pi * (j / n_t) for j in range(n_t + 1)]

    outer_grid: list[list[bmesh.types.BMVert]] = []
    inner_grid: list[list[bmesh.types.BMVert]] = []
    for i in range(n_p + 1):
        t = i / n_p
        phi = 0.515 + 0.165 * t
        # Bulge inward toward lens equator around t=0.45
        bulge = math.sin(t * math.pi) * 0.115
        o_row = []
        i_row = []
        for th in thetas:
            folds = 0.022 * math.sin(t * math.pi) * (0.5 + 0.5 * math.cos(44.0 * th))
            o_row.append(bm.verts.new(globe_pt(phi, th, 0.125)))
            i_row.append(bm.verts.new(globe_pt(phi, th, 0.170 + bulge + folds)))
        outer_grid.append(o_row)
        inner_grid.append(i_row)

    for i in range(n_p):
        for j in range(n_t):
            bm.faces.new((outer_grid[i][j], outer_grid[i][j + 1], outer_grid[i + 1][j + 1], outer_grid[i + 1][j]))
            bm.faces.new((inner_grid[i][j + 1], inner_grid[i][j], inner_grid[i + 1][j], inner_grid[i + 1][j + 1]))
    for j in range(n_t):
        bm.faces.new((outer_grid[0][j + 1], outer_grid[0][j], inner_grid[0][j], inner_grid[0][j + 1]))
        bm.faces.new((outer_grid[-1][j], outer_grid[-1][j + 1], inner_grid[-1][j + 1], inner_grid[-1][j]))
    for i in range(n_p):
        bm.faces.new((outer_grid[i][0], outer_grid[i + 1][0], inner_grid[i + 1][0], inner_grid[i][0]))
        bm.faces.new((outer_grid[i + 1][-1], outer_grid[i][-1], inner_grid[i][-1], inner_grid[i + 1][-1]))

    return finalize_mesh(bm, "Ciliary_Body", mat, col)


def add_cylinder_segment(bm: bmesh.types.BMesh, p0: mathutils.Vector, p1: mathutils.Vector, r0: float, r1: float, segs: int = 8) -> None:
    """Append a tapered tube segment between p0 and p1 into an existing BMesh."""
    axis = p1 - p0
    if axis.length < 1e-6:
        return
    z_dir = axis.normalized()
    ref = mathutils.Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else mathutils.Vector((1, 0, 0))
    x_dir = z_dir.cross(ref).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring0 = []
    ring1 = []
    for k in range(segs):
        ang = (k / segs) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        offset = x_dir * ca + y_dir * sa
        ring0.append(bm.verts.new(p0 + offset * r0))
        ring1.append(bm.verts.new(p1 + offset * r1))

    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))


def build_zonules(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build delicate radial suspensory ligament fibers from ciliary processes to lens equator."""
    bm = bmesh.new()
    n_fibers = 36
    for j in range(n_fibers):
        th = math.pi * 0.5 + math.pi * (j / (n_fibers - 1))
        # Slightly fan anterior and posterior zonular insertions
        for dy_c, dy_l in [(-0.025, -0.020), (0.025, 0.020)]:
            p_ciliary = globe_pt(0.585, th, 0.275)
            p_ciliary.y += dy_c
            p_lens = mathutils.Vector((0.445 * math.cos(th), -0.71 + dy_l, 0.445 * math.sin(th)))
            add_cylinder_segment(bm, p_ciliary, p_lens, 0.0045, 0.0035, segs=6)
    return finalize_mesh(bm, "Zonules", mat, col)


def build_optic_nerve(col: bpy.types.Collection, mat_nerve: bpy.types.Material) -> bpy.types.Object:
    """Build 15.5-degree nasal optic disc & posterior CN II optic nerve sheath."""
    bm = bmesh.new()
    # 15.5 deg nasal (-X) offset on posterior globe
    ang = math.radians(15.5)
    dir_vec = mathutils.Vector((-math.sin(ang), math.cos(ang), 0.02)).normalized()
    ref = mathutils.Vector((0, 0, 1))
    u_vec = dir_vec.cross(ref).normalized()
    v_vec = dir_vec.cross(u_vec).normalized()

    # Profile stations along dir_vec: (dist_from_origin, radius)
    stations = [
        (1.032, 0.088),  # Optic disc cup slightly proud of inner retina
        (1.045, 0.095),  # Optic disc rim
        (1.120, 0.135),  # Lamina cribrosa / scleral canal
        (1.220, 0.178),  # Nerve sheath exit flare
        (1.550, 0.170),
        (1.950, 0.165),  # Posterior cut face (~10 mm stalk)
    ]
    segs = 32
    rings = []
    for dist, rad in stations:
        ring = []
        for k in range(segs):
            th = (k / segs) * 2.0 * math.pi
            pt = dir_vec * dist + (u_vec * math.cos(th) + v_vec * math.sin(th)) * rad
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))

    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return finalize_mesh(bm, "Optic_Nerve", mat_nerve, col)


def catmull_rom(pts: list[mathutils.Vector], subdivisions: int = 8) -> list[mathutils.Vector]:
    """Interpolate a smooth Catmull-Rom spline through 3D points."""
    if len(pts) < 2:
        return pts
    padded = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out: list[mathutils.Vector] = []
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1], padded[i], padded[i + 1], padded[i + 2]
        for s in range(subdivisions):
            t = s / subdivisions
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pt)
    out.append(pts[-1])
    return out


def build_retinal_vessels(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build smooth curved 3D retinal vessels emerging from 15.5 deg nasal optic disc."""
    bm = bmesh.new()
    # Exact optic disc center aligned with build_optic_nerve (15.5 deg toward -X, slight +Z)
    ang = math.radians(15.5)
    disc_dir = mathutils.Vector((-math.sin(ang), math.cos(ang), 0.02)).normalized()

    def project_retina(v: mathutils.Vector) -> mathutils.Vector:
        nrm = mathutils.Vector((v.x / (RX - 0.162), v.y / (RY - 0.162), v.z / (RZ - 0.162))).normalized()
        return mathutils.Vector((nrm.x * (RX - 0.162), nrm.y * (RY - 0.162), nrm.z * (RZ - 0.162)))

    disc_pt = project_retina(disc_dir)

    # Organic curved arcades in (phi, theta) space starting right from disc_pt
    # Cutaway inner shell is theta in [pi/2, 3*pi/2]; theta=pi is -X, pi/2 is +Z (superior), 3*pi/2 is -Z (inferior)
    arcades = [
        # Superior temporal arcade (arches cleanly above fovea)
        [disc_pt, globe_pt(2.74, 2.35, 0.162), globe_pt(2.42, 1.98, 0.162), globe_pt(2.02, 1.78, 0.162), globe_pt(1.58, 1.66, 0.162)],
        [globe_pt(2.42, 1.98, 0.162), globe_pt(2.18, 2.28, 0.162), globe_pt(1.85, 2.46, 0.162)],
        # Inferior temporal arcade (arches cleanly below fovea)
        [disc_pt, globe_pt(2.74, 3.93, 0.162), globe_pt(2.42, 4.30, 0.162), globe_pt(2.02, 4.50, 0.162), globe_pt(1.58, 4.62, 0.162)],
        [globe_pt(2.42, 4.30, 0.162), globe_pt(2.18, 4.00, 0.162), globe_pt(1.85, 3.82, 0.162)],
        # Superior & inferior nasal branches
        [disc_pt, globe_pt(2.58, 2.94, 0.162), globe_pt(2.15, 2.80, 0.162), globe_pt(1.68, 2.72, 0.162)],
        [disc_pt, globe_pt(2.58, 3.34, 0.162), globe_pt(2.15, 3.48, 0.162), globe_pt(1.68, 3.56, 0.162)],
    ]

    for ctrl_pts in arcades:
        smooth_pts = [project_retina(p) for p in catmull_rom(ctrl_pts, subdivisions=8)]
        r_start = 0.015 if ctrl_pts[0] == disc_pt else 0.009
        for idx in range(len(smooth_pts) - 1):
            t0 = idx / (len(smooth_pts) - 1)
            t1 = (idx + 1) / (len(smooth_pts) - 1)
            r0 = r_start * (1.0 - 0.72 * t0)
            r1 = r_start * (1.0 - 0.72 * t1)
            add_cylinder_segment(bm, smooth_pts[idx], smooth_pts[idx + 1], r0, r1, segs=8)

    return finalize_mesh(bm, "Retinal_Vessels", mat, col)


def build_fovea_macula(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build subtle flush foveal/macular highlight ring along posterior visual axis."""
    bm = bmesh.new()
    n_t = 24
    thetas = [math.pi * 0.5 + math.pi * (j / n_t) for j in range(n_t + 1)]
    ring_in = []
    ring_out = []
    for th in thetas:
        p_in = globe_pt(math.pi - 0.045, th, 0.161)
        p_out = globe_pt(math.pi - 0.115, th, 0.161)
        ring_in.append(bm.verts.new(p_in))
        ring_out.append(bm.verts.new(p_out))
    for j in range(n_t):
        bm.faces.new((ring_in[j], ring_in[j + 1], ring_out[j + 1], ring_out[j]))
    return finalize_mesh(bm, "Fovea_Macula", mat, col)


def build_extraocular_muscles(col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    """Build Superior, Inferior, and Medial rectus straps flush-inserted onto sclera."""
    bm = bmesh.new()
    straps = [
        (math.pi * 0.5 + 0.08, 0.22, 0.68, 2.70),   # Superior rectus
        (math.pi * 1.5 - 0.08, 0.22, 0.68, 2.70),   # Inferior rectus
        (math.pi, 0.24, 0.65, 2.72),                # Medial rectus (-X)
    ]

    for th_c, w_th, phi_a, phi_b in straps:
        n_len = 22
        n_w = 8
        outer_g = []
        inner_g = []
        for i in range(n_len + 1):
            t_l = i / n_len
            phi = phi_a + (phi_b - phi_a) * t_l
            # Press flush into sclera anteriorly (t_l < 0.25) and gently taper posteriorly
            thick = 0.012 + 0.070 * math.sin(t_l * math.pi)
            lift = 0.008 * (1.0 - min(1.0, t_l / 0.35)) - 0.025 * (t_l ** 2.0)
            width_scale = 0.78 + 0.28 * math.sin(t_l * math.pi)
            o_row = []
            i_row = []
            for j in range(n_w + 1):
                u = (j / n_w) - 0.5
                th = th_c + u * w_th * width_scale
                crown = math.cos(u * math.pi) * thick * 0.35
                o_row.append(bm.verts.new(globe_pt(phi, th, lift - thick - crown)))
                i_row.append(bm.verts.new(globe_pt(phi, th, lift)))
            outer_g.append(o_row)
            inner_g.append(i_row)

        for i in range(n_len):
            for j in range(n_w):
                bm.faces.new((outer_g[i][j], outer_g[i][j + 1], outer_g[i + 1][j + 1], outer_g[i + 1][j]))
                bm.faces.new((inner_g[i][j + 1], inner_g[i][j], inner_g[i + 1][j], inner_g[i + 1][j + 1]))
        for j in range(n_w):
            bm.faces.new((outer_g[0][j + 1], outer_g[0][j], inner_g[0][j], inner_g[0][j + 1]))
            bm.faces.new((outer_g[-1][j], outer_g[-1][j + 1], inner_g[-1][j + 1], inner_g[-1][j]))
        for i in range(n_len):
            bm.faces.new((outer_g[i][0], outer_g[i + 1][0], inner_g[i + 1][0], inner_g[i][0]))
            bm.faces.new((outer_g[i + 1][-1], outer_g[i][-1], inner_g[i][-1], inner_g[i + 1][-1]))

    return finalize_mesh(bm, "Extraocular_Muscles", mat, col)


def import_and_clean_tripo_reference(col: bpy.types.Collection) -> None:
    """Import Tripo raw GLB, prune protruding stalk vertices, decimate, and store hidden for reference."""
    if not TRIPO_GLB.exists():
        print(f"Tripo GLB not found at {TRIPO_GLB}; skipping reference import.")
        return

    bpy.ops.import_scene.gltf(filepath=str(TRIPO_GLB))
    tripo_objs = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if not tripo_objs:
        return
    obj = tripo_objs[0]
    obj.name = "Tripo_Raw_Cleaned_Ref"
    link_object(obj, col)

    # Apply transforms and prune vertices extending beyond globe sphere (erroneous stalk)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mesh = obj.data
    v_co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", v_co)
    v_co = v_co.reshape(-1, 3)

    # Center and normalize to ~24 mm (2.40 units)
    center = v_co.mean(axis=0)
    radii = np.linalg.norm(v_co - center, axis=1)
    r95 = float(np.percentile(radii, 95))
    scale_factor = 1.20 / max(r95, 1e-4)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Remove stalk vertices protruding well past sphere radius on the cutaway side
    del_verts = [v for v in bm.verts if (v.co - mathutils.Vector(center)).length > r95 * 1.09]
    if del_verts:
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    for v in bm.verts:
        v.co = (v.co - mathutils.Vector(center)) * scale_factor
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Decimate heavily (~35k tris) so .blend stays responsive
    dec = obj.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = 0.02
    bpy.ops.object.modifier_apply(modifier=dec.name)

    # Offset aside and hide from renders & export
    obj.location = (-3.6, 0.0, 0.0)
    obj.hide_viewport = True
    obj.hide_render = True
    print(f"Cleaned Tripo reference stored in {col.name}: {len(obj.data.polygons)} tris")


def setup_studio_and_render(
    col_studio: bpy.types.Collection,
    col_intact: bpy.types.Collection,
    col_cutaway: bpy.types.Collection,
    col_optics: bpy.types.Collection,
    col_muscles: bpy.types.Collection,
) -> None:
    """Configure bright softbox studio lighting + Cycles and render 4 QA views."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 10
    scene.cycles.transmission_bounces = 10
    scene.cycles.transparent_max_bounces = 10
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    # Light cream engineering-notebook world matching target aesthetic
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.945, 0.930, 0.895, 1.0)
    bg.inputs["Strength"].default_value = 1.1

    def add_area_light(name: str, loc: tuple[float, float, float], target: tuple[float, float, float], energy: float, size_x: float, size_y: float, color=(1.0, 1.0, 1.0)) -> None:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.shape = "RECTANGLE"
        ldata.size = size_x
        ldata.size_y = size_y
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        direction = mathutils.Vector(target) - mathutils.Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link_object(lobj, col_studio)

    # Signature rectangular softbox key light (produces crisp corneal reflection)
    add_area_light("Softbox_Key", (-1.8, -3.4, 2.2), (0.0, -0.9, 0.0), energy=210.0, size_x=1.4, size_y=1.0, color=(1.0, 0.99, 0.97))
    # Right temporal fill for cutaway interior illumination
    add_area_light("Cutaway_Fill", (3.8, -1.6, 1.1), (0.0, 0.0, 0.0), energy=140.0, size_x=2.6, size_y=2.2, color=(0.98, 0.99, 1.0))
    # Posterior rim light
    add_area_light("Rim_Back", (1.2, 3.6, 1.8), (0.0, 0.2, 0.0), energy=130.0, size_x=2.5, size_y=2.0, color=(1.0, 0.97, 0.92))

    cam_data = bpy.data.cameras.new("QACamera")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("QACamera", cam_data)
    link_object(cam_obj, col_studio)
    scene.camera = cam_obj

    def point_cam(loc: tuple[float, float, float], target: tuple[float, float, float], lens: float = 50.0) -> None:
        cam_data.lens = lens
        cam_obj.location = loc
        direction = mathutils.Vector(target) - mathutils.Vector(loc)
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    def set_vis(intact: bool, cutaway: bool, optics: bool, muscles: bool) -> None:
        for o in col_intact.objects:
            o.hide_render = not intact
        for o in col_cutaway.objects:
            o.hide_render = not cutaway
        for o in col_optics.objects:
            o.hide_render = not optics
        for o in col_muscles.objects:
            o.hide_render = not muscles

    RENDER_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Intact front-three-quarter
    set_vis(intact=True, cutaway=False, optics=True, muscles=True)
    # Hide internal lens/ciliary/vessels/fovea in intact render, keep optic nerve visible
    for o in col_optics.objects:
        o.hide_render = (o.name != "Optic_Nerve")
    point_cam((1.9, -4.4, 0.9), (0.0, -0.1, 0.0), lens=52.0)
    scene.render.filepath = str(RENDER_DIR / "01_intact_front.png")
    bpy.ops.render.render(write_still=True)

    # 2. Macro iris & cornea
    point_cam((0.95, -2.55, 0.35), (0.0, -1.05, 0.0), lens=65.0)
    scene.render.filepath = str(RENDER_DIR / "02_macro_iris.png")
    bpy.ops.render.render(write_still=True)

    # 3. Cutaway 3/4 view (from temporal +X side)
    set_vis(intact=False, cutaway=True, optics=True, muscles=True)
    point_cam((4.0, -2.6, 1.35), (-0.15, -0.05, 0.0), lens=50.0)
    scene.render.filepath = str(RENDER_DIR / "03_cutaway_3q.png")
    bpy.ops.render.render(write_still=True)

    # 4. Posterior view showing 15.5 deg nasal optic nerve & muscles
    set_vis(intact=True, cutaway=False, optics=True, muscles=True)
    for o in col_optics.objects:
        o.hide_render = (o.name != "Optic_Nerve")
    point_cam((-2.4, 4.3, 1.15), (-0.15, 0.3, 0.0), lens=48.0)
    scene.render.filepath = str(RENDER_DIR / "04_posterior_nerve.png")
    bpy.ops.render.render(write_still=True)

    # Restore all production parts visible for viewport/GLB export
    set_vis(intact=True, cutaway=True, optics=True, muscles=True)


def main() -> None:
    """Build master .blend, render QA views, and export uncompressed production GLB."""
    clear_scene()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    col_intact = get_or_create_collection("01_Eye_Intact")
    col_cutaway = get_or_create_collection("02_Eye_Cutaway")
    col_optics = get_or_create_collection("03_Internal_Optics")
    col_muscles = get_or_create_collection("04_Extraocular_Muscles")
    col_studio = get_or_create_collection("90_Studio_Render")
    col_tripo = get_or_create_collection("99_Tripo_Cleaned_Ref")

    # Load generated PBR textures
    img_iris_alb = load_image("human_eye_iris_albedo.png", is_srgb=True)
    img_iris_nrm = load_image("human_eye_iris_normal.png", is_srgb=False)
    img_sclera_alb = load_image("human_eye_sclera_albedo.png", is_srgb=True)
    img_sclera_nrm = load_image("human_eye_sclera_normal.png", is_srgb=False)
    img_sclera_rgh = load_image("human_eye_sclera_roughness.png", is_srgb=False)
    img_retina_alb = load_image("human_eye_retina_albedo.png", is_srgb=True)

    # Materials
    mat_sclera = make_principled_material(
        "Mat_Sclera",
        roughness=0.22,
        coat_weight=0.45,
        coat_roughness=0.05,
        subsurface=0.12,
        albedo_img=img_sclera_alb,
        normal_img=img_sclera_nrm,
        normal_strength=0.45,
        roughness_img=img_sclera_rgh,
    )
    mat_cornea = make_principled_material(
        "Mat_Cornea",
        base_color=(0.985, 0.995, 1.0, 1.0),
        roughness=0.025,
        transmission=1.0,
        ior=1.376,
        coat_weight=0.5,
        coat_roughness=0.02,
        specular=0.6,
    )
    mat_iris = make_principled_material(
        "Mat_Iris",
        roughness=0.44,
        specular=0.35,
        albedo_img=img_iris_alb,
        normal_img=img_iris_nrm,
        normal_strength=0.75,
    )
    mat_pupil = make_principled_material(
        "Mat_Pupil_Backplate",
        base_color=(0.001, 0.001, 0.002, 1.0),
        roughness=1.0,
        specular=0.0,
    )
    mat_choroid = make_principled_material(
        "Mat_Choroid",
        base_color=(0.135, 0.022, 0.025, 1.0),
        roughness=0.55,
        coat_weight=0.05,
        coat_roughness=0.25,
    )
    mat_retina = make_principled_material(
        "Mat_Retina",
        roughness=0.36,
        coat_weight=0.2,
        coat_roughness=0.18,
        albedo_img=img_retina_alb,
    )
    mat_lens = make_principled_material(
        "Mat_Crystalline_Lens",
        base_color=(0.94, 0.97, 0.99, 1.0),
        roughness=0.05,
        transmission=0.96,
        ior=1.41,
        coat_weight=0.25,
        coat_roughness=0.04,
    )
    mat_ciliary = make_principled_material(
        "Mat_Ciliary_Body",
        base_color=(0.56, 0.14, 0.13, 1.0),
        roughness=0.32,
        coat_weight=0.3,
        coat_roughness=0.12,
        subsurface=0.15,
    )
    mat_zonules = make_principled_material(
        "Mat_Zonules",
        base_color=(0.86, 0.89, 0.92, 1.0),
        roughness=0.28,
        transmission=0.45,
        ior=1.38,
    )
    mat_nerve = make_principled_material(
        "Mat_Optic_Nerve",
        base_color=(0.91, 0.80, 0.56, 1.0),
        roughness=0.42,
        subsurface=0.12,
    )
    mat_vessels = make_principled_material(
        "Mat_Retinal_Vessels",
        base_color=(0.62, 0.05, 0.05, 1.0),
        roughness=0.28,
        coat_weight=0.3,
    )
    mat_fovea = make_principled_material(
        "Mat_Fovea_Macula",
        base_color=(0.78, 0.56, 0.16, 1.0),
        roughness=0.35,
        emission=(0.78, 0.56, 0.16, 1.0),
        emission_strength=0.15,
    )
    mat_muscles = make_principled_material(
        "Mat_Extraocular_Muscles",
        base_color=(0.46, 0.09, 0.10, 1.0),
        roughness=0.48,
        subsurface=0.15,
        coat_weight=0.12,
    )

    # Build 01_Eye_Intact
    build_sclera_intact(col_intact, mat_sclera)
    build_cornea_intact(col_intact, mat_cornea)
    build_iris(col_intact, mat_iris, cutaway=False)
    build_pupil_backplate(col_intact, mat_pupil)

    # Build 02_Eye_Cutaway (3-layer solid wall + sliced cornea & iris)
    build_solid_cutaway_shell("Sclera_Cutaway", col_cutaway, mat_sclera, PHI_LIMBUS, math.pi, 0.000, 0.080, n_phi=42, uv_mode="polar")
    build_solid_cutaway_shell("Choroid_Cutaway", col_cutaway, mat_choroid, 0.515, math.pi, 0.082, 0.125, n_phi=38, uv_mode="polar")
    build_solid_cutaway_shell("Retina_Cutaway", col_cutaway, mat_retina, 0.680, math.pi, 0.127, 0.160, n_phi=34, ora_serrata_scallop=0.045, uv_mode="retina")
    build_cornea_cutaway(col_cutaway, mat_cornea)
    build_iris(col_cutaway, mat_iris, cutaway=True)

    # Build 03_Internal_Optics
    build_crystalline_lens(col_optics, mat_lens)
    build_ciliary_body(col_optics, mat_ciliary)
    build_zonules(col_optics, mat_zonules)
    build_optic_nerve(col_optics, mat_nerve)
    build_retinal_vessels(col_optics, mat_vessels)
    build_fovea_macula(col_optics, mat_fovea)

    # Build 04_Extraocular_Muscles
    build_extraocular_muscles(col_muscles, mat_muscles)

    # Import & clean Tripo reference (kept hidden in 99_Tripo_Cleaned_Ref)
    import_and_clean_tripo_reference(col_tripo)

    # Studio lighting + Cycles QA renders
    setup_studio_and_render(col_studio, col_intact, col_cutaway, col_optics, col_muscles)

    # Pack all textures & purge orphan blocks before saving master .blend
    bpy.ops.file.pack_all()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    blend_path = BUILD_DIR / "human_eye_master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"Saved master blend: {blend_path}")

    # Select ONLY production collections for clean GLB export
    bpy.ops.object.select_all(action="DESELECT")
    prod_cols = (col_intact, col_cutaway, col_optics, col_muscles)
    exported_names = []
    for col in prod_cols:
        for obj in col.objects:
            obj.hide_set(False)
            obj.hide_viewport = False
            obj.hide_render = False
            obj.select_set(True)
            exported_names.append(obj.name)

    uncompressed_glb = BUILD_DIR / "human_eye_uncompressed.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(uncompressed_glb),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
    )
    print(f"Exported {len(exported_names)} parts to {uncompressed_glb}: {exported_names}")


if __name__ == "__main__":
    main()
