"""
Parametric 3D-Printable Stimara Rookz v3 — Round Spin Ends + PLA Snap-On Caps
=============================================================================
Engineered specifically for measured 7.96 x 7.96 mm N52 barrel magnets (axially
magnetized, 1 per end) and support-free upright PLA printing on the Snapmaker U1.

Key Engineering Highlights:
  - Total Assembled Size: 44.0 mm tall x 12.80 mm circular head OD
  - Circular Round Ends + Flat Spin Faces (11.3 mm flat contact circle with smooth
    0.75 mm crown bevel) -> effortless 360-deg end-to-end & side-roll spin tricks
  - Squareish Hourglass Waist (8.6 -> 7.8 mm rounded square, R = 1.9 mm) -> crisp
    tactile finger grip smoothly morphing into circular heads via analytical ray-loft
  - PLA-Safe Zero-Stress Snap-On Caps:
      * 1.00 mm flat circular cap face -> 2.00 mm magnet-to-magnet gap (~1,311 g N52 pull!)
      * 45-deg self-centering shoulder & 45-deg annular snap bead (0.08 mm default radial
        interference -> ~1.5% peak PLA hoop strain during snap, 0% residual stress once
        seated inside the 0.20 mm deep spigot groove -> zero long-term PLA creep!)
      * Caps print flat-face DOWN on build plate -> mirror-smooth spin faces, zero supports
      * Body prints UPRIGHT on bottom spigot -> 45-deg self-supporting bottom bore cone,
        zero bridges, zero supports
  - Includes a ~10-minute Snapmaker U1 Fit-Test Kit (3 magnet bores + spigot stub +
    3 snap-cap tightness variants: Easy / Med / Firm) plus ready-to-slice 4-pack 3MF!

Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict

# ==============================================================================
# PARAMETRIC CONFIGURATION (Measured 7.96 x 7.96 mm N52 Barrel Magnets, PLA)
# ==============================================================================
TOTAL_LENGTH = 44.00        # mm assembled length (Z_asm: 0.00 -> 44.00, matches v2!)
HEAD_OD = 12.80             # mm circular head outer diameter (R = 6.40 mm)
HEAD_R = HEAD_OD / 2.0      # 6.40 mm

# Squareish hourglass waist (morphs smoothly from circular head R=6.40 -> rounded square)
WAIST_SHOULDER_W = 8.60     # mm width just past shoulder flare
WAIST_MIN_W = 7.80          # mm narrowest center waist width (Z_asm = 22.00 mm)
WAIST_CORNER_R = 1.90       # mm crisp-yet-comfortable rounded-square waist corners

# Measured N52 barrel magnet dimensions
MAG_OD = 7.96               # mm measured diameter
MAG_LEN = 7.96              # mm measured length
BORE_DEFAULT_ID = 8.24      # mm (verified smooth slip-in fit on Snapmaker U1 PLA!)
BORE_SNUG_ID = 8.16         # mm (snugger backup variant)
MAG_AXIAL_CLEAR = 0.12      # mm axial breathing room so cap always snaps 100% flush

# Snap-on cap & spigot geometry (in shared Z_asm coordinates from bottom face Z=0)
CAP_FACE_THICK = 1.00       # mm solid flat spin face over magnet (5 layers @ 0.20 mm)
CAP_CROWN_H = 0.75          # mm smooth outer crown bevel height on flat spin end
CAP_CROWN_R_INSET = 0.75    # mm -> 11.30 mm flat circular spin face (45-deg max angle!)
CAP_SEAM_Z = 5.30           # mm Z_asm where cap meets body (micro V-groove shadow seam)
SEAM_CHAMFER = 0.20         # mm 45-deg decorative V-groove chamfer on cap & body
SPIGOT_TIP_Z = 1.15         # mm Z_asm where body spigot begins (0.15 mm clear of cap floor)
SPIGOT_R = 5.20             # mm spigot OD = 10.40 mm (wall = 1.12 mm around 8.16 bore!)
SPIGOT_TIP_CHAMFER = 0.20   # mm 45-deg lead-in chamfer on spigot tip
GROOVE_Z_CENTER = 2.70      # mm Z_asm center of snap groove & cap bead
GROOVE_DEPTH = 0.20         # mm -> groove root R = 5.00 mm (wall = 0.92 mm > 2 perimeters!)
GROOVE_FLAT_H = 0.60        # mm flat bottom of spigot groove
CAP_ID_R = 5.34             # mm cap inner bore OD = 10.68 mm (+0.14 mm radial clearance)
CAP_BEAD_FLAT_H = 0.44      # mm flat crest of cap snap bead (sits stress-free in 0.60 groove)
SEAT_CONE_CLEAR = 0.08      # mm clearance along 45-deg self-centering shoulder cone

# Snap-cap interference presets (radial overlap over SPIGOT_R = 5.20 mm)
SNAP_PRESETS = {
    "A_EasySnap":  {"interference": 0.03, "id_ring_r": 0.90, "label": "Easy / Glue-Ready (+0.03mm)"},
    "B_MedSnap":   {"interference": 0.08, "id_ring_r": 1.60, "label": "Recommended PLA Snap (+0.08mm)"},
    "C_FirmSnap":  {"interference": 0.13, "id_ring_r": 2.30, "label": "Firm Snap (+0.13mm)"},
}

# Outer silhouette Z milestones (symmetric around Z_asm = 22.00 mm)
Z_HEAD_END = 10.60          # mm end of circular head band (covers entire 7.96 mm magnet)
Z_FLARE_END = 16.00         # mm end of smooth circle-to-squareish shoulder flare

# North polarity cue dimple inside top bore floor
NORTH_DIMPLE_R = 0.85       # mm
NORTH_DIMPLE_D = 0.35       # mm

# Mesh resolution
N_RING = 128                # angular vertices per ring (smooth circles + crisp squircle!)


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
        print(f"  V={V}, F={F}, E={E}, Euler={euler} | Vol={vol:.1f} mm^3 ({vol*0.00124:.2f} g PLA)")
        print(f"  Bounds: X=[{bx[0]:.2f}, {bx[1]:.2f}], Y=[{by[0]:.2f}, {by[1]:.2f}], Z=[{bz[0]:.2f}, {bz[1]:.2f}] mm")
        print(f"  Boundary={boundary_edges}, Non-manifold={non_manifold_edges}")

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
            header = b"Stimara Rookz v3 RoundSnapCap 8x8mm N52 STL - Watertight"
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
# ANALYTICAL CIRCLE <-> ROUNDED-SQUARE RING & LOFTING HELPERS
# ==============================================================================
ANGLES = [2.0 * math.pi * k / N_RING for k in range(N_RING)]
COS_A = [math.cos(a) for a in ANGLES]
SIN_A = [math.sin(a) for a in ANGLES]


def squircle_radius_at_angle(half_w, corner_r, cos_a, sin_a):
    """
    Exact ray radius from origin to a rounded square with half-width `half_w` and
    corner radius `corner_r`. When `corner_r >= half_w`, returns exact circle `half_w`.
    """
    if corner_r >= half_w - 1e-9:
        return half_w
    f = half_w - corner_r
    c = abs(cos_a)
    s = abs(sin_a)
    if half_w * s <= f * c:
        return half_w / max(c, 1e-12)
    if half_w * c <= f * s:
        return half_w / max(s, 1e-12)
    disc = corner_r * corner_r - f * f * (c - s) * (c - s)
    return f * (c + s) + math.sqrt(max(0.0, disc))


def make_ring_squircle(mesh, z, half_w, corner_r):
    ring = []
    for k in range(N_RING):
        r = squircle_radius_at_angle(half_w, corner_r, COS_A[k], SIN_A[k])
        ring.append(mesh.add_vertex(r * COS_A[k], r * SIN_A[k], z))
    return ring


def make_ring_circle(mesh, z, radius):
    return [mesh.add_vertex(radius * COS_A[k], radius * SIN_A[k], z) for k in range(N_RING)]


def build_closed_loft(mesh, apex_start_z, rings, apex_end_z):
    """
    Connects a sequence of CCW rings from `apex_start_z` through `rings[0..M-1]`
    to `apex_end_z` into a single guaranteed-watertight manifold shell.
    """
    v_start = mesh.add_vertex(0.0, 0.0, apex_start_z)
    v_end = mesh.add_vertex(0.0, 0.0, apex_end_z)
    n = len(rings[0])

    # Start cap: outward normal points away from progression into rings[0]
    r0 = rings[0]
    for i in range(n):
        j = (i + 1) % n
        mesh.add_tri(v_start, r0[j], r0[i])

    # Consecutive rings
    for idx in range(len(rings) - 1):
        ra = rings[idx]
        rb = rings[idx + 1]
        for i in range(n):
            j = (i + 1) % n
            mesh.add_quad(ra[i], ra[j], rb[j], rb[i])

    # End cap
    rlast = rings[-1]
    for i in range(n):
        j = (i + 1) % n
        mesh.add_tri(rlast[i], rlast[j], v_end)


def cosine_ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


def body_outer_profile_at_z_asm(z_asm):
    """
    Returns (half_w, corner_r) of the Rookz v3 main body's outer profile in Z_asm
    between the lower seam (Z_asm = 5.50 mm) and upper seam (Z_asm = 38.50 mm).
    Circular (corner_r == half_w == 6.40) on the heads, smoothly morphing to a
    squareish rounded-square hourglass waist in the middle!
    """
    z_sym = min(z_asm, TOTAL_LENGTH - z_asm)
    if z_sym <= Z_HEAD_END:
        return HEAD_R, HEAD_R
    elif z_sym <= Z_FLARE_END:
        t = (z_sym - Z_HEAD_END) / (Z_FLARE_END - Z_HEAD_END)
        s = cosine_ease(t)
        hw = HEAD_R + (WAIST_SHOULDER_W / 2.0 - HEAD_R) * s
        cr = HEAD_R + (WAIST_CORNER_R - HEAD_R) * s
        return hw, cr
    else:
        t = (z_asm - Z_FLARE_END) / (TOTAL_LENGTH - 2.0 * Z_FLARE_END)
        dip = math.sin(math.pi * t)
        w = WAIST_SHOULDER_W - (WAIST_SHOULDER_W - WAIST_MIN_W) * (dip * dip)
        return w / 2.0, WAIST_CORNER_R


def spigot_profile_points_bottom():
    """
    Returns list of (z_asm, radius) along the bottom spigot & 45-deg shoulder from
    Z_asm = SPIGOT_TIP_Z (1.15 mm) up to Z_asm = CAP_SEAM_Z + SEAM_CHAMFER (5.50 mm).
    Every transition is <= 45 deg so the body prints upright with ZERO supports!
    """
    g_half = GROOVE_FLAT_H / 2.0
    g_r = SPIGOT_R - GROOVE_DEPTH
    z_g0 = GROOVE_Z_CENTER - g_half - GROOVE_DEPTH
    z_g1 = GROOVE_Z_CENTER - g_half
    z_g2 = GROOVE_Z_CENTER + g_half
    z_g3 = GROOVE_Z_CENTER + g_half + GROOVE_DEPTH

    # 45-deg shoulder from SPIGOT_R (5.20) to (HEAD_R - SEAM_CHAMFER = 6.20)
    shoulder_dr = (HEAD_R - SEAM_CHAMFER) - SPIGOT_R  # 1.00 mm
    z_sh0 = CAP_SEAM_Z - shoulder_dr                  # 4.30 mm
    assert z_sh0 > z_g3 + 0.50, "Upper spigot barrel too short!"

    return [
        (SPIGOT_TIP_Z, SPIGOT_R - SPIGOT_TIP_CHAMFER),
        (SPIGOT_TIP_Z + SPIGOT_TIP_CHAMFER, SPIGOT_R),
        (z_g0, SPIGOT_R),
        (z_g1, g_r),
        (z_g2, g_r),
        (z_g3, SPIGOT_R),
        (z_sh0, SPIGOT_R),
        (CAP_SEAM_Z, HEAD_R - SEAM_CHAMFER),
        (CAP_SEAM_Z + SEAM_CHAMFER, HEAD_R),
    ]


# ==============================================================================
# 1. ROOKZ v3 MAIN BODY BUILDER (UPRIGHT, ZERO SUPPORTS, ROUND HEADS + SQUAREISH WAIST)
# ==============================================================================
def build_rookz_v3_body(bore_diameter=BORE_DEFAULT_ID):
    bore_r = bore_diameter / 2.0
    mag_r = MAG_OD / 2.0
    mesh = Mesh()

    # Exact magnet seating in Z_asm:
    # Bottom magnet sits on cap inner floor (Z_asm = 1.00) -> top of magnet at 8.96 mm.
    # Add MAG_AXIAL_CLEAR (0.12 mm) -> magnet stops at Z_asm = 9.08 mm!
    target_bot_stop_z_asm = CAP_FACE_THICK + MAG_LEN + MAG_AXIAL_CLEAR  # 9.08 mm
    # For bottom 45-deg conical roof: 7.96 mm magnet outer rim contacts cone at:
    #   z_contact = z_bot_cone_start + (bore_r - mag_r)
    z_bot_cone_start_asm = target_bot_stop_z_asm - (bore_r - mag_r)
    z_bot_cone_apex_asm = z_bot_cone_start_asm + bore_r

    # Top bore flat floor (mirrored): magnet sits from 43.00 down to 35.04 mm -> floor at 34.92 mm
    z_top_floor_asm = TOTAL_LENGTH - target_bot_stop_z_asm

    # Safety assertions
    groove_wall = (SPIGOT_R - GROOVE_DEPTH) - bore_r
    assert groove_wall >= 0.85, f"Spigot groove root wall too thin: {groove_wall:.2f} mm!"
    for k in range(20):
        t = k / 19.0
        zc = z_bot_cone_start_asm + bore_r * t
        rc = bore_r * (1.0 - t)
        hw, _ = body_outer_profile_at_z_asm(zc)
        assert hw - rc >= 1.40, f"Bottom cone wall too thin at Z_asm={zc:.2f}: {hw - rc:.2f} mm!"

    # Shift body Z so bottom spigot rests flat on the build plate at Z_print = 0.00 mm
    def zp(z_asm):
        return z_asm - SPIGOT_TIP_Z

    rings = []

    # A. Bottom internal 45-deg conical roof (going DOWN from apex to cone start)
    n_cone = 6
    for k in range(1, n_cone + 1):
        t = k / n_cone
        r = bore_r * t
        z = z_bot_cone_apex_asm - bore_r * t
        rings.append(make_ring_circle(mesh, zp(z), r))

    # B. Bottom cylindrical magnet bore going DOWN to bottom spigot tip (Z_asm = 1.15)
    n_bore = 6
    z_bore_bot_end = SPIGOT_TIP_Z + 0.25
    for k in range(1, n_bore + 1):
        t = k / n_bore
        z = z_bot_cone_start_asm + (z_bore_bot_end - z_bot_cone_start_asm) * t
        rings.append(make_ring_circle(mesh, zp(z), bore_r))
    # Subtle 0.25 mm bore mouth lead-in chamfer
    rings.append(make_ring_circle(mesh, zp(SPIGOT_TIP_Z), bore_r + 0.25))

    # C. Bottom spigot + snap groove + 45-deg shoulder (going UP to Z_asm = 5.50)
    bot_spig = spigot_profile_points_bottom()
    for z_asm, r in bot_spig:
        rings.append(make_ring_circle(mesh, zp(z_asm), r))

    # D. Lower circular head band (Z_asm: 5.50 -> 10.60)
    z_head_start = CAP_SEAM_Z + SEAM_CHAMFER
    for k in range(1, 7):
        t = k / 6.0
        z = z_head_start + (Z_HEAD_END - z_head_start) * t
        rings.append(make_ring_circle(mesh, zp(z), HEAD_R))

    # E. Lower S-curve flare: smooth morph from Circle -> Squareish Waist (10.60 -> 16.00)
    for k in range(1, 17):
        t = k / 16.0
        z = Z_HEAD_END + (Z_FLARE_END - Z_HEAD_END) * t
        hw, cr = body_outer_profile_at_z_asm(z)
        rings.append(make_ring_squircle(mesh, zp(z), hw, cr))

    # F. Concave squareish hourglass waist (16.00 -> 28.00)
    z_w0, z_w1 = Z_FLARE_END, TOTAL_LENGTH - Z_FLARE_END
    for k in range(1, 17):
        t = k / 16.0
        z = z_w0 + (z_w1 - z_w0) * t
        hw, cr = body_outer_profile_at_z_asm(z)
        rings.append(make_ring_squircle(mesh, zp(z), hw, cr))

    # G. Upper S-curve flare: smooth morph from Squareish Waist -> Circle (28.00 -> 33.40)
    z_h1 = TOTAL_LENGTH - Z_HEAD_END
    for k in range(1, 17):
        t = k / 16.0
        z = z_w1 + (z_h1 - z_w1) * t
        hw, cr = body_outer_profile_at_z_asm(z)
        rings.append(make_ring_squircle(mesh, zp(z), hw, cr))

    # H. Upper circular head band (33.40 -> 38.50)
    z_top_seam_start = TOTAL_LENGTH - (CAP_SEAM_Z + SEAM_CHAMFER)
    for k in range(1, 7):
        t = k / 6.0
        z = z_h1 + (z_top_seam_start - z_h1) * t
        rings.append(make_ring_circle(mesh, zp(z), HEAD_R))

    # I. Top 45-deg shoulder + snap groove + top spigot (mirrored!)
    for z_asm, r in reversed(bot_spig[:-1]):
        rings.append(make_ring_circle(mesh, zp(TOTAL_LENGTH - z_asm), r))

    # J. Top bore entrance chamfer + cylindrical bore going DOWN to z_top_floor_asm
    z_top_tip = TOTAL_LENGTH - SPIGOT_TIP_Z
    rings.append(make_ring_circle(mesh, zp(z_top_tip), bore_r + 0.25))
    rings.append(make_ring_circle(mesh, zp(z_top_tip - 0.25), bore_r))
    for k in range(1, n_bore + 1):
        t = k / n_bore
        z = (z_top_tip - 0.25) + (z_top_floor_asm - (z_top_tip - 0.25)) * t
        rings.append(make_ring_circle(mesh, zp(z), bore_r))

    # K. North-end polarity cue dimple on top bore floor
    rings.append(make_ring_circle(mesh, zp(z_top_floor_asm), NORTH_DIMPLE_R))
    rings.append(make_ring_circle(mesh, zp(z_top_floor_asm - NORTH_DIMPLE_D), NORTH_DIMPLE_R))

    build_closed_loft(
        mesh,
        apex_start_z=zp(z_bot_cone_apex_asm),
        rings=rings,
        apex_end_z=zp(z_top_floor_asm - NORTH_DIMPLE_D),
    )
    return mesh


# ==============================================================================
# 2. PLA-SAFE SNAP-ON CIRCULAR CAP BUILDER (FLAT SPIN FACE DOWN ON BUILD PLATE!)
# ==============================================================================
def build_rookz_v3_cap(interference=0.08, id_ring_r=1.60):
    """
    Builds a circular flat-topped snap-on cap printing FLAT-FACE DOWN at Z = 0.
    Every internal & external overhang is <= 45 deg (ZERO supports!).
    Includes a subtle shallow center ring on the inner floor (`id_ring_r`) so you
    can visually tell Easy (small dot), Med (medium ring), and Firm (wide ring) apart!
    """
    mesh = Mesh()
    bead_r = SPIGOT_R - interference
    bead_protrusion = CAP_ID_R - bead_r  # e.g. 5.34 - 5.12 = 0.22 mm
    assert bead_protrusion > 0.05, "Snap bead protrusion too small!"
    assert bead_r >= (SPIGOT_R - GROOVE_DEPTH) + 0.05, "Bead hits groove root!"

    b_half = CAP_BEAD_FLAT_H / 2.0
    z_b0 = GROOVE_Z_CENTER - b_half - bead_protrusion
    z_b1 = GROOVE_Z_CENTER - b_half
    z_b2 = GROOVE_Z_CENTER + b_half
    z_b3 = GROOVE_Z_CENTER + b_half + bead_protrusion

    # Inner 45-deg self-centering cone matching body shoulder with SEAT_CONE_CLEAR
    # Body shoulder: Z = R - 0.90; Cap inner cone: Z = R - (0.90 - SEAT_CONE_CLEAR)
    cone_offset = (HEAD_R - SEAM_CHAMFER) - CAP_SEAM_Z - SEAT_CONE_CLEAR  # 0.82 mm
    z_seat_bot = CAP_ID_R - cone_offset           # 4.52 mm
    r_seat_top = CAP_SEAM_Z + cone_offset         # 6.12 mm
    assert z_seat_bot > z_b3 + 0.30, "Not enough vertical room between bead and 45-deg seat!"

    rings = []

    # A. Flat circular outer spin face at Z = 0.00 (prints mirror-smooth on build plate!)
    flat_r = HEAD_R - CAP_CROWN_R_INSET  # 5.65 mm (11.30 mm flat spin diameter)
    rings.append(make_ring_circle(mesh, 0.0, flat_r * 0.5))
    rings.append(make_ring_circle(mesh, 0.0, flat_r))

    # B. Smooth convex crown bevel (Z: 0.00 -> 0.75 mm, max overhang <= 45 deg!)
    n_crown = 6
    for k in range(1, n_crown + 1):
        t = k / n_crown
        # Blend 60% linear + 40% sine so bottom start angle stays safely <= 42 deg!
        s = 0.60 * t + 0.40 * math.sin(0.5 * math.pi * t)
        z = CAP_CROWN_H * t
        r = flat_r + (HEAD_R - flat_r) * s
        rings.append(make_ring_circle(mesh, z, r))

    # C. Outer circular skirt up to micro shadow-seam bevel (Z: 0.75 -> 5.30 mm)
    rings.append(make_ring_circle(mesh, CAP_SEAM_Z - SEAM_CHAMFER, HEAD_R))
    rings.append(make_ring_circle(mesh, CAP_SEAM_Z, HEAD_R - SEAM_CHAMFER))

    # D. Narrow top seating lip -> 45-deg inner cone -> snap bead -> inner floor
    rings.append(make_ring_circle(mesh, CAP_SEAM_Z, r_seat_top))
    rings.append(make_ring_circle(mesh, z_seat_bot, CAP_ID_R))
    rings.append(make_ring_circle(mesh, z_b3, CAP_ID_R))
    rings.append(make_ring_circle(mesh, z_b2, bead_r))
    rings.append(make_ring_circle(mesh, z_b1, bead_r))
    rings.append(make_ring_circle(mesh, z_b0, CAP_ID_R))
    rings.append(make_ring_circle(mesh, CAP_FACE_THICK, CAP_ID_R))

    # E. Subtle tactile ID dimple on inner floor (0.20 mm deep, clear of magnet rim)
    rings.append(make_ring_circle(mesh, CAP_FACE_THICK, id_ring_r))
    rings.append(make_ring_circle(mesh, CAP_FACE_THICK - 0.20, id_ring_r))

    build_closed_loft(
        mesh,
        apex_start_z=0.0,
        rings=rings,
        apex_end_z=CAP_FACE_THICK - 0.20,
    )
    return mesh


# ==============================================================================
# 3. QUICK ~10-MINUTE SNAPMAKER U1 FIT-TEST KIT (STUB + 3 CAPS + 3-BORE BLOCK)
# ==============================================================================
def build_fittest_spigot_stub(bore_diameter=BORE_DEFAULT_ID):
    """
    Short 13.5 mm upright test stub of ONE Rookz v3 head (exact spigot, snap groove,
    45-deg shoulder, circular head, and 8.16 mm magnet bore). Prints in ~4 minutes!
    """
    bore_r = bore_diameter / 2.0
    mesh = Mesh()
    stub_h_asm = 13.50  # prints flat on top at Z_asm = 13.50, spigot down at Z_asm = 1.15
    # Actually print this stub INVERTED (spigot UP, flat base at Z=0!) so you can test
    # magnet drop-in AND snap caps straight on without needing a brim!
    # Wait: let's match the EXACT upright top-end print orientation of the real body!
    # That way the spigot & groove print in the EXACT same vertical layer direction!
    # Base flat at Z_print = 0 (representing Z_asm = 30.50), spigot UP at Z_print = 12.35!
    z_base_asm = TOTAL_LENGTH - 13.50  # 30.50 mm
    z_top_tip_asm = TOTAL_LENGTH - SPIGOT_TIP_Z  # 42.85 mm
    z_floor_asm = TOTAL_LENGTH - (CAP_FACE_THICK + MAG_LEN + MAG_AXIAL_CLEAR)  # 34.92 mm

    def zp(z_asm):
        return z_asm - z_base_asm

    rings = []
    # Flat circular base at Z_print = 0 (with tiny 0.4 mm elephant-foot chamfer)
    rings.append(make_ring_circle(mesh, 0.0, HEAD_R - 0.40))
    rings.append(make_ring_circle(mesh, 0.40, HEAD_R))
    # Full circular head up to upper seam
    z_seam_bot = TOTAL_LENGTH - (CAP_SEAM_Z + SEAM_CHAMFER)
    rings.append(make_ring_circle(mesh, zp(z_seam_bot), HEAD_R))
    # Exact upper 45-deg shoulder + snap groove + spigot
    bot_spig = spigot_profile_points_bottom()
    for z_asm, r in reversed(bot_spig[:-1]):
        rings.append(make_ring_circle(mesh, zp(TOTAL_LENGTH - z_asm), r))
    # Bore entrance chamfer + bore down to exact magnet seating floor
    rings.append(make_ring_circle(mesh, zp(z_top_tip_asm), bore_r + 0.25))
    rings.append(make_ring_circle(mesh, zp(z_top_tip_asm - 0.25), bore_r))
    rings.append(make_ring_circle(mesh, zp(z_floor_asm), bore_r))
    rings.append(make_ring_circle(mesh, zp(z_floor_asm), NORTH_DIMPLE_R))
    rings.append(make_ring_circle(mesh, zp(z_floor_asm - NORTH_DIMPLE_D), NORTH_DIMPLE_R))

    build_closed_loft(
        mesh,
        apex_start_z=0.0,
        rings=rings,
        apex_end_z=zp(z_floor_asm - NORTH_DIMPLE_D),
    )
    return mesh


def build_fittest_magnet_strip(diameters=(8.08, 8.16, 8.24)):
    """
    Compact 3-bore magnet tolerance bar (8.08 / 8.16 / 8.24 mm, 8.08 mm deep)
    with a center dimple marking the TIGHTEST hole (8.08 mm -> increasing left to right).
    """
    mesh = Mesh()
    cell_w = 13.0
    bar_d = 13.0
    bar_h = 9.80
    pocket_d = MAG_LEN + MAG_AXIAL_CLEAR  # 8.08 mm
    chamfer = 0.25
    n_edge = 12

    for idx, diam in enumerate(diameters):
        x0 = idx * cell_w
        x1 = (idx + 1) * cell_w
        cx = 0.5 * (x0 + x1)
        cy = bar_d / 2.0
        pr = diam / 2.0

        # Outer rectangle CCW at z = bar_h
        outer_uv = []
        for i in range(n_edge):
            outer_uv.append((x0 + cell_w * (i / n_edge), 0.0))
        for i in range(n_edge):
            outer_uv.append((x1, bar_d * (i / n_edge)))
        for i in range(n_edge):
            outer_uv.append((x1 - cell_w * (i / n_edge), bar_d))
        for i in range(n_edge):
            outer_uv.append((x0, bar_d - bar_d * (i / n_edge)))

        n_tot = len(outer_uv)
        r_out = [mesh.add_vertex(u, v, bar_h) for (u, v) in outer_uv]
        r_ct, r_cb, r_fl = [], [], []
        for (u, v) in outer_uv:
            ang = math.atan2(v - cy, u - cx)
            ca, sa = math.cos(ang), math.sin(ang)
            r_ct.append(mesh.add_vertex(cx + (pr + chamfer) * ca, cy + (pr + chamfer) * sa, bar_h))
            r_cb.append(mesh.add_vertex(cx + pr * ca, cy + pr * sa, bar_h - chamfer))
            r_fl.append(mesh.add_vertex(cx + pr * ca, cy + pr * sa, bar_h - pocket_d))

        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_quad(r_out[i], r_out[j], r_ct[j], r_ct[i])
            mesh.add_quad(r_ct[i], r_ct[j], r_cb[j], r_cb[i])
            mesh.add_quad(r_cb[i], r_cb[j], r_fl[j], r_fl[i])

        if idx == 0:
            r_dt, r_db = [], []
            for (u, v) in outer_uv:
                ang = math.atan2(v - cy, u - cx)
                ca, sa = math.cos(ang), math.sin(ang)
                r_dt.append(mesh.add_vertex(cx + 0.9 * ca, cy + 0.9 * sa, bar_h - pocket_d))
                r_db.append(mesh.add_vertex(cx + 0.9 * ca, cy + 0.9 * sa, bar_h - pocket_d - 0.35))
            cv = mesh.add_vertex(cx, cy, bar_h - pocket_d - 0.35)
            for i in range(n_tot):
                j = (i + 1) % n_tot
                mesh.add_quad(r_fl[i], r_fl[j], r_dt[j], r_dt[i])
                mesh.add_quad(r_dt[i], r_dt[j], r_db[j], r_db[i])
                mesh.add_tri(r_db[i], r_db[j], cv)
        else:
            cv = mesh.add_vertex(cx, cy, bar_h - pocket_d)
            for i in range(n_tot):
                j = (i + 1) % n_tot
                mesh.add_tri(r_fl[i], r_fl[j], cv)

        # Bottom grid for cell
        bgrid = []
        for iy in range(n_edge + 1):
            y = bar_d * (iy / n_edge)
            row = [mesh.add_vertex(x0 + cell_w * (ix / n_edge), y, 0.0) for ix in range(n_edge + 1)]
            bgrid.append(row)
        for iy in range(n_edge):
            for ix in range(n_edge):
                mesh.add_quad(bgrid[iy][ix], bgrid[iy + 1][ix], bgrid[iy + 1][ix + 1], bgrid[iy][ix + 1])

        # Front & Back walls
        for ix in range(n_edge):
            xa = x0 + cell_w * (ix / n_edge)
            xb = x0 + cell_w * ((ix + 1) / n_edge)
            mesh.add_quad(
                mesh.add_vertex(xa, 0.0, 0.0), mesh.add_vertex(xb, 0.0, 0.0),
                mesh.add_vertex(xb, 0.0, bar_h), mesh.add_vertex(xa, 0.0, bar_h),
            )
            mesh.add_quad(
                mesh.add_vertex(xb, bar_d, 0.0), mesh.add_vertex(xa, bar_d, 0.0),
                mesh.add_vertex(xa, bar_d, bar_h), mesh.add_vertex(xb, bar_d, bar_h),
            )

    # Left & Right end walls
    x_max = len(diameters) * cell_w
    for iy in range(n_edge):
        ya = bar_d * (iy / n_edge)
        yb = bar_d * ((iy + 1) / n_edge)
        mesh.add_quad(
            mesh.add_vertex(0.0, yb, 0.0), mesh.add_vertex(0.0, ya, 0.0),
            mesh.add_vertex(0.0, ya, bar_h), mesh.add_vertex(0.0, yb, bar_h),
        )
        mesh.add_quad(
            mesh.add_vertex(x_max, ya, 0.0), mesh.add_vertex(x_max, yb, 0.0),
            mesh.add_vertex(x_max, yb, bar_h), mesh.add_vertex(x_max, ya, bar_h),
        )
    return mesh


# ==============================================================================
# 4. MULTI-OBJECT 3MF BUILD PLATE EXPORTER (SNAPMAKER U1 / ORCA READY)
# ==============================================================================
def write_u1_4color_8pack_3mf(body_mesh, cap_mesh, filepath):
    """
    Writes a Snapmaker U1 / Orca-ready 4-Color 8-Pack 3MF (2 Bodies + 4 Caps per color):
      - T1 (Extruder 1): Black / Midnight Navy (#0F172A)
      - T2 (Extruder 2): Deep Royal Blue (#1E3A8A)
      - T3 (Extruder 3): Cobalt Blue (#3B82F6)
      - T4 (Extruder 4): Electric Cyan / Light Blue (#00D9FF)
    Arranged into 4 generously spaced quadrants on the 270x270 mm U1 build plate so
    you can print By-Layer with 4 toolheads (recommended, zero gantry risk) OR test
    By-Object grouping. Pre-sets 5 mm outer brim on upright Bodies and 0 brim on Caps.
    """
    materials = [
        ("T1_Black_Midnight", "#0F172AFF"),
        ("T2_Cobalt_Blue", "#2563EBFF"),
        ("T3_Electric_Cyan", "#00D9FFFF"),
        ("T4_Hot_Magenta", "#FF2A85FF"),
    ]

    def mesh_xml(obj_id, name, mesh, pindex):
        lines = [
            f'  <object id="{obj_id}" name="{name}" type="model" pid="1" pindex="{pindex}">',
            "   <mesh>",
            "    <vertices>",
        ]
        for x, y, z in mesh.verts:
            lines.append(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}" />')
        lines.append("    </vertices>")
        lines.append("    <triangles>")
        for a, b, c in mesh.tris:
            lines.append(f'     <triangle v1="{a}" v2="{b}" v3="{c}" pid="1" p1="{pindex}" />')
        lines.append("    </triangles>")
        lines.append("   </mesh>")
        lines.append("  </object>")
        return "\n".join(lines)

    # 4 color quadrants centered on 270x270 mm bed (X: 80 & 190, Y: 80 & 190 -> 110 mm apart!)
    quads = [
        (0, "T1_Black",        80.0,  80.0),
        (1, "T2_CobaltBlue",  190.0,  80.0),
        (2, "T3_ElectricCyan", 80.0, 190.0),
        (3, "T4_HotMagenta",  190.0, 190.0),
    ]

    model_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        ' <metadata name="Title">Stimara Rookz v3 8-Pack 4-Color (8.24mm Bore + Cap A)</metadata>',
        ' <metadata name="Application">Parametric Rookz v3 Generator</metadata>',
        ' <resources>',
        '  <basematerials id="1">',
    ]
    for mname, mhex in materials:
        model_parts.append(f'   <base name="{mname}" displaycolor="{mhex}" />')
    model_parts.append("  </basematerials>")

    build_items = []
    settings_objs = []
    plate_instances = []
    next_id = 2

    for ext_idx, label, qx, qy in quads:
        ext_num = ext_idx + 1
        # 2 upright bodies spaced 24 mm apart in X (room for 5 mm outer brims)
        b_id = next_id; next_id += 1
        model_parts.append(mesh_xml(b_id, f"Rookz_v3_Body_8.24mm_{label}", body_mesh, ext_idx))
        for inst_i, dx in enumerate((-12.0, 12.0)):
            build_items.append(
                f'  <item objectid="{b_id}" transform="1 0 0 0 1 0 0 0 1 {qx + dx:.2f} {qy + 12.0:.2f} 0" printable="1" />'
            )
            plate_instances.append(
                f'    <model_instance><metadata key="object_id" value="{b_id}"/><metadata key="instance_id" value="{inst_i}"/></model_instance>'
            )
        settings_objs.append(f'''  <object id="{b_id}">
    <metadata key="name" value="Rookz_v3_Body_8.24mm_{label}"/>
    <metadata key="extruder" value="{ext_num}"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_generator" value="arachne"/>
    <metadata key="wall_loops" value="4"/>
    <metadata key="sparse_infill_density" value="30%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <metadata key="brim_type" value="outer_only"/>
    <metadata key="brim_width" value="5"/>
  </object>''')

        # 4 flat-down caps arranged cleanly below the 2 bodies (no brim!)
        c_id = next_id; next_id += 1
        model_parts.append(mesh_xml(c_id, f"Rookz_v3_Cap_A_{label}", cap_mesh, ext_idx))
        cap_offsets = [(-24.0, -12.0), (-8.0, -12.0), (8.0, -12.0), (24.0, -12.0)]
        for inst_i, (dx, dy) in enumerate(cap_offsets):
            build_items.append(
                f'  <item objectid="{c_id}" transform="1 0 0 0 1 0 0 0 1 {qx + dx:.2f} {qy + dy:.2f} 0" printable="1" />'
            )
            plate_instances.append(
                f'    <model_instance><metadata key="object_id" value="{c_id}"/><metadata key="instance_id" value="{inst_i}"/></model_instance>'
            )
        settings_objs.append(f'''  <object id="{c_id}">
    <metadata key="name" value="Rookz_v3_Cap_A_{label}"/>
    <metadata key="extruder" value="{ext_num}"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_generator" value="arachne"/>
    <metadata key="wall_loops" value="4"/>
    <metadata key="brim_type" value="no_brim"/>
  </object>''')

    model_parts.append(" </resources>")
    model_parts.append(" <build>")
    model_parts.extend(build_items)
    model_parts.append(" </build>")
    model_parts.append("</model>")

    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
 <Default Extension="config" ContentType="text/xml" />
</Types>
'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
</Relationships>
'''
    settings = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
{chr(10).join(settings_objs)}
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value="Rookz_v3_8Pack_4Color_U1"/>
{chr(10).join(plate_instances)}
  </plate>
</config>
'''
    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", "\n".join(model_parts))
        zf.writestr("Metadata/model_settings.config", settings)


def write_multi_3mf(objects, items, filepath, title="Stimara Rookz v3 Plate"):
    """
    objects: list of (obj_id, name, mesh)
    items:   list of (obj_id, tx, ty, tz)
    """
    res_blocks = []
    for obj_id, name, mesh in objects:
        v_xml = "\n".join(
            f'          <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}" />'
            for (x, y, z) in mesh.verts
        )
        t_xml = "\n".join(
            f'          <triangle v1="{i0}" v2="{i1}" v3="{i2}" />'
            for (i0, i1, i2) in mesh.tris
        )
        res_blocks.append(f'''    <object id="{obj_id}" name="{name}" type="model">
      <mesh>
        <vertices>
{v_xml}
        </vertices>
        <triangles>
{t_xml}
        </triangles>
      </mesh>
    </object>''')

    items_xml = "\n".join(
        f'    <item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {tx:.3f} {ty:.3f} {tz:.3f}" />'
        for (oid, tx, ty, tz) in items
    )

    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">{title}</metadata>
  <metadata name="Application">Parametric Rookz v3 Generator</metadata>
  <resources>
{chr(10).join(res_blocks)}
  </resources>
  <build>
{items_xml}
  </build>
</model>
'''
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
</Types>
'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
</Relationships>
'''
    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)


# ==============================================================================
# 5. PURE-PYTHON STUDIO RENDERER & ENGINEERING CUTAWAY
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


def flip_mesh_z(mesh, z_mirror):
    """Returns a copy of `mesh` rotated 180 deg around X (flipped upside-down at z_mirror)."""
    m = Mesh()
    for (x, y, z) in mesh.verts:
        m.verts.append((x, -y, z_mirror - z))
    m.tris = list(mesh.tris)
    return m


def build_cylinder_mesh(radius, height, n_seg=48):
    m = Mesh()
    r0 = [m.add_vertex(radius * math.cos(2 * math.pi * k / n_seg),
                       radius * math.sin(2 * math.pi * k / n_seg), 0.0) for k in range(n_seg)]
    r1 = [m.add_vertex(radius * math.cos(2 * math.pi * k / n_seg),
                       radius * math.sin(2 * math.pi * k / n_seg), height) for k in range(n_seg)]
    c0 = m.add_vertex(0.0, 0.0, 0.0)
    c1 = m.add_vertex(0.0, 0.0, height)
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        m.add_quad(r0[k], r0[kn], r1[kn], r1[k])
        m.add_tri(r0[kn], r0[k], c0)
        m.add_tri(r1[k], r1[kn], c1)
    return m


def render_meshes_png(
    filepath,
    mesh_instances,
    width=960,
    height=700,
    yaw_deg=34.0,
    pitch_deg=24.0,
    bg_rgb=(14, 21, 38),
    padding=0.84,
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
        r = int(bg_rgb[0] * (1.0 - 0.30 * t))
        g = int(bg_rgb[1] * (1.0 - 0.30 * t))
        b = int(bg_rgb[2] * (1.0 - 0.25 * t))
        row_start = y * width * 3
        for x in range(width):
            p = row_start + x * 3
            fb[p] = r; fb[p + 1] = g; fb[p + 2] = b

    zbuf = [-1e9] * (width * height)

    def norm3(a, b, c):
        l = math.sqrt(a * a + b * b + c * c)
        return (a / l, b / l, c / l)

    L1 = norm3(0.42, 0.68, 0.60)
    L2 = norm3(-0.72, 0.22, 0.42)
    L3 = norm3(0.10, -0.58, 0.35)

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
            nz = ux * wy - uy * vx if False else (ux * wy - uy * wx)
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nl < 1e-12:
                continue
            nx /= nl; ny /= nl; nz /= nl
            snx, sny, snz = xform_n(nx, ny, nz)

            d1 = max(0.0, snx * L1[0] + sny * L1[1] + snz * L1[2])
            d2 = max(0.0, snx * L2[0] + sny * L2[1] + snz * L2[2])
            d3 = max(0.0, snx * L3[0] + sny * L3[1] + snz * L3[2])
            hx, hy, hz = norm3(L1[0], L1[1], L1[2] + 1.0)
            spec = max(0.0, snx * hx + sny * hy + snz * hz) ** 32

            shade = 0.24 + 0.68 * d1 + 0.22 * d2 + 0.12 * d3
            cr = min(255, int(br * shade + 56 * spec))
            cg = min(255, int(bg * shade + 56 * spec))
            cb = min(255, int(bb * shade + 60 * spec))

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


def render_v3_cross_section_png(filepath, bore_diameter=BORE_DEFAULT_ID, width=1040, height=620):
    """
    3-panel engineering cutaway:
      LEFT:   XY Cross-section of Round Head (12.80 mm circle) overlaid with Squareish Waist (7.80 mm)
      CENTER: Full XZ Cutaway of Assembled Rookz v3 (Body + 2x 7.96mm N52 magnets + 2x Snap Caps)
      RIGHT:  3x Zoomed Detail of Bottom Snap-Cap Joint (45-deg seat, zero-stress bead in groove, 1.0 mm spin face)
    """
    fb = bytearray(width * height * 3)
    bg_c = (15, 23, 42)
    for i in range(0, len(fb), 3):
        fb[i], fb[i + 1], fb[i + 2] = bg_c

    def set_px(x, y, rgb):
        if 0 <= x < width and 0 <= y < height:
            p = (y * width + x) * 3
            fb[p], fb[p + 1], fb[p + 2] = rgb

    def fill_circle(cx, cy, r, rgb):
        r2 = r * r
        for y in range(max(0, int(cy - r - 1)), min(height, int(cy + r + 2))):
            for x in range(max(0, int(cx - r - 1)), min(width, int(cx + r + 2))):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r2:
                    set_px(x, y, rgb)

    def fill_squircle(cx, cy, hw, cr, rgb):
        for y in range(max(0, int(cy - hw - 1)), min(height, int(cy + hw + 2))):
            dy = abs(y - cy) - (hw - cr)
            for x in range(max(0, int(cx - hw - 1)), min(width, int(cx + hw + 2))):
                dx = abs(x - cx) - (hw - cr)
                if dx <= 0 and dy <= 0:
                    set_px(x, y, rgb)
                elif dx > 0 and dy <= 0:
                    if dx <= cr: set_px(x, y, rgb)
                elif dy > 0 and dx <= 0:
                    if dy <= cr: set_px(x, y, rgb)
                else:
                    if dx * dx + dy * dy <= cr * cr: set_px(x, y, rgb)

    # Colors (Hart Midnight Neon engineering palette!)
    body_c = (59, 130, 246)      # Cobalt blue body
    body_edge = (96, 165, 250)
    cap_c = (0, 217, 255)        # Electric cyan snap caps
    cap_edge = (165, 243, 252)
    waist_c = (255, 42, 133)     # Hot magenta waist silhouette overlay
    air_c = (24, 34, 58)
    mag_n = (239, 68, 68)        # Red = North half
    mag_s = (56, 189, 248)       # Light blue = South half
    mag_rim = (203, 213, 225)    # Nickel plating

    # --- PANEL 1 (LEFT): XY Cross-Section (Circular Head vs Squareish Waist + 7.96mm Magnet) ---
    cx1, cy1 = 190, 310
    s1 = 21.0  # px/mm
    fill_circle(cx1, cy1, HEAD_R * s1 + 2, body_edge)
    fill_circle(cx1, cy1, HEAD_R * s1, body_c)
    # Dashed/solid spigot circle reference
    fill_circle(cx1, cy1, SPIGOT_R * s1, (40, 96, 195))
    # Bore + Magnet
    fill_circle(cx1, cy1, (bore_diameter / 2.0) * s1, air_c)
    fill_circle(cx1, cy1, (MAG_OD / 2.0) * s1, mag_rim)
    fill_circle(cx1, cy1, (MAG_OD / 2.0 - 0.35) * s1, mag_n)
    # Overlay squareish waist outline (7.80 mm, R=1.90) in bright magenta ring!
    hw_w = (WAIST_MIN_W / 2.0) * s1
    cr_w = WAIST_CORNER_R * s1
    for y in range(int(cy1 - hw_w - 4), int(cy1 + hw_w + 5)):
        for x in range(int(cx1 - hw_w - 4), int(cx1 + hw_w + 5)):
            dx = abs(x - cx1) - (hw_w - cr_w)
            dy = abs(y - cy1) - (hw_w - cr_w)
            if dx <= 0 and dy <= 0:
                d = max(dx, dy) - cr_w
            elif dx > 0 and dy <= 0:
                d = dx - cr_w
            elif dy > 0 and dx <= 0:
                d = dy - cr_w
            else:
                d = math.sqrt(dx * dx + dy * dy) - cr_w
            if abs(d) <= 1.8:
                set_px(x, y, waist_c)

    # Helper to classify any (r_abs, z_asm) point in the assembled XZ plane
    bore_r = bore_diameter / 2.0
    mag_r = MAG_OD / 2.0
    bot_stop = CAP_FACE_THICK + MAG_LEN + MAG_AXIAL_CLEAR
    bot_cone_start = bot_stop - (bore_r - mag_r)
    bot_cone_apex = bot_cone_start + bore_r
    top_floor = TOTAL_LENGTH - bot_stop

    bot_spig = spigot_profile_points_bottom()
    # Cap inner profile (MedSnap 0.08)
    bead_r = SPIGOT_R - 0.08
    b_prot = CAP_ID_R - bead_r
    b_half = CAP_BEAD_FLAT_H / 2.0
    z_b0, z_b1 = GROOVE_Z_CENTER - b_half - b_prot, GROOVE_Z_CENTER - b_half
    z_b2, z_b3 = GROOVE_Z_CENTER + b_half, GROOVE_Z_CENTER + b_half + b_prot
    cone_off = (HEAD_R - SEAM_CHAMFER) - CAP_SEAM_Z - SEAT_CONE_CLEAR
    z_seat_bot = CAP_ID_R - cone_off
    r_seat_top = CAP_SEAM_Z + cone_off

    def interp_polyline(pts, z):
        if z < pts[0][0] or z > pts[-1][0]:
            return None
        for i in range(len(pts) - 1):
            z0, r0 = pts[i]
            z1, r1 = pts[i + 1]
            if z0 <= z <= z1:
                if abs(z1 - z0) < 1e-9:
                    return max(r0, r1)
                return r0 + (r1 - r0) * ((z - z0) / (z1 - z0))
        return None

    cap_in_pts = [
        (CAP_FACE_THICK, CAP_ID_R), (z_b0, CAP_ID_R), (z_b1, bead_r),
        (z_b2, bead_r), (z_b3, CAP_ID_R), (z_seat_bot, CAP_ID_R),
        (CAP_SEAM_Z, r_seat_top),
    ]
    cap_out_pts = []
    flat_r = HEAD_R - CAP_CROWN_R_INSET
    for k in range(13):
        t = k / 12.0
        s = 0.60 * t + 0.40 * math.sin(0.5 * math.pi * t)
        cap_out_pts.append((CAP_CROWN_H * t, flat_r + (HEAD_R - flat_r) * s))
    cap_out_pts.append((CAP_SEAM_Z - SEAM_CHAMFER, HEAD_R))
    cap_out_pts.append((CAP_SEAM_Z, HEAD_R - SEAM_CHAMFER))

    def classify_xz(r_abs, z_asm):
        if z_asm < 0.0 or z_asm > TOTAL_LENGTH:
            return None
        # Check Bottom Cap & Top Cap
        for z_local in (z_asm, TOTAL_LENGTH - z_asm):
            if 0.0 <= z_local <= CAP_SEAM_Z:
                ro = interp_polyline(cap_out_pts, z_local)
                if ro is not None and r_abs <= ro:
                    if z_local <= CAP_FACE_THICK:
                        return cap_c
                    ri = interp_polyline(cap_in_pts, z_local)
                    if ri is not None and r_abs >= ri:
                        return cap_c
        # Check Bottom Magnet (South down, North up)
        if CAP_FACE_THICK <= z_asm <= CAP_FACE_THICK + MAG_LEN and r_abs <= mag_r:
            return mag_s if z_asm < CAP_FACE_THICK + MAG_LEN / 2.0 else mag_n
        # Check Top Magnet (South down, North up -> series alignment!)
        if TOTAL_LENGTH - CAP_FACE_THICK - MAG_LEN <= z_asm <= TOTAL_LENGTH - CAP_FACE_THICK and r_abs <= mag_r:
            return mag_s if z_asm < TOTAL_LENGTH - CAP_FACE_THICK - MAG_LEN / 2.0 else mag_n
        # Check Body
        if SPIGOT_TIP_Z <= z_asm <= TOTAL_LENGTH - SPIGOT_TIP_Z:
            # Outer boundary
            z_sym = min(z_asm, TOTAL_LENGTH - z_asm)
            if z_sym <= CAP_SEAM_Z + SEAM_CHAMFER:
                ro = interp_polyline(bot_spig, z_sym)
            else:
                ro, _ = body_outer_profile_at_z_asm(z_asm)
            if ro is not None and r_abs <= ro:
                # Carve bottom bore + 45-deg cone
                if z_asm <= bot_cone_start and r_abs < bore_r:
                    return air_c
                if bot_cone_start < z_asm <= bot_cone_apex:
                    rc = bore_r * (1.0 - (z_asm - bot_cone_start) / bore_r)
                    if r_abs < rc:
                        return air_c
                # Carve top bore + dimple
                if z_asm >= top_floor and r_abs < bore_r:
                    return air_c
                if top_floor - NORTH_DIMPLE_D <= z_asm < top_floor and r_abs < NORTH_DIMPLE_R:
                    return air_c
                return body_c
        return None

    # --- PANEL 2 (CENTER): Full Assembled XZ Cutaway ---
    cx2, cy2 = 475, 310
    s2 = 11.8  # px/mm (44 mm -> 519 px tall!)
    for py in range(40, height - 40):
        z_asm = TOTAL_LENGTH / 2.0 + (cy2 - py) / s2
        for px in range(cx2 - 90, cx2 + 91):
            r_abs = abs(px - cx2) / s2
            c = classify_xz(r_abs, z_asm)
            if c is not None:
                set_px(px, py, c)

    # --- PANEL 3 (RIGHT): 2.8x Zoomed Bottom Snap-Cap & Magnet Joint Detail ---
    cx3, y_bot3 = 815, 565
    s3 = 32.5  # px/mm (12.8 mm OD -> 416 px wide -> fits cleanly inside [607, 1023]!)
    for py in range(45, y_bot3 + 5):
        z_asm = (y_bot3 - py) / s3
        for px in range(cx3 - 215, cx3 + 216):
            r_abs = abs(px - cx3) / s3
            c = classify_xz(r_abs, z_asm)
            if c is not None:
                set_px(px, py, c)

    # Subtle panel divider hairlines
    for x_div in (365, 585):
        for y in range(30, height - 30):
            set_px(x_div, y, (38, 56, 92))

    write_png(filepath, width, height, fb)


# ==============================================================================
# MAIN ENTRYPOINT
# ==============================================================================
def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print("=" * 72)
    print("Stimara Rookz v3 — Round Spin Ends + PLA Snap-On Caps (7.96x7.96 N52)")
    print("=" * 72)

    # 1. Build & verify main bodies (8.24 mm default verified fit + 8.16 mm backup)
    body_824 = build_rookz_v3_body(BORE_DEFAULT_ID)
    body_824.verify_watertight("Rookz_v3_Body_8.24mm")
    body_824.write_binary_stl(os.path.join(out_dir, "Stimara_Rookz_v3_Body_8.24mm.stl"))

    body_816 = build_rookz_v3_body(BORE_SNUG_ID)
    body_816.verify_watertight("Rookz_v3_Body_8.16mm")
    body_816.write_binary_stl(os.path.join(out_dir, "Stimara_Rookz_v3_Body_8.16mm.stl"))

    # 2. Build & verify all 3 PLA snap-cap variants (Cap A_EasySnap confirmed!)
    caps = {}
    for key, cfg in SNAP_PRESETS.items():
        cap = build_rookz_v3_cap(interference=cfg["interference"], id_ring_r=cfg["id_ring_r"])
        cap.verify_watertight(f"Rookz_v3_Cap_{key}")
        cap.write_binary_stl(os.path.join(out_dir, f"Stimara_Rookz_v3_Cap_{key}.stl"))
        caps[key] = cap

    # 3. Build & verify Quick 10-Minute Fit-Test Kit
    stub = build_fittest_spigot_stub(BORE_DEFAULT_ID)
    stub.verify_watertight("FitTest_Spigot_Stub_8.24mm")
    stub.write_binary_stl(os.path.join(out_dir, "FitTest_Spigot_Stub_8.24mm.stl"))

    strip = build_fittest_magnet_strip((8.08, 8.16, 8.24))
    strip.verify_watertight("FitTest_MagnetBore_Strip")
    strip.write_binary_stl(os.path.join(out_dir, "FitTest_MagnetBore_Strip_8.08_8.16_8.24mm.stl"))

    # Export combined Fit-Test Kit 3MF plate for Snapmaker U1
    write_multi_3mf(
        objects=[
            (1, "FitTest_MagnetBore_Strip_8.08_8.16_8.24", strip),
            (2, "FitTest_Spigot_Stub_8.24", stub),
            (3, "FitTest_Cap_A_EasySnap_0.03", caps["A_EasySnap"]),
            (4, "FitTest_Cap_B_MedSnap_0.08", caps["B_MedSnap"]),
            (5, "FitTest_Cap_C_FirmSnap_0.13", caps["C_FirmSnap"]),
        ],
        items=[
            (1, -19.5, -18.0, 0.0),
            (2, -24.0,  10.0, 0.0),
            (3,  -6.0,  10.0, 0.0),
            (4,  11.0,  10.0, 0.0),
            (5,  28.0,  10.0, 0.0),
        ],
        filepath=os.path.join(out_dir, "Rookz_v3_FitTest_Kit_SnapmakerU1.3mf"),
        title="Stimara Rookz v3 10-Min Fit-Test Kit (Snapmaker U1 PLA)",
    )

    # 4A. Export Full 8-Pack 4-Color Snapmaker U1 Plate (8.24mm Bore + Cap A, 2 per color T1..T4!)
    write_u1_4color_8pack_3mf(
        body_824,
        caps["A_EasySnap"],
        os.path.join(out_dir, "Stimara_Rookz_v3_8Pack_4Color_8.24mm_CapA_SnapmakerU1.3mf"),
    )

    # 4B. Export Single-Color 2-Pack Plate (2 Bodies + 4 Caps — zero-toolchange option: print 4x!)
    write_multi_3mf(
        objects=[
            (1, "Rookz_v3_Body_8.24mm", body_824),
            (2, "Rookz_v3_Cap_A_EasySnap", caps["A_EasySnap"]),
        ],
        items=[
            (1, -12.0,  11.0, 0.0),
            (1,  12.0,  11.0, 0.0),
            (2, -24.0, -11.0, 0.0),
            (2,  -8.0, -11.0, 0.0),
            (2,   8.0, -11.0, 0.0),
            (2,  24.0, -11.0, 0.0),
        ],
        filepath=os.path.join(out_dir, "Stimara_Rookz_v3_2Pack_SingleColor_8.24mm_CapA.3mf"),
        title="Stimara Rookz v3 Single-Color 2-Pack (2 Bodies + 4 Caps, 8.24mm + Cap A)",
    )

    # 4C. Update 4-Pack Plate to confirmed 8.24mm + Cap A as well
    write_multi_3mf(
        objects=[
            (1, "Rookz_v3_Body_8.24mm", body_824),
            (2, "Rookz_v3_Cap_A_North", caps["A_EasySnap"]),
            (3, "Rookz_v3_Cap_A_South", caps["A_EasySnap"]),
        ],
        items=[
            (1, -24.0, -11.0, 0.0),
            (1,  -4.0, -11.0, 0.0),
            (1, -24.0,  11.0, 0.0),
            (1,  -4.0,  11.0, 0.0),
            (2,  16.0,  11.0, 0.0),
            (2,  32.0,  11.0, 0.0),
            (2,  48.0,  11.0, 0.0),
            (2,  64.0,  11.0, 0.0),
            (3,  16.0, -11.0, 0.0),
            (3,  32.0, -11.0, 0.0),
            (3,  48.0, -11.0, 0.0),
            (3,  64.0, -11.0, 0.0),
        ],
        filepath=os.path.join(out_dir, "Stimara_Rookz_v3_4Pack_Plate_SnapmakerU1.3mf"),
        title="Stimara Rookz v3 4-Pack Plate (8.24mm + Cap A)",
    )

    # 5. Render Studio PNG Previews (Showing Allen's 8-Pack in Black + 3 Blues!)
    print("\nRendering previews...")
    cap_a = caps["A_EasySnap"]
    cap_top_flipped = flip_mesh_z(cap_a, TOTAL_LENGTH)

    # Preview 1: 8-Pack Assembled (2x Black, 2x Cobalt Blue, 2x Electric Cyan, 2x Hot Magenta!)
    set_colors = [
        (32, 38, 52),     # T1: Black / Midnight
        (37, 99, 235),    # T2: Cobalt Blue
        (0, 217, 255),    # T3: Electric Cyan
        (255, 42, 133),   # T4: Hot Magenta (#FF2A85)
    ]
    assembled_8pack = []
    pitch_xy = HEAD_OD + 0.30
    for col_i, rgb in enumerate(set_colors):
        ox = (col_i - 1.5) * pitch_xy
        for row_i in range(2):
            oy = (row_i - 0.5) * pitch_xy
            assembled_8pack.append((body_824, (ox, oy, SPIGOT_TIP_Z), rgb))
            assembled_8pack.append((cap_a, (ox, oy, 0.0), rgb))
            assembled_8pack.append((cap_top_flipped, (ox, oy, 0.0), rgb))
    render_meshes_png(
        os.path.join(out_dir, "Preview_v3_4Pack_Assembled.png"),
        assembled_8pack,
        width=960, height=700, yaw_deg=30.0, pitch_deg=24.0,
    )

    # Preview 2: Exploded Assembly (Body + 2x N52 Barrels + 2x Snap Caps)
    mag_half_s = build_cylinder_mesh(MAG_OD / 2.0, MAG_LEN / 2.0)
    mag_half_n = build_cylinder_mesh(MAG_OD / 2.0, MAG_LEN / 2.0)
    exploded = [
        (cap_a,           (-13.0, 0.0, -16.0),             (0, 212, 248)),
        (mag_half_s,      (-13.0, 0.0,  -8.0),             (70, 175, 245)),
        (mag_half_n,      (-13.0, 0.0,  -8.0 + MAG_LEN/2), (235, 72, 72)),
        (body_824,        (-13.0, 0.0, SPIGOT_TIP_Z),      (48, 118, 232)),
        (mag_half_s,      (-13.0, 0.0,  44.0),             (70, 175, 245)),
        (mag_half_n,      (-13.0, 0.0,  44.0 + MAG_LEN/2), (235, 72, 72)),
        (cap_top_flipped, (-13.0, 0.0,  16.0),             (0, 212, 248)),
        (body_824,        ( 13.0, 0.0, SPIGOT_TIP_Z),      (48, 118, 232)),
        (cap_a,           ( 13.0, 0.0, 0.0),               (0, 212, 248)),
        (cap_top_flipped, ( 13.0, 0.0, 0.0),               (0, 212, 248)),
    ]
    render_meshes_png(
        os.path.join(out_dir, "Preview_v3_Exploded_Assembly.png"),
        exploded,
        width=920, height=760, yaw_deg=28.0, pitch_deg=18.0,
    )

    # Preview 3: Engineering Cross-Section & Snap-Fit Zoom Detail
    render_v3_cross_section_png(
        os.path.join(out_dir, "Preview_v3_CrossSection_SnapFit.png"),
        bore_diameter=BORE_DEFAULT_ID,
    )

    # Preview 4: Fit-Test Kit Plate Layout
    fittest_scene = [
        (strip,              (-19.5, -18.0, 0.0), (59, 130, 246)),
        (stub,               (-24.0,  10.0, 0.0), (59, 130, 246)),
        (caps["A_EasySnap"], ( -6.0,  10.0, 0.0), (0, 217, 255)),
        (caps["B_MedSnap"],  ( 11.0,  10.0, 0.0), (168, 85, 247)),
        (caps["C_FirmSnap"], ( 28.0,  10.0, 0.0), (255, 42, 133)),
    ]
    render_meshes_png(
        os.path.join(out_dir, "Preview_v3_FitTest_Kit.png"),
        fittest_scene,
        width=920, height=620, yaw_deg=26.0, pitch_deg=34.0,
    )

    print("\nAll Rookz v3 STL, 3MF, and PNG files generated & verified successfully!")


if __name__ == "__main__":
    main()
