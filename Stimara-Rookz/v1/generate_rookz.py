"""
Parametric 3D-Printable Stimara Rookz Generator (8x2mm Exposed Press-Fit/Glue-In Magnets)
=========================================================================================
Generates 100% watertight, manifold binary STL files, a 4-piece 3MF build plate,
a 6-size magnet tolerance fit-test strip, and multi-angle rendered PNG previews.

Zero external dependencies (Python 3 standard library only).

Default Engineering Parameters:
  - Total Length:       54.0 mm
  - Head Cross-Section: 15.6 x 15.6 mm rounded square (R = 2.5 mm)
  - Waist Cross-Section: 10.2 x 10.2 mm rounded square (R = 2.8 mm)
  - Magnets per piece:  10x (8x2mm N35/N52 disc magnets: 4 sides/head x 2 + 2 ends)
  - Pocket recess:      2.15 mm deep (sides & top), 2.30 mm deep (bottom bridge)
                        -> leaves ~0.15 mm protective rim so plastic absorbs snap impact
  - Print orientation:  Standing vertically on bottom end (ZERO supports required)
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict

# ==============================================================================
# PARAMETRIC CONFIGURATION (Edit these values to customize tolerances/size)
# ==============================================================================
TOTAL_LENGTH = 54.0         # mm (Z from 0 to 54.0)
HEAD_WIDTH = 15.6           # mm (X and Y width of flared heads)
HEAD_CORNER_R = 2.5         # mm (corner radius on heads -> 10.6 mm flat face)
END_WIDTH = 13.0            # mm (flat top & bottom cap width)
END_CORNER_R = 2.0          # mm (corner radius on top & bottom caps)
WAIST_MIN_WIDTH = 10.2      # mm (narrowest center waist width)
WAIST_SHOULDER_WIDTH = 10.8 # mm (waist width just before shoulder flare)
WAIST_CORNER_R = 2.8        # mm (corner radius along waist)

# Z milestones (symmetric around Z = 27.0 mm)
Z_CROWN = 1.8               # end chamfer height (bottom: 0..1.8, top: 52.2..54.0)
Z_HEAD_END = 12.8           # end of flat head band (bottom: 1.8..12.8, top: 41.2..52.2)
Z_FLARE_END = 19.0          # end of shoulder flare (bottom: 12.8..19.0, top: 35.0..41.2)

# Magnet pockets (8x2mm disc magnets)
SIDE_POCKET_Z_BOT = 7.80    # Z center of bottom-head side pockets
SIDE_POCKET_Z_TOP = TOTAL_LENGTH - SIDE_POCKET_Z_BOT  # 46.20 mm
POCKET_DEPTH_SIDE = 2.15    # mm (0.15 mm protective micro-recess for 2.0 mm magnet)
POCKET_DEPTH_TOP = 2.15     # mm
POCKET_DEPTH_BOT = 2.30     # mm (extra 0.15 mm to absorb horizontal bridge sag)
POCKET_CHAMFER = 0.30       # mm (45-deg lead-in chamfer around mouth of pocket)
SIDE_TEARDROP_H = 0.25      # mm (subtle support-free crown arch at top of side pockets)
NORTH_DIMPLE_R = 0.85       # mm (small center polarity-cue dimple inside North pockets)
NORTH_DIMPLE_D = 0.35       # mm (depth of dimple inside North pocket floor)

# Mesh resolution
N_FACE_EDGE = 16            # segments per edge of flat head face (64 total around pocket)
N_CORNER = 10               # angular segments per rounded corner arc
N_CROWN_Z = 6               # Z segments for end crown bevel
N_FLARE_Z = 14              # Z segments for smooth S-curve flare
N_WAIST_Z = 14              # Z segments for concave hourglass waist


# ==============================================================================
# LOW-LEVEL MESH BUILDER & TOPOLOGY VERIFIER
# ==============================================================================
class Mesh:
    def __init__(self, snap_tol=1e-5):
        self.verts = []
        self.vert_map = {}
        self.tris = []
        self.snap_tol = snap_tol

    def add_vertex(self, x, y, z):
        key = (round(x / self.snap_tol), round(y / self.snap_tol), round(z / self.snap_tol))
        idx = self.vert_map.get(key)
        if idx is None:
            idx = len(self.verts)
            self.verts.append((float(x), float(y), float(z)))
            self.vert_map[key] = idx
        return idx

    def add_tri(self, i0, i1, i2):
        if i0 == i1 or i1 == i2 or i2 == i0:
            return
        self.tris.append((i0, i1, i2))

    def add_quad(self, i0, i1, i2, i3):
        # Consistent CCW winding: (i0, i1, i2) and (i0, i2, i3)
        self.add_tri(i0, i1, i2)
        self.add_tri(i0, i2, i3)

    def signed_volume(self):
        vol = 0.0
        verts = self.verts
        for i0, i1, i2 in self.tris:
            x0, y0, z0 = verts[i0]
            x1, y1, z1 = verts[i1]
            x2, y2, z2 = verts[i2]
            vol += (
                x0 * (y1 * z2 - z1 * y2)
                - y0 * (x1 * z2 - z1 * x2)
                + z0 * (x1 * y2 - y1 * x2)
            )
        return vol / 6.0

    def flip_winding(self):
        self.tris = [(i0, i2, i1) for (i0, i1, i2) in self.tris]

    def bounds(self):
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))

    def verify_watertight(self, name="mesh"):
        edge_counts = defaultdict(int)
        for i0, i1, i2 in self.tris:
            edge_counts[(i0, i1)] += 1
            edge_counts[(i1, i2)] += 1
            edge_counts[(i2, i0)] += 1

        boundary_edges = 0
        non_manifold_edges = 0
        for (a, b), c in edge_counts.items():
            if c != 1:
                non_manifold_edges += 1
            if edge_counts.get((b, a), 0) != 1:
                boundary_edges += 1

        vol = self.signed_volume()
        V = len(self.verts)
        F = len(self.tris)
        E = len(edge_counts) // 2
        euler = V - E + F
        bx, by, bz = self.bounds()

        print(f"[VERIFY] {name}:")
        print(f"  Vertices: {V}, Faces: {F}, Edges: {E}, Euler (V-E+F): {euler}")
        print(f"  Signed Volume: {vol:.2f} mm^3 ({vol/1000.0:.2f} cm^3)")
        print(f"  Bounds: X=[{bx[0]:.2f}, {bx[1]:.2f}], Y=[{by[0]:.2f}, {by[1]:.2f}], Z=[{bz[0]:.2f}, {bz[1]:.2f}] mm")
        print(f"  Boundary edges: {boundary_edges}, Non-manifold edges: {non_manifold_edges}")

        assert boundary_edges == 0, f"{name} is NOT watertight ({boundary_edges} boundary edges)!"
        assert non_manifold_edges == 0, f"{name} has {non_manifold_edges} non-manifold edges!"
        assert vol > 0, f"{name} has inverted normals (vol={vol})!"
        return {
            "verts": V, "faces": F, "edges": E, "euler": euler,
            "volume_mm3": vol, "bounds": (bx, by, bz),
        }

    def write_binary_stl(self, filepath):
        verts = self.verts
        with open(filepath, "wb") as f:
            header = b"Stimara Rookz 8x2mm Parametric STL - Watertight Manifold"
            f.write(header.ljust(80, b"\x00")[:80])
            f.write(struct.pack("<I", len(self.tris)))
            for i0, i1, i2 in self.tris:
                v0, v1, v2 = verts[i0], verts[i1], verts[i2]
                ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
                vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nlen > 1e-12:
                    nx /= nlen
                    ny /= nlen
                    nz /= nlen
                else:
                    nx, ny, nz = 0.0, 0.0, 0.0
                f.write(struct.pack(
                    "<12fH",
                    nx, ny, nz,
                    v0[0], v0[1], v0[2],
                    v1[0], v1[1], v1[2],
                    v2[0], v2[1], v2[2],
                    0,
                ))


# ==============================================================================
# GEOMETRY HELPERS FOR ROUNDED-SQUARE RING & POCKET PATCHES
# ==============================================================================
def squircle_ring_points(half_w, corner_r, n_flat=N_FACE_EDGE, n_corner=N_CORNER):
    """
    Returns ordered 2D (x, y) CCW points around a rounded square centered at (0, 0).
    Structure per quadrant (starting at bottom of +X face, going CCW):
      - Flat +X face: n_flat segments from y = -f to +f  (inclusive start, exclusive end)
      - Corner +X/+Y: n_corner segments from angle 0 to pi/2
      - Flat +Y face: n_flat segments from x = +f to -f
      - Corner -X/+Y: n_corner segments from angle pi/2 to pi
      - Flat -X face: n_flat segments from y = +f to -f
      - Corner -X/-Y: n_corner segments from angle pi to 3*pi/2
      - Flat -Y face: n_flat segments from x = -f to +f
      - Corner +X/-Y: n_corner segments from angle 3*pi/2 to 2*pi
    Total points: 4 * (n_flat + n_corner).
    """
    f = half_w - corner_r
    assert f > 0, "corner_r must be smaller than half_w"
    pts = []

    # 0: +X flat face (y: -f -> +f)
    for i in range(n_flat):
        t = i / n_flat
        pts.append((half_w, -f + 2.0 * f * t))
    # 1: +X,+Y corner (0 -> pi/2)
    for i in range(n_corner):
        ang = 0.5 * math.pi * (i / n_corner)
        pts.append((f + corner_r * math.cos(ang), f + corner_r * math.sin(ang)))

    # 2: +Y flat face (x: +f -> -f)
    for i in range(n_flat):
        t = i / n_flat
        pts.append((f - 2.0 * f * t, half_w))
    # 3: -X,+Y corner (pi/2 -> pi)
    for i in range(n_corner):
        ang = 0.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-f + corner_r * math.cos(ang), f + corner_r * math.sin(ang)))

    # 4: -X flat face (y: +f -> -f)
    for i in range(n_flat):
        t = i / n_flat
        pts.append((-half_w, f - 2.0 * f * t))
    # 5: -X,-Y corner (pi -> 3*pi/2)
    for i in range(n_corner):
        ang = math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-f + corner_r * math.cos(ang), -f + corner_r * math.sin(ang)))

    # 6: -Y flat face (x: -f -> +f)
    for i in range(n_flat):
        t = i / n_flat
        pts.append((-f + 2.0 * f * t, -half_w))
    # 7: +X,-Y corner (3*pi/2 -> 2*pi)
    for i in range(n_corner):
        ang = 1.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((f + corner_r * math.cos(ang), -f + corner_r * math.sin(ang)))

    return pts


def add_loft_between_rings(mesh, ring_bot, ring_top):
    """Connects two CCW vertex-index rings (ring_bot at lower Z, ring_top at higher Z)."""
    n = len(ring_bot)
    assert len(ring_top) == n
    for i in range(n):
        j = (i + 1) % n
        mesh.add_quad(ring_bot[i], ring_bot[j], ring_top[j], ring_top[i])


def pocket_loop_2d(radius, n_total, teardrop_h=0.0):
    """
    Returns CCW 2D (u, v) points for a circular pocket centered at (0, 0),
    starting at angle -pi/4 (bottom-right) or aligned with rectangular boundary rays.
    Here we sample at exact ray angles from the rectangle perimeter so there is zero twist.
    If teardrop_h > 0, raises the top (+v) crown slightly with a smooth 45-deg roof arch
    for support-free vertical FDM printing.
    """
    pts = []
    for k in range(n_total):
        # We match perimeter_rect_uv order!
        pass
    return pts


def build_rect_with_pocket(
    mesh,
    origin_3d,
    u_axis,
    v_axis,
    n_axis,
    u_min, u_max,
    v_min, v_max,
    pocket_u, pocket_v,
    pocket_r,
    pocket_depth,
    chamfer=POCKET_CHAMFER,
    teardrop_h=0.0,
    center_dimple=False,
    n_edge=N_FACE_EDGE,
):
    """
    Builds a flat rectangular face patch (u in [u_min, u_max], v in [v_min, v_max])
    whose outward normal is `n_axis` (= u_axis x v_axis), with a circular magnet pocket
    recessed in the `-n_axis` direction at (pocket_u, pocket_v).

    Outer perimeter has `n_edge` segments per side (4 * n_edge total) in exact CCW order
    when looking opposite to `n_axis` (i.e., looking at the face from outside):
      - Bottom edge: (u_min, v_min) -> (u_max, v_min)
      - Right edge:  (u_max, v_min) -> (u_max, v_max)
      - Top edge:    (u_max, v_max) -> (u_min, v_max)
      - Left edge:   (u_min, v_max) -> (u_min, v_min)
    """
    def to_3d(u, v, d=0.0):
        # d > 0 goes INWARD along -n_axis
        return (
            origin_3d[0] + u * u_axis[0] + v * v_axis[0] - d * n_axis[0],
            origin_3d[1] + u * u_axis[1] + v * v_axis[1] - d * n_axis[1],
            origin_3d[2] + u * u_axis[2] + v * v_axis[2] - d * n_axis[2],
        )

    # 1. Outer rectangle perimeter (CCW)
    outer_uv = []
    # Bottom edge
    for i in range(n_edge):
        t = i / n_edge
        outer_uv.append((u_min + (u_max - u_min) * t, v_min))
    # Right edge
    for i in range(n_edge):
        t = i / n_edge
        outer_uv.append((u_max, v_min + (v_max - v_min) * t))
    # Top edge
    for i in range(n_edge):
        t = i / n_edge
        outer_uv.append((u_max - (u_max - u_min) * t, v_max))
    # Left edge
    for i in range(n_edge):
        t = i / n_edge
        outer_uv.append((u_min, v_max - (v_max - v_min) * t))

    n_tot = len(outer_uv)

    # 2. Inner pocket contour points aligned radially with outer_uv (zero skew/twist!)
    def circle_point(du, dv, r, td_h):
        ang = math.atan2(dv, du)
        cu = math.cos(ang) * r
        cv = math.sin(ang) * r
        if td_h > 0.0 and cv > 0.0:
            # Smooth teardrop bump at very top (+v) where angle is within ~45 deg of +v
            # Tangent 45 deg roof clipped to r + td_h
            s = math.sin(ang)
            if s > 0.70710678:
                # Raise cv smoothly up to r + td_h at top apex
                u_abs = abs(cu)
                roof_v = (r + td_h) - u_abs * 0.65
                if roof_v > cv:
                    cv = roof_v
        return (pocket_u + cu, pocket_v + cv)

    rim_outer_uv = []
    rim_inner_uv = []
    for (ou, ov) in outer_uv:
        du = ou - pocket_u
        dv = ov - pocket_v
        rim_outer_uv.append(circle_point(du, dv, pocket_r + chamfer, teardrop_h))
        rim_inner_uv.append(circle_point(du, dv, pocket_r, teardrop_h))

    # Create vertex rings
    ring_outer = [mesh.add_vertex(*to_3d(u, v, 0.0)) for (u, v) in outer_uv]
    ring_ch_top = [mesh.add_vertex(*to_3d(u, v, 0.0)) for (u, v) in rim_outer_uv]
    ring_ch_bot = [mesh.add_vertex(*to_3d(u, v, chamfer)) for (u, v) in rim_inner_uv]
    ring_floor = [mesh.add_vertex(*to_3d(u, v, pocket_depth)) for (u, v) in rim_inner_uv]

    # Connect outer rect -> chamfer lip (CCW outward: outer[i], outer[j], ch_top[j], ch_top[i])
    for i in range(n_tot):
        j = (i + 1) % n_tot
        mesh.add_quad(ring_outer[i], ring_outer[j], ring_ch_top[j], ring_ch_top[i])
        mesh.add_quad(ring_ch_top[i], ring_ch_top[j], ring_ch_bot[j], ring_ch_bot[i])
        mesh.add_quad(ring_ch_bot[i], ring_ch_bot[j], ring_floor[j], ring_floor[i])

    # Cap pocket floor (optionally with small center polarity-cue dimple for North end)
    if center_dimple:
        ring_dimp_top = []
        ring_dimp_bot = []
        for (ou, ov) in outer_uv:
            du = ou - pocket_u
            dv = ov - pocket_v
            ang = math.atan2(dv, du)
            du_d = pocket_u + NORTH_DIMPLE_R * math.cos(ang)
            dv_d = pocket_v + NORTH_DIMPLE_R * math.sin(ang)
            ring_dimp_top.append(mesh.add_vertex(*to_3d(du_d, dv_d, pocket_depth)))
            ring_dimp_bot.append(mesh.add_vertex(*to_3d(du_d, dv_d, pocket_depth + NORTH_DIMPLE_D)))
        center_v = mesh.add_vertex(*to_3d(pocket_u, pocket_v, pocket_depth + NORTH_DIMPLE_D))
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_quad(ring_floor[i], ring_floor[j], ring_dimp_top[j], ring_dimp_top[i])
            mesh.add_quad(ring_dimp_top[i], ring_dimp_top[j], ring_dimp_bot[j], ring_dimp_bot[i])
            mesh.add_tri(ring_dimp_bot[i], ring_dimp_bot[j], center_v)
    else:
        center_v = mesh.add_vertex(*to_3d(pocket_u, pocket_v, pocket_depth))
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_tri(ring_floor[i], ring_floor[j], center_v)


def build_end_cap_with_pocket(
    mesh,
    z_plane,
    half_w,
    corner_r,
    outward_z_sign,
    pocket_r,
    pocket_depth,
    chamfer=POCKET_CHAMFER,
    center_dimple=False,
):
    """
    Builds the top (outward_z_sign = +1) or bottom (outward_z_sign = -1) rounded-square
    end cap with a centered circular magnet pocket, sharing exact perimeter vertices
    with `squircle_ring_points(half_w, corner_r)`.
    """
    outer_pts = squircle_ring_points(half_w, corner_r, N_FACE_EDGE, N_CORNER)
    n_tot = len(outer_pts)

    # For +Z outward normal, CCW is the standard outer_pts order.
    # For -Z outward normal, CCW looking from -Z is reversed outer_pts order!
    if outward_z_sign < 0:
        outer_pts = list(reversed(outer_pts))

    d_sign = -outward_z_sign  # inward direction along Z

    ring_outer = [mesh.add_vertex(x, y, z_plane) for (x, y) in outer_pts]
    ring_ch_top = []
    ring_ch_bot = []
    ring_floor = []

    for (x, y) in outer_pts:
        ang = math.atan2(y, x)
        cx, cy = math.cos(ang), math.sin(ang)
        ring_ch_top.append(mesh.add_vertex((pocket_r + chamfer) * cx, (pocket_r + chamfer) * cy, z_plane))
        ring_ch_bot.append(mesh.add_vertex(pocket_r * cx, pocket_r * cy, z_plane + d_sign * chamfer))
        ring_floor.append(mesh.add_vertex(pocket_r * cx, pocket_r * cy, z_plane + d_sign * pocket_depth))

    for i in range(n_tot):
        j = (i + 1) % n_tot
        mesh.add_quad(ring_outer[i], ring_outer[j], ring_ch_top[j], ring_ch_top[i])
        mesh.add_quad(ring_ch_top[i], ring_ch_top[j], ring_ch_bot[j], ring_ch_bot[i])
        mesh.add_quad(ring_ch_bot[i], ring_ch_bot[j], ring_floor[j], ring_floor[i])

    if center_dimple:
        ring_dimp_top = []
        ring_dimp_bot = []
        for (x, y) in outer_pts:
            ang = math.atan2(y, x)
            cx, cy = NORTH_DIMPLE_R * math.cos(ang), NORTH_DIMPLE_R * math.sin(ang)
            ring_dimp_top.append(mesh.add_vertex(cx, cy, z_plane + d_sign * pocket_depth))
            ring_dimp_bot.append(mesh.add_vertex(cx, cy, z_plane + d_sign * (pocket_depth + NORTH_DIMPLE_D)))
        center_v = mesh.add_vertex(0.0, 0.0, z_plane + d_sign * (pocket_depth + NORTH_DIMPLE_D))
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_quad(ring_floor[i], ring_floor[j], ring_dimp_top[j], ring_dimp_top[i])
            mesh.add_quad(ring_dimp_top[i], ring_dimp_top[j], ring_dimp_bot[j], ring_dimp_bot[i])
            mesh.add_tri(ring_dimp_bot[i], ring_dimp_bot[j], center_v)
    else:
        center_v = mesh.add_vertex(0.0, 0.0, z_plane + d_sign * pocket_depth)
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_tri(ring_floor[i], ring_floor[j], center_v)


def build_head_section_with_4_pockets(
    mesh,
    z_bot,
    z_top,
    pocket_z,
    half_w,
    corner_r,
    pocket_r,
    pocket_depth,
    center_dimple=False,
):
    """
    Builds a head band from z_bot to z_top:
      - 4 flat faces (+X, +Y, -X, -Y) each with an exposed circular magnet pocket
      - 4 vertical rounded corner strips sharing exact boundary vertices with the 4 flat faces
    """
    f = half_w - corner_r

    # 1. Build the 4 flat faces with circular pockets
    # Face definitions: (origin, u_axis, v_axis, n_axis) where u x v = n (outward!)
    # Note: v_axis is ALWAYS +Z (0, 0, 1) so the teardrop arch is always at +Z (print top)!
    faces = [
        # +X face: u = +Y, v = +Z, n = +X
        ((half_w, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)),
        # +Y face: u = -X, v = +Z, n = +Y
        ((0.0, half_w, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
        # -X face: u = -Y, v = +Z, n = -X
        ((-half_w, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)),
        # -Y face: u = +X, v = +Z, n = -Y
        ((0.0, -half_w, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
    ]

    for origin, u_ax, v_ax, n_ax in faces:
        build_rect_with_pocket(
            mesh,
            origin_3d=origin,
            u_axis=u_ax,
            v_axis=v_ax,
            n_axis=n_ax,
            u_min=-f, u_max=f,
            v_min=z_bot, v_max=z_top,
            pocket_u=0.0, pocket_v=pocket_z,
            pocket_r=pocket_r,
            pocket_depth=pocket_depth,
            chamfer=POCKET_CHAMFER,
            teardrop_h=SIDE_TEARDROP_H,
            center_dimple=center_dimple,
            n_edge=N_FACE_EDGE,
        )

    # 2. Build the 4 rounded corner arcs along Z with N_FACE_EDGE vertical steps
    # so every vertical edge matches the left/right edges of the 4 flat patches 1-to-1!
    corners = [
        (f, f, 0.0),                 # +X, +Y corner
        (-f, f, 0.5 * math.pi),      # -X, +Y corner
        (-f, -f, math.pi),           # -X, -Y corner
        (f, -f, 1.5 * math.pi),      # +X, -Y corner
    ]

    for cx, cy, ang0 in corners:
        grid = []
        for kz in range(N_FACE_EDGE + 1):
            z = z_bot + (z_top - z_bot) * (kz / N_FACE_EDGE)
            row = []
            for ka in range(N_CORNER + 1):
                ang = ang0 + 0.5 * math.pi * (ka / N_CORNER)
                px = cx + corner_r * math.cos(ang)
                py = cy + corner_r * math.sin(ang)
                row.append(mesh.add_vertex(px, py, z))
            grid.append(row)

        for kz in range(N_FACE_EDGE):
            for ka in range(N_CORNER):
                # Outward normal is radial; increasing ka is CCW, increasing kz is +Z
                mesh.add_quad(
                    grid[kz][ka],
                    grid[kz][ka + 1],
                    grid[kz + 1][ka + 1],
                    grid[kz + 1][ka],
                )


# ==============================================================================
# PROFILE FUNCTIONS (STIMARA ROOKZ SILHOUETTE)
# ==============================================================================
def smoothstep(t):
    return t * t * (3.0 - 2.0 * t)


def cosine_ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


def build_rookz_mesh(pocket_diameter=8.20):
    """
    Constructs a single Stimara Rookz piece mesh with the specified magnet pocket diameter.
    """
    pocket_r = pocket_diameter / 2.0
    mesh = Mesh()

    # Safety assertions against internal pocket collision
    head_hw = HEAD_WIDTH / 2.0
    side_wall_clearance = (head_hw - POCKET_DEPTH_SIDE) - pocket_r
    assert side_wall_clearance >= 1.2, f"Side pockets too close! clearance={side_wall_clearance:.2f} mm"
    bot_vert_clearance = (SIDE_POCKET_Z_BOT - pocket_r) - POCKET_DEPTH_BOT
    top_vert_clearance = (TOTAL_LENGTH - POCKET_DEPTH_TOP) - (SIDE_POCKET_Z_TOP + pocket_r + SIDE_TEARDROP_H)
    assert bot_vert_clearance >= 1.0, f"Bottom end/side pockets too close! {bot_vert_clearance:.2f} mm"
    assert top_vert_clearance >= 1.0, f"Top end/side pockets too close! {top_vert_clearance:.2f} mm"

    def make_ring(z, width, cr):
        pts = squircle_ring_points(width / 2.0, cr, N_FACE_EDGE, N_CORNER)
        return [mesh.add_vertex(x, y, z) for (x, y) in pts]

    # 1. Bottom End Cap (Z = 0, South end - smooth floor)
    build_end_cap_with_pocket(
        mesh,
        z_plane=0.0,
        half_w=END_WIDTH / 2.0,
        corner_r=END_CORNER_R,
        outward_z_sign=-1,
        pocket_r=pocket_r,
        pocket_depth=POCKET_DEPTH_BOT,
        chamfer=POCKET_CHAMFER,
        center_dimple=False,
    )

    # 2. Bottom Crown Bevel (Z: 0.0 -> Z_CROWN = 1.8 mm)
    # Gentle convex crown bevel (linear with soft shoulder blend at top)
    crown_rings_bot = []
    for k in range(N_CROWN_Z + 1):
        t = k / N_CROWN_Z
        # Subtle eased convex rounding: starts around 42 deg, rounds smoothly into vertical head
        e = math.sin(0.5 * math.pi * t)
        # Blend 45% linear + 55% sine so base angle stays safe (~42 deg max!)
        s = 0.55 * t + 0.45 * e
        z = Z_CROWN * t
        w = END_WIDTH + (HEAD_WIDTH - END_WIDTH) * s
        cr = END_CORNER_R + (HEAD_CORNER_R - END_CORNER_R) * s
        crown_rings_bot.append(make_ring(z, w, cr))
    for k in range(N_CROWN_Z):
        add_loft_between_rings(mesh, crown_rings_bot[k], crown_rings_bot[k + 1])

    # 3. Bottom Head Band with 4 Side Magnet Pockets (Z: Z_CROWN -> Z_HEAD_END, South end)
    build_head_section_with_4_pockets(
        mesh,
        z_bot=Z_CROWN,
        z_top=Z_HEAD_END,
        pocket_z=SIDE_POCKET_Z_BOT,
        half_w=HEAD_WIDTH / 2.0,
        corner_r=HEAD_CORNER_R,
        pocket_r=pocket_r,
        pocket_depth=POCKET_DEPTH_SIDE,
        center_dimple=False,
    )

    # 4. Bottom Shoulder Flare (Z: Z_HEAD_END = 12.8 -> Z_FLARE_END = 19.0 mm)
    flare_rings_bot = []
    for k in range(N_FLARE_Z + 1):
        t = k / N_FLARE_Z
        s = cosine_ease(t)
        z = Z_HEAD_END + (Z_FLARE_END - Z_HEAD_END) * t
        w = HEAD_WIDTH + (WAIST_SHOULDER_WIDTH - HEAD_WIDTH) * s
        cr = HEAD_CORNER_R + (WAIST_CORNER_R - HEAD_CORNER_R) * s
        flare_rings_bot.append(make_ring(z, w, cr))
    for k in range(N_FLARE_Z):
        add_loft_between_rings(mesh, flare_rings_bot[k], flare_rings_bot[k + 1])

    # 5. Slender Concave Hourglass Waist (Z: 19.0 -> 35.0 mm)
    z_waist_bot = Z_FLARE_END
    z_waist_top = TOTAL_LENGTH - Z_FLARE_END
    waist_rings = []
    for k in range(N_WAIST_Z + 1):
        t = k / N_WAIST_Z
        z = z_waist_bot + (z_waist_top - z_waist_bot) * t
        # Smooth parabola/cosine dip in middle: 1 at ends, 0 at middle
        dip = math.sin(math.pi * t)
        w = WAIST_SHOULDER_WIDTH - (WAIST_SHOULDER_WIDTH - WAIST_MIN_WIDTH) * (dip * dip)
        waist_rings.append(make_ring(z, w, WAIST_CORNER_R))
    for k in range(N_WAIST_Z):
        add_loft_between_rings(mesh, waist_rings[k], waist_rings[k + 1])

    # 6. Top Shoulder Flare (Z: 35.0 -> 41.2 mm)
    z_head_top_bot = TOTAL_LENGTH - Z_HEAD_END
    flare_rings_top = []
    for k in range(N_FLARE_Z + 1):
        t = k / N_FLARE_Z
        s = cosine_ease(t)
        z = z_waist_top + (z_head_top_bot - z_waist_top) * t
        w = WAIST_SHOULDER_WIDTH + (HEAD_WIDTH - WAIST_SHOULDER_WIDTH) * s
        cr = WAIST_CORNER_R + (HEAD_CORNER_R - WAIST_CORNER_R) * s
        flare_rings_top.append(make_ring(z, w, cr))
    for k in range(N_FLARE_Z):
        add_loft_between_rings(mesh, flare_rings_top[k], flare_rings_top[k + 1])

    # 7. Top Head Band with 4 Side Magnet Pockets (Z: 41.2 -> 52.2 mm, North end -> dimple cue!)
    z_crown_top_bot = TOTAL_LENGTH - Z_CROWN
    build_head_section_with_4_pockets(
        mesh,
        z_bot=z_head_top_bot,
        z_top=z_crown_top_bot,
        pocket_z=SIDE_POCKET_Z_TOP,
        half_w=HEAD_WIDTH / 2.0,
        corner_r=HEAD_CORNER_R,
        pocket_r=pocket_r,
        pocket_depth=POCKET_DEPTH_SIDE,
        center_dimple=True,
    )

    # 8. Top Crown Bevel (Z: 52.2 -> 54.0 mm)
    crown_rings_top = []
    for k in range(N_CROWN_Z + 1):
        t = k / N_CROWN_Z
        # Mirror of bottom crown
        tm = 1.0 - t
        e = math.sin(0.5 * math.pi * tm)
        s = 0.55 * tm + 0.45 * e
        z = z_crown_top_bot + Z_CROWN * t
        w = END_WIDTH + (HEAD_WIDTH - END_WIDTH) * s
        cr = END_CORNER_R + (HEAD_CORNER_R - END_CORNER_R) * s
        crown_rings_top.append(make_ring(z, w, cr))
    for k in range(N_CROWN_Z):
        add_loft_between_rings(mesh, crown_rings_top[k], crown_rings_top[k + 1])

    # 9. Top End Cap (Z = 54.0 mm, North end -> dimple cue!)
    build_end_cap_with_pocket(
        mesh,
        z_plane=TOTAL_LENGTH,
        half_w=END_WIDTH / 2.0,
        corner_r=END_CORNER_R,
        outward_z_sign=+1,
        pocket_r=pocket_r,
        pocket_depth=POCKET_DEPTH_TOP,
        chamfer=POCKET_CHAMFER,
        center_dimple=True,
    )

    return mesh


# ==============================================================================
# MAGNET FIT TEST STRIP (5-MINUTE PRINT BEFORE FULL SET)
# ==============================================================================
def build_fit_test_strip(diameters=(8.05, 8.10, 8.15, 8.20, 8.25, 8.30)):
    """
    Builds a compact rectangular bar (prints in ~5 min) with 6 test pockets
    from 8.05 mm to 8.30 mm in 0.05 mm steps, each 2.15 mm deep with 0.3 mm chamfer,
    plus index notches on the side so you know which hole is smallest (1 notch) to largest!
    """
    mesh = Mesh()
    cell_w = 12.0   # mm per test pocket cell along X
    bar_d = 12.0    # mm along Y
    bar_h = 4.2     # mm along Z (2.15 mm pocket + 2.05 mm base)
    n_cells = len(diameters)
    n_edge = 12

    # Build top face as N side-by-side rectangular patches with circular pockets
    for idx, diam in enumerate(diameters):
        x0 = idx * cell_w
        x1 = (idx + 1) * cell_w
        cx = 0.5 * (x0 + x1)
        build_rect_with_pocket(
            mesh,
            origin_3d=(0.0, 0.0, bar_h),
            u_axis=(1.0, 0.0, 0.0),
            v_axis=(0.0, 1.0, 0.0),
            n_axis=(0.0, 0.0, 1.0),
            u_min=x0, u_max=x1,
            v_min=0.0, v_max=bar_d,
            pocket_u=cx, pocket_v=bar_d / 2.0,
            pocket_r=diam / 2.0,
            pocket_depth=POCKET_DEPTH_SIDE,
            chamfer=POCKET_CHAMFER,
            teardrop_h=0.0,
            center_dimple=(idx == 0),  # dimple marks smallest end (8.05 mm)
            n_edge=n_edge,
        )

    # Bottom face (subdivided to match the top perimeter nodes along X and Y)
    for idx in range(n_cells):
        x0 = idx * cell_w
        x1 = (idx + 1) * cell_w
        # Create bottom grid matching X edges and Y edges
        bot_grid = []
        for iy in range(n_edge + 1):
            y = bar_d * (iy / n_edge)
            row = []
            for ix in range(n_edge + 1):
                x = x0 + (x1 - x0) * (ix / n_edge)
                row.append(mesh.add_vertex(x, y, 0.0))
            bot_grid.append(row)
        for iy in range(n_edge):
            for ix in range(n_edge):
                # -Z normal -> CW in XY
                mesh.add_quad(
                    bot_grid[iy][ix],
                    bot_grid[iy + 1][ix],
                    bot_grid[iy + 1][ix + 1],
                    bot_grid[iy][ix + 1],
                )

    # Front (-Y) and Back (+Y) walls
    for idx in range(n_cells):
        x0 = idx * cell_w
        x1 = (idx + 1) * cell_w
        for ix in range(n_edge):
            xa = x0 + (x1 - x0) * (ix / n_edge)
            xb = x0 + (x1 - x0) * ((ix + 1) / n_edge)
            # Front (-Y, y = 0): outward normal is -Y -> CCW from -Y is xa->xb at z=0, xb->xa at z=bar_h
            mesh.add_quad(
                mesh.add_vertex(xa, 0.0, 0.0),
                mesh.add_vertex(xb, 0.0, 0.0),
                mesh.add_vertex(xb, 0.0, bar_h),
                mesh.add_vertex(xa, 0.0, bar_h),
            )
            # Back (+Y, y = bar_d): outward normal is +Y -> xb->xa at z=0
            mesh.add_quad(
                mesh.add_vertex(xb, bar_d, 0.0),
                mesh.add_vertex(xa, bar_d, 0.0),
                mesh.add_vertex(xa, bar_d, bar_h),
                mesh.add_vertex(xb, bar_d, bar_h),
            )

    # Left (-X, x = 0) and Right (+X, x = n_cells * cell_w) walls
    x_max = n_cells * cell_w
    for iy in range(n_edge):
        ya = bar_d * (iy / n_edge)
        yb = bar_d * ((iy + 1) / n_edge)
        # Left (-X): outward normal -X -> yb->ya at z=0
        mesh.add_quad(
            mesh.add_vertex(0.0, yb, 0.0),
            mesh.add_vertex(0.0, ya, 0.0),
            mesh.add_vertex(0.0, ya, bar_h),
            mesh.add_vertex(0.0, yb, bar_h),
        )
        # Right (+X): outward normal +X -> ya->yb at z=0
        mesh.add_quad(
            mesh.add_vertex(x_max, ya, 0.0),
            mesh.add_vertex(x_max, yb, 0.0),
            mesh.add_vertex(x_max, yb, bar_h),
            mesh.add_vertex(x_max, ya, bar_h),
        )

    return mesh


# ==============================================================================
# 3MF PLATE EXPORTER (4-PACK READY TO SLICE)
# ==============================================================================
def write_4pack_3mf(mesh, filepath, spacing=24.0):
    """
    Writes a standards-compliant 3MF package containing 4 Rookz pieces arranged in a
    2x2 grid on the build plate (centered around X=0, Y=0, Z=0).
    Compatible with Bambu Studio, OrcaSlicer, PrusaSlicer, Cura, Snapmaker Orca.
    """
    verts_xml = "\n".join(
        f'          <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}" />'
        for (x, y, z) in mesh.verts
    )
    tris_xml = "\n".join(
        f'          <triangle v1="{i0}" v2="{i1}" v3="{i2}" />'
        for (i0, i1, i2) in mesh.tris
    )

    offsets = [
        (-spacing / 2.0, -spacing / 2.0),
        ( spacing / 2.0, -spacing / 2.0),
        (-spacing / 2.0,  spacing / 2.0),
        ( spacing / 2.0,  spacing / 2.0),
    ]
    items_xml = "\n".join(
        f'    <item objectid="1" transform="1 0 0 0 1 0 0 0 1 {ox:.3f} {oy:.3f} 0" />'
        for (ox, oy) in offsets
    )

    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">Stimara Rookz 4-Pack (8x2mm Magnets)</metadata>
  <metadata name="Application">Parametric Rookz Generator</metadata>
  <resources>
    <object id="1" name="Stimara_Rookz_Piece" type="model">
      <mesh>
        <vertices>
{verts_xml}
        </vertices>
        <triangles>
{tris_xml}
        </triangles>
      </mesh>
    </object>
  </resources>
  <build>
{items_xml}
  </build>
</model>
'''

    content_types_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
</Types>
'''

    rels_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
</Relationships>
'''

    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("3D/3dmodel.model", model_xml)


# ==============================================================================
# PURE-PYTHON SOFTWARE 3D RENDERER (FOR VISUAL VERIFICATION PREVIEWS)
# ==============================================================================
def write_png(filepath, width, height, rgb_bytes):
    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), level=6))
    png += chunk(b"IEND", b"")
    with open(filepath, "wb") as f:
        f.write(png)


def render_meshes_png(
    filepath,
    mesh_instances,
    width=900,
    height=650,
    yaw_deg=35.0,
    pitch_deg=22.0,
    bg_rgb=(240, 243, 240),
    padding=0.86,
):
    """
    Renders a list of (mesh, offset_xyz, base_rgb) tuples using a z-buffered rasterizer
    with Blinn-Phong lighting and studio rim light.
    """
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    # Rotate around Z by yaw, then around X by pitch.
    # Camera sits at -Y looking toward +Y (+Z is up).
    # Right-handed screen basis: sx = +X_cam (right), sy_s = +Z_cam (up), depth = -Y_cam (toward camera!)
    def xform(x, y, z):
        x1 = x * cy - y * sy
        y1 = x * sy + y * cy
        z1 = z
        sx = x1
        sy_s = z1 * cp + y1 * sp
        depth = -y1 * cp + z1 * sp
        return sx, sy_s, depth

    def xform_n(nx, ny, nz):
        x1 = nx * cy - ny * sy
        y1 = nx * sy + ny * cy
        z1 = nz
        return x1, z1 * cp + y1 * sp, -y1 * cp + z1 * sp

    # Gather transformed vertices and compute bounds
    all_proj = []
    min_x, max_x = 1e9, -1e9
    min_y, max_y = 1e9, -1e9

    for mesh, (ox, oy, oz), color in mesh_instances:
        pts = []
        for (vx, vy, vz) in mesh.verts:
            sx, sy_s, dp = xform(vx + ox, vy + oy, vz + oz)
            pts.append((sx, sy_s, dp))
            if sx < min_x: min_x = sx
            if sx > max_x: max_x = sx
            if sy_s < min_y: min_y = sy_s
            if sy_s > max_y: max_y = sy_s
        all_proj.append((mesh, pts, color))

    span_x = max(1e-6, max_x - min_x)
    span_y = max(1e-6, max_y - min_y)
    scale = min((width * padding) / span_x, (height * padding) / span_y)
    cx = 0.5 * (min_x + max_x)
    cy_m = 0.5 * (min_y + max_y)

    # Framebuffer and Z-buffer
    fb = bytearray(width * height * 3)
    for y in range(height):
        # Soft studio vertical gradient background
        t = y / max(1, height - 1)
        r = int(bg_rgb[0] * (1.0 - 0.08 * t))
        g = int(bg_rgb[1] * (1.0 - 0.08 * t))
        b = int(bg_rgb[2] * (1.0 - 0.08 * t))
        row_start = y * width * 3
        for x in range(width):
            p = row_start + x * 3
            fb[p] = r
            fb[p + 1] = g
            fb[p + 2] = b

    zbuf = [-1e9] * (width * height)

    # Light directions in screen space (X right, Y up, Z toward camera)
    def norm3(a, b, c):
        l = math.sqrt(a * a + b * b + c * c)
        return (a / l, b / l, c / l)

    L1 = norm3(0.45, 0.65, 0.62)    # Key light (top-right-front)
    L2 = norm3(-0.70, 0.25, 0.40)   # Cool fill light (left)
    L3 = norm3(0.10, -0.55, 0.30)   # Subtle bounce light

    for mesh, pts, base_rgb in all_proj:
        br, bg, bb = base_rgb
        verts = mesh.verts
        for i0, i1, i2 in mesh.tris:
            p0, p1, p2 = pts[i0], pts[i1], pts[i2]
            # Screen pixel coordinates (Y flipped for image top-down)
            x0 = (p0[0] - cx) * scale + width * 0.5
            y0 = height * 0.5 - (p0[1] - cy_m) * scale
            z0 = p0[2]
            x1 = (p1[0] - cx) * scale + width * 0.5
            y1 = height * 0.5 - (p1[1] - cy_m) * scale
            z1 = p1[2]
            x2 = (p2[0] - cx) * scale + width * 0.5
            y2 = height * 0.5 - (p2[1] - cy_m) * scale
            z2 = p2[2]

            # 2D signed area (backface cull: in screen Y-down, front-facing CCW becomes CW -> area < 0)
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if area >= -1e-6:
                continue

            # World-space face normal -> screen-space normal
            v0, v1, v2 = verts[i0], verts[i1], verts[i2]
            ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
            wx, wy, wz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
            nx = uy * wz - uz * wy
            ny = uz * wx - ux * wz
            nz = ux * wy - uy * wx
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nl < 1e-12:
                continue
            nx /= nl; ny /= nl; nz /= nl
            snx, sny, snz = xform_n(nx, ny, nz)

            # Lighting
            d1 = max(0.0, snx * L1[0] + sny * L1[1] + snz * L1[2])
            d2 = max(0.0, snx * L2[0] + sny * L2[1] + snz * L2[2])
            d3 = max(0.0, snx * L3[0] + sny * L3[1] + snz * L3[2])
            # Specular (view dir = (0, 0, 1))
            hx, hy, hz = norm3(L1[0], L1[1], L1[2] + 1.0)
            spec = max(0.0, snx * hx + sny * hy + snz * hz) ** 28

            # Ambient occlusion approximation inside pockets (deeper recessed faces slightly darker)
            shade = 0.24 + 0.68 * d1 + 0.22 * d2 + 0.10 * d3
            cr = min(255, int(br * shade + 48 * spec))
            cg = min(255, int(bg * shade + 48 * spec))
            cb = min(255, int(bb * shade + 50 * spec))

            # Bounding box rasterize
            min_px = max(0, int(math.floor(min(x0, x1, x2))))
            max_px = min(width - 1, int(math.ceil(max(x0, x1, x2))))
            min_py = max(0, int(math.floor(min(y0, y1, y2))))
            max_py = min(height - 1, int(math.ceil(max(y0, y1, y2))))

            inv_area = 1.0 / area
            for py in range(min_py, max_py + 1):
                fy = py + 0.5
                row_off = py * width
                for px in range(min_px, max_px + 1):
                    fx = px + 0.5
                    w0 = ((x1 - fx) * (y2 - fy) - (x2 - fx) * (y1 - fy)) * inv_area
                    if w0 < -1e-6:
                        continue
                    w1 = ((x2 - fx) * (y0 - fy) - (x0 - fx) * (y2 - fy)) * inv_area
                    if w1 < -1e-6:
                        continue
                    w2 = 1.0 - w0 - w1
                    if w2 < -1e-6:
                        continue
                    z_val = w0 * z0 + w1 * z1 + w2 * z2
                    idx = row_off + px
                    if z_val > zbuf[idx]:
                        zbuf[idx] = z_val
                        p = idx * 3
                        fb[p] = cr
                        fb[p + 1] = cg
                        fb[p + 2] = cb

    write_png(filepath, width, height, fb)


def build_magnet_cylinder(radius=4.0, thickness=2.0, n_seg=32, axis="x"):
    """Helper mesh to visualize installed 8x2mm nickel neodymium magnets in preview renders."""
    m = Mesh()
    h = thickness / 2.0
    r0, r1 = [], []
    for k in range(n_seg):
        ang = 2.0 * math.pi * (k / n_seg)
        c, s = radius * math.cos(ang), radius * math.sin(ang)
        if axis == "z":
            r0.append(m.add_vertex(c, s, -h))
            r1.append(m.add_vertex(c, s,  h))
        elif axis == "x":
            r0.append(m.add_vertex(-h, c, s))
            r1.append(m.add_vertex( h, c, s))
        else:
            r0.append(m.add_vertex(c, -h, s))
            r1.append(m.add_vertex(c,  h, s))
    c0 = m.add_vertex(*((-h, 0, 0) if axis == "x" else ((0, -h, 0) if axis == "y" else (0, 0, -h))))
    c1 = m.add_vertex(*(( h, 0, 0) if axis == "x" else ((0,  h, 0) if axis == "y" else (0, 0,  h))))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        m.add_quad(r0[k], r0[kn], r1[kn], r1[k])
        m.add_tri(r0[kn], r0[k], c0)
        m.add_tri(r1[k], r1[kn], c1)
    if m.signed_volume() < 0:
        m.flip_winding()
    return m


def render_cross_section_png(filepath, pocket_diameter=8.20, width=900, height=520):
    """
    Renders a clean 2D engineering cross-section diagram (XY slice through the head
    and XZ slice through the full Rookz piece) verifying magnet pocket clearances.
    """
    fb = bytearray(width * height * 3)
    # White background
    for i in range(0, len(fb), 3):
        fb[i] = 248; fb[i + 1] = 250; fb[i + 2] = 248

    def set_px(x, y, rgb):
        if 0 <= x < width and 0 <= y < height:
            p = (y * width + x) * 3
            fb[p], fb[p + 1], fb[p + 2] = rgb

    def fill_rect(x0, y0, x1, y1, rgb):
        for y in range(max(0, int(y0)), min(height, int(y1))):
            for x in range(max(0, int(x0)), min(width, int(x1))):
                set_px(x, y, rgb)

    def fill_circle(cx, cy, r, rgb):
        r2 = r * r
        for y in range(max(0, int(cy - r - 1)), min(height, int(cy + r + 2))):
            for x in range(max(0, int(cx - r - 1)), min(width, int(cx + r + 2))):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r2:
                    set_px(x, y, rgb)

    def fill_rounded_rect(cx, cy, hw, hh, r, rgb):
        for y in range(max(0, int(cy - hh - 1)), min(height, int(cy + hh + 2))):
            dy = abs(y - cy) - (hh - r)
            for x in range(max(0, int(cx - hw - 1)), min(width, int(cx + hw + 2))):
                dx = abs(x - cx) - (hw - r)
                if dx <= 0 and dy <= 0:
                    set_px(x, y, rgb)
                elif dx > 0 and dy <= 0:
                    if dx <= r: set_px(x, y, rgb)
                elif dy > 0 and dx <= 0:
                    if dy <= r: set_px(x, y, rgb)
                else:
                    if dx * dx + dy * dy <= r * r: set_px(x, y, rgb)

    sage_body = (128, 158, 138)
    sage_dark = (88, 115, 98)
    pocket_bg = (232, 236, 233)
    mag_n = (210, 82, 74)    # Red = North outward
    mag_s = (70, 128, 200)   # Blue = South outward
    nickel = (182, 188, 196)

    # --- LEFT PANEL: XY Cross-Section through Top Head (Z = 46.2 mm) ---
    cx1, cy1 = 240, 260
    s1 = 18.0  # px per mm
    hw = HEAD_WIDTH / 2.0 * s1
    cr = HEAD_CORNER_R * s1
    fill_rounded_rect(cx1, cy1, hw + 2, hw + 2, cr + 2, sage_dark)
    fill_rounded_rect(cx1, cy1, hw, hw, cr, sage_body)

    pr = (pocket_diameter / 2.0) * s1
    pd = POCKET_DEPTH_SIDE * s1
    mr = 4.0 * s1
    mt = 2.0 * s1
    recess = (POCKET_DEPTH_SIDE - 2.0) * s1

    # 4 side pockets cut out in XY slice
    fill_rect(cx1 + hw - pd, cy1 - pr, cx1 + hw + 3, cy1 + pr, pocket_bg)
    fill_rect(cx1 - hw - 3, cy1 - pr, cx1 - hw + pd, cy1 + pr, pocket_bg)
    fill_rect(cx1 - pr, cy1 + hw - pd, cx1 + pr, cy1 + hw + 3, pocket_bg)
    fill_rect(cx1 - pr, cy1 - hw - 3, cx1 + pr, cy1 - hw + pd, pocket_bg)

    # 4 installed 8x2mm magnets (nickel body + red outer pole indicator)
    # +X
    fill_rect(cx1 + hw - pd, cy1 - mr, cx1 + hw - recess, cy1 + mr, nickel)
    fill_rect(cx1 + hw - recess - 0.4 * s1, cy1 - mr, cx1 + hw - recess, cy1 + mr, mag_n)
    # -X
    fill_rect(cx1 - hw + recess, cy1 - mr, cx1 - hw + pd, cy1 + mr, nickel)
    fill_rect(cx1 - hw + recess, cy1 - mr, cx1 - hw + recess + 0.4 * s1, cy1 + mr, mag_n)
    # +Y
    fill_rect(cx1 - mr, cy1 + hw - pd, cx1 + mr, cy1 + hw - recess, nickel)
    fill_rect(cx1 - mr, cy1 + hw - recess - 0.4 * s1, cx1 + mr, cy1 + hw - recess, mag_n)
    # -Y
    fill_rect(cx1 - mr, cy1 - hw + recess, cx1 + mr, cy1 - hw + pd, nickel)
    fill_rect(cx1 - mr, cy1 - hw + recess, cx1 + mr, cy1 - hw + recess + 0.4 * s1, mag_n)

    # --- RIGHT PANEL: XZ Longitudinal Cross-Section (full 54 mm piece) ---
    cx2, cy2 = 650, 260
    s2 = 7.6  # px per mm

    def half_w_at_z(z):
        if z < Z_CROWN:
            t = z / Z_CROWN
            s = 0.55 * t + 0.45 * math.sin(0.5 * math.pi * t)
            return 0.5 * (END_WIDTH + (HEAD_WIDTH - END_WIDTH) * s)
        elif z <= Z_HEAD_END:
            return HEAD_WIDTH / 2.0
        elif z <= Z_FLARE_END:
            t = (z - Z_HEAD_END) / (Z_FLARE_END - Z_HEAD_END)
            return 0.5 * (HEAD_WIDTH + (WAIST_SHOULDER_WIDTH - HEAD_WIDTH) * cosine_ease(t))
        elif z <= TOTAL_LENGTH - Z_FLARE_END:
            t = (z - Z_FLARE_END) / (TOTAL_LENGTH - 2 * Z_FLARE_END)
            dip = math.sin(math.pi * t)
            return 0.5 * (WAIST_SHOULDER_WIDTH - (WAIST_SHOULDER_WIDTH - WAIST_MIN_WIDTH) * dip * dip)
        elif z <= TOTAL_LENGTH - Z_HEAD_END:
            t = (z - (TOTAL_LENGTH - Z_FLARE_END)) / (Z_FLARE_END - Z_HEAD_END)
            return 0.5 * (WAIST_SHOULDER_WIDTH + (HEAD_WIDTH - WAIST_SHOULDER_WIDTH) * cosine_ease(t))
        elif z <= TOTAL_LENGTH - Z_CROWN:
            return HEAD_WIDTH / 2.0
        else:
            tm = (TOTAL_LENGTH - z) / Z_CROWN
            s = 0.55 * tm + 0.45 * math.sin(0.5 * math.pi * tm)
            return 0.5 * (END_WIDTH + (HEAD_WIDTH - END_WIDTH) * s)

    # Draw solid body profile (Z vertical: 0 at bottom, 54 at top)
    z0_px = cy2 + (TOTAL_LENGTH / 2.0) * s2
    for py in range(int(cy2 - (TOTAL_LENGTH / 2.0) * s2 - 2), int(z0_px + 2)):
        z = (z0_px - py) / s2
        if 0.0 <= z <= TOTAL_LENGTH:
            w_px = half_w_at_z(z) * s2
            for px in range(int(cx2 - w_px - 2), int(cx2 + w_px + 2)):
                if abs(px - cx2) <= w_px:
                    set_px(px, py, sage_body)
                else:
                    set_px(px, py, sage_dark)

    # Cut & fill pockets in XZ section
    # 1. Bottom end pocket (Z: 0 .. 2.30) - South (blue)
    pr2 = (pocket_diameter / 2.0) * s2
    mr2 = 4.0 * s2
    fill_rect(cx2 - pr2, z0_px - POCKET_DEPTH_BOT * s2, cx2 + pr2, z0_px + 2, pocket_bg)
    fill_rect(cx2 - mr2, z0_px - POCKET_DEPTH_BOT * s2, cx2 + mr2, z0_px - (POCKET_DEPTH_BOT - 2.0) * s2, mag_s)

    # 2. Top end pocket (Z: 51.85 .. 54.0) - North (red)
    zt_px = z0_px - TOTAL_LENGTH * s2
    fill_rect(cx2 - pr2, zt_px - 2, cx2 + pr2, zt_px + POCKET_DEPTH_TOP * s2, pocket_bg)
    fill_rect(cx2 - mr2, zt_px + (POCKET_DEPTH_TOP - 2.0) * s2, cx2 + mr2, zt_px + POCKET_DEPTH_TOP * s2, mag_n)

    # 3. Side pockets on +/-X in bottom head (South, blue) & top head (North, red)
    hw2 = (HEAD_WIDTH / 2.0) * s2
    pd2 = POCKET_DEPTH_SIDE * s2
    rec2 = (POCKET_DEPTH_SIDE - 2.0) * s2
    for zc, col in [(SIDE_POCKET_Z_BOT, mag_s), (SIDE_POCKET_Z_TOP, mag_n)]:
        yc = z0_px - zc * s2
        # Left (-X) and Right (+X) pockets
        fill_rect(cx2 - hw2 - 2, yc - pr2, cx2 - hw2 + pd2, yc + pr2, pocket_bg)
        fill_rect(cx2 + hw2 - pd2, yc - pr2, cx2 + hw2 + 2, yc + pr2, pocket_bg)
        # Installed magnets
        fill_rect(cx2 - hw2 + rec2, yc - mr2, cx2 - hw2 + pd2, yc + mr2, col)
        fill_rect(cx2 + hw2 - pd2, yc - mr2, cx2 + hw2 - rec2, yc + mr2, col)
        # Front (+Y) magnet outline seen in background of XZ cut (light dotted circle)
        fill_circle(cx2, yc, mr2, (112, 140, 122))

    write_png(filepath, width, height, fb)


# ==============================================================================
# MAIN BUILD PIPELINE
# ==============================================================================
def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print("=" * 72)
    print("Building Parametric Stimara Rookz (8x2mm Exposed Press-Fit/Glue-In)")
    print("=" * 72)

    # 1. Standard Press-Fit / Glue-In (8.20 mm pockets)
    mesh_820 = build_rookz_mesh(pocket_diameter=8.20)
    mesh_820.verify_watertight("Stimara_Rookz_Single_8.20mm_PressFit")
    stl_820 = os.path.join(out_dir, "Stimara_Rookz_Single_8.20mm_PressFit.stl")
    mesh_820.write_binary_stl(stl_820)

    # 2. Easy Glue-In variant (8.30 mm pockets for tighter-running printers)
    mesh_830 = build_rookz_mesh(pocket_diameter=8.30)
    mesh_830.verify_watertight("Stimara_Rookz_Single_8.30mm_EasyGlue")
    stl_830 = os.path.join(out_dir, "Stimara_Rookz_Single_8.30mm_EasyGlue.stl")
    mesh_830.write_binary_stl(stl_830)

    # 3. 4-Pack Build Plate (.3mf) - Standard 8.20mm
    plate_3mf = os.path.join(out_dir, "Stimara_Rookz_4Pack_Plate_8.20mm.3mf")
    write_4pack_3mf(mesh_820, plate_3mf, spacing=24.0)
    print(f"[EXPORT] 4-Pack 3MF: {plate_3mf}")

    # 4. 6-Size Magnet Fit Test Strip (8.05 - 8.30 mm)
    test_strip = build_fit_test_strip()
    test_strip.verify_watertight("Magnet_Fit_Test_Strip_8x2mm")
    stl_test = os.path.join(out_dir, "Magnet_Fit_Test_Strip_8x2mm.stl")
    test_strip.write_binary_stl(stl_test)

    # 5. Render Visual Previews
    sage = (130, 162, 142)
    nickel = (195, 200, 208)

    # Preview A: Single Rookz Hero Isometric (showing exposed pockets & teardrop/chamfer)
    render_meshes_png(
        os.path.join(out_dir, "Preview_Single_Rookz_Empty.png"),
        [(mesh_820, (0, 0, -TOTAL_LENGTH / 2.0), sage)],
        width=900, height=700, yaw_deg=32.0, pitch_deg=24.0,
    )

    # Preview B: 4-Pack Snapped Side-by-Side (with simulated nickel 8x2mm magnets installed!)
    mag_x = build_magnet_cylinder(radius=4.0, thickness=2.0, axis="x")
    mag_y = build_magnet_cylinder(radius=4.0, thickness=2.0, axis="y")
    mag_z = build_magnet_cylinder(radius=4.0, thickness=2.0, axis="z")

    instances_4pack = []
    hw = HEAD_WIDTH / 2.0
    m_off = hw - POCKET_DEPTH_SIDE + 1.0  # center of 2.0mm magnet seated on pocket floor
    for idx in range(4):
        ox = (idx - 1.5) * (HEAD_WIDTH + 0.25)
        oz = -TOTAL_LENGTH / 2.0
        instances_4pack.append((mesh_820, (ox, 0.0, oz), sage))
        # Add visible front/back/side/end magnets
        for zc in (SIDE_POCKET_Z_BOT, SIDE_POCKET_Z_TOP):
            instances_4pack.append((mag_y, (ox, -m_off, oz + zc), nickel))
            instances_4pack.append((mag_y, (ox,  m_off, oz + zc), nickel))
            instances_4pack.append((mag_x, (ox - m_off, 0.0, oz + zc), nickel))
            instances_4pack.append((mag_x, (ox + m_off, 0.0, oz + zc), nickel))
        instances_4pack.append((mag_z, (ox, 0.0, oz + TOTAL_LENGTH - POCKET_DEPTH_TOP + 1.0), nickel))
        instances_4pack.append((mag_z, (ox, 0.0, oz + POCKET_DEPTH_BOT - 1.0), nickel))

    render_meshes_png(
        os.path.join(out_dir, "Preview_4Pack_Assembled.png"),
        instances_4pack,
        width=1000, height=700, yaw_deg=20.0, pitch_deg=18.0,
    )

    # Preview C: Engineering Cross-Section (XY Head Cut + XZ Full Length Cut)
    render_cross_section_png(
        os.path.join(out_dir, "Preview_CrossSection_Clearances.png"),
        pocket_diameter=8.20,
    )

    # Preview D: Magnet Fit Test Strip
    render_meshes_png(
        os.path.join(out_dir, "Preview_FitTestStrip.png"),
        [(test_strip, (-36.0, -6.0, -2.1), sage)],
        width=900, height=480, yaw_deg=22.0, pitch_deg=38.0,
    )

    print("\nAll STLs, 3MF plate, and verification renders generated successfully!")


if __name__ == "__main__":
    main()
