"""
2016 Chevy Colorado Front & Rear Emblem — 3D-Printable Photo-Measurement & Curvature Jig Kit
=============================================================================================
Designed for the Snapmaker U1 (270 x 270 mm build plate, 2-color PLA or single-color PLA).

Generates 4 precision metrology tools on ONE single build plate (240 x 190 x 8.0 mm):
  1. Jig_1_Photo_C_Frame (240 x 156 x 3.0 mm)
     - Open-right rigid C-Frame with 112 mm clear vertical opening (accommodates emblems
       up to 300+ mm wide without clipping).
     - 4 outer bullseye fiducial targets at EXACT 220.00 x 142.00 mm corners + 2 midpoint
       check targets at 110.00 mm -> enables sub-0.2 mm perspective dewarping (homography)
       from a single phone photo!
     - Crisp 10 mm / 50 mm raised metric ticks along Top, Bottom, and Left inner rails
       + bold horizontal centerline marker (Y = 78.0 mm).
  2. Jig_2_Curvature_Straightedge_220mm (220 x 20 x 4.8 mm)
     - Rigid straightedge with stiffening spine + 10 mm alternating zebra blocks +
       exact 110.00 mm center marker. Hold across the bowtie face to reveal bow curvature.
  3. Jig_3_Depth_Zebra_Gauge (34 x 42 x 3.0 mm)
     - L-shaped perpendicular depth gauge with 2.0 mm alternating zebra bars (0..36 mm,
       extended bars at 10, 20, 30 mm) + 10.00 x 10.00 mm reference square on the foot.
       Rest flat on the grille/tailgate next to the emblem to measure exact protrusion.
  4. Jig_4_Gap_Step_Wedge_1to8mm (96 x 16 x 8.0 mm)
     - Precision 1, 2, 3, 4, 5, 6, 7, 8 mm stair-step feeler gauge (exact multiples of
       0.20 mm layer height, alternating T1/T2 colors per mm) to slide into the gap
       between the Straightedge and emblem tips for exact circular-arc curvature radius R.

Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict


# ==============================================================================
# 1. WATERTIGHT TRIANGLE MESH ENGINE
# ==============================================================================
class Mesh:
    def __init__(self):
        self.verts = []
        self.tris = []
        self._vmap = {}

    def add_vertex(self, x, y, z):
        key = (round(x, 5), round(y, 5), round(z, 5))
        idx = self._vmap.get(key)
        if idx is None:
            idx = len(self.verts)
            self.verts.append((float(x), float(y), float(z)))
            self._vmap[key] = idx
        return idx

    def add_tri(self, i0, i1, i2):
        if i0 != i1 and i1 != i2 and i2 != i0:
            self.tris.append((i0, i1, i2))

    def add_quad(self, i0, i1, i2, i3):
        self.add_tri(i0, i1, i2)
        self.add_tri(i0, i2, i3)

    def add_box(self, x0, y0, z0, x1, y1, z1):
        """Adds an outward-oriented closed axis-aligned box [x0,x1] x [y0,y1] x [z0,z1]."""
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        v000 = self.add_vertex(x0, y0, z0)
        v100 = self.add_vertex(x1, y0, z0)
        v110 = self.add_vertex(x1, y1, z0)
        v010 = self.add_vertex(x0, y1, z0)
        v001 = self.add_vertex(x0, y0, z1)
        v101 = self.add_vertex(x1, y0, z1)
        v111 = self.add_vertex(x1, y1, z1)
        v011 = self.add_vertex(x0, y1, z1)
        # Bottom (-Z)
        self.add_quad(v000, v010, v110, v100)
        # Top (+Z)
        self.add_quad(v001, v101, v111, v011)
        # Front (-Y)
        self.add_quad(v000, v100, v101, v001)
        # Back (+Y)
        self.add_quad(v010, v011, v111, v110)
        # Left (-X)
        self.add_quad(v000, v001, v011, v010)
        # Right (+X)
        self.add_quad(v100, v110, v111, v101)

    def add_prism_from_rects(self, rects_xy, z0, z1):
        """
        Adds a single watertight manifold prism formed by a union of axis-aligned
        grid-aligned rectangles on a shared 2D cell grid (zero internal coplanar walls!).
        rects_xy: list of (x0, y0, x1, y1).
        """
        xs = sorted({round(v, 5) for r in rects_xy for v in (r[0], r[2])})
        ys = sorted({round(v, 5) for r in rects_xy for v in (r[1], r[3])})
        nx, ny = len(xs) - 1, len(ys) - 1
        filled = [[False] * ny for _ in range(nx)]
        for ix in range(nx):
            mx = 0.5 * (xs[ix] + xs[ix + 1])
            for iy in range(ny):
                my = 0.5 * (ys[iy] + ys[iy + 1])
                for (rx0, ry0, rx1, ry1) in rects_xy:
                    if rx0 <= mx <= rx1 and ry0 <= my <= ry1:
                        filled[ix][iy] = True
                        break

        for ix in range(nx):
            x0, x1 = xs[ix], xs[ix + 1]
            for iy in range(ny):
                if not filled[ix][iy]:
                    continue
                y0, y1 = ys[iy], ys[iy + 1]
                v000 = self.add_vertex(x0, y0, z0)
                v100 = self.add_vertex(x1, y0, z0)
                v110 = self.add_vertex(x1, y1, z0)
                v010 = self.add_vertex(x0, y1, z0)
                v001 = self.add_vertex(x0, y0, z1)
                v101 = self.add_vertex(x1, y0, z1)
                v111 = self.add_vertex(x1, y1, z1)
                v011 = self.add_vertex(x0, y1, z1)
                # Bottom & Top
                self.add_quad(v000, v010, v110, v100)
                self.add_quad(v001, v101, v111, v011)
                # Exposed side walls only
                if ix == 0 or not filled[ix - 1][iy]:
                    self.add_quad(v000, v001, v011, v010)
                if ix == nx - 1 or not filled[ix + 1][iy]:
                    self.add_quad(v100, v110, v111, v101)
                if iy == 0 or not filled[ix][iy - 1]:
                    self.add_quad(v000, v100, v101, v001)
                if iy == ny - 1 or not filled[ix][iy + 1]:
                    self.add_quad(v010, v011, v111, v110)

    def add_voxel_boxes(self, boxes_xyz):
        """
        Boolean-unions a list of axis-aligned boxes (x0,y0,z0,x1,y1,z1) on their exact
        coordinate grid so every multi-level solid is 100% single-shell watertight
        with ZERO internal walls or non-manifold edges.
        """
        xs = sorted({round(v, 5) for b in boxes_xyz for v in (b[0], b[3])})
        ys = sorted({round(v, 5) for b in boxes_xyz for v in (b[1], b[4])})
        zs = sorted({round(v, 5) for b in boxes_xyz for v in (b[2], b[5])})
        nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
        filled = [[[False] * nz for _ in range(ny)] for _ in range(nx)]
        for ix in range(nx):
            mx = 0.5 * (xs[ix] + xs[ix + 1])
            for iy in range(ny):
                my = 0.5 * (ys[iy] + ys[iy + 1])
                for iz in range(nz):
                    mz = 0.5 * (zs[iz] + zs[iz + 1])
                    for (bx0, by0, bz0, bx1, by1, bz1) in boxes_xyz:
                        if bx0 <= mx <= bx1 and by0 <= my <= by1 and bz0 <= mz <= bz1:
                            filled[ix][iy][iz] = True
                            break

        for ix in range(nx):
            x0, x1 = xs[ix], xs[ix + 1]
            for iy in range(ny):
                y0, y1 = ys[iy], ys[iy + 1]
                for iz in range(nz):
                    if not filled[ix][iy][iz]:
                        continue
                    z0, z1 = zs[iz], zs[iz + 1]
                    if iz == 0 or not filled[ix][iy][iz - 1]:
                        self.add_quad(
                            self.add_vertex(x0, y0, z0),
                            self.add_vertex(x0, y1, z0),
                            self.add_vertex(x1, y1, z0),
                            self.add_vertex(x1, y0, z0),
                        )
                    if iz == nz - 1 or not filled[ix][iy][iz + 1]:
                        self.add_quad(
                            self.add_vertex(x0, y0, z1),
                            self.add_vertex(x1, y0, z1),
                            self.add_vertex(x1, y1, z1),
                            self.add_vertex(x0, y1, z1),
                        )
                    if ix == 0 or not filled[ix - 1][iy][iz]:
                        self.add_quad(
                            self.add_vertex(x0, y0, z0),
                            self.add_vertex(x0, y0, z1),
                            self.add_vertex(x0, y1, z1),
                            self.add_vertex(x0, y1, z0),
                        )
                    if ix == nx - 1 or not filled[ix + 1][iy][iz]:
                        self.add_quad(
                            self.add_vertex(x1, y0, z0),
                            self.add_vertex(x1, y1, z0),
                            self.add_vertex(x1, y1, z1),
                            self.add_vertex(x1, y0, z1),
                        )
                    if iy == 0 or not filled[ix][iy - 1][iz]:
                        self.add_quad(
                            self.add_vertex(x0, y0, z0),
                            self.add_vertex(x1, y0, z0),
                            self.add_vertex(x1, y0, z1),
                            self.add_vertex(x0, y0, z1),
                        )
                    if iy == ny - 1 or not filled[ix][iy + 1][iz]:
                        self.add_quad(
                            self.add_vertex(x0, y1, z0),
                            self.add_vertex(x0, y1, z1),
                            self.add_vertex(x1, y1, z1),
                            self.add_vertex(x1, y1, z0),
                        )

    def merge_translated(self, other, dx=0.0, dy=0.0, dz=0.0):
        idx_map = [
            self.add_vertex(vx + dx, vy + dy, vz + dz)
            for (vx, vy, vz) in other.verts
        ]
        for (i0, i1, i2) in other.tris:
            self.add_tri(idx_map[i0], idx_map[i1], idx_map[i2])

    def verify_watertight(self, label):
        edge_counts = defaultdict(int)
        dir_edges = defaultdict(int)
        vol6 = 0.0
        for (i0, i1, i2) in self.tris:
            v0, v1, v2 = self.verts[i0], self.verts[i1], self.verts[i2]
            cx = v1[1] * v2[2] - v1[2] * v2[1]
            cy = v1[2] * v2[0] - v1[0] * v2[2]
            cz = v1[0] * v2[1] - v1[1] * v2[0]
            vol6 += v0[0] * cx + v0[1] * cy + v0[2] * cz
            for a, b in ((i0, i1), (i1, i2), (i2, i0)):
                edge_counts[(min(a, b), max(a, b))] += 1
                dir_edges[(a, b)] += 1
        bad_edges = sum(1 for c in edge_counts.values() if c != 2)
        bad_winding = sum(1 for (a, b), c in dir_edges.items() if c != 1 or dir_edges.get((b, a), 0) != 1)
        vol_cm3 = (vol6 / 6.0) / 1000.0
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        print(
            f"  [OK] {label:36s} | tris={len(self.tris):5d} | "
            f"bbox=({max(xs)-min(xs):.1f} x {max(ys)-min(ys):.1f} x {max(zs)-min(zs):.1f} mm) | "
            f"vol={vol_cm3:6.2f} cm3 | bad_edges={bad_edges}, bad_wind={bad_winding}"
        )
        if bad_edges != 0 or bad_winding != 0 or vol_cm3 <= 0.0:
            raise AssertionError(
                f"Mesh '{label}' failed watertight check! bad_edges={bad_edges}, bad_wind={bad_winding}, vol={vol_cm3}"
            )
        return vol_cm3

    def write_binary_stl(self, filepath):
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        header = b"2016 Colorado Emblem Measurement Kit - Parametric Watertight STL".ljust(80, b" ")
        with open(filepath, "wb") as f:
            f.write(header)
            f.write(struct.pack("<I", len(self.tris)))
            for (i0, i1, i2) in self.tris:
                v0, v1, v2 = self.verts[i0], self.verts[i1], self.verts[i2]
                ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
                wx, wy, wz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
                nx = uy * wz - uz * wy
                ny = uz * wx - ux * wz
                nz = ux * wy - uy * wx
                nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                f.write(struct.pack(
                    "<12fH",
                    nx / nl, ny / nl, nz / nl,
                    v0[0], v0[1], v0[2],
                    v1[0], v1[1], v1[2],
                    v2[0], v2[1], v2[2],
                    0,
                ))


# ==============================================================================
# 2. GEOMETRY HELPERS FOR CALIBRATION MARKINGS
# ==============================================================================
def add_bullseye_target_rects(cx, cy, outer=10.0, wall=2.2, dot=2.2):
    """
    Returns non-overlapping rectangles forming a high-contrast concentric bullseye square:
      - Outer hollow ring: outer x outer mm, thickness = wall
      - Center dot: dot x dot mm
    Ideal for sub-pixel (<0.1 mm) homography corner detection from phone photos.
    """
    ho = outer / 2.0
    hi = ho - wall
    hd = dot / 2.0
    return [
        # Outer ring (4 non-overlapping bars)
        (cx - ho, cy - ho, cx + ho, cy - hi),  # bottom bar
        (cx - ho, cy + hi, cx + ho, cy + ho),  # top bar
        (cx - ho, cy - hi, cx - hi, cy + hi),  # left bar
        (cx + hi, cy - hi, cx + ho, cy + hi),  # right bar
        # Center precision dot
        (cx - hd, cy - hd, cx + hd, cy + hd),
    ]


# ==============================================================================
# 3. PART GENERATORS (Returns (t1_base_mesh, t2_contrast_mesh, combined_single_mesh))
# ==============================================================================
BASE_Z = 2.40      # mm base height for C-Frame, Straightedge scale, Depth Gauge (T1)
MARK_Z = 3.00      # mm top height of raised contrast markings (T2 = 0.60 mm = 3 layers @ 0.2mm)


def build_part1_photo_c_frame():
    """
    Part 1: Open-Right Photogrammetry C-Frame (240.0 x 156.0 x 3.0 mm)
      - Left rail:   X = [0, 20],  Y = [0, 156]
      - Bottom rail: X = [0, 240], Y = [0, 22]
      - Top rail:    X = [0, 240], Y = [134, 156]
      - Clear opening: 220 mm wide (open on right!) x 112.0 mm tall (Y = 22..134, mid Y = 78.0)
      - 6 Bullseye Fiducials:
          Outer 4 corners: (10, 7), (230, 7), (10, 149), (230, 149) -> EXACT 220.00 x 142.00 mm!
          Midpoint checks: (120, 7), (120, 149) -> EXACT 110.00 mm halfway!
      - Metric ruler ticks every 10 mm along Top/Bottom (from X=20 to X=240 = 0..220 mm)
        and Left vertical rail (symmetrically ±50 mm from centerline Y=78.0 mm).
    """
    base_rects = [
        (0.0, 0.0, 20.0, 156.0),     # Left vertical rail
        (0.0, 0.0, 240.0, 22.0),     # Bottom horizontal rail
        (0.0, 134.0, 240.0, 156.0),  # Top horizontal rail
    ]
    t1 = Mesh()
    t1.add_prism_from_rects(base_rects, 0.0, BASE_Z)

    mark_rects = []
    # 6 Precision Bullseye Fiducial Targets
    fiducials = [
        (10.0, 7.0), (120.0, 7.0), (230.0, 7.0),
        (10.0, 149.0), (120.0, 149.0), (230.0, 149.0),
    ]
    for (fx, fy) in fiducials:
        mark_rects.extend(add_bullseye_target_rects(fx, fy, outer=10.0, wall=2.0, dot=2.0))

    # Top & Bottom Horizontal Metric Ticks (x_meas = 0..220 mm -> X = 20..240 mm)
    # Ticks occupy Y=[134..142] on top and Y=[14..22] on bottom (2 mm clear gap from fiducials!)
    for xm in range(0, 221, 10):
        xc = 20.0 + float(xm)
        is_major = (xm % 50 == 0)
        tw = 2.4 if is_major else 1.4
        tl = 8.0 if is_major else 4.8
        x0 = max(20.0, xc - tw / 2.0)
        x1 = min(240.0, xc + tw / 2.0)
        # Bottom inner edge (Y = 22 down)
        mark_rects.append((x0, 22.0 - tl, x1, 22.0))
        # Top inner edge (Y = 134 up)
        mark_rects.append((x0, 134.0, x1, 134.0 + tl))

    # Left Vertical Rail Ticks (centered at Y = 78.0 mm; dy = -50..+50 mm)
    # Ticks extend left from inner edge X = 20.0
    for dy in range(-50, 51, 10):
        yc = 78.0 + float(dy)
        if dy == 0:
            th, tl = 3.0, 14.0      # Bold centerline marker!
        elif abs(dy) == 50:
            th, tl = 2.4, 10.0      # Major ±50 mm ticks
        else:
            th, tl = 1.4, 5.5       # Regular 10 mm ticks
        mark_rects.append((20.0 - tl, yc - th / 2.0, 20.0, yc + th / 2.0))

    t2 = Mesh()
    t2.add_prism_from_rects(mark_rects, BASE_Z, MARK_Z)

    # Combined single-color mesh (unified watertight voxel shell!)
    boxes = [(r[0], r[1], 0.0, r[2], r[3], BASE_Z) for r in base_rects]
    boxes += [(r[0], r[1], BASE_Z, r[2], r[3], MARK_Z) for r in mark_rects]
    single = Mesh()
    single.add_voxel_boxes(boxes)
    return t1, t2, single


def build_part2_curvature_straightedge():
    """
    Part 2: 220 mm Rigid Curvature Straightedge (220.0 x 20.0 x 4.8 mm)
      - Measuring edge along Y = 0.0 (dead flat!)
      - Flat scale shelf: Y = [0, 13], Z = [0, 2.4] (T1) with 0.6 mm T2 zebra blocks
        at Z = [2.4, 3.0] (10 mm alternating blocks symmetric from center X = 110.0!)
      - Rigid stiffening spine: Y = [13, 20], Z = [0, 4.8] (T1) so it will NEVER bow
        when pressed against the emblem face!
    """
    t1_boxes = [
        (0.0, 0.0, 0.0, 220.0, 20.0, BASE_Z),      # Full 2.4 mm flat base
        (0.0, 13.0, BASE_Z, 220.0, 20.0, 4.80),    # Stiffening spine along back
    ]
    t1 = Mesh()
    t1.add_voxel_boxes(t1_boxes)

    mark_rects = []
    # Alternating 10 mm zebra blocks symmetric about center X = 110.0 mm
    # Placed at even 10 mm slots: [0,10], [20,30], ..., [100,110], [110,120]?
    # Make symmetric: [110-10k .. 110-10(k-1)] for odd k = 1,3,5,7,9,11?
    # Better: center marker at [108.5..111.5] (full depth Y=0..11.5), and alternating
    # 10 mm stripes [0..10], [20..30], [40..50], [60..70], [80..90],
    # and mirrored [130..140], [150..160], [170..180], [190..200], [210..220]!
    # Plus [100..107] & [113..120] left dark so the center 3 mm stripe pops dramatically!
    mark_rects.append((108.5, 0.0, 111.5, 11.5))   # Bold exact 110.00 mm center pointer
    for x0 in (0.0, 20.0, 40.0, 60.0, 80.0, 130.0, 150.0, 170.0, 190.0, 210.0):
        mark_rects.append((x0, 0.0, x0 + 10.0, 7.5))
    # 50 mm from center ticks (X = 60 and X = 160 -> extend taller to Y = 11.0!)
    for xc in (10.0, 60.0, 160.0, 210.0):
        mark_rects.append((xc - 1.2, 7.5, xc + 1.2, 11.5))

    t2 = Mesh()
    t2.add_prism_from_rects(mark_rects, BASE_Z, MARK_Z)

    single = Mesh()
    single.add_voxel_boxes(t1_boxes + [(r[0], r[1], BASE_Z, r[2], r[3], MARK_Z) for r in mark_rects])
    return t1, t2, single


def build_part3_depth_zebra_gauge():
    """
    Part 3: L-Shaped Protrusion Depth & Bevel Zebra Gauge (36.0 x 42.0 x 3.0 mm)
      - Base foot: X = [0, 36], Y = [0, 14] (rests dead-square on grille/tailgate!)
      - Measuring column: X = [0, 18], Y = [0, 42]
      - Alternating 2.0 mm high-contrast zebra stripes along left edge X = 0 from
        Y = 0 to 36 mm:
          T2 bars at Y = [2..4], [6..8], [10..12], [14..16], [18..20],
                         [22..24], [26..28], [30..32], [34..36]
          Extended bars at Y = [10..12], [20..22]? Wait: make 10, 20, 30 mm sit on
          the exact TOP edge of a T2 bar:
            [0..2]   T1 (0 -> 2 mm)
            [2..4]   T2 (2 -> 4 mm)
            [4..6]   T1 (4 -> 6 mm)
            [6..8]   T2 (6 -> 8 mm)
            [8..10]  T1 (8 -> 10 mm) -- wait: make [8..10] T1, then [10..12] T2 extended to X=15!
          Better yet: start T2 at [0..2] (odd bands = T2: 0-2, 4-6, 8-10, 12-14, 16-18,
          20-22, 24-26, 28-30, 32-34, 36-38)!
          Check: TOP edge of 3rd bright bar = 10.0 mm! Wait:
            Bar 1:  0..2  (top =  2)
            Gap 1:  2..4  (top =  4)
            Bar 2:  4..6  (top =  6)
            Gap 2:  6..8  (top =  8)
            Bar 3:  8..10 (top = 10 -> WIDE 15 mm bar ending right at 10.0 mm!)
            ...
            Bar 5: 18..20 (Wait: 12-14, 16-18, 20-22 -> 18-20 is a GAP!)
          Look at parity: every 10 mm is 5 x 2 mm = ODD number of 2 mm bands!
          So if [0..2] is dark and [2..4] is bright, then 10 mm is dark-to-bright,
          and 20 mm is bright-to-dark.
          Solution: add crisp 1.2 mm wide long pointer bars at exact Y = 10, 20, 30 mm
          on the right half of the tower (X = 9.5..16.5), while the left half (X = 0..8.5)
          has pure clean alternating 2.0 mm zebra bands! Crystal clear & unambiguous!
      - Exact 10.00 x 10.00 mm square calibration target on the right foot (X=22..32, Y=2..12).
    """
    base_rects = [
        (0.0, 0.0, 36.0, 14.0),  # Wide base foot
        (0.0, 0.0, 18.0, 42.0),  # Vertical measuring tower
    ]
    t1 = Mesh()
    t1.add_prism_from_rects(base_rects, 0.0, BASE_Z)

    mark_rects = []
    # Pure alternating 2.0 mm zebra bands along measuring edge X = [0, 8.5]
    # Bright (T2) at [2..4], [6..8], [10..12], ..., [38..40]
    for y0 in range(2, 40, 4):
        mark_rects.append((0.0, float(y0), 8.5, float(y0 + 2)))
    # Crisp 10 mm, 20 mm, 30 mm, 40 mm major index bars on X = [10.0, 16.5]
    for ym in (10.0, 20.0, 30.0, 40.0):
        mark_rects.append((10.0, ym - 0.8, 16.5, ym + 0.8))
    # 10.00 x 10.00 mm Bullseye calibration square on foot (centered at X=28, Y=7)
    mark_rects.extend(add_bullseye_target_rects(28.0, 7.0, outer=10.0, wall=2.0, dot=2.0))

    t2 = Mesh()
    t2.add_prism_from_rects(mark_rects, BASE_Z, MARK_Z)

    single = Mesh()
    single.add_voxel_boxes(
        [(r[0], r[1], 0.0, r[2], r[3], BASE_Z) for r in base_rects]
        + [(r[0], r[1], BASE_Z, r[2], r[3], MARK_Z) for r in mark_rects]
    )
    return t1, t2, single


def build_part4_gap_step_wedge():
    """
    Part 4: 1..8 mm Precision Curvature Gap Step-Wedge (96.0 x 16.0 x 8.0 mm)
      - Continuous 0.80 mm T1 base spine uniting all 8 steps into one rigid bar.
      - Steps X = [0..10], [10..20], ..., [70..80] with exact Z heights:
          1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0 mm (exact 0.20 mm layer multiples!)
      - Alternating colors:
          Odd steps (1, 3, 5, 7 mm) + handle (4.0 mm, X=80..96) = T1 (Dark)
          Even steps (2, 4, 6, 8 mm) = T2 (Bright Electric Cyan / White)
    """
    spine_z = 0.80
    t1_boxes = [(0.0, 0.0, 0.0, 96.0, 16.0, spine_z)]
    t2_boxes = []
    for step_mm in range(1, 9):
        x0 = (step_mm - 1) * 10.0
        x1 = step_mm * 10.0
        b = (x0, 0.0, spine_z, x1, 16.0, float(step_mm))
        if step_mm % 2 == 1:
            t1_boxes.append(b)
        else:
            t2_boxes.append(b)
    # Finger handle tab at thick end (X = 80..96, Z = 0.8..4.0)
    t1_boxes.append((80.0, 0.0, spine_z, 96.0, 16.0, 4.0))

    t1 = Mesh()
    t1.add_voxel_boxes(t1_boxes)

    t2 = Mesh()
    for b in t2_boxes:
        t2.add_box(*b)

    single = Mesh()
    single.add_voxel_boxes(t1_boxes + t2_boxes)
    return t1, t2, single


# ==============================================================================
# 4. SNAPMAKER U1 2-COLOR 3MF WRITER (ORCA / SNAPMAKER ORCA COMPATIBLE)
# ==============================================================================
def write_u1_2color_3mf(parts_placed, filepath, title="2016 Colorado Emblem Measurement Kit"):
    """
    parts_placed: list of (name, t1_mesh, t2_mesh, tx, ty)
    Creates a native multi-part 2-color 3MF where each part is a multi-volume object
    combining T1 (Black/Dark Base, extruder 1) and T2 (Bright Cyan/White Contrast, extruder 2),
    pre-centered on the Snapmaker U1 270 x 270 mm bed!
    """
    # Center plate around (135, 135) -> plate bounding box is [0..240] x [0..190]
    bed_ox = (270.0 - 240.0) / 2.0  # 15.0 mm
    bed_oy = (270.0 - 190.0) / 2.0  # 40.0 mm

    def mesh_xml(obj_id, mesh_name, mesh):
        v_lines = "\n".join(
            f'          <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}" />'
            for (x, y, z) in mesh.verts
        )
        t_lines = "\n".join(
            f'          <triangle v1="{i0}" v2="{i1}" v3="{i2}" />'
            for (i0, i1, i2) in mesh.tris
        )
        return f'''    <object id="{obj_id}" name="{mesh_name}" type="model">
      <mesh>
        <vertices>
{v_lines}
        </vertices>
        <triangles>
{t_lines}
        </triangles>
      </mesh>
    </object>'''

    res_blocks = []
    build_items = []
    settings_objs = []
    plate_instances = []

    next_id = 1
    for (part_name, t1_mesh, t2_mesh, tx, ty) in parts_placed:
        id_t1 = next_id; next_id += 1
        id_t2 = next_id; next_id += 1
        id_asm = next_id; next_id += 1

        res_blocks.append(mesh_xml(id_t1, f"{part_name}_T1_Base", t1_mesh))
        res_blocks.append(mesh_xml(id_t2, f"{part_name}_T2_Markings", t2_mesh))
        res_blocks.append(f'''    <object id="{id_asm}" name="{part_name}" type="model">
      <components>
        <component objectid="{id_t1}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />
        <component objectid="{id_t2}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />
      </components>
    </object>''')

        px, py = bed_ox + tx, bed_oy + ty
        build_items.append(
            f'    <item objectid="{id_asm}" transform="1 0 0 0 1 0 0 0 1 {px:.3f} {py:.3f} 0" printable="1" />'
        )
        plate_instances.append(
            f'    <model_instance><metadata key="object_id" value="{id_asm}"/><metadata key="instance_id" value="0"/></model_instance>'
        )
        settings_objs.append(f'''  <object id="{id_asm}">
    <metadata key="name" value="{part_name}"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_loops" value="3"/>
    <metadata key="sparse_infill_density" value="25%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <metadata key="brim_type" value="no_brim"/>
    <part id="{id_t1}" subtype="normal_part">
      <metadata key="name" value="{part_name}_T1_DarkBase"/>
      <metadata key="extruder" value="1"/>
    </part>
    <part id="{id_t2}" subtype="normal_part">
      <metadata key="name" value="{part_name}_T2_BrightMarkings"/>
      <metadata key="extruder" value="2"/>
    </part>
  </object>''')

    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">{title}</metadata>
  <metadata name="Application">2016 Colorado Emblem Measurement Kit Generator</metadata>
  <resources>
{chr(10).join(res_blocks)}
  </resources>
  <build>
{chr(10).join(build_items)}
  </build>
</model>
'''
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.microsoft.com/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
  <Default Extension="config" ContentType="text/xml" />
</Types>
'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.microsoft.com/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
</Relationships>
'''
    settings_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
{chr(10).join(settings_objs)}
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value="Colorado2016_Measurement_Kit_U1"/>
{chr(10).join(plate_instances)}
  </plate>
</config>
'''
    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
        zf.writestr("Metadata/model_settings.config", settings_xml)


# ==============================================================================
# 5. PURE-PYTHON STUDIO PNG PREVIEW RENDERER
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


def render_meshes_png(
    filepath,
    mesh_instances,
    width=1200,
    height=860,
    yaw_deg=0.0,
    pitch_deg=90.0,
    bg_rgb=(8, 13, 26),
    padding=0.88,
):
    """Orthographic Z-buffered triangle rasterizer with Hart Midnight Neon studio lighting."""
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

    span_x = max(1e-3, max_x - min_x)
    span_y = max(1e-3, max_y - min_y)
    scale = padding * min(width / span_x, height / span_y)
    cx_w = 0.5 * (min_x + max_x)
    cy_w = 0.5 * (min_y + max_y)

    fb = bytearray(width * height * 3)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(bg_rgb[0] + 7 * t)
        g = int(bg_rgb[1] + 10 * t)
        b = int(bg_rgb[2] + 18 * t)
        row = bytes((r, g, b)) * width
        fb[y * width * 3 : (y + 1) * width * 3] = row
    zbuf = [-1e9] * (width * height)

    # Studio 3-point light directions (in screen space)
    l1 = (0.35, 0.45, 0.82)
    l2 = (-0.55, 0.25, 0.79)

    for mesh, pts, (cr, cg, cb) in all_proj:
        for (i0, i1, i2) in mesh.tris:
            v0, v1, v2 = mesh.verts[i0], mesh.verts[i1], mesh.verts[i2]
            ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
            wx, wy, wz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
            nx = uy * wz - uz * wy
            ny = uz * wx - ux * wz
            nz = ux * wy - uy * wx
            nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = xform_n(nx / nl, ny / nl, nz / nl)
            if nz <= -0.02:
                continue

            p0, p1, p2 = pts[i0], pts[i1], pts[i2]
            sx0 = (p0[0] - cx_w) * scale + width * 0.5
            sy0 = height * 0.5 - (p0[1] - cy_w) * scale
            sx1 = (p1[0] - cx_w) * scale + width * 0.5
            sy1 = height * 0.5 - (p1[1] - cy_w) * scale
            sx2 = (p2[0] - cx_w) * scale + width * 0.5
            sy2 = height * 0.5 - (p2[1] - cy_w) * scale

            denom = (sy1 - sy2) * (sx0 - sx2) + (sx2 - sx1) * (sy0 - sy2)
            if abs(denom) < 1e-6:
                continue
            inv_d = 1.0 / denom

            d1 = max(0.0, nx * l1[0] + ny * l1[1] + nz * l1[2])
            d2 = max(0.0, nx * l2[0] + ny * l2[1] + nz * l2[2])
            shade = min(1.15, 0.30 + 0.62 * d1 + 0.24 * d2)
            rr = min(255, int(cr * shade))
            gg = min(255, int(cg * shade))
            bb = min(255, int(cb * shade))

            x_min = max(0, int(math.floor(min(sx0, sx1, sx2))))
            x_max = min(width - 1, int(math.ceil(max(sx0, sx1, sx2))))
            y_min = max(0, int(math.floor(min(sy0, sy1, sy2))))
            y_max = min(height - 1, int(math.ceil(max(sy0, sy1, sy2))))

            for py in range(y_min, y_max + 1):
                row_off = py * width
                for px in range(x_min, x_max + 1):
                    w0 = ((sy1 - sy2) * (px - sx2) + (sx2 - sx1) * (py - sy2)) * inv_d
                    if w0 < -1e-4:
                        continue
                    w1 = ((sy2 - sy0) * (px - sx2) + (sx0 - sx2) * (py - sy2)) * inv_d
                    if w1 < -1e-4:
                        continue
                    w2 = 1.0 - w0 - w1
                    if w2 < -1e-4:
                        continue
                    z_val = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]
                    idx = row_off + px
                    if z_val > zbuf[idx]:
                        zbuf[idx] = z_val
                        off3 = idx * 3
                        fb[off3] = rr
                        fb[off3 + 1] = gg
                        fb[off3 + 2] = bb

    write_png(filepath, width, height, fb)


# ==============================================================================
# 6. MAIN ENTRYPOINT
# ==============================================================================
def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    stl_dir = os.path.join(out_dir, "STL_Parts")
    os.makedirs(stl_dir, exist_ok=True)

    print("=" * 78)
    print("2016 Chevy Colorado Emblem — Photo-Measurement & Curvature Jig Kit (Snapmaker U1)")
    print("=" * 78)

    p1_t1, p1_t2, p1_s = build_part1_photo_c_frame()
    p2_t1, p2_t2, p2_s = build_part2_curvature_straightedge()
    p3_t1, p3_t2, p3_s = build_part3_depth_zebra_gauge()
    p4_t1, p4_t2, p4_s = build_part4_gap_step_wedge()

    print("\nWatertightness & Volume Verification:")
    vol_total = 0.0
    for label, m in [
        ("Jig1_CFrame_T1_Base", p1_t1),
        ("Jig1_CFrame_T2_Markings", p1_t2),
        ("Jig1_CFrame_SingleColor", p1_s),
        ("Jig2_Straightedge_T1_Base", p2_t1),
        ("Jig2_Straightedge_T2_Markings", p2_t2),
        ("Jig2_Straightedge_SingleColor", p2_s),
        ("Jig3_DepthGauge_T1_Base", p3_t1),
        ("Jig3_DepthGauge_T2_Markings", p3_t2),
        ("Jig3_DepthGauge_SingleColor", p3_s),
        ("Jig4_StepWedge_T1_OddSteps", p4_t1),
        ("Jig4_StepWedge_T2_EvenSteps", p4_t2),
        ("Jig4_StepWedge_SingleColor", p4_s),
    ]:
        v = m.verify_watertight(label)
        if label.endswith("SingleColor"):
            vol_total += v

    # Export individual single-color STLs
    p1_s.write_binary_stl(os.path.join(stl_dir, "Jig_1_Photo_C_Frame_240x156.stl"))
    p2_s.write_binary_stl(os.path.join(stl_dir, "Jig_2_Curvature_Straightedge_220mm.stl"))
    p3_s.write_binary_stl(os.path.join(stl_dir, "Jig_3_Depth_Zebra_Gauge_0to40mm.stl"))
    p4_s.write_binary_stl(os.path.join(stl_dir, "Jig_4_Gap_Step_Wedge_1to8mm.stl"))

    # Plate layout (240 x 190 mm total -> fits Snapmaker U1 270 x 270 mm with >=15 mm margin!)
    layout = [
        ("Jig_1_Photo_C_Frame",        p1_t1, p1_t2,   0.0,   0.0),
        ("Jig_3_Depth_Zebra_Gauge",    p3_t1, p3_t2,  42.0,  56.0),
        ("Jig_4_Gap_Step_Wedge_1to8mm",p4_t1, p4_t2, 110.0,  70.0),
        ("Jig_2_Curvature_Straightedge",p2_t1, p2_t2, 10.0, 170.0),
    ]

    # Combined single-color plate STL
    combined = Mesh()
    for (name, _t1, _t2, tx, ty), sm in zip(layout, [p1_s, p3_s, p4_s, p2_s]):
        combined.merge_translated(sm, tx, ty, 0.0)
    combined.verify_watertight("Combined_SingleColor_Plate")
    combined.write_binary_stl(
        os.path.join(out_dir, "Colorado2016_Emblem_Measurement_Kit_SingleColor.stl")
    )

    # Snapmaker U1 2-Color 3MF (T1 Dark Base + T2 Bright Electric Cyan / White Contrast)
    write_u1_2color_3mf(
        layout,
        os.path.join(out_dir, "Colorado2016_Emblem_Measurement_Kit_2Color_SnapmakerU1.3mf"),
    )

    # Render Studio Previews (Top-Down Plan + 3/4 Isometric)
    c_dark = (26, 36, 56)       # T1: Matte Black / Midnight PLA
    c_cyan = (0, 217, 255)      # T2: Electric Cyan / White High-Contrast Markings
    scene = []
    for (_name, m1, m2, tx, ty) in layout:
        scene.append((m1, (tx, ty, 0.0), c_dark))
        scene.append((m2, (tx, ty, 0.0), c_cyan))

    render_meshes_png(
        os.path.join(out_dir, "Preview_1_TopDown_Kit_Layout.png"),
        scene, width=1280, height=960, yaw_deg=0.0, pitch_deg=90.0,
    )
    render_meshes_png(
        os.path.join(out_dir, "Preview_2_Isometric_3Q_View.png"),
        scene, width=1280, height=840, yaw_deg=-26.0, pitch_deg=44.0,
    )

    est_pla_g = vol_total * 1.24 * 0.55  # ~25% infill + 3 walls effective solid fraction
    print(f"\nTotal Solid Volume: {vol_total:.1f} cm3 | Est. PLA @ 25% infill: ~{est_pla_g:.0f} g")
    print("All STL, 2-Color Snapmaker U1 3MF, and PNG previews generated successfully!")


if __name__ == "__main__":
    main()
