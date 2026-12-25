"""
Parametric 3D-Printable Stimara Rookz v2 — Stacked-End Configuration (5x 8x2mm per end)
========================================================================================
Uses a stack of 5x (8x2mm) neodymium disc magnets (8x10mm cylinder stack) recessed
into EACH end — eliminating side pockets entirely for:
  - Sleeker, slimmer heads (11.2 mm wide vs 15.6 mm in v1)
  - Thin 1.50 mm outer head walls for strong side-to-side magnetic snapping
  - Smooth, continuous Stimara Rookz side faces
  - Faster, zero-repulsion assembly (just drop 1 stack of 5 magnets into each end!)
  - Self-supporting 45-deg conical ceiling inside the bottom pocket (zero bridging!)

Zero external dependencies (Python 3 standard library only).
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
TOTAL_LENGTH = 44.0          # mm (Z from 0 to 44.0 mm — tuned for 8.75 mm 5-magnet stack)
HEAD_WIDTH = 11.2            # mm (slimmer rounded-square head -> 1.50 mm side walls!)
HEAD_CORNER_R = 2.4          # mm (smooth squircle corners, 6.4 mm flat side pads)
END_WIDTH = 10.2             # mm (flat top & bottom cap width)
END_CORNER_R = 2.0           # mm (corner radius on top & bottom caps)
WAIST_MIN_WIDTH = 7.8        # mm (slender ergonomic hourglass waist at Z = 22 mm)
WAIST_SHOULDER_WIDTH = 8.4   # mm (waist width just before shoulder flare)
WAIST_CORNER_R = 2.6         # mm (rounded waist grip)

# Z milestones (symmetric around Z = 22.0 mm)
Z_CROWN = 0.9                # sleek top/bottom crown bevel height
Z_HEAD_END = 10.2            # end of flat head band (covers entire 8.95 mm magnet bore)
Z_FLARE_END = 15.2           # end of smooth S-curve shoulder flare (5.0 mm sweep)

# Stacked Magnet Pockets (measured 5x 8x2mm stack = 8.75 mm tall per end)
MAGNET_DIAMETER = 8.0        # mm nominal magnet OD
STACK_HEIGHT = 8.75          # mm (measured height of 5 stacked magnets = 1.75 mm each)
RECESS_MARGIN = 0.20         # mm protective micro-recess so plastic rim takes end impact
POCKET_CHAMFER = 0.30        # mm (45-deg lead-in chamfer around mouth)
NORTH_DIMPLE_R = 0.85        # mm (small floor dimple on top/North pocket = polarity cue + glue well)
NORTH_DIMPLE_D = 0.35        # mm

# Mesh resolution
N_FACE_EDGE = 16             # segments per flat face (64 + 40 = 104 perimeter verts per ring)
N_CORNER = 10                # segments per rounded corner arc
N_CROWN_Z = 5                # Z steps for end crown bevel
N_HEAD_Z = 10                # Z steps for flat head band
N_FLARE_Z = 14               # Z steps for smooth S-curve flare
N_WAIST_Z = 14               # Z steps for concave hourglass waist
N_BORE_Z = 8                 # Z steps along cylindrical magnet bore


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
            header = b"Stimara Rookz v2 Stacked-End 5x(8x2mm) STL - Watertight Manifold"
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
# GEOMETRY HELPERS
# ==============================================================================
def squircle_ring_points(half_w, corner_r, n_flat=N_FACE_EDGE, n_corner=N_CORNER):
    f = half_w - corner_r
    assert f > 0, "corner_r must be smaller than half_w"
    pts = []
    # +X flat
    for i in range(n_flat):
        t = i / n_flat
        pts.append((half_w, -f + 2.0 * f * t))
    # +X/+Y corner
    for i in range(n_corner):
        ang = 0.5 * math.pi * (i / n_corner)
        pts.append((f + corner_r * math.cos(ang), f + corner_r * math.sin(ang)))
    # +Y flat
    for i in range(n_flat):
        t = i / n_flat
        pts.append((f - 2.0 * f * t, half_w))
    # -X/+Y corner
    for i in range(n_corner):
        ang = 0.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-f + corner_r * math.cos(ang), f + corner_r * math.sin(ang)))
    # -X flat
    for i in range(n_flat):
        t = i / n_flat
        pts.append((-half_w, f - 2.0 * f * t))
    # -X/-Y corner
    for i in range(n_corner):
        ang = math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-f + corner_r * math.cos(ang), -f + corner_r * math.sin(ang)))
    # -Y flat
    for i in range(n_flat):
        t = i / n_flat
        pts.append((-f + 2.0 * f * t, -half_w))
    # +X/-Y corner
    for i in range(n_corner):
        ang = 1.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((f + corner_r * math.cos(ang), -f + corner_r * math.sin(ang)))
    return pts


def add_loft_between_rings(mesh, ring_bot, ring_top):
    n = len(ring_bot)
    assert len(ring_top) == n
    for i in range(n):
        j = (i + 1) % n
        mesh.add_quad(ring_bot[i], ring_bot[j], ring_top[j], ring_top[i])


def cosine_ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


def build_deep_end_pocket_cap(
    mesh,
    z_plane,
    half_w,
    corner_r,
    outward_z_sign,
    pocket_r,
    cyl_depth,
    chamfer=POCKET_CHAMFER,
    conical_roof=False,
    center_dimple=False,
):
    """
    Builds the top (+1) or bottom (-1) rounded-square end cap with a deep cylindrical
    bore for a stack of 5x (8x2mm) magnets.
      - If conical_roof=True (used on the bottom print face Z=0): caps the bore with a
        45-deg self-supporting conical dome so NO horizontal bridging occurs AND the
        outer rim of the 8.0 mm magnet seats cleanly at z = cyl_depth + (pocket_r - 4.0)!
      - If center_dimple=True (used on the top/North end): puts a small center dimple
        on the flat floor as both a polarity cue and a CA glue well.
    """
    outer_pts = squircle_ring_points(half_w, corner_r, N_FACE_EDGE, N_CORNER)
    n_tot = len(outer_pts)

    if outward_z_sign < 0:
        outer_pts = list(reversed(outer_pts))

    d_sign = -outward_z_sign  # inward direction (+1 for bottom cap, -1 for top cap)

    ring_outer = [mesh.add_vertex(x, y, z_plane) for (x, y) in outer_pts]
    angles = [math.atan2(y, x) for (x, y) in outer_pts]
    dirs = [(math.cos(a), math.sin(a)) for a in angles]

    ring_ch_top = [
        mesh.add_vertex((pocket_r + chamfer) * cx, (pocket_r + chamfer) * cy, z_plane)
        for (cx, cy) in dirs
    ]
    ring_ch_bot = [
        mesh.add_vertex(pocket_r * cx, pocket_r * cy, z_plane + d_sign * chamfer)
        for (cx, cy) in dirs
    ]

    # Outer cap -> chamfer -> bore entrance
    for i in range(n_tot):
        j = (i + 1) % n_tot
        mesh.add_quad(ring_outer[i], ring_outer[j], ring_ch_top[j], ring_ch_top[i])
        mesh.add_quad(ring_ch_top[i], ring_ch_top[j], ring_ch_bot[j], ring_ch_bot[i])

    # Deep cylindrical bore wall (subdivided along Z for clean shading/triangulation)
    prev_ring = ring_ch_bot
    for kz in range(1, N_BORE_Z + 1):
        depth = chamfer + (cyl_depth - chamfer) * (kz / N_BORE_Z)
        cur_ring = [
            mesh.add_vertex(pocket_r * cx, pocket_r * cy, z_plane + d_sign * depth)
            for (cx, cy) in dirs
        ]
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_quad(prev_ring[i], prev_ring[j], cur_ring[j], cur_ring[i])
        prev_ring = cur_ring

    if conical_roof:
        # Self-supporting 45-degree conical ceiling: tapers linearly from pocket_r to 0
        # over height = pocket_r (exact 45-deg overhang, zero bridging!)
        n_cone = 6
        for kc in range(1, n_cone):
            t = kc / n_cone
            r_cur = pocket_r * (1.0 - t)
            d_cur = cyl_depth + pocket_r * t
            cur_ring = [
                mesh.add_vertex(r_cur * cx, r_cur * cy, z_plane + d_sign * d_cur)
                for (cx, cy) in dirs
            ]
            for i in range(n_tot):
                j = (i + 1) % n_tot
                mesh.add_quad(prev_ring[i], prev_ring[j], cur_ring[j], cur_ring[i])
            prev_ring = cur_ring
        apex_v = mesh.add_vertex(0.0, 0.0, z_plane + d_sign * (cyl_depth + pocket_r))
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_tri(prev_ring[i], prev_ring[j], apex_v)
    elif center_dimple:
        ring_dimp_top = [
            mesh.add_vertex(NORTH_DIMPLE_R * cx, NORTH_DIMPLE_R * cy, z_plane + d_sign * cyl_depth)
            for (cx, cy) in dirs
        ]
        ring_dimp_bot = [
            mesh.add_vertex(
                NORTH_DIMPLE_R * cx,
                NORTH_DIMPLE_R * cy,
                z_plane + d_sign * (cyl_depth + NORTH_DIMPLE_D),
            )
            for (cx, cy) in dirs
        ]
        center_v = mesh.add_vertex(0.0, 0.0, z_plane + d_sign * (cyl_depth + NORTH_DIMPLE_D))
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_quad(prev_ring[i], prev_ring[j], ring_dimp_top[j], ring_dimp_top[i])
            mesh.add_quad(ring_dimp_top[i], ring_dimp_top[j], ring_dimp_bot[j], ring_dimp_bot[i])
            mesh.add_tri(ring_dimp_bot[i], ring_dimp_bot[j], center_v)
    else:
        center_v = mesh.add_vertex(0.0, 0.0, z_plane + d_sign * cyl_depth)
        for i in range(n_tot):
            j = (i + 1) % n_tot
            mesh.add_tri(prev_ring[i], prev_ring[j], center_v)


# ==============================================================================
# STIMARA ROOKZ v2 MESH BUILDER (SMOOTH SIDES + 5-STACK END BORES)
# ==============================================================================
def profile_at_z(z):
    """Returns (width, corner_radius) of the Rookz v2 outer silhouette at height z."""
    if z < Z_CROWN:
        t = z / Z_CROWN
        s = 0.55 * t + 0.45 * math.sin(0.5 * math.pi * t)
        w = END_WIDTH + (HEAD_WIDTH - END_WIDTH) * s
        cr = END_CORNER_R + (HEAD_CORNER_R - END_CORNER_R) * s
        return w, cr
    elif z <= Z_HEAD_END:
        return HEAD_WIDTH, HEAD_CORNER_R
    elif z <= Z_FLARE_END:
        t = (z - Z_HEAD_END) / (Z_FLARE_END - Z_HEAD_END)
        s = cosine_ease(t)
        w = HEAD_WIDTH + (WAIST_SHOULDER_WIDTH - HEAD_WIDTH) * s
        cr = HEAD_CORNER_R + (WAIST_CORNER_R - HEAD_CORNER_R) * s
        return w, cr
    elif z <= TOTAL_LENGTH - Z_FLARE_END:
        t = (z - Z_FLARE_END) / (TOTAL_LENGTH - 2.0 * Z_FLARE_END)
        dip = math.sin(math.pi * t)
        w = WAIST_SHOULDER_WIDTH - (WAIST_SHOULDER_WIDTH - WAIST_MIN_WIDTH) * (dip * dip)
        return w, WAIST_CORNER_R
    elif z <= TOTAL_LENGTH - Z_HEAD_END:
        t = (z - (TOTAL_LENGTH - Z_FLARE_END)) / (Z_FLARE_END - Z_HEAD_END)
        s = cosine_ease(t)
        w = WAIST_SHOULDER_WIDTH + (HEAD_WIDTH - WAIST_SHOULDER_WIDTH) * s
        cr = WAIST_CORNER_R + (HEAD_CORNER_R - WAIST_CORNER_R) * s
        return w, cr
    elif z <= TOTAL_LENGTH - Z_CROWN:
        return HEAD_WIDTH, HEAD_CORNER_R
    else:
        tm = (TOTAL_LENGTH - z) / Z_CROWN
        s = 0.55 * tm + 0.45 * math.sin(0.5 * math.pi * tm)
        w = END_WIDTH + (HEAD_WIDTH - END_WIDTH) * s
        cr = END_CORNER_R + (HEAD_CORNER_R - END_CORNER_R) * s
        return w, cr


def build_rookz_v2_mesh(pocket_diameter=8.20):
    pocket_r = pocket_diameter / 2.0
    mag_r = MAGNET_DIAMETER / 2.0
    mesh = Mesh()

    # Exact target seating depth = STACK_HEIGHT + RECESS_MARGIN (10.20 mm)
    target_seat_depth = STACK_HEIGHT + RECESS_MARGIN
    # For bottom conical roof: 8.0mm magnet outer rim contacts 45-deg cone at:
    #   z_contact = bot_cyl_depth + (pocket_r - mag_r)
    # Solve so z_contact == target_seat_depth!
    bot_cyl_depth = target_seat_depth - (pocket_r - mag_r)
    top_cyl_depth = target_seat_depth

    # Wall thickness & geometric safety checks
    min_side_wall = (HEAD_WIDTH / 2.0) - pocket_r
    assert min_side_wall >= 1.30, f"Side wall too thin ({min_side_wall:.2f} mm)!"
    # Check conical roof clearance along Z
    for k in range(20):
        t = k / 19.0
        zc = bot_cyl_depth + pocket_r * t
        rc = pocket_r * (1.0 - t)
        w_outer, _ = profile_at_z(zc)
        wall = (w_outer / 2.0) - rc
        assert wall >= 1.30, f"Cone wall too thin at z={zc:.2f}: wall={wall:.2f} mm"
    # Check end-cap flat rim outside chamfered mouth
    end_rim = (END_WIDTH / 2.0) - (pocket_r + POCKET_CHAMFER)
    assert end_rim >= 0.50, f"End cap rim too thin ({end_rim:.2f} mm)!"

    print(f"  [SPEC] Pocket Ø={pocket_diameter:.2f}mm | Side wall={min_side_wall:.2f}mm | "
          f"End rim={end_rim:.2f}mm | Bot cone stop={bot_cyl_depth + (pocket_r - mag_r):.2f}mm")

    # 1. Bottom End Cap + Deep Conical-Roof Bore (Z = 0, South end)
    build_deep_end_pocket_cap(
        mesh,
        z_plane=0.0,
        half_w=END_WIDTH / 2.0,
        corner_r=END_CORNER_R,
        outward_z_sign=-1,
        pocket_r=pocket_r,
        cyl_depth=bot_cyl_depth,
        chamfer=POCKET_CHAMFER,
        conical_roof=True,
        center_dimple=False,
    )

    # 2. Continuous Outer Loft from Z = 0 to Z = TOTAL_LENGTH
    z_samples = []
    # Bottom crown
    for k in range(N_CROWN_Z):
        z_samples.append(Z_CROWN * (k / N_CROWN_Z))
    # Bottom head
    for k in range(N_HEAD_Z):
        z_samples.append(Z_CROWN + (Z_HEAD_END - Z_CROWN) * (k / N_HEAD_Z))
    # Bottom flare
    for k in range(N_FLARE_Z):
        z_samples.append(Z_HEAD_END + (Z_FLARE_END - Z_HEAD_END) * (k / N_FLARE_Z))
    # Waist
    z_w0, z_w1 = Z_FLARE_END, TOTAL_LENGTH - Z_FLARE_END
    for k in range(N_WAIST_Z):
        z_samples.append(z_w0 + (z_w1 - z_w0) * (k / N_WAIST_Z))
    # Top flare
    z_h1 = TOTAL_LENGTH - Z_HEAD_END
    for k in range(N_FLARE_Z):
        z_samples.append(z_w1 + (z_h1 - z_w1) * (k / N_FLARE_Z))
    # Top head
    z_c1 = TOTAL_LENGTH - Z_CROWN
    for k in range(N_HEAD_Z):
        z_samples.append(z_h1 + (z_c1 - z_h1) * (k / N_HEAD_Z))
    # Top crown (inclusive of TOTAL_LENGTH)
    for k in range(N_CROWN_Z + 1):
        z_samples.append(z_c1 + Z_CROWN * (k / N_CROWN_Z))

    rings = []
    for z in z_samples:
        w, cr = profile_at_z(z)
        pts = squircle_ring_points(w / 2.0, cr, N_FACE_EDGE, N_CORNER)
        rings.append([mesh.add_vertex(x, y, z) for (x, y) in pts])

    for k in range(len(rings) - 1):
        add_loft_between_rings(mesh, rings[k], rings[k + 1])

    # 3. Top End Cap + Deep Flat-Floor Dimpled Bore (Z = TOTAL_LENGTH, North end)
    build_deep_end_pocket_cap(
        mesh,
        z_plane=TOTAL_LENGTH,
        half_w=END_WIDTH / 2.0,
        corner_r=END_CORNER_R,
        outward_z_sign=+1,
        pocket_r=pocket_r,
        cyl_depth=top_cyl_depth,
        chamfer=POCKET_CHAMFER,
        conical_roof=False,
        center_dimple=True,
    )

    return mesh


# ==============================================================================
# 4-PACK 3MF EXPORTER
# ==============================================================================
def write_4pack_3mf(mesh, filepath, spacing=20.0):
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
  <metadata name="Title">Stimara Rookz v2 Stacked-End 4-Pack (5x 8x2mm per end)</metadata>
  <metadata name="Application">Parametric Rookz v2 Generator</metadata>
  <resources>
    <object id="1" name="Stimara_Rookz_v2_StackedEnd" type="model">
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
# PURE-PYTHON STUDIO RENDERER & ENGINEERING CROSS-SECTION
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
    width=900,
    height=680,
    yaw_deg=32.0,
    pitch_deg=24.0,
    bg_rgb=(242, 245, 242),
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
            spec = max(0.0, snx * hx + sny * hy + snz * hz) ** 28

            shade = 0.24 + 0.68 * d1 + 0.22 * d2 + 0.10 * d3
            cr = min(255, int(br * shade + 48 * spec))
            cg = min(255, int(bg * shade + 48 * spec))
            cb = min(255, int(bb * shade + 50 * spec))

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


def build_magnet_stack_cylinder(radius=4.0, height=10.0, n_seg=36):
    m = Mesh()
    h = height / 2.0
    r0, r1 = [], []
    for k in range(n_seg):
        ang = 2.0 * math.pi * (k / n_seg)
        c, s = radius * math.cos(ang), radius * math.sin(ang)
        r0.append(m.add_vertex(c, s, -h))
        r1.append(m.add_vertex(c, s,  h))
    c0 = m.add_vertex(0.0, 0.0, -h)
    c1 = m.add_vertex(0.0, 0.0,  h)
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        m.add_quad(r0[k], r0[kn], r1[kn], r1[k])
        m.add_tri(r0[kn], r0[k], c0)
        m.add_tri(r1[k], r1[kn], c1)
    if m.signed_volume() < 0:
        m.flip_winding()
    return m


def render_v2_cross_section_png(filepath, pocket_diameter=8.20, width=920, height=540):
    fb = bytearray(width * height * 3)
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
    mag_n = (210, 82, 74)    # Red = North pole
    mag_s = (70, 128, 200)   # Blue = South pole
    nickel = (182, 188, 196)
    seam_c = (120, 126, 134)

    # --- LEFT PANEL: XY Cross-Section through Head (shows 1.50 mm walls around 8mm stack) ---
    cx1, cy1 = 235, 270
    s1 = 24.0  # px per mm
    hw = (HEAD_WIDTH / 2.0) * s1
    cr = HEAD_CORNER_R * s1
    fill_rounded_rect(cx1, cy1, hw + 2, hw + 2, cr + 2, sage_dark)
    fill_rounded_rect(cx1, cy1, hw, hw, cr, sage_body)
    fill_circle(cx1, cy1, (pocket_diameter / 2.0) * s1, pocket_bg)
    fill_circle(cx1, cy1, 4.0 * s1, nickel)
    fill_circle(cx1, cy1, 1.2 * s1, mag_n)

    # --- RIGHT PANEL: XZ Cross-Section of 2 Adjacent Pieces Side-by-Side (showing polarity) ---
    s2 = 9.0  # px per mm
    z0_px = 270 + (TOTAL_LENGTH / 2.0) * s2
    pr_mm = pocket_diameter / 2.0
    target_seat = STACK_HEIGHT + RECESS_MARGIN
    bot_cyl = target_seat - (pr_mm - 4.0)

    for piece_idx, (cx_p, flipped) in enumerate([(575, False), (575 + int((HEAD_WIDTH + 0.35) * s2), True)]):
        # Solid outer silhouette
        for py in range(int(z0_px - TOTAL_LENGTH * s2 - 2), int(z0_px + 2)):
            z = (z0_px - py) / s2
            if 0.0 <= z <= TOTAL_LENGTH:
                w, _ = profile_at_z(z)
                w_px = (w / 2.0) * s2
                for px in range(int(cx_p - w_px - 2), int(cx_p + w_px + 2)):
                    if abs(px - cx_p) <= w_px:
                        set_px(px, py, sage_body)
                    else:
                        set_px(px, py, sage_dark)

        # Carve pockets (bottom conical bore + top flat bore; flip visual if piece is inverted)
        for py in range(int(z0_px - TOTAL_LENGTH * s2 - 1), int(z0_px + 1)):
            z = (z0_px - py) / s2
            z_local = (TOTAL_LENGTH - z) if flipped else z
            # Bottom bore + 45-deg cone
            if 0.0 <= z_local <= bot_cyl:
                r_px = pr_mm * s2
                fill_rect(cx_p - r_px, py, cx_p + r_px, py + 1, pocket_bg)
            elif bot_cyl < z_local <= bot_cyl + pr_mm:
                r_px = (pr_mm - (z_local - bot_cyl)) * s2
                if r_px > 0:
                    fill_rect(cx_p - r_px, py, cx_p + r_px, py + 1, pocket_bg)
            # Top bore
            if TOTAL_LENGTH - target_seat <= z_local <= TOTAL_LENGTH:
                r_px = pr_mm * s2
                fill_rect(cx_p - r_px, py, cx_p + r_px, py + 1, pocket_bg)

        # Draw the 5 stacked 8x2mm magnets in each end!
        # Series polarity: Piece 0 has N at top, S at bottom. Piece 1 is flipped (S at top, N at bottom).
        mr_px = 4.0 * s2
        for end_is_top in (False, True):
            # Z span of the 5-magnet stack (10.0 mm tall, recessed 0.20 mm from end)
            if end_is_top:
                z_start = TOTAL_LENGTH - RECESS_MARGIN - STACK_HEIGHT
            else:
                z_start = RECESS_MARGIN
            disc_t = STACK_HEIGHT / 5.0
            for m_i in range(5):
                zm0 = z_start + m_i * disc_t
                zm1 = zm0 + disc_t
                # Convert to screen Y (account for piece flip)
                if flipped:
                    ya = z0_px - (TOTAL_LENGTH - zm0) * s2
                    yb = z0_px - (TOTAL_LENGTH - zm1) * s2
                    y_top_m, y_bot_m = min(ya, yb), max(ya, yb)
                    # Flipped piece: top half of each magnet is South (blue), bottom half is North (red)
                    c_upper, c_lower = mag_s, mag_n
                else:
                    y_top_m = z0_px - zm1 * s2
                    y_bot_m = z0_px - zm0 * s2
                    # Upright piece: top half of each magnet is North (red), bottom half is South (blue)
                    c_upper, c_lower = mag_n, mag_s
                y_mid = 0.5 * (y_top_m + y_bot_m)
                fill_rect(cx_p - mr_px, y_top_m, cx_p + mr_px, y_mid, c_upper)
                fill_rect(cx_p - mr_px, y_mid, cx_p + mr_px, y_bot_m, c_lower)
                # Thin seam line between stacked discs
                fill_rect(cx_p - mr_px, y_top_m, cx_p + mr_px, y_top_m + 1, seam_c)

    write_png(filepath, width, height, fb)


# ==============================================================================
# MAIN BUILD PIPELINE
# ==============================================================================
def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print("=" * 72)
    print("Building Stimara Rookz v2 — Stacked-End (5x 8x2mm per end, Smooth Sides)")
    print("=" * 72)

    # 1. Standard Press-Fit / Glue-In (8.20 mm bores)
    mesh_820 = build_rookz_v2_mesh(pocket_diameter=8.20)
    mesh_820.verify_watertight("Stimara_Rookz_v2_StackedEnd_8.20mm")
    stl_820 = os.path.join(out_dir, "Stimara_Rookz_v2_StackedEnd_8.20mm.stl")
    mesh_820.write_binary_stl(stl_820)

    # 2. Easy Glue-In (8.30 mm bores)
    mesh_830 = build_rookz_v2_mesh(pocket_diameter=8.30)
    mesh_830.verify_watertight("Stimara_Rookz_v2_StackedEnd_8.30mm")
    stl_830 = os.path.join(out_dir, "Stimara_Rookz_v2_StackedEnd_8.30mm.stl")
    mesh_830.write_binary_stl(stl_830)

    # 3. 4-Pack Build Plate (.3mf)
    plate_3mf = os.path.join(out_dir, "Stimara_Rookz_v2_4Pack_Plate_8.20mm.3mf")
    write_4pack_3mf(mesh_820, plate_3mf, spacing=20.0)
    print(f"[EXPORT] 4-Pack 3MF: {plate_3mf}")

    # 4. Visual Verification Renders
    sage = (130, 162, 142)
    nickel = (195, 200, 208)

    # Single Piece Isometric (showing smooth Rookz sides & top end bore)
    render_meshes_png(
        os.path.join(out_dir, "Preview_v2_Single_Empty.png"),
        [(mesh_820, (0, 0, -TOTAL_LENGTH / 2.0), sage)],
        width=900, height=700, yaw_deg=32.0, pitch_deg=26.0,
    )

    # 4-Pack Side-by-Side (with simulated nickel 8x10mm stacks seated in both ends)
    stack_cyl = build_magnet_stack_cylinder(radius=4.0, height=STACK_HEIGHT)
    instances_4pack = []
    for idx in range(4):
        ox = (idx - 1.5) * (HEAD_WIDTH + 0.20)
        oz = -TOTAL_LENGTH / 2.0
        instances_4pack.append((mesh_820, (ox, 0.0, oz), sage))
        # Top & bottom magnet stacks
        instances_4pack.append((stack_cyl, (ox, 0.0, oz + TOTAL_LENGTH - RECESS_MARGIN - STACK_HEIGHT / 2.0), nickel))
        instances_4pack.append((stack_cyl, (ox, 0.0, oz + RECESS_MARGIN + STACK_HEIGHT / 2.0), nickel))

    render_meshes_png(
        os.path.join(out_dir, "Preview_v2_4Pack_Assembled.png"),
        instances_4pack,
        width=1000, height=700, yaw_deg=18.0, pitch_deg=20.0,
    )

    # Engineering Cross-Section (XY Head wall check + XZ 2-Piece Polarity & Conical Roof check)
    render_v2_cross_section_png(
        os.path.join(out_dir, "Preview_v2_CrossSection_Polarity.png"),
        pocket_diameter=8.20,
    )

    print("\nAll v2 STLs, 3MF plate, and verification renders generated successfully!")


if __name__ == "__main__":
    main()
