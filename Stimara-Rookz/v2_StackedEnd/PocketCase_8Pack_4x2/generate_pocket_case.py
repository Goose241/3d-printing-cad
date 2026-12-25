"""
Parametric 3D-Printable Compact Pocket Case for 8x Stimara Rookz v2
===================================================================
Sleek, form-fitting two-half pocket sleeve where the top and bottom halves
slide directly onto the top and bottom magnet ends of an upright 4x2 block
of EIGHT Stimara Rookz v2 pieces (44.0 x 11.2 x 11.2 mm each).

Closed outer size: 52.6 x 30.2 x 48.0 mm (2.07" x 1.19" x 1.89")

Design highlights:
  - Tight, glove-like interior fit (+0.50 mm X/Y, +0.40 mm Z, matching R=2.5 mm corners)
  - Symmetrical 50/50 split (24.0 mm bottom half + 24.0 mm top half) sliding over
    the top and bottom magnet ends
  - Secure 6.5 mm tapered telescoping lip (0.30 mm lead-in -> 0.16 mm snug seat)
  - 15.3 mm of all 8 Rookz (full upper heads + waist) exposed when opened for
    effortless single-piece or 4-pack grab
  - Zero supports, zero hardware, fast ~31 g print in PLA or PETG

Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict

# ==============================================================================
# PARAMETRIC DIMENSIONS (Upright 4x2 block: 44.8 x 22.4 x 44.0 mm)
# ==============================================================================
ROOKZ_LEN = 44.0
ROOKZ_W = 11.2

# Tight, form-fitting interior cavity
INNER_W_X = 45.30           # 4 x 11.2 = 44.80 mm -> +0.50 mm snug total X clearance
INNER_D_Y = 22.90           # 2 x 11.2 = 22.40 mm -> +0.50 mm snug total Y clearance
INNER_CORNER_R = 2.50       # closely matches Rookz 2.40 mm head corner radius
INNER_H_Z = 44.40           # 44.00 mm tall -> +0.40 mm snug Z clearance

# Slim, pocket-friendly walls & tapered slip-fit clearances
LIP_WALL = 1.60             # mm (4 solid perimeters)
FIT_CLEARANCE_BOT = 0.16    # mm per side at bottom seat (snug pocket-safe hold)
FIT_CLEARANCE_TOP = 0.30    # mm per side at top lead-in (smooth engagement)
OUTER_W_X = 52.60           # mm (2.07")
OUTER_D_Y = 30.20           # mm (1.19")
OUTER_CORNER_R = 6.15       # mm (smooth pocket-friendly rounded corners)

# Derived telescoping lip & lid cavity dimensions
LIP_OUT_X = INNER_W_X + 2.0 * LIP_WALL          # 48.50 mm
LIP_OUT_Y = INNER_D_Y + 2.0 * LIP_WALL          # 26.10 mm
LIP_CORNER_R = INNER_CORNER_R + LIP_WALL        # 4.10 mm

LID_IN_X = LIP_OUT_X + 2.0 * FIT_CLEARANCE_BOT  # 48.82 mm
LID_IN_Y = LIP_OUT_Y + 2.0 * FIT_CLEARANCE_BOT  # 26.42 mm
LID_IN_R = LIP_CORNER_R + FIT_CLEARANCE_BOT     # 4.26 mm

# Symmetrical 50/50 vertical split (sliding on from top & bottom magnet ends)
FLOOR_THICK = 1.80          # mm bottom end wall
ROOF_THICK = 1.80           # mm top end wall
CLOSED_H = FLOOR_THICK + INNER_H_Z + ROOF_THICK # 48.00 mm (1.89")
BASE_OUTER_H = CLOSED_H / 2.0                   # 24.00 mm (clean 50/50 split line)
LID_TOTAL_H = CLOSED_H / 2.0                    # 24.00 mm
LIP_ENGAGE = 6.50                               # mm secure telescoping overlap
LIP_TOP_Z = BASE_OUTER_H + LIP_ENGAGE           # 30.50 mm (leaves 15.3 mm of Rookz exposed!)

OUTER_CHAMFER = 1.00        # mm smooth pocket bevel on top & bottom ends
SEAM_CHAMFER = 0.35         # mm crisp recessed shadow reveal at center split line

# Mesh resolution
N_CORNER = 14
N_EDGE = 14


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
            header = b"Stimara Rookz v2 Upright 4x2 Pocket Case STL - Watertight"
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
# ROUNDED-RECTANGLE CONTOUR & SHELL BUILDER
# ==============================================================================
def rounded_rect_pts(w_x, d_y, r, n_edge=N_EDGE, n_corner=N_CORNER):
    hx, hy = w_x / 2.0, d_y / 2.0
    fx, fy = hx - r, hy - r
    assert fx > 0.1 and fy > 0.1, f"Corner radius {r} too large for {w_x}x{d_y}"
    pts = []
    for i in range(n_edge):
        t = i / n_edge
        pts.append((hx, -fy + 2.0 * fy * t))
    for i in range(n_corner):
        ang = 0.5 * math.pi * (i / n_corner)
        pts.append((fx + r * math.cos(ang), fy + r * math.sin(ang)))
    for i in range(n_edge):
        t = i / n_edge
        pts.append((fx - 2.0 * fx * t, hy))
    for i in range(n_corner):
        ang = 0.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-fx + r * math.cos(ang), fy + r * math.sin(ang)))
    for i in range(n_edge):
        t = i / n_edge
        pts.append((-hx, fy - 2.0 * fy * t))
    for i in range(n_corner):
        ang = math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-fx + r * math.cos(ang), -fy + r * math.sin(ang)))
    for i in range(n_edge):
        t = i / n_edge
        pts.append((-fx + 2.0 * fx * t, -hy))
    for i in range(n_corner):
        ang = 1.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((fx + r * math.cos(ang), -fy + r * math.sin(ang)))
    return pts


def build_profile_shell(profile_rings):
    mesh = Mesh()
    rings = []
    for (wx, dy, r, z) in profile_rings:
        pts = rounded_rect_pts(wx, dy, r)
        rings.append([mesh.add_vertex(x, y, z) for (x, y) in pts])

    n = len(rings[0])
    c_bot = mesh.add_vertex(0.0, 0.0, profile_rings[0][3])
    for i in range(n):
        j = (i + 1) % n
        mesh.add_tri(rings[0][j], rings[0][i], c_bot)

    for k in range(len(rings) - 1):
        ra, rb = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            mesh.add_quad(ra[i], ra[j], rb[j], rb[i])

    c_in = mesh.add_vertex(0.0, 0.0, profile_rings[-1][3])
    for i in range(n):
        j = (i + 1) % n
        mesh.add_tri(rings[-1][i], rings[-1][j], c_in)

    return mesh


def build_bottom_half():
    taper_delta = FIT_CLEARANCE_TOP - FIT_CLEARANCE_BOT  # 0.14 mm per side
    lip_top_x = LIP_OUT_X - 2.0 * taper_delta
    lip_top_y = LIP_OUT_Y - 2.0 * taper_delta
    lip_top_r = max(1.0, LIP_CORNER_R - taper_delta)
    lip_chamf = 0.30
    in_lead = 0.30

    profile = [
        # Bottom outer bevel (Z = 0 -> 1.0)
        (OUTER_W_X - 2 * OUTER_CHAMFER, OUTER_D_Y - 2 * OUTER_CHAMFER, OUTER_CORNER_R - OUTER_CHAMFER, 0.0),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, OUTER_CHAMFER),
        # Lower half exterior up to center shadow-seam bevel (Z = 24.0)
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, BASE_OUTER_H - SEAM_CHAMFER),
        (OUTER_W_X - 2 * SEAM_CHAMFER, OUTER_D_Y - 2 * SEAM_CHAMFER, OUTER_CORNER_R - SEAM_CHAMFER, BASE_OUTER_H),
        # Step inward to telescoping lip base
        (LIP_OUT_X, LIP_OUT_Y, LIP_CORNER_R, BASE_OUTER_H),
        # Tapered telescoping lip rising 6.5 mm up to Z = 30.5
        (lip_top_x, lip_top_y, lip_top_r, LIP_TOP_Z - lip_chamf),
        (lip_top_x - 2 * lip_chamf, lip_top_y - 2 * lip_chamf, lip_top_r - lip_chamf, LIP_TOP_Z),
        # Smooth inner lead-in bevel so Rookz drop straight in effortlessly
        (INNER_W_X + 2 * in_lead, INNER_D_Y + 2 * in_lead, INNER_CORNER_R + in_lead, LIP_TOP_Z),
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, LIP_TOP_Z - in_lead),
        # Deep form-fitting cavity down to bottom magnet end floor (Z = 1.8)
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, FLOOR_THICK),
    ]
    return build_profile_shell(profile)


def build_top_half():
    in_lead_chamf = 0.45
    # Printed upside-down (top magnet end on Z = 0) for flawless top face & zero supports
    profile = [
        (OUTER_W_X - 2 * OUTER_CHAMFER, OUTER_D_Y - 2 * OUTER_CHAMFER, OUTER_CORNER_R - OUTER_CHAMFER, 0.0),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, OUTER_CHAMFER),
        # Upper half exterior up to matching center seam bevel (Z = 24.0)
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, LID_TOTAL_H - SEAM_CHAMFER),
        (OUTER_W_X - 2 * SEAM_CHAMFER, OUTER_D_Y - 2 * SEAM_CHAMFER, OUTER_CORNER_R - SEAM_CHAMFER, LID_TOTAL_H),
        # Rim across to smooth inner lead-in bevel
        (LID_IN_X + 2 * in_lead_chamf, LID_IN_Y + 2 * in_lead_chamf, LID_IN_R + in_lead_chamf, LID_TOTAL_H),
        (LID_IN_X, LID_IN_Y, LID_IN_R, LID_TOTAL_H - in_lead_chamf),
        # Inner cavity down to top magnet end roof (Z = 1.8)
        # Note: stepped slightly inward above the 6.5 mm lip engagement zone so the upper half
        # ALSO hugs the upper heads of the 8 Rookz snugly!
        (LID_IN_X, LID_IN_Y, LID_IN_R, LID_TOTAL_H - (LIP_ENGAGE + 1.0)),
        # 45-deg self-supporting inner taper from LID_IN down to snug INNER_W_X/INNER_D_Y!
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, LID_TOTAL_H - (LIP_ENGAGE + 1.0) - (LID_IN_X - INNER_W_X) / 2.0),
        # Form-fitting upper pocket hugging the top magnet heads down to Z = ROOF_THICK!
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, ROOF_THICK),
    ]
    return build_profile_shell(profile)


# ==============================================================================
# COMBINED 3MF BUILD PLATE (BOTTOM HALF + TOP HALF SIDE-BY-SIDE)
# ==============================================================================
def write_plate_3mf(base_mesh, lid_mesh, filepath):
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

    y_off = OUTER_D_Y / 2.0 + 6.0  # 12 mm spacing on plate
    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">Stimara Rookz v2 Upright 4x2 Pocket Case (Top &amp; Bottom Halves)</metadata>
  <metadata name="Application">Parametric Pocket Case Generator</metadata>
  <resources>
{mesh_to_xml(base_mesh, 1, "PocketCase_BottomHalf_4x2")}
{mesh_to_xml(lid_mesh, 2, "PocketCase_TopHalf_4x2")}
  </resources>
  <build>
    <item objectid="1" transform="1 0 0 0 1 0 0 0 1 0 {-y_off:.3f} 0" />
    <item objectid="2" transform="1 0 0 0 1 0 0 0 1 0 {y_off:.3f} 0" />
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
# PURE-PYTHON STUDIO RENDERER & CROSS-SECTION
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
    rx, rz = math.radians(rot_x_deg), math.radians(rot_z_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cz, sz = math.cos(rz), math.sin(rz)
    ox, oy, oz = offset
    out = Mesh(snap_tol=1e-6)
    out.verts = []
    for (x, y, z) in mesh.verts:
        y1 = y * cx - z * sx
        z1 = y * sx + z * cx
        x2 = x * cz - y1 * sz
        y2 = x * sz + y1 * cz
        out.verts.append((x2 + ox, y2 + oy, z1 + oz))
    out.tris = list(mesh.tris)
    return out


def render_meshes_png(
    filepath,
    mesh_instances,
    width=980,
    height=680,
    yaw_deg=30.0,
    pitch_deg=26.0,
    bg_rgb=(242, 244, 243),
    padding=0.84,
):
    yaw, pitch = math.radians(yaw_deg), math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    def xform(x, y, z):
        x1 = x * cy - y * sy
        y1 = x * sy + y * cy
        return x1, z * cp + y1 * sp, -y1 * cp + z * sp

    def xform_n(nx, ny, nz):
        x1 = nx * cy - ny * sy
        y1 = nx * sy + ny * cy
        return x1, nz * cp + y1 * sp, -y1 * cp + nz * sp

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

    scale = min((width * padding) / max(1e-6, max_x - min_x), (height * padding) / max(1e-6, max_y - min_y))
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


def render_upright_cross_section(filepath, rv2, width=960, height=520):
    """
    Left panel: XY top-down cross-section showing tight 4x2 fit (+0.5mm clearance & matching corners).
    Right panel: XZ vertical cross-section showing top & bottom halves sliding over magnet ends.
    """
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

    base_col = (76, 84, 92)
    lid_col = (112, 122, 132)
    bg_cav = (238, 240, 242)
    sage = (128, 162, 142)
    plum = (158, 122, 152)
    mag_col = (188, 194, 202)

    # --- LEFT PANEL: XY Cross-Section (4 across x 2 rows) ---
    cx1, cy1 = 245, 260
    s1 = 7.4
    fill_rounded_rect(cx1, cy1, (OUTER_W_X / 2.0) * s1, (OUTER_D_Y / 2.0) * s1, OUTER_CORNER_R * s1, base_col)
    fill_rounded_rect(cx1, cy1, (INNER_W_X / 2.0) * s1, (INNER_D_Y / 2.0) * s1, INNER_CORNER_R * s1, bg_cav)
    for row_i, col in enumerate([sage, plum]):
        ry = (row_i - 0.5) * (ROOKZ_W + 0.05)
        for col_i in range(4):
            rx = (col_i - 1.5) * (ROOKZ_W + 0.05)
            fill_rounded_rect(cx1 + rx * s1, cy1 + ry * s1, (ROOKZ_W / 2.0) * s1, (ROOKZ_W / 2.0) * s1, 2.4 * s1, col)
            fill_rounded_rect(cx1 + rx * s1, cy1 + ry * s1, 4.0 * s1, 4.0 * s1, 4.0 * s1, mag_col)

    # --- RIGHT PANEL: XZ Vertical Cross-Section (showing top/bottom halves + stepped snug upper pocket) ---
    cx2 = 710
    s2 = 8.4
    z0 = 260 + (CLOSED_H * 0.5) * s2

    # Top half outer (Z from BASE_OUTER_H to CLOSED_H)
    fill_rect(cx2 - (OUTER_W_X / 2.0) * s2, z0 - CLOSED_H * s2, cx2 + (OUTER_W_X / 2.0) * s2, z0 - BASE_OUTER_H * s2, lid_col)
    # Carve top half lower wide bore (for lip) + upper snug bore (hugging top magnet heads!)
    step_z_bot = BASE_OUTER_H + LIP_ENGAGE + 1.0  # Z = 31.5
    step_h = (LID_IN_X - INNER_W_X) / 2.0         # 1.76 mm
    fill_rect(cx2 - (LID_IN_X / 2.0) * s2, z0 - step_z_bot * s2, cx2 + (LID_IN_X / 2.0) * s2, z0 - BASE_OUTER_H * s2 + 1, bg_cav)
    for py in range(int(z0 - (step_z_bot + step_h) * s2), int(z0 - step_z_bot * s2) + 1):
        z = (z0 - py) / s2
        t = max(0.0, min(1.0, (z - step_z_bot) / step_h))
        hw = 0.5 * (LID_IN_X + (INNER_W_X - LID_IN_X) * t) * s2
        fill_rect(cx2 - hw, py, cx2 + hw, py + 1, bg_cav)
    fill_rect(cx2 - (INNER_W_X / 2.0) * s2, z0 - (CLOSED_H - ROOF_THICK) * s2, cx2 + (INNER_W_X / 2.0) * s2, z0 - (step_z_bot + step_h) * s2 + 1, bg_cav)

    # Bottom half outer + lip
    fill_rect(cx2 - (OUTER_W_X / 2.0) * s2, z0 - BASE_OUTER_H * s2, cx2 + (OUTER_W_X / 2.0) * s2, z0, base_col)
    fill_rect(cx2 - (LIP_OUT_X / 2.0) * s2, z0 - LIP_TOP_Z * s2, cx2 + (LIP_OUT_X / 2.0) * s2, z0 - BASE_OUTER_H * s2 + 1, base_col)
    fill_rect(cx2 - (INNER_W_X / 2.0) * s2, z0 - LIP_TOP_Z * s2 - 1, cx2 + (INNER_W_X / 2.0) * s2, z0 - FLOOR_THICK * s2, bg_cav)

    # Draw 4 upright Rookz v2 silhouettes inside
    for col_i in range(4):
        rx = (col_i - 1.5) * (ROOKZ_W + 0.05)
        for py in range(int(z0 - (FLOOR_THICK + ROOKZ_LEN) * s2), int(z0 - FLOOR_THICK * s2) + 1):
            zr = (z0 - py) / s2 - FLOOR_THICK
            if 0.0 <= zr <= ROOKZ_LEN:
                w, _ = rv2.profile_at_z(zr)
                fill_rect(cx2 + (rx - w / 2.0) * s2, py, cx2 + (rx + w / 2.0) * s2, py + 1, sage)
        # Top & bottom magnet stacks shown inside each Rookz
        fill_rect(cx2 + (rx - 4.0) * s2, z0 - (FLOOR_THICK + 0.2 + 8.75) * s2, cx2 + (rx + 4.0) * s2, z0 - (FLOOR_THICK + 0.2) * s2, mag_col)
        fill_rect(cx2 + (rx - 4.0) * s2, z0 - (FLOOR_THICK + ROOKZ_LEN - 0.2) * s2, cx2 + (rx + 4.0) * s2, z0 - (FLOOR_THICK + ROOKZ_LEN - 0.2 - 8.75) * s2, mag_col)

    write_png(filepath, width, height, fb)


# ==============================================================================
# MAIN BUILD PIPELINE
# ==============================================================================
def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print("=" * 72)
    print("Building Snug Upright 4x2 Pocket Case (Top & Bottom Magnet-End Halves)")
    print("=" * 72)
    print(f"  Closed Outer Size:  {OUTER_W_X:.1f} x {OUTER_D_Y:.1f} x {CLOSED_H:.1f} mm")
    print(f"  Snug Interior Fit:  {INNER_W_X:.2f} x {INNER_D_Y:.2f} x {INNER_H_Z:.2f} mm (R={INNER_CORNER_R:.2f} mm)")
    print(f"  Rookz 4x2 Block:    {4*ROOKZ_W:.2f} x {2*ROOKZ_W:.2f} x {ROOKZ_LEN:.2f} mm (R=2.40 mm)")
    print(f"  50/50 Split:        {BASE_OUTER_H:.1f} mm bottom + {LID_TOTAL_H:.1f} mm top | {LIP_ENGAGE:.1f} mm overlap")

    base_mesh = build_bottom_half()
    base_mesh.verify_watertight("Rookz_v2_PocketCase_BottomHalf_4x2")
    base_mesh.write_binary_stl(os.path.join(out_dir, "Rookz_v2_PocketCase_BottomHalf_4x2.stl"))

    lid_mesh = build_top_half()
    lid_mesh.verify_watertight("Rookz_v2_PocketCase_TopHalf_4x2")
    lid_mesh.write_binary_stl(os.path.join(out_dir, "Rookz_v2_PocketCase_TopHalf_4x2.stl"))

    plate_3mf = os.path.join(out_dir, "Rookz_v2_PocketCase_4x2_Plate.3mf")
    write_plate_3mf(base_mesh, lid_mesh, plate_3mf)
    print(f"[EXPORT] Combined 3MF Plate: {plate_3mf}")

    # Render Open (with 8 upright Rookz peeking out!), Closed, and Cross-Section
    import sys
    parent_dir = os.path.dirname(out_dir)
    if parent_dir not in sys.path:
        sys.path.insert(0, parent_dir)
    import generate_rookz_v2 as rv2

    rookz_upright = rv2.build_rookz_v2_mesh(pocket_diameter=8.20)
    stack_cyl = rv2.build_magnet_stack_cylinder(radius=4.0, height=rv2.STACK_HEIGHT)

    charcoal = (78, 86, 94)
    slate_lid = (96, 106, 116)
    sage = (130, 162, 142)
    plum = (162, 126, 156)
    nickel = (195, 200, 208)

    # Preview A: Open Pocket Case (bottom half holding 8 upright Rookz + top half lifted beside/above)
    open_instances = [
        (base_mesh, (-36.0, 0.0, 0.0), charcoal),
        # Top half standing right-side-up next to it (flipped 180 from print orientation, resting on rim)
        (transform_mesh_copy(lid_mesh, rot_x_deg=180.0, offset=(36.0, 0.0, LID_TOTAL_H)), (0.0, 0.0, 0.0), slate_lid),
    ]
    for row_i, col in enumerate([sage, plum]):
        ry = (row_i - 0.5) * (ROOKZ_W + 0.05)
        for col_i in range(4):
            rx = -36.0 + (col_i - 1.5) * (ROOKZ_W + 0.05)
            open_instances.append((rookz_upright, (rx, ry, FLOOR_THICK), col))
            open_instances.append((stack_cyl, (rx, ry, FLOOR_THICK + ROOKZ_LEN - 0.2 - rv2.STACK_HEIGHT / 2.0), nickel))

    render_meshes_png(
        os.path.join(out_dir, "Preview_PocketCase_Open_4x2.png"),
        open_instances,
        width=1020, height=680, yaw_deg=28.0, pitch_deg=26.0,
    )

    # Preview B: Closed Pocket Case Hero View
    lid_closed = transform_mesh_copy(lid_mesh, rot_x_deg=180.0, offset=(0.0, 0.0, CLOSED_H))
    render_meshes_png(
        os.path.join(out_dir, "Preview_PocketCase_Closed.png"),
        [(base_mesh, (0.0, 0.0, 0.0), charcoal), (lid_closed, (0.0, 0.0, 0.0), slate_lid)],
        width=900, height=640, yaw_deg=32.0, pitch_deg=24.0,
    )

    # Preview C: Engineering XY & XZ Cross-Section
    render_upright_cross_section(os.path.join(out_dir, "Preview_PocketCase_CrossSection.png"), rv2)

    print("\nAll upright 4x2 pocket case STLs, 3MF plate, and previews generated successfully!")


if __name__ == "__main__":
    main()
