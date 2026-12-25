"""
Parametric 3D-Printable Simple Gift Box / Case for 8x Stimara Rookz v2
======================================================================
Clean, minimalist two-piece slip-fit gift box (Base + Lid) sized specifically
for EIGHT Stimara Rookz v2 pieces (44.0 x 11.2 x 11.2 mm each) arranged as two
neat 4-pack bays separated by a low center divider.

Design highlights:
  - Zero supports, zero hardware (no extra magnets or hinges needed)
  - Smooth tapered friction-fit lip (0.34 mm lead-in -> 0.18 mm snug seat)
  - Sleek flush outer profile (103.0 x 53.8 x 15.8 mm closed) with subtle
    chamfered shadow seam between base and lid
  - Top 1.4 mm of each Rookz piece peeks above the open tray rim for effortless lifting

Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict

# ==============================================================================
# PARAMETRIC DIMENSIONS (Tuned for 8x Stimara Rookz v2: 44.0 x 11.2 x 11.2 mm)
# ==============================================================================
# Rookz v2 reference
ROOKZ_LEN = 44.0
ROOKZ_W = 11.2

# Interior two-bay layout (4 pieces side-by-side per bay)
BAY_W_X = 46.0              # 4 x 11.2 = 44.8 mm -> +1.2 mm total X clearance per bay
BAY_D_Y = 45.2              # 44.0 mm length -> +1.2 mm total Y clearance
DIVIDER_W = 2.4             # crisp low center divider separating the two 4-packs
INNER_W_X = 2.0 * BAY_W_X + DIVIDER_W   # 94.4 mm
INNER_D_Y = BAY_D_Y                      # 45.2 mm
INNER_CORNER_R = 1.6        # mm (clears Rookz 2.4 mm head corner radius comfortably)

# Wall thicknesses & tapered slip-fit clearances
LIP_WALL = 1.80             # mm (4 perimeters, rigid telescoping lip)
FIT_CLEARANCE_BOT = 0.18    # mm per side at bottom of lip (snug velvet finish)
FIT_CLEARANCE_TOP = 0.34    # mm per side at top of lip (effortless lead-in)
OUTER_W_X = 103.0           # mm (exact flush exterior for both Base and Lid)
OUTER_D_Y = 53.8            # mm
OUTER_CORNER_R = 5.5        # mm (modern rounded gift-box corners)

# Lip base outer dimensions (before taper)
LIP_OUT_X = INNER_W_X + 2.0 * LIP_WALL   # 98.0 mm
LIP_OUT_Y = INNER_D_Y + 2.0 * LIP_WALL   # 48.8 mm
LIP_CORNER_R = INNER_CORNER_R + LIP_WALL # 3.4 mm

# Lid inner cavity dimensions (constant straight bore mating with tapered lip)
LID_IN_X = LIP_OUT_X + 2.0 * FIT_CLEARANCE_BOT       # 98.36 mm
LID_IN_Y = LIP_OUT_Y + 2.0 * FIT_CLEARANCE_BOT       # 49.16 mm
LID_IN_R = LIP_CORNER_R + FIT_CLEARANCE_BOT          # 3.58 mm

# Vertical Z heights
FLOOR_THICK = 2.0           # mm base floor
ROOF_THICK = 2.0            # mm lid roof
OUTER_CHAMFER = 0.8         # mm crisp 45-deg bevel on top & bottom exterior edges
SEAM_CHAMFER = 0.35         # mm subtle V-groove shadow reveal where lid meets base
BASE_OUTER_H = 6.8          # mm lower exterior height of base (split line Z = 6.8)
DIVIDER_TOP_Z = 8.6         # mm top of center divider (6.6 mm above floor)
LIP_TOP_Z = 11.8            # mm top of base telescoping lip (5.0 mm engagement; Rookz top = 13.2)
LID_TOTAL_H = 9.0           # mm lid height (7.0 mm interior skirt + 2.0 mm roof -> closed H = 15.8 mm)
# Closed interior clearance = 15.8 - 2.0 - 2.0 = 11.8 mm (Rookz = 11.2 mm -> +0.60 mm headspace!)

# Mesh discretization
N_CORNER = 10               # segments per rounded corner arc
N_SIDE_Y = 12               # segments along +/-X straight walls (Y direction)
N_BAY_X = 12                # segments along each bay's X straight edge
N_DIV_X = 2                 # segments across the 2.4 mm divider width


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
        return {"verts": V, "faces": F, "edges": E, "euler": euler, "volume_mm3": vol}

    def write_binary_stl(self, filepath):
        verts = self.verts
        with open(filepath, "wb") as f:
            header = b"Stimara Rookz v2 8-Pack Gift Box STL - Watertight Manifold"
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
                    nx /= nlen; ny /= nlen; nz /= nlen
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
# STRUCTURED ROUNDED-RECTANGLE CONTOUR (MATCHING DIVIDER X POSITIONS!)
# ==============================================================================
def rounded_rect_pts_split(w_x, d_y, r, div_half_x=DIVIDER_W / 2.0):
    """
    Returns ordered CCW 2D (x, y) points around a rounded rectangle centered at (0, 0),
    with explicit exact vertices at x = +div_half_x and x = -div_half_x on the +Y and -Y
    straight edges so the center divider attaches with 100% 1-to-1 shared vertices!

    Segment layout (total N = 2*N_SIDE_Y + 4*N_CORNER + 4*N_BAY_X + 2*N_DIV_X):
      0) +X edge:  y from -(hy-r) -> +(hy-r)       [N_SIDE_Y]
      1) +X/+Y corner: 0 -> pi/2                   [N_CORNER]
      2) +Y right: x from +(hx-r) -> +div_half_x   [N_BAY_X]
      3) +Y div:   x from +div_half_x -> -div_half_x [N_DIV_X]
      4) +Y left:  x from -div_half_x -> -(hx-r)   [N_BAY_X]
      5) -X/+Y corner: pi/2 -> pi                  [N_CORNER]
      6) -X edge:  y from +(hy-r) -> -(hy-r)       [N_SIDE_Y]
      7) -X/-Y corner: pi -> 3*pi/2                [N_CORNER]
      8) -Y left:  x from -(hx-r) -> -div_half_x   [N_BAY_X]
      9) -Y div:   x from -div_half_x -> +div_half_x [N_DIV_X]
     10) -Y right: x from +div_half_x -> +(hx-r)   [N_BAY_X]
     11) +X/-Y corner: 3*pi/2 -> 2*pi              [N_CORNER]
    """
    hx = w_x / 2.0
    hy = d_y / 2.0
    fx = hx - r
    fy = hy - r
    assert fx > div_half_x + 0.1 and fy > 0.1

    pts = []
    # 0: +X edge
    for i in range(N_SIDE_Y):
        t = i / N_SIDE_Y
        pts.append((hx, -fy + 2.0 * fy * t))
    # 1: +X/+Y corner
    for i in range(N_CORNER):
        ang = 0.5 * math.pi * (i / N_CORNER)
        pts.append((fx + r * math.cos(ang), fy + r * math.sin(ang)))
    # 2: +Y right bay
    for i in range(N_BAY_X):
        t = i / N_BAY_X
        pts.append((fx + (div_half_x - fx) * t, hy))
    # 3: +Y divider span
    for i in range(N_DIV_X):
        t = i / N_DIV_X
        pts.append((div_half_x - 2.0 * div_half_x * t, hy))
    # 4: +Y left bay
    for i in range(N_BAY_X):
        t = i / N_BAY_X
        pts.append((-div_half_x + (-fx - (-div_half_x)) * t, hy))
    # 5: -X/+Y corner
    for i in range(N_CORNER):
        ang = 0.5 * math.pi + 0.5 * math.pi * (i / N_CORNER)
        pts.append((-fx + r * math.cos(ang), fy + r * math.sin(ang)))
    # 6: -X edge
    for i in range(N_SIDE_Y):
        t = i / N_SIDE_Y
        pts.append((-hx, fy - 2.0 * fy * t))
    # 7: -X/-Y corner
    for i in range(N_CORNER):
        ang = math.pi + 0.5 * math.pi * (i / N_CORNER)
        pts.append((-fx + r * math.cos(ang), -fy + r * math.sin(ang)))
    # 8: -Y left bay
    for i in range(N_BAY_X):
        t = i / N_BAY_X
        pts.append((-fx + (-div_half_x - (-fx)) * t, -hy))
    # 9: -Y divider span
    for i in range(N_DIV_X):
        t = i / N_DIV_X
        pts.append((-div_half_x + 2.0 * div_half_x * t, -hy))
    # 10: -Y right bay
    for i in range(N_BAY_X):
        t = i / N_BAY_X
        pts.append((div_half_x + (fx - div_half_x) * t, -hy))
    # 11: +X/-Y corner
    for i in range(N_CORNER):
        ang = 1.5 * math.pi + 0.5 * math.pi * (i / N_CORNER)
        pts.append((fx + r * math.cos(ang), -fy + r * math.sin(ang)))

    return pts


def loft_ring_pair(mesh, ring_a, ring_b, flip=False):
    """Connects two rings of equal length. Default assumes ring_a->ring_b is outward CCW."""
    n = len(ring_a)
    assert len(ring_b) == n
    for i in range(n):
        j = (i + 1) % n
        if not flip:
            mesh.add_quad(ring_a[i], ring_a[j], ring_b[j], ring_b[i])
        else:
            mesh.add_quad(ring_a[i], ring_b[i], ring_b[j], ring_a[j])


def cap_planar_convex_loop(mesh, ring_verts, cx, cy, z, outward_up=True):
    """Caps a convex/star-shaped CCW loop on plane z using a center fan."""
    center = mesh.add_vertex(cx, cy, z)
    n = len(ring_verts)
    for i in range(n):
        j = (i + 1) % n
        if outward_up:
            mesh.add_tri(ring_verts[i], ring_verts[j], center)
        else:
            mesh.add_tri(ring_verts[j], ring_verts[i], center)


# ==============================================================================
# BUILD GIFT BOX BASE (2 BAYS + LOW CENTER DIVIDER + TAPERED SLIP-FIT LIP)
# ==============================================================================
def build_giftbox_base():
    mesh = Mesh()
    dh = DIVIDER_W / 2.0
    hy_in = INNER_D_Y / 2.0

    # Taper amount on top of lip
    taper_delta = FIT_CLEARANCE_TOP - FIT_CLEARANCE_BOT  # 0.16 mm per side
    lip_top_x = LIP_OUT_X - 2.0 * taper_delta
    lip_top_y = LIP_OUT_Y - 2.0 * taper_delta
    lip_top_r = max(1.0, LIP_CORNER_R - taper_delta)
    lip_chamf = 0.30

    # Outer shell profile rings from Z = 0 up to lip top, then across lip rim into inner wall at DIVIDER_TOP_Z
    # Each entry: (w_x, d_y, r, z)
    outer_profile = [
        # Bottom outer chamfer (45 deg)
        (OUTER_W_X - 2 * OUTER_CHAMFER, OUTER_D_Y - 2 * OUTER_CHAMFER, OUTER_CORNER_R - OUTER_CHAMFER, 0.0),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, OUTER_CHAMFER),
        # Main vertical outer wall up to seam bevel
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, BASE_OUTER_H - SEAM_CHAMFER),
        # Crisp shadow-reveal chamfer at split seam
        (OUTER_W_X - 2 * SEAM_CHAMFER, OUTER_D_Y - 2 * SEAM_CHAMFER, OUTER_CORNER_R - SEAM_CHAMFER, BASE_OUTER_H),
        # Horizontal step inward to base of telescoping lip
        (LIP_OUT_X, LIP_OUT_Y, LIP_CORNER_R, BASE_OUTER_H),
        # Tapered telescoping lip rising to top chamfer
        (lip_top_x, lip_top_y, lip_top_r, LIP_TOP_Z - lip_chamf),
        # Top lead-in chamfer on outer edge of lip
        (lip_top_x - 2 * lip_chamf, lip_top_y - 2 * lip_chamf, lip_top_r - lip_chamf, LIP_TOP_Z),
        # Inner edge of top lip rim
        (INNER_W_X + 2 * 0.25, INNER_D_Y + 2 * 0.25, INNER_CORNER_R + 0.25, LIP_TOP_Z),
        # Tiny inner chamfer entering tray cavity
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, LIP_TOP_Z - 0.25),
        # Inner cavity wall down to divider top Z
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, DIVIDER_TOP_Z),
    ]

    rings = []
    for (wx, dy, r, z) in outer_profile:
        pts = rounded_rect_pts_split(wx, dy, r, div_half_x=dh)
        rings.append([mesh.add_vertex(x, y, z) for (x, y) in pts])

    # Cap bottom face (Z = 0, outward normal -Z)
    cap_planar_convex_loop(mesh, rings[0], 0.0, 0.0, 0.0, outward_up=False)

    # Loft entire exterior + lip + upper inner cavity wall down to Z = DIVIDER_TOP_Z
    for k in range(len(rings) - 1):
        loft_ring_pair(mesh, rings[k], rings[k + 1], flip=False)

    # Now split the inner ring at Z = DIVIDER_TOP_Z into:
    #   1) Center Divider Top Cap (Z = DIVIDER_TOP_Z, x in [-dh, +dh], y in [-hy_in, +hy_in])
    #   2) Right Bay (x >= +dh) dropping from DIVIDER_TOP_Z down to FLOOR_THICK
    #   3) Left Bay  (x <= -dh) dropping from DIVIDER_TOP_Z down to FLOOR_THICK
    inner_pts = rounded_rect_pts_split(INNER_W_X, INNER_D_Y, INNER_CORNER_R, div_half_x=dh)
    inner_top_ring = rings[-1]

    # Exact index offsets in `rounded_rect_pts_split`:
    idx_pY_div_start = N_SIDE_Y + N_CORNER + N_BAY_X                  # (+dh, +hy_in)
    idx_pY_div_end   = idx_pY_div_start + N_DIV_X                     # (-dh, +hy_in)
    idx_mY_div_start = idx_pY_div_end + N_BAY_X + N_CORNER + N_SIDE_Y + N_CORNER + N_BAY_X  # (-dh, -hy_in)
    idx_mY_div_end   = idx_mY_div_start + N_DIV_X                     # (+dh, -hy_in)

    # Sanity check exact coordinates of split vertices
    assert abs(inner_pts[idx_pY_div_start][0] - dh) < 1e-6 and abs(inner_pts[idx_pY_div_start][1] - hy_in) < 1e-6
    assert abs(inner_pts[idx_pY_div_end][0] + dh) < 1e-6 and abs(inner_pts[idx_pY_div_end][1] - hy_in) < 1e-6
    assert abs(inner_pts[idx_mY_div_start][0] + dh) < 1e-6 and abs(inner_pts[idx_mY_div_start][1] + hy_in) < 1e-6
    assert abs(inner_pts[idx_mY_div_end][0] - dh) < 1e-6 and abs(inner_pts[idx_mY_div_end][1] + hy_in) < 1e-6

    # Build divider top surface grid (N_DIV_X across X, N_SIDE_Y along Y) so divider side edges
    # share exact vertices along Y for both bays!
    div_top_grid = []
    for iy in range(N_SIDE_Y + 1):
        y = -hy_in + 2.0 * hy_in * (iy / N_SIDE_Y)
        row = []
        for ix in range(N_DIV_X + 1):
            x = -dh + 2.0 * dh * (ix / N_DIV_X)
            row.append(mesh.add_vertex(x, y, DIVIDER_TOP_Z))
        div_top_grid.append(row)

    # Add top face quads of divider (outward normal +Z -> CCW in XY)
    for iy in range(N_SIDE_Y):
        for ix in range(N_DIV_X):
            mesh.add_quad(
                div_top_grid[iy][ix],
                div_top_grid[iy][ix + 1],
                div_top_grid[iy + 1][ix + 1],
                div_top_grid[iy + 1][ix],
            )

    # Build Right Bay CCW 2D contour (x >= +dh):
    #   From idx_mY_div_end (+dh, -hy_in) -> around +X side -> idx_pY_div_start (+dh, +hy_in)
    #   -> down divider right face (x = +dh, y from +hy_in -> -hy_in)
    right_outer_idx = list(range(idx_mY_div_end, len(inner_pts))) + list(range(0, idx_pY_div_start))
    right_bay_xy = [inner_pts[i] for i in right_outer_idx]
    for iy in range(N_SIDE_Y, 0, -1):
        y = -hy_in + 2.0 * hy_in * (iy / N_SIDE_Y)
        right_bay_xy.append((dh, y))

    right_top = [mesh.add_vertex(x, y, DIVIDER_TOP_Z) for (x, y) in right_bay_xy]
    right_bot = [mesh.add_vertex(x, y, FLOOR_THICK) for (x, y) in right_bay_xy]
    # Note: going downward inside a cavity, outward normal points INWARD toward bay center!
    # For a CCW loop in XY, `loft_ring_pair(top, bot, flip=False)` points INWARD!
    loft_ring_pair(mesh, right_top, right_bot, flip=False)
    cap_planar_convex_loop(mesh, right_bot, 0.5 * (dh + INNER_W_X / 2.0), 0.0, FLOOR_THICK, outward_up=True)

    # Build Left Bay CCW 2D contour (x <= -dh):
    #   From idx_pY_div_end (-dh, +hy_in) -> around -X side -> idx_mY_div_start (-dh, -hy_in)
    #   -> up divider left face (x = -dh, y from -hy_in -> +hy_in)
    left_outer_idx = list(range(idx_pY_div_end, idx_mY_div_start))
    left_bay_xy = [inner_pts[i] for i in left_outer_idx]
    for iy in range(0, N_SIDE_Y):
        y = -hy_in + 2.0 * hy_in * (iy / N_SIDE_Y)
        left_bay_xy.append((-dh, y))

    left_top = [mesh.add_vertex(x, y, DIVIDER_TOP_Z) for (x, y) in left_bay_xy]
    left_bot = [mesh.add_vertex(x, y, FLOOR_THICK) for (x, y) in left_bay_xy]
    loft_ring_pair(mesh, left_top, left_bot, flip=False)
    cap_planar_convex_loop(mesh, left_bot, -0.5 * (dh + INNER_W_X / 2.0), 0.0, FLOOR_THICK, outward_up=True)

    return mesh


# ==============================================================================
# BUILD GIFT BOX LID (PRINTED UPSIDE-DOWN ON Z = 0 FOR FLAWLESS TOP FINISH)
# ==============================================================================
def build_giftbox_lid():
    mesh = Mesh()
    dh = DIVIDER_W / 2.0
    in_lead_chamf = 0.45  # smooth lead-in bevel at inside mouth of lid

    # Lid is modeled in print orientation: outer roof at Z = 0, open mouth at Z = LID_TOTAL_H
    lid_profile = [
        # Outer top chamfer (sits on build plate at Z = 0)
        (OUTER_W_X - 2 * OUTER_CHAMFER, OUTER_D_Y - 2 * OUTER_CHAMFER, OUTER_CORNER_R - OUTER_CHAMFER, 0.0),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, OUTER_CHAMFER),
        # Straight exterior skirt up to seam bevel
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, LID_TOTAL_H - SEAM_CHAMFER),
        # Matching shadow-reveal bevel at mating rim
        (OUTER_W_X - 2 * SEAM_CHAMFER, OUTER_D_Y - 2 * SEAM_CHAMFER, OUTER_CORNER_R - SEAM_CHAMFER, LID_TOTAL_H),
        # Flat mating rim across to inner lead-in bevel
        (LID_IN_X + 2 * in_lead_chamf, LID_IN_Y + 2 * in_lead_chamf, LID_IN_R + in_lead_chamf, LID_TOTAL_H),
        # Inner lead-in chamfer for effortless closure
        (LID_IN_X, LID_IN_Y, LID_IN_R, LID_TOTAL_H - in_lead_chamf),
        # Straight inner skirt down to lid ceiling floor (Z = ROOF_THICK)
        (LID_IN_X, LID_IN_Y, LID_IN_R, ROOF_THICK),
    ]

    rings = []
    for (wx, dy, r, z) in lid_profile:
        pts = rounded_rect_pts_split(wx, dy, r, div_half_x=dh)
        rings.append([mesh.add_vertex(x, y, z) for (x, y) in pts])

    # Cap outer top face (Z = 0, outward normal -Z)
    cap_planar_convex_loop(mesh, rings[0], 0.0, 0.0, 0.0, outward_up=False)

    # Loft outer skirt -> rim -> inner cavity wall
    for k in range(len(rings) - 1):
        loft_ring_pair(mesh, rings[k], rings[k + 1], flip=False)

    # Cap inner lid ceiling (Z = ROOF_THICK, outward normal +Z into cavity)
    cap_planar_convex_loop(mesh, rings[-1], 0.0, 0.0, ROOF_THICK, outward_up=True)

    return mesh


# ==============================================================================
# COMBINED 2-PART 3MF PLATE EXPORTER (BASE + LID SIDE-BY-SIDE)
# ==============================================================================
def write_giftbox_plate_3mf(base_mesh, lid_mesh, filepath):
    def mesh_to_xml(mesh, obj_id, name):
        verts_xml = "\n".join(
            f'          <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}" />'
            for (x, y, z) in mesh.verts
        )
        tris_xml = "\n".join(
            f'          <triangle v1="{i0}" v2="{i1}" v3="{i2}" />'
            for (i0, i1, i2) in mesh.tris
        )
        return f'''    <object id="{obj_id}" name="{name}" type="model">
      <mesh>
        <vertices>
{verts_xml}
        </vertices>
        <triangles>
{tris_xml}
        </triangles>
      </mesh>
    </object>'''

    y_off = OUTER_D_Y / 2.0 + 6.0  # 12 mm gap between Base and Lid on the build plate
    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">Stimara Rookz v2 8-Pack Gift Box (Base + Lid)</metadata>
  <metadata name="Application">Parametric Rookz Gift Box Generator</metadata>
  <resources>
{mesh_to_xml(base_mesh, 1, "GiftBox_Base_8Pack")}
{mesh_to_xml(lid_mesh, 2, "GiftBox_Lid_8Pack")}
  </resources>
  <build>
    <item objectid="1" transform="1 0 0 0 1 0 0 0 1 0 {-y_off:.3f} 0" />
    <item objectid="2" transform="1 0 0 0 1 0 0 0 1 0 {y_off:.3f} 0" />
  </build>
</model>
'''
    content_types_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.microsoft.com/package/2006/content-types">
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
# PURE-PYTHON STUDIO RENDERER & CROSS-SECTION DIAGRAM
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
        raw.append(0)
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), level=6))
    png += chunk(b"IEND", b"")
    with open(filepath, "wb") as f:
        f.write(png)


def transform_mesh_copy(mesh, rot_x_deg=0.0, rot_z_deg=0.0, offset=(0.0, 0.0, 0.0)):
    """Returns a transformed copy of a mesh for assembled preview rendering."""
    rx = math.radians(rot_x_deg)
    rz = math.radians(rot_z_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cz, sz = math.cos(rz), math.sin(rz)
    ox, oy, oz = offset
    out = Mesh(snap_tol=1e-6)
    out.verts = []
    for (x, y, z) in mesh.verts:
        # Rotate around X then Z
        y1 = y * cx - z * sx
        z1 = y * sx + z * cx
        x1 = x
        x2 = x1 * cz - y1 * sz
        y2 = x1 * sz + y1 * cz
        out.verts.append((x2 + ox, y2 + oy, z1 + oz))
    out.tris = list(mesh.tris)
    return out


def render_meshes_png(
    filepath,
    mesh_instances,
    width=1000,
    height=680,
    yaw_deg=28.0,
    pitch_deg=34.0,
    bg_rgb=(242, 244, 243),
    padding=0.86,
):
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    def xform(x, y, z):
        x1 = x * cy - y * sy
        y1 = x * sy + y * cy
        z1 = z
        return x1, z1 * cp + y1 * sp, -y1 * cp + z1 * sp

    def xform_n(nx, ny, nz):
        x1 = nx * cy - ny * sy
        y1 = nx * sy + ny * cy
        z1 = nz
        return x1, z1 * cp + y1 * sp, -y1 * cp + z1 * sp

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

    fb = bytearray(width * height * 3)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(bg_rgb[0] * (1.0 - 0.08 * t))
        g = int(bg_rgb[1] * (1.0 - 0.08 * t))
        b = int(bg_rgb[2] * (1.0 - 0.08 * t))
        row_start = y * width * 3
        for x in range(width):
            p = row_start + x * 3
            fb[p] = r; fb[p + 1] = g; fb[p + 2] = b

    zbuf = [-1e9] * (width * height)

    def norm3(a, b, c):
        l = math.sqrt(a * a + b * b + c * c)
        return (a / l, b / l, c / l)

    L1 = norm3(0.45, 0.65, 0.62)
    L2 = norm3(-0.70, 0.25, 0.40)
    L3 = norm3(0.10, -0.55, 0.30)

    for mesh, pts, base_rgb in all_proj:
        br, bg, bb = base_rgb
        verts = mesh.verts
        for i0, i1, i2 in mesh.tris:
            p0, p1, p2 = pts[i0], pts[i1], pts[i2]
            x0 = (p0[0] - cx) * scale + width * 0.5
            y0 = height * 0.5 - (p0[1] - cy_m) * scale
            z0 = p0[2]
            x1 = (p1[0] - cx) * scale + width * 0.5
            y1 = height * 0.5 - (p1[1] - cy_m) * scale
            z1 = p1[2]
            x2 = (p2[0] - cx) * scale + width * 0.5
            y2 = height * 0.5 - (p2[1] - cy_m) * scale
            z2 = p2[2]

            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if area >= -1e-6:
                continue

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

            d1 = max(0.0, snx * L1[0] + sny * L1[1] + snz * L1[2])
            d2 = max(0.0, snx * L2[0] + sny * L2[1] + snz * L2[2])
            d3 = max(0.0, snx * L3[0] + sny * L3[1] + snz * L3[2])
            hx, hy, hz = norm3(L1[0], L1[1], L1[2] + 1.0)
            spec = max(0.0, snx * hx + sny * hy + snz * hz) ** 26

            shade = 0.24 + 0.68 * d1 + 0.22 * d2 + 0.10 * d3
            cr = min(255, int(br * shade + 46 * spec))
            cg = min(255, int(bg * shade + 46 * spec))
            cb = min(255, int(bb * shade + 48 * spec))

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
                        fb[p] = cr; fb[p + 1] = cg; fb[p + 2] = cb

    write_png(filepath, width, height, fb)


def render_box_cross_section(filepath, width=980, height=400):
    """Renders XZ cross-section through closed gift box holding all 8 Rookz pieces."""
    fb = bytearray(width * height * 3)
    for i in range(0, len(fb), 3):
        fb[i] = 248; fb[i + 1] = 249; fb[i + 2] = 248

    def set_px(x, y, rgb):
        if 0 <= x < width and 0 <= y < height:
            p = (y * width + x) * 3
            fb[p], fb[p + 1], fb[p + 2] = rgb

    def fill_rect(x0, y0, x1, y1, rgb):
        for y in range(max(0, int(y0)), min(height, int(y1))):
            for x in range(max(0, int(x0)), min(width, int(x1))):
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

    s = 8.2  # px per mm
    cx = width * 0.5
    closed_h = BASE_OUTER_H + LID_TOTAL_H  # 15.8 mm
    z0 = height * 0.5 + (closed_h * 0.5) * s

    base_col = (76, 84, 92)      # matte charcoal base
    lid_col = (110, 120, 130)    # lighter slate lid
    bg_cav = (238, 240, 242)
    sage = (128, 162, 142)
    plum = (158, 122, 152)
    mag_col = (188, 194, 202)

    # 1. Closed lid silhouette (Z from BASE_OUTER_H to closed_h)
    fill_rect(cx - (OUTER_W_X / 2.0) * s, z0 - closed_h * s, cx + (OUTER_W_X / 2.0) * s, z0 - BASE_OUTER_H * s, lid_col)
    # Carve lid interior cavity
    fill_rect(cx - (LID_IN_X / 2.0) * s, z0 - (closed_h - ROOF_THICK) * s, cx + (LID_IN_X / 2.0) * s, z0 - BASE_OUTER_H * s + 1, bg_cav)

    # 2. Base lower body (Z from 0 to BASE_OUTER_H)
    fill_rect(cx - (OUTER_W_X / 2.0) * s, z0 - BASE_OUTER_H * s, cx + (OUTER_W_X / 2.0) * s, z0, base_col)
    # Base telescoping lip (Z from BASE_OUTER_H to LIP_TOP_Z)
    fill_rect(cx - (LIP_OUT_X / 2.0) * s, z0 - LIP_TOP_Z * s, cx + (LIP_OUT_X / 2.0) * s, z0 - BASE_OUTER_H * s + 1, base_col)
    # Carve interior two bays (Z from FLOOR_THICK to LIP_TOP_Z)
    dh = DIVIDER_W / 2.0
    in_hx = INNER_W_X / 2.0
    fill_rect(cx - in_hx * s, z0 - LIP_TOP_Z * s - 1, cx - dh * s, z0 - FLOOR_THICK * s, bg_cav)
    fill_rect(cx + dh * s, z0 - LIP_TOP_Z * s - 1, cx + in_hx * s, z0 - FLOOR_THICK * s, bg_cav)
    # Carve above center divider (Z from DIVIDER_TOP_Z to LIP_TOP_Z)
    fill_rect(cx - dh * s - 1, z0 - LIP_TOP_Z * s - 1, cx + dh * s + 1, z0 - DIVIDER_TOP_Z * s, bg_cav)

    # 3. Draw all 8 Rookz v2 heads in XZ section (4 in left bay, 4 in right bay)
    bay_centers = [-(dh + BAY_W_X / 2.0), +(dh + BAY_W_X / 2.0)]
    bay_colors = [sage, plum]
    for b_idx, (bcx, col) in enumerate(zip(bay_centers, bay_colors)):
        for k in range(4):
            rx = bcx + (k - 1.5) * (ROOKZ_W + 0.08)
            rz_mid = FLOOR_THICK + ROOKZ_W / 2.0
            fill_rounded_rect(cx + rx * s, z0 - rz_mid * s, (ROOKZ_W / 2.0) * s, (ROOKZ_W / 2.0) * s, 2.4 * s, col)
            # Magnet core circle inside each Rookz head
            fill_rounded_rect(cx + rx * s, z0 - rz_mid * s, 4.0 * s, 4.0 * s, 4.0 * s, mag_col)

    write_png(filepath, width, height, fb)


# ==============================================================================
# MAIN BUILD PIPELINE
# ==============================================================================
def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print("=" * 72)
    print("Building Simple 8-Pack Stimara Rookz v2 Gift Box (Base + Lid)")
    print("=" * 72)
    print(f"  Closed Outer Size:  {OUTER_W_X:.1f} x {OUTER_D_Y:.1f} x {BASE_OUTER_H + LID_TOTAL_H:.1f} mm")
    print(f"  Each 4-Pack Bay:    {BAY_W_X:.1f} x {BAY_D_Y:.1f} mm (fits 44.8 x 44.0 mm 4-pack)")
    print(f"  Closed Headspace:   {BASE_OUTER_H + LID_TOTAL_H - FLOOR_THICK - ROOF_THICK:.1f} mm (fits 11.2 mm Rookz)")
    print(f"  Slip-Fit Taper:     {FIT_CLEARANCE_TOP:.2f} mm lead-in -> {FIT_CLEARANCE_BOT:.2f} mm snug seat")

    # 1. Build & verify Base
    base_mesh = build_giftbox_base()
    base_mesh.verify_watertight("Rookz_v2_GiftBox_Base_8Pack")
    base_stl = os.path.join(out_dir, "Rookz_v2_GiftBox_Base_8Pack.stl")
    base_mesh.write_binary_stl(base_stl)

    # 2. Build & verify Lid
    lid_mesh = build_giftbox_lid()
    lid_mesh.verify_watertight("Rookz_v2_GiftBox_Lid_8Pack")
    lid_stl = os.path.join(out_dir, "Rookz_v2_GiftBox_Lid_8Pack.stl")
    lid_mesh.write_binary_stl(lid_stl)

    # 3. Export ready-to-slice combined 3MF plate
    plate_3mf = os.path.join(out_dir, "Rookz_v2_GiftBox_8Pack_Plate.3mf")
    write_giftbox_plate_3mf(base_mesh, lid_mesh, plate_3mf)
    print(f"[EXPORT] Combined 3MF Plate: {plate_3mf}")

    # 4. Import Rookz v2 mesh from parent directory to render an authentic filled-box preview!
    import sys
    parent_dir = os.path.dirname(out_dir)
    if parent_dir not in sys.path:
        sys.path.insert(0, parent_dir)
    import generate_rookz_v2 as rv2

    rookz_upright = rv2.build_rookz_v2_mesh(pocket_diameter=8.20)
    # Lay Rookz flat along Y (centered at X=0, Y=0, Z=0 -> height from -5.6 to +5.6)
    rookz_flat = transform_mesh_copy(
        rookz_upright,
        rot_x_deg=90.0,
        offset=(0.0, ROOKZ_LEN / 2.0, 0.0),
    )

    charcoal = (78, 86, 94)
    slate_lid = (94, 102, 112)
    sage = (130, 162, 142)
    plum = (162, 126, 156)

    # Preview A: Open Gift Box filled with 8 Rookz (4 Sage + 4 Plum) + Lid sitting behind it
    open_instances = [(base_mesh, (0.0, -28.0, 0.0), charcoal)]
    # Lid resting open behind the base (flipped right-side up or open beside it)
    lid_upright_open = transform_mesh_copy(lid_mesh, rot_x_deg=0.0, offset=(0.0, 38.0, 0.0))
    open_instances.append((lid_upright_open, (0.0, 0.0, 0.0), slate_lid))

    dh = DIVIDER_W / 2.0
    z_rookz = FLOOR_THICK + ROOKZ_W / 2.0
    for bay_x, col in [(-(dh + BAY_W_X / 2.0), sage), (+(dh + BAY_W_X / 2.0), plum)]:
        for k in range(4):
            rx = bay_x + (k - 1.5) * (ROOKZ_W + 0.08)
            open_instances.append((rookz_flat, (rx, -28.0, z_rookz), col))

    render_meshes_png(
        os.path.join(out_dir, "Preview_GiftBox_Open_8Rookz.png"),
        open_instances,
        width=1050, height=700, yaw_deg=24.0, pitch_deg=38.0,
    )

    # Preview B: Closed Gift Box Hero View
    lid_closed = transform_mesh_copy(lid_mesh, rot_x_deg=180.0, offset=(0.0, 0.0, BASE_OUTER_H + LID_TOTAL_H))
    render_meshes_png(
        os.path.join(out_dir, "Preview_GiftBox_Closed.png"),
        [(base_mesh, (0.0, 0.0, 0.0), charcoal), (lid_closed, (0.0, 0.0, 0.0), slate_lid)],
        width=960, height=620, yaw_deg=30.0, pitch_deg=28.0,
    )

    # Preview C: Engineering XZ Cross-Section
    render_box_cross_section(os.path.join(out_dir, "Preview_GiftBox_CrossSection.png"))

    print("\nAll 8-pack gift box STLs, 3MF plate, and verification renders generated successfully!")


if __name__ == "__main__":
    main()
