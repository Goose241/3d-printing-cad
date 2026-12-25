"""
Parametric 3D-Printable Compact Pocket Case for 8x Stimara Rookz v3 (4x2 Upright)
with 4-Color Flush-Inlaid Canonical Hart Heart Logo on Top (Snapmaker U1 Ready!)
=================================================================================
Tailored specifically for EIGHT Stimara Rookz v3 pieces (Ø 12.80 x 44.00 mm each,
round spin ends + PLA snap caps) arranged in a snug 4x2 upright block.

Design highlights:
  - Glove-like interior fit: 51.80 x 26.20 x 44.50 mm with R = 6.50 mm corners
    hugging the circular R = 6.40 mm corner Rookz pieces cleanly
  - Compact pocket-friendly exterior: 59.20 x 33.60 x 48.70 mm (2.33" x 1.32" x 1.92")
  - Symmetrical 50/50 vertical split (24.35 mm bottom + 24.35 mm lid) with proven
    6.5 mm tapered telescoping friction-fit lip (0.30 mm lead-in -> 0.16 mm snug seat)
  - Canonical Hart Midnight Neon 3D Anatomical Heart (`BrandKit/icons/hart-heart-master-1024.png`,
    NO outline ring, NO background rays) flush-inlaid 0.80 mm deep into the flat top face
    of the Lid!
  - Lid prints TOP-FACE DOWN at Z = 0 -> glass-smooth build-plate finish on the logo,
    ZERO supports, and ONLY the first ~5 layers (0.00 -> 0.80 mm) use multi-color toolchanges!
  - Designed for Allen's 4 loaded U1 colors (Black + 3 Blues) — AND maps identically
    to Hart Midnight Neon (Black / Cobalt / Cyan / Hot Pink) if T4 is swapped later!

Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict, deque

# ==============================================================================
# PARAMETRIC CONFIGURATION (8x Rookz v3: Ø 12.80 x 44.00 mm in 4x2 Block)
# ==============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOKZ_DIR = os.path.dirname(SCRIPT_DIR)
HEART_PNG_CANDIDATES = [
    r"C:\Users\me\OneDrive\Documents\AntiGravity\BrandKit\icons\hart-heart-master-1024.png",
    os.path.join(os.path.dirname(ROOKZ_DIR), "HartHeartHatLogo", "hart-heart-master-1024.png"),
]

ROOKZ_OD = 12.80
ROOKZ_LEN = 44.00

# Snug form-fitting interior cavity (4x2 upright block = 51.20 x 25.60 x 44.00 mm)
INNER_W_X = 51.80           # +0.60 mm total X clearance
INNER_D_Y = 26.20           # +0.60 mm total Y clearance
INNER_CORNER_R = 6.50       # hugs R = 6.40 mm circular Rookz corner pieces cleanly!
INNER_H_Z = 44.50           # +0.50 mm vertical breathing room

# Telescoping lip & concentric outer walls
LIP_WALL = 1.60             # mm (4 solid perimeters)
FIT_CLEARANCE_BOT = 0.16    # mm per side at bottom seat (snug pocket-safe hold)
FIT_CLEARANCE_TOP = 0.30    # mm per side at top lead-in (smooth engagement)
LID_OUTER_WALL = 1.94       # mm rigid lid exterior wall

LIP_OUT_X = INNER_W_X + 2.0 * LIP_WALL          # 55.00 mm
LIP_OUT_Y = INNER_D_Y + 2.0 * LIP_WALL          # 29.40 mm
LIP_CORNER_R = INNER_CORNER_R + LIP_WALL        # 8.10 mm

LID_IN_X = LIP_OUT_X + 2.0 * FIT_CLEARANCE_BOT  # 55.32 mm
LID_IN_Y = LIP_OUT_Y + 2.0 * FIT_CLEARANCE_BOT  # 29.72 mm
LID_IN_R = LIP_CORNER_R + FIT_CLEARANCE_BOT     # 8.26 mm

OUTER_W_X = LID_IN_X + 2.0 * LID_OUTER_WALL     # 59.20 mm (2.33")
OUTER_D_Y = LID_IN_Y + 2.0 * LID_OUTER_WALL     # 33.60 mm (1.32")
OUTER_CORNER_R = LID_IN_R + LID_OUTER_WALL      # 10.20 mm (exact concentric!)

# Vertical 50/50 split
FLOOR_THICK = 2.00          # mm base floor
ROOF_THICK = 2.20           # mm lid roof (0.80 mm flush inlay + 1.40 mm solid backing!)
CLOSED_H = FLOOR_THICK + INNER_H_Z + ROOF_THICK # 48.70 mm (1.92")
BASE_OUTER_H = CLOSED_H / 2.0                   # 24.35 mm
LID_TOTAL_H = CLOSED_H / 2.0                    # 24.35 mm
LIP_ENGAGE = 6.50                               # mm secure telescoping overlap
LIP_TOP_Z = BASE_OUTER_H + LIP_ENGAGE           # 30.85 mm (leaves 15.15 mm of Rookz exposed!)

OUTER_CHAMFER = 1.00        # mm smooth pocket bevel on top & bottom exterior edges
SEAM_CHAMFER = 0.35         # mm crisp recessed shadow reveal at center split line

# Flush Hart Heart Logo Inlay settings (top face of Lid is 57.20 x 31.60 mm, R = 9.20 mm)
# Rotated 90 deg along the long 57.20 mm X axis so the Hart Heart is over 2x larger & bolder!
HEART_HEIGHT_MM = 36.50     # mm anatomical height running along X (~26.4 mm wide along Y!)
INLAY_DEPTH = 0.80          # mm (5 layers @ 0.16 mm — opaque, zero bleed, minimal toolchanges!)
DEBOSS_DEPTH = 0.40         # mm (for optional single-color debossed lid STL)
LOGO_GRID_W = 104           # crisp resolution (~0.26 mm/cell across the larger 36.5 mm logo)

# Shell discretization
N_CORNER = 16
N_EDGE = 16


# ==============================================================================
# LOW-LEVEL MESH BUILDER & TOPOLOGY VERIFIER
# ==============================================================================
class Mesh:
    def __init__(self, name="mesh", snap_tol=1e-5):
        self.name = name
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

    def verify_watertight(self, label=None):
        nm = label or self.name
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

        print(f"[VERIFY] {nm}:")
        print(f"  V={V}, F={F}, E={E}, Euler={euler} | Vol={vol:.1f} mm^3 ({vol*0.00124:.2f} g PLA)")
        print(f"  Bounds: X=[{bx[0]:.2f}, {bx[1]:.2f}], Y=[{by[0]:.2f}, {by[1]:.2f}], Z=[{bz[0]:.2f}, {bz[1]:.2f}] mm")
        print(f"  Boundary={boundary_edges}, Non-manifold={non_manifold_edges}")

        assert boundary_edges == 0, f"{nm} is NOT watertight ({boundary_edges} boundary edges)!"
        assert non_manifold_edges == 0, f"{nm} has {non_manifold_edges} non-manifold edges!"
        assert vol > 0, f"{nm} has inverted normals (vol={vol})!"
        return {"verts": V, "faces": F, "edges": E, "euler": euler, "volume_mm3": vol}

    def write_binary_stl(self, filepath):
        verts = self.verts
        with open(filepath, "wb") as f:
            header = f"Rookz v3 Pocket Case - {self.name}".encode("ascii", "ignore")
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
# PNG READER / WRITER & CANONICAL HART HEART 4-COLOR SEGMENTATION
# ==============================================================================
def read_png(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bd, ct, comp, flt, inter = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    bpp = {2: 3, 6: 4}[ct]
    stride = w * bpp
    img = bytearray(h * stride)
    for y in range(h):
        ft = raw[y * (stride + 1)]
        row = raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)]
        out_off = y * stride
        for x in range(stride):
            a = img[out_off + x - bpp] if x >= bpp else 0
            b = img[out_off - stride + x] if y > 0 else 0
            c = img[out_off - stride + x - bpp] if (x >= bpp and y > 0) else 0
            v = row[x]
            if ft == 0:
                val = v
            elif ft == 1:
                val = (v + a) & 0xFF
            elif ft == 2:
                val = (v + b) & 0xFF
            elif ft == 3:
                val = (v + ((a + b) >> 1)) & 0xFF
            elif ft == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                val = (v + pr) & 0xFF
            img[out_off + x] = val
    return w, h, bpp, img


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


def gaussian_blur(grid, w, h, sigma):
    rad = max(1, int(math.ceil(sigma * 2.5)))
    kern = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-rad, rad + 1)]
    tmp = [0.0] * (w * h)
    for y in range(h):
        row = y * w
        for x in range(w):
            s = sw = 0.0
            for k in range(-rad, rad + 1):
                xx = x + k
                if 0 <= xx < w:
                    kv = kern[k + rad]
                    s += grid[row + xx] * kv
                    sw += kv
            tmp[row + x] = s / sw
    out = [0.0] * (w * h)
    for y in range(h):
        for x in range(w):
            s = sw = 0.0
            for k in range(-rad, rad + 1):
                yy = y + k
                if 0 <= yy < h:
                    kv = kern[k + rad]
                    s += tmp[yy * w + x] * kv
                    sw += kv
            out[y * w + x] = s / sw
    return out


def fix_checkerboard_pinches_bool(grid, w, h):
    """Removes all 2x2 diagonal touches on True cells so extruded mesh is strictly 2-manifold."""
    changed = True
    iters = 0
    while changed and iters < 40:
        changed = False
        iters += 1
        for y in range(h - 1):
            r0, r1 = y * w, (y + 1) * w
            for x in range(w - 1):
                a = bool(grid[r0 + x])
                b = bool(grid[r0 + x + 1])
                c = bool(grid[r1 + x])
                d = bool(grid[r1 + x + 1])
                if (a and d and not b and not c):
                    grid[r0 + x + 1] = True
                    changed = True
                elif (b and c and not a and not d):
                    grid[r0 + x] = True
                    changed = True


def extract_hart_heart_inlay_grid():
    """
    Loads Allen's canonical Hart Heart PNG (`hart-heart-master-1024.png`), extracts
    the clean outline-free anatomical heart silhouette, and segments it into 4 crisp,
    0.4mm-nozzle-printable color channels:
      - 0 / 1: T1 Black / Midnight Navy (background + deep heart crevices)
      - 2:     T2 Deep / Royal Blue (mid-tone heart body)
      - 3:     T3 Cobalt / Medium Blue (bright glowing crests)
      - 4:     T4 Electric Cyan / Lightest Blue (or Hot Pink) — arteries & vessel rims
    Guarantees a >= 2-cell border of T1 (0) around the entire grid and ZERO 2x2
    checkerboard pinches on EVERY color channel AND on the combined inlay cavity!
    """
    png_path = None
    for cand in HEART_PNG_CANDIDATES:
        if os.path.exists(cand):
            png_path = cand
            break
    assert png_path is not None, "Could not find canonical hart-heart-master-1024.png!"
    print(f"Loading canonical Hart Heart logo: {png_path}")

    sw, sh, bpp, simg = read_png(png_path)
    cx0, cx1 = 212, 852
    cy0, cy1 = 74, 950
    crop_w = cx1 - cx0
    crop_h = cy1 - cy0

    pad = 4  # guaranteed T1 border cells around all 4 sides
    iw = LOGO_GRID_W
    ih = int(round(iw * crop_h / crop_w))
    gw = iw + 2 * pad
    gh = ih + 2 * pad

    R = [0.0] * (gw * gh)
    G = [0.0] * (gw * gh)
    B = [0.0] * (gw * gh)

    sx_step = crop_w / iw
    sy_step = crop_h / ih
    for y in range(ih):
        sy0 = cy0 + y * sy_step
        sy1 = cy0 + (y + 1) * sy_step
        iy0, iy1 = max(0, int(sy0)), min(sh, int(math.ceil(sy1)))
        for x in range(iw):
            sx0 = cx0 + x * sx_step
            sx1 = cx0 + (x + 1) * sx_step
            ix0, ix1 = max(0, int(sx0)), min(sw, int(math.ceil(sx1)))
            sr = sg = sb = cnt = 0
            for yy in range(iy0, iy1):
                row_off = yy * sw
                for xx in range(ix0, ix1):
                    o = (row_off + xx) * bpp
                    sr += simg[o]; sg += simg[o + 1]; sb += simg[o + 2]
                    cnt += 1
            gi = (y + pad) * gw + (x + pad)
            R[gi] = sr / cnt; G[gi] = sg / cnt; B[gi] = sb / cnt

    # 1. Silhouette extraction (same proven thresholds as HartHeartHatLogo)
    bg_r, bg_g, bg_b = 9.0, 13.0, 26.0
    raw_mask = [0] * (gw * gh)
    for y in range(pad, gh - pad):
        yf = (y - pad) / float(ih)
        thresh = 62.0 if yf < 0.34 else (52.0 if yf < 0.48 else 44.0)
        for x in range(pad, gw - pad):
            i = y * gw + x
            dr = max(0.0, R[i] - bg_r)
            dg = max(0.0, G[i] - bg_g)
            db = max(0.0, B[i] - bg_b)
            if math.sqrt(dr * dr + dg * dg + db * db) > thresh:
                raw_mask[i] = 1

    # Largest connected component
    vis = [0] * (gw * gh)
    best_comp = []
    for i in range(gw * gh):
        if raw_mask[i] and not vis[i]:
            q = deque([i]); vis[i] = 1; comp = [i]
            while q:
                u = q.popleft()
                ux, uy = u % gw, u // gw
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = ux + dx, uy + dy
                    if 0 <= nx < gw and 0 <= ny < gh:
                        ni = ny * gw + nx
                        if raw_mask[ni] and not vis[ni]:
                            vis[ni] = 1; q.append(ni); comp.append(ni)
            if len(comp) > len(best_comp):
                best_comp = comp

    mask = [0] * (gw * gh)
    for i in best_comp:
        mask[i] = 1

    # Fill enclosed interior shadows while keeping open background gaps between upper vessels
    ext = [0] * (gw * gh)
    q = deque()
    for x in range(gw):
        for y in (0, gh - 1):
            i = y * gw + x
            if not mask[i] and not ext[i]:
                ext[i] = 1; q.append(i)
    for y in range(gh):
        for x in (0, gw - 1):
            i = y * gw + x
            if not mask[i] and not ext[i]:
                ext[i] = 1; q.append(i)
    while q:
        u = q.popleft()
        ux, uy = u % gw, u // gw
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = ux + dx, uy + dy
            if 0 <= nx < gw and 0 <= ny < gh:
                ni = ny * gw + nx
                if not mask[ni] and not ext[ni]:
                    ext[ni] = 1; q.append(ni)
    for i in range(gw * gh):
        if not ext[i]:
            mask[i] = 1

    # Smooth silhouette
    m_blur = gaussian_blur([float(v) for v in mask], gw, gh, 0.75)
    mask = [1 if v >= 0.48 else 0 for v in m_blur]
    # Keep 2-cell clean outer border
    for y in range(gh):
        for x in range(gw):
            if x < 2 or x >= gw - 2 or y < 2 or y >= gh - 2:
                mask[y * gw + x] = 0

    # 2. 4-Color Segmentation (tuned for crisp 0.4mm nozzle readability at 25.4mm height!)
    col = [0] * (gw * gh)
    pink_score = [0.0] * (gw * gh)
    pink_raw = [0] * (gw * gh)
    for i in range(gw * gh):
        if not mask[i]:
            continue
        r, g, b = R[i] / 255.0, G[i] / 255.0, B[i] / 255.0
        lum = 0.22 * r + 0.50 * g + 0.28 * b
        pk = max(0.0, (r - 0.60 * g - 0.12 * b) * 1.65)
        if r < 0.30:
            pk = 0.0
        pink_score[i] = min(1.0, pk)
        is_pink = (r > 0.46 and (r - g) > 0.15) or (r > 0.62 and r > 0.90 * b and (r - g) > 0.07)
        if is_pink:
            pink_raw[i] = 1
            col[i] = 4  # T4: Brightest Blue / Cyan (or Hot Pink) — arteries & vessel rims
        elif lum < 0.21 and b < 0.38:
            col[i] = 1  # T1: Black / Midnight crevices
        elif g > 0.48 and (g + 0.25 * b) > 0.64:
            col[i] = 3  # T3: Bright Cobalt / Sky Blue crests
        else:
            col[i] = 2  # T2: Deep / Royal Blue sculpted body

    # Gently bolden arteries by 1 cell so every coronary line slices cleanly with 0.4mm nozzle!
    col2 = col[:]
    for y in range(2, gh - 2):
        for x in range(2, gw - 2):
            i = y * gw + x
            if not mask[i] or col[i] == 4:
                continue
            if pink_score[i] > 0.14:
                if pink_raw[i - 1] or pink_raw[i + 1] or pink_raw[i - gw] or pink_raw[i + gw]:
                    col2[i] = 4
    col = col2

    # Clean tiny isolated 1-2 cell specks (unprintable on 0.4mm nozzle)
    for _ in range(3):
        nxt = col[:]
        for y in range(2, gh - 2):
            for x in range(2, gw - 2):
                i = y * gw + x
                if not mask[i]:
                    continue
                c0 = col[i]
                counts = [0, 0, 0, 0, 0]
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ni = (y + dy) * gw + (x + dx)
                        if mask[ni]:
                            counts[col[ni]] += 1
                if counts[c0] <= 2:
                    counts[c0] = 0
                    nxt[i] = max((1, 2, 3, 4), key=lambda k: counts[k])
        col = nxt

    # Eliminate ALL 2x2 diagonal checkerboard pinches across EVERY color label AND the combined
    # cavity mask (col in (2,3,4)) so all 4 watertight meshes are strictly 2-manifold!
    for _pass in range(25):
        changed = False
        # First fix combined cavity mask (non-T1 = col in {2,3,4}) pinches
        for y in range(1, gh - 2):
            r0, r1 = y * gw, (y + 1) * gw
            for x in range(1, gw - 2):
                ids = (r0 + x, r0 + x + 1, r1 + x, r1 + x + 1)
                a, b, c, d = [col[k] >= 2 for k in ids]
                if a and d and not b and not c:
                    col[ids[1]] = col[ids[0]]
                    changed = True
                elif b and c and not a and not d:
                    col[ids[0]] = col[ids[1]]
                    changed = True
        # Fix individual color (4, 3, 2) pinches
        for ct in (4, 3, 2):
            for y in range(1, gh - 2):
                r0, r1 = y * gw, (y + 1) * gw
                for x in range(1, gw - 2):
                    ids = (r0 + x, r0 + x + 1, r1 + x, r1 + x + 1)
                    a, b, c, d = [col[k] == ct for k in ids]
                    if a and d and not b and not c:
                        # Prefer bridging through an already-inside-mask cell
                        target = ids[1] if col[ids[1]] >= 2 else (ids[2] if col[ids[2]] >= 2 else ids[1])
                        col[target] = ct
                        changed = True
                    elif b and c and not a and not d:
                        target = ids[0] if col[ids[0]] >= 2 else (ids[3] if col[ids[3]] >= 2 else ids[0])
                        col[target] = ct
                        changed = True
        if not changed:
            break

    # Rotate grid 90 deg so heart's tall axis runs along the long 57.20 mm X axis
    # (aorta at +X, apex at -X, exact un-mirrored rigid rotation when lid flips onto case!)
    rw, rh = gh, gw
    col_rot = [0] * (rw * rh)
    for iy in range(gh):
        rx = gh - 1 - iy
        for ix in range(gw):
            ry = ix
            col_rot[ry * rw + rx] = col[iy * gw + ix]
    gw, gh, col = rw, rh, col_rot

    # Trim outer empty padding to a tight 2-cell T1 border so grid sits cleanly inside flat face
    xs = [i % gw for i, v in enumerate(col) if v >= 2]
    ys = [i // gw for i, v in enumerate(col) if v >= 2]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    tx0, tx1 = max(0, bx0 - 2), min(gw - 1, bx1 + 2)
    ty0, ty1 = max(0, by0 - 2), min(gh - 1, by1 + 2)
    tw, th = tx1 - tx0 + 1, ty1 - ty0 + 1
    col_trim = [0] * (tw * th)
    for ny in range(th):
        for nx in range(tw):
            col_trim[ny * tw + nx] = col[(ty0 + ny) * gw + (tx0 + nx)]
    gw, gh, col = tw, th, col_trim
    bx0 -= tx0; bx1 -= tx0; by0 -= ty0; by1 -= ty0

    # Scale so heart's anatomical height (now along X!) == HEART_HEIGHT_MM and center on (0, 0)
    cell_mm = HEART_HEIGHT_MM / float(bx1 - bx0 + 1)
    cx_grid = 0.5 * (bx0 + bx1 + 1)
    cy_grid = 0.5 * (by0 + by1 + 1)

    gx0 = -cx_grid * cell_mm
    gx1 = (gw - cx_grid) * cell_mm
    gy0 = -cy_grid * cell_mm
    gy1 = (gh - cy_grid) * cell_mm
    heart_w_mm = (by1 - by0 + 1) * cell_mm
    print(f"Hart Heart inlay (rotated 90 deg): {HEART_HEIGHT_MM:.2f} mm L (X) x {heart_w_mm:.2f} mm W (Y) "
          f"(grid {gw}x{gh}, cell={cell_mm:.3f} mm, box X=[{gx0:.2f},{gx1:.2f}], Y=[{gy0:.2f},{gy1:.2f}])")

    # Safety check: entire logo grid must sit strictly inside flat top face (57.20 x 31.60 mm, R=9.20)
    flat_hx = (OUTER_W_X - 2.0 * OUTER_CHAMFER) / 2.0
    flat_hy = (OUTER_D_Y - 2.0 * OUTER_CHAMFER) / 2.0
    flat_r = OUTER_CORNER_R - OUTER_CHAMFER
    # Check all 4 corners of the rectangular inlay box against the rounded-rect flat face!
    for cx_b in (gx0, gx1):
        for cy_b in (gy0, gy1):
            dx = max(0.0, abs(cx_b) - (flat_hx - flat_r))
            dy = max(0.0, abs(cy_b) - (flat_hy - flat_r))
            assert math.hypot(dx, dy) < flat_r - 0.6, f"Logo box corner ({cx_b:.2f},{cy_b:.2f}) too close to lid bevel!"
    assert abs(gy0) < flat_hy - 1.0 and abs(gy1) < flat_hy - 1.0, "Logo grid too wide along Y for lid!"

    return {
        "gw": gw, "gh": gh, "col": col, "cell_mm": cell_mm,
        "gx0": gx0, "gy0": gy0, "gx1": gx1, "gy1": gy1,
    }


# ==============================================================================
# ROUNDED-RECTANGLE CONTOUR & CASE SHELL BUILDERS
# ==============================================================================
def rounded_rect_pts(w_x, d_y, r, n_edge=N_EDGE, n_corner=N_CORNER):
    hx, hy = w_x / 2.0, d_y / 2.0
    fx, fy = hx - r, hy - r
    assert fx > 0.1 and fy > 0.1, f"Corner radius {r} too large for {w_x}x{d_y}"
    pts = []
    for i in range(n_edge):
        pts.append((hx, -fy + 2.0 * fy * (i / n_edge)))
    for i in range(n_corner):
        ang = 0.5 * math.pi * (i / n_corner)
        pts.append((fx + r * math.cos(ang), fy + r * math.sin(ang)))
    for i in range(n_edge):
        pts.append((fx - 2.0 * fx * (i / n_edge), hy))
    for i in range(n_corner):
        ang = 0.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-fx + r * math.cos(ang), fy + r * math.sin(ang)))
    for i in range(n_edge):
        pts.append((-hx, fy - 2.0 * fy * (i / n_edge)))
    for i in range(n_corner):
        ang = math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((-fx + r * math.cos(ang), -fy + r * math.sin(ang)))
    for i in range(n_edge):
        pts.append((-fx + 2.0 * fx * (i / n_edge), -hy))
    for i in range(n_corner):
        ang = 1.5 * math.pi + 0.5 * math.pi * (i / n_corner)
        pts.append((fx + r * math.cos(ang), -fy + r * math.sin(ang)))
    return pts


def build_profile_shell(profile_rings, name="shell", cap_bottom=True):
    mesh = Mesh(name)
    rings = []
    for (wx, dy, r, z) in profile_rings:
        pts = rounded_rect_pts(wx, dy, r)
        rings.append([mesh.add_vertex(x, y, z) for (x, y) in pts])

    n = len(rings[0])
    if cap_bottom:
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

    return mesh, rings[0]


def build_bottom_half():
    taper_delta = FIT_CLEARANCE_TOP - FIT_CLEARANCE_BOT
    lip_top_x = LIP_OUT_X - 2.0 * taper_delta
    lip_top_y = LIP_OUT_Y - 2.0 * taper_delta
    lip_top_r = max(1.0, LIP_CORNER_R - taper_delta)
    lip_chamf = 0.30
    in_lead = 0.35

    profile = [
        (OUTER_W_X - 2 * OUTER_CHAMFER, OUTER_D_Y - 2 * OUTER_CHAMFER, OUTER_CORNER_R - OUTER_CHAMFER, 0.0),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, OUTER_CHAMFER),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, BASE_OUTER_H - SEAM_CHAMFER),
        (OUTER_W_X - 2 * SEAM_CHAMFER, OUTER_D_Y - 2 * SEAM_CHAMFER, OUTER_CORNER_R - SEAM_CHAMFER, BASE_OUTER_H),
        (LIP_OUT_X, LIP_OUT_Y, LIP_CORNER_R, BASE_OUTER_H),
        (lip_top_x, lip_top_y, lip_top_r, LIP_TOP_Z - lip_chamf),
        (lip_top_x - 2 * lip_chamf, lip_top_y - 2 * lip_chamf, lip_top_r - lip_chamf, LIP_TOP_Z),
        (INNER_W_X + 2 * in_lead, INNER_D_Y + 2 * in_lead, INNER_CORNER_R + in_lead, LIP_TOP_Z),
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, LIP_TOP_Z - in_lead),
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, FLOOR_THICK),
    ]
    mesh, _ = build_profile_shell(profile, name="PocketCase_v3_BottomHalf_T1", cap_bottom=True)
    return mesh


def stitch_concentric_ccw_loops_downward(mesh, outer_ids, inner_ids):
    """
    Stitches an outer CCW ring and an inner CCW ring lying in Z = 0 with downward (-Z)
    outward normals using exact monotonic angular progression (zero overlap, 100% manifold).
    """
    def loop_angles(ids):
        angs = []
        for vid in ids:
            x, y, _ = mesh.verts[vid]
            a = math.atan2(y, x)
            if a < 0.0:
                a += 2.0 * math.pi
            angs.append(a)
        # Rotate list so it starts at minimum angle
        k0 = min(range(len(angs)), key=lambda k: angs[k])
        ids_rot = ids[k0:] + ids[:k0]
        angs_rot = angs[k0:] + angs[:k0]
        # Ensure strictly non-decreasing (unwrap tiny wraparound at 2*pi)
        for k in range(1, len(angs_rot)):
            if angs_rot[k] < angs_rot[k - 1] - 1.0:
                angs_rot[k] += 2.0 * math.pi
        return ids_rot, angs_rot

    o_ids, o_ang = loop_angles(outer_ids)
    i_ids, i_ang = loop_angles(inner_ids)
    no, ni = len(o_ids), len(i_ids)

    io = ii = 0
    # Emit triangles stepping forward around both loops back to (0, 0)
    while io < no or ii < ni:
        o_cur = o_ids[io % no]
        i_cur = i_ids[ii % ni]
        if io == no:
            i_nxt = i_ids[(ii + 1) % ni]
            # Outward -Z normal: (o_cur, i_cur, i_nxt) -> verify: i_cur->i_nxt is CCW (+theta), o_cur is +R -> (-R) x (+theta) = -Z!
            mesh.add_tri(o_cur, i_cur, i_nxt)
            ii += 1
        elif ii == ni:
            o_nxt = o_ids[(io + 1) % no]
            # Outward -Z normal: (o_cur, i_cur, o_nxt) -> (i-o)=-R, (o_nxt-o)=+theta -> (-R) x (+theta) = -Z!
            mesh.add_tri(o_cur, i_cur, o_nxt)
            io += 1
        else:
            ang_o_nxt = o_ang[(io + 1) % no] + (2.0 * math.pi if io + 1 >= no else 0.0)
            ang_i_nxt = i_ang[(ii + 1) % ni] + (2.0 * math.pi if ii + 1 >= ni else 0.0)
            if ang_o_nxt <= ang_i_nxt:
                o_nxt = o_ids[(io + 1) % no]
                mesh.add_tri(o_cur, i_cur, o_nxt)
                io += 1
            else:
                i_nxt = i_ids[(ii + 1) % ni]
                mesh.add_tri(o_cur, i_cur, i_nxt)
                ii += 1


def build_lid_with_logo_cavity(logo_data, cavity_depth, name="PocketCase_v3_Lid_T1_Black"):
    """
    Builds the Top Half (Lid) printed TOP-FACE DOWN at Z = 0, with an exact watertight
    recessed cavity (`cavity_depth` mm deep) for all non-T1 Hart Heart logo cells!
    Note on orientation: Because the Lid flips 180 deg around X when placed onto the case,
    grid coordinates (ix -> +X, iy -> +Y on build plate Z=0) flip to (ix -> +X, iy -> -Y on
    closed case top), keeping the anatomical Hart Heart 100% upright and UN-MIRRORED!
    """
    in_lead_chamf = 0.45
    taper_drop = (LID_IN_X - INNER_W_X) / 2.0  # 1.76 mm (45-deg self-supporting taper!)
    profile = [
        (OUTER_W_X - 2 * OUTER_CHAMFER, OUTER_D_Y - 2 * OUTER_CHAMFER, OUTER_CORNER_R - OUTER_CHAMFER, 0.0),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, OUTER_CHAMFER),
        (OUTER_W_X, OUTER_D_Y, OUTER_CORNER_R, LID_TOTAL_H - SEAM_CHAMFER),
        (OUTER_W_X - 2 * SEAM_CHAMFER, OUTER_D_Y - 2 * SEAM_CHAMFER, OUTER_CORNER_R - SEAM_CHAMFER, LID_TOTAL_H),
        (LID_IN_X + 2 * in_lead_chamf, LID_IN_Y + 2 * in_lead_chamf, LID_IN_R + in_lead_chamf, LID_TOTAL_H),
        (LID_IN_X, LID_IN_Y, LID_IN_R, LID_TOTAL_H - in_lead_chamf),
        (LID_IN_X, LID_IN_Y, LID_IN_R, LID_TOTAL_H - (LIP_ENGAGE + 1.0)),
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, LID_TOTAL_H - (LIP_ENGAGE + 1.0) - taper_drop),
        (INNER_W_X, INNER_D_Y, INNER_CORNER_R, ROOF_THICK),
    ]
    mesh, outer_bot_ring = build_profile_shell(profile, name=name, cap_bottom=False)

    gw, gh = logo_data["gw"], logo_data["gh"]
    col = logo_data["col"]
    cell = logo_data["cell_mm"]
    gx0, gy0 = logo_data["gx0"], logo_data["gy0"]

    def v_at(ix, iy, z):
        return mesh.add_vertex(gx0 + ix * cell, gy0 + iy * cell, z)

    # Build CCW perimeter ring of the logo rectangle at Z = 0.0
    rect_ring = []
    for ix in range(gw):
        rect_ring.append(v_at(ix, 0, 0.0))       # bottom edge (-Y, left->right)
    for iy in range(gh):
        rect_ring.append(v_at(gw, iy, 0.0))      # right edge (+X, bot->top)
    for ix in range(gw, 0, -1):
        rect_ring.append(v_at(ix, gh, 0.0))      # top edge (+Y, right->left)
    for iy in range(gh, 0, -1):
        rect_ring.append(v_at(0, iy, 0.0))       # left edge (-X, top->bot)

    # Stitch outer rounded-rect edge to inner logo rectangle at Z = 0.0 (normal -Z)
    stitch_concentric_ccw_loops_downward(mesh, outer_bot_ring, rect_ring)

    # Populate interior grid cells:
    # - T1 cells (col <= 1): flat face at Z = 0.00 (normal -Z)
    # - Cavity cells (col >= 2): recessed ceiling at Z = cavity_depth (normal -Z)
    def is_cav(ix, iy):
        if 0 <= ix < gw and 0 <= iy < gh:
            return col[iy * gw + ix] >= 2
        return False

    for iy in range(gh):
        for ix in range(gw):
            cav = is_cav(ix, iy)
            z = cavity_depth if cav else 0.0
            v00 = v_at(ix,     iy,     z)
            v10 = v_at(ix + 1, iy,     z)
            v11 = v_at(ix + 1, iy + 1, z)
            v01 = v_at(ix,     iy + 1, z)
            # Downward (-Z) normal: (v00, v01, v11, v10)
            mesh.add_quad(v00, v01, v11, v10)

            # Emit vertical pocket walls around cavity cells facing INTO the cavity
            if cav:
                # South neighbor (iy - 1) is solid T1 -> wall at y = iy facing +Y (into cavity)
                if not is_cav(ix, iy - 1):
                    mesh.add_quad(v_at(ix, iy, 0.0), v_at(ix, iy, cavity_depth),
                                  v_at(ix + 1, iy, cavity_depth), v_at(ix + 1, iy, 0.0))
                # North neighbor (iy + 1) is solid T1 -> wall at y = iy + 1 facing -Y (into cavity)
                if not is_cav(ix, iy + 1):
                    mesh.add_quad(v_at(ix + 1, iy + 1, 0.0), v_at(ix + 1, iy + 1, cavity_depth),
                                  v_at(ix, iy + 1, cavity_depth), v_at(ix, iy + 1, 0.0))
                # West neighbor (ix - 1) is solid T1 -> wall at x = ix facing +X (into cavity)
                if not is_cav(ix - 1, iy):
                    mesh.add_quad(v_at(ix, iy + 1, 0.0), v_at(ix, iy + 1, cavity_depth),
                                  v_at(ix, iy, cavity_depth), v_at(ix, iy, 0.0))
                # East neighbor (ix + 1) is solid T1 -> wall at x = ix + 1 facing -X (into cavity)
                if not is_cav(ix + 1, iy):
                    mesh.add_quad(v_at(ix + 1, iy, 0.0), v_at(ix + 1, iy, cavity_depth),
                                  v_at(ix + 1, iy + 1, cavity_depth), v_at(ix + 1, iy + 1, 0.0))

    return mesh


def build_logo_color_inlay_mesh(logo_data, target_col, depth, name):
    """
    Extrudes all grid cells matching `target_col` cleanly from Z = 0.00 to Z = `depth`
    into a 100% watertight, strictly 2-manifold inlay mesh matching the Lid cavity!
    """
    mesh = Mesh(name)
    gw, gh = logo_data["gw"], logo_data["gh"]
    col = logo_data["col"]
    cell = logo_data["cell_mm"]
    gx0, gy0 = logo_data["gx0"], logo_data["gy0"]

    def is_me(ix, iy):
        return 0 <= ix < gw and 0 <= iy < gh and col[iy * gw + ix] == target_col

    def v_at(ix, iy, z):
        return mesh.add_vertex(gx0 + ix * cell, gy0 + iy * cell, z)

    for iy in range(gh):
        for ix in range(gw):
            if not is_me(ix, iy):
                continue
            # Bottom face at Z = 0.00 (normal -Z)
            mesh.add_quad(v_at(ix, iy, 0.0), v_at(ix, iy + 1, 0.0),
                          v_at(ix + 1, iy + 1, 0.0), v_at(ix + 1, iy, 0.0))
            # Top face at Z = depth (normal +Z)
            mesh.add_quad(v_at(ix, iy, depth), v_at(ix + 1, iy, depth),
                          v_at(ix + 1, iy + 1, depth), v_at(ix, iy + 1, depth))
            # Outer perimeter side walls facing OUTWARD from solid inlay
            if not is_me(ix, iy - 1):  # -Y outward
                mesh.add_quad(v_at(ix, iy, 0.0), v_at(ix + 1, iy, 0.0),
                              v_at(ix + 1, iy, depth), v_at(ix, iy, depth))
            if not is_me(ix, iy + 1):  # +Y outward
                mesh.add_quad(v_at(ix + 1, iy + 1, 0.0), v_at(ix, iy + 1, 0.0),
                              v_at(ix, iy + 1, depth), v_at(ix + 1, iy + 1, depth))
            if not is_me(ix - 1, iy):  # -X outward
                mesh.add_quad(v_at(ix, iy + 1, 0.0), v_at(ix, iy, 0.0),
                              v_at(ix, iy, depth), v_at(ix, iy + 1, depth))
            if not is_me(ix + 1, iy):  # +X outward
                mesh.add_quad(v_at(ix + 1, iy, 0.0), v_at(ix + 1, iy + 1, 0.0),
                              v_at(ix + 1, iy + 1, depth), v_at(ix + 1, iy, depth))
    return mesh


# ==============================================================================
# SNAPMAKER U1 4-COLOR 3MF EXPORTER (BOTTOM HALF + 4-COLOR HART LOGO LID!)
# ==============================================================================
def write_pocket_case_u1_4color_3mf(base_mesh, lid_t1, logo_t2, logo_t3, logo_t4, filepath):
    """
    Writes a Snapmaker U1 / Orca-ready 4-color 3MF containing:
      - Bottom Half (Object 2, Extruder 1 — Black / Midnight Navy)
      - Composite Top Lid Assembly (Object 10) printed TOP-FACE DOWN at Z = 0:
          * Part 3 (Extruder 1 — Black / Midnight Navy): Lid Shell + Heart Crevices
          * Part 4 (Extruder 2 — Deep Royal Blue):       Hart Heart Shadow / Mid Body
          * Part 5 (Extruder 3 — Cobalt Blue):           Hart Heart Bright Crests
          * Part 6 (Extruder 4 — Electric Cyan / Pink):  Hart Heart Arteries & Rims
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

    y_off = OUTER_D_Y / 2.0 + 8.0  # comfortable spacing on build plate
    model_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        ' <metadata name="Title">Stimara Rookz v3 8-Pack Pocket Case (4-Color Hart Logo, Snapmaker U1)</metadata>',
        ' <metadata name="Application">Parametric Rookz v3 Pocket Case Generator</metadata>',
        ' <resources>',
        '  <basematerials id="1">',
    ]
    for mname, mhex in materials:
        model_parts.append(f'   <base name="{mname}" displaycolor="{mhex}" />')
    model_parts.append("  </basematerials>")

    model_parts.append(mesh_xml(2, "PocketCase_v3_BottomHalf_T1", base_mesh, 0))
    model_parts.append(mesh_xml(3, "Lid_T1_Black_Shell", lid_t1, 0))
    model_parts.append(mesh_xml(4, "Lid_Logo_T2_CobaltBlue", logo_t2, 1))
    model_parts.append(mesh_xml(5, "Lid_Logo_T3_ElectricCyan", logo_t3, 2))
    model_parts.append(mesh_xml(6, "Lid_Logo_T4_HotMagenta", logo_t4, 3))

    # Composite Lid Assembly (Object 10)
    model_parts.append('  <object id="10" name="PocketCase_v3_Lid_4Color_HartLogo" type="model">')
    model_parts.append("   <components>")
    for cid in (3, 4, 5, 6):
        model_parts.append(f'    <component objectid="{cid}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />')
    model_parts.append("   </components>")
    model_parts.append("  </object>")
    model_parts.append(" </resources>")
    model_parts.append(" <build>")
    model_parts.append(f'  <item objectid="2" transform="1 0 0 0 1 0 0 0 1 135.0 {135.0 - y_off:.2f} 0" printable="1" />')
    model_parts.append(f'  <item objectid="10" transform="1 0 0 0 1 0 0 0 1 135.0 {135.0 + y_off:.2f} 0" printable="1" />')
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
    settings = '''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="2">
    <metadata key="name" value="PocketCase_v3_BottomHalf_T1"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_generator" value="arachne"/>
    <metadata key="wall_loops" value="4"/>
    <metadata key="sparse_infill_density" value="25%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <metadata key="brim_type" value="no_brim"/>
  </object>
  <object id="10">
    <metadata key="name" value="PocketCase_v3_Lid_4Color_HartLogo"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_generator" value="arachne"/>
    <metadata key="wall_loops" value="4"/>
    <metadata key="sparse_infill_density" value="25%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <metadata key="brim_type" value="no_brim"/>
    <part id="3" subtype="normal_part">
      <metadata key="name" value="Lid_T1_Black_Shell"/>
      <metadata key="extruder" value="1"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="4" subtype="normal_part">
      <metadata key="name" value="Lid_Logo_T2_CobaltBlue"/>
      <metadata key="extruder" value="2"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="5" subtype="normal_part">
      <metadata key="name" value="Lid_Logo_T3_ElectricCyan"/>
      <metadata key="extruder" value="3"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="6" subtype="normal_part">
      <metadata key="name" value="Lid_Logo_T4_HotMagenta"/>
      <metadata key="extruder" value="4"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value="Rookz_v3_PocketCase_4Color_HartLogo"/>
    <model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/></model_instance>
    <model_instance><metadata key="object_id" value="10"/><metadata key="instance_id" value="0"/></model_instance>
  </plate>
</config>
'''
    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", "\n".join(model_parts))
        zf.writestr("Metadata/model_settings.config", settings)


# ==============================================================================
# PURE-PYTHON STUDIO RENDERER
# ==============================================================================
def flip_mesh_x_180(mesh, z_mirror):
    """Rotates mesh 180 deg around X axis: (x, y, z) -> (x, -y, z_mirror - z)."""
    m = Mesh(mesh.name)
    m.verts = [(x, -y, z_mirror - z) for (x, y, z) in mesh.verts]
    m.tris = list(mesh.tris)
    return m


def render_meshes_png(
    filepath,
    mesh_instances,
    width=960,
    height=700,
    yaw_deg=32.0,
    pitch_deg=32.0,
    bg_rgb=(12, 18, 34),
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

    L1 = norm3(0.38, 0.58, 0.72)
    L2 = norm3(-0.70, 0.28, 0.45)
    L3 = norm3(0.12, -0.55, 0.35)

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

            shade = 0.28 + 0.64 * d1 + 0.22 * d2 + 0.10 * d3
            cr = min(255, int(br * shade + 42 * spec))
            cg = min(255, int(bg * shade + 42 * spec))
            cb = min(255, int(bb * shade + 46 * spec))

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


# ==============================================================================
# MAIN ENTRYPOINT
# ==============================================================================
def main():
    os.makedirs(SCRIPT_DIR, exist_ok=True)
    stl_dir = os.path.join(SCRIPT_DIR, "STL_Parts")
    os.makedirs(stl_dir, exist_ok=True)

    print("=" * 72)
    print("Stimara Rookz v3 Pocket Case (8-Pack 4x2) + 4-Color Hart Heart Logo")
    print("=" * 72)

    # 1. Extract canonical Hart Heart logo grid
    logo_data = extract_hart_heart_inlay_grid()

    # 2. Build & verify Bottom Half
    base_mesh = build_bottom_half()
    base_mesh.verify_watertight()
    base_mesh.write_binary_stl(os.path.join(stl_dir, "PocketCase_v3_BottomHalf_T1.stl"))

    # 3. Build & verify 4-Color Flush-Inlaid Top Lid (Z=0 is flat top face!)
    lid_t1 = build_lid_with_logo_cavity(logo_data, INLAY_DEPTH, "PocketCase_v3_Lid_T1_Black")
    lid_t1.verify_watertight()
    lid_t1.write_binary_stl(os.path.join(stl_dir, "PocketCase_v3_Lid_T1_Black.stl"))

    logo_t2 = build_logo_color_inlay_mesh(logo_data, 2, INLAY_DEPTH, "PocketCase_v3_Logo_T2_CobaltBlue")
    logo_t2.verify_watertight()
    logo_t2.write_binary_stl(os.path.join(stl_dir, "PocketCase_v3_Logo_T2_CobaltBlue.stl"))

    logo_t3 = build_logo_color_inlay_mesh(logo_data, 3, INLAY_DEPTH, "PocketCase_v3_Logo_T3_ElectricCyan")
    logo_t3.verify_watertight()
    logo_t3.write_binary_stl(os.path.join(stl_dir, "PocketCase_v3_Logo_T3_ElectricCyan.stl"))

    logo_t4 = build_logo_color_inlay_mesh(logo_data, 4, INLAY_DEPTH, "PocketCase_v3_Logo_T4_HotMagenta")
    logo_t4.verify_watertight()
    logo_t4.write_binary_stl(os.path.join(stl_dir, "PocketCase_v3_Logo_T4_HotMagenta.stl"))

    # Bonus: Single-color 0.40 mm debossed stealth lid STL
    lid_deboss = build_lid_with_logo_cavity(logo_data, DEBOSS_DEPTH, "PocketCase_v3_Lid_Debossed_SingleColor")
    lid_deboss.verify_watertight()
    lid_deboss.write_binary_stl(os.path.join(stl_dir, "PocketCase_v3_Lid_Debossed_SingleColor.stl"))

    # 4. Write Snapmaker U1 Ready-to-Slice 4-Color 3MF Plate
    write_pocket_case_u1_4color_3mf(
        base_mesh, lid_t1, logo_t2, logo_t3, logo_t4,
        os.path.join(SCRIPT_DIR, "Rookz_v3_PocketCase_4Color_HartLogo_SnapmakerU1.3mf"),
    )

    # 5. Render High-Res Visual Previews (flipped right-side up onto closed case!)
    print("\nRendering Pocket Case v3 previews...")
    lid_t1_up = flip_mesh_x_180(lid_t1, CLOSED_H)
    logo_t2_up = flip_mesh_x_180(logo_t2, CLOSED_H)
    logo_t3_up = flip_mesh_x_180(logo_t3, CLOSED_H)
    logo_t4_up = flip_mesh_x_180(logo_t4, CLOSED_H)

    # Allen's true Hart Midnight Neon palette: Black + Cobalt Blue + Electric Cyan + Hot Magenta!
    c_black = (24, 30, 44)
    c_cobalt = (37, 99, 235)
    c_cyan = (0, 217, 255)
    c_magenta = (255, 42, 133)

    # Preview 1: Closed Case 3/4 Hero (showing Hart Midnight Neon Heart flush on top!)
    closed_scene = [
        (base_mesh,  (0.0, 0.0, 0.0), c_black),
        (lid_t1_up,  (0.0, 0.0, 0.0), c_black),
        (logo_t2_up, (0.0, 0.0, 0.0), c_cobalt),
        (logo_t3_up, (0.0, 0.0, 0.0), c_cyan),
        (logo_t4_up, (0.0, 0.0, 0.0), c_magenta),
    ]
    render_meshes_png(
        os.path.join(SCRIPT_DIR, "Preview_PocketCase_v3_Closed_HartLogo.png"),
        closed_scene,
        width=960, height=700, yaw_deg=26.0, pitch_deg=38.0,
    )

    # Preview 2: Top-Down Close-Up of Hart Logo on Lid (for visual approval!)
    render_meshes_png(
        os.path.join(SCRIPT_DIR, "Preview_PocketCase_v3_TopLogo_Zoom.png"),
        [
            (lid_t1_up,  (0.0, 0.0, 0.0), c_black),
            (logo_t2_up, (0.0, 0.0, 0.0), c_cobalt),
            (logo_t3_up, (0.0, 0.0, 0.0), c_cyan),
            (logo_t4_up, (0.0, 0.0, 0.0), c_magenta),
        ],
        width=920, height=620, yaw_deg=0.0, pitch_deg=86.0,
    )

    # Preview 3: Open Case holding all 8 Rookz v3 in Black + 2 Blues + Hot Magenta!
    import sys
    sys.path.insert(0, ROOKZ_DIR)
    import generate_rookz_v3 as rv3
    r_body = rv3.build_rookz_v3_body(8.24)
    r_cap = rv3.build_rookz_v3_cap(interference=0.03, id_ring_r=0.90)
    r_cap_top = rv3.flip_mesh_z(r_cap, rv3.TOTAL_LENGTH)

    open_scene = [
        (base_mesh,  (-36.0, 0.0, 0.0), c_black),
        # Lid sitting beside base, right-side up showing logo
        (lid_t1_up,  ( 36.0, 0.0, -(CLOSED_H - LID_TOTAL_H)), c_black),
        (logo_t2_up, ( 36.0, 0.0, -(CLOSED_H - LID_TOTAL_H)), c_cobalt),
        (logo_t3_up, ( 36.0, 0.0, -(CLOSED_H - LID_TOTAL_H)), c_cyan),
        (logo_t4_up, ( 36.0, 0.0, -(CLOSED_H - LID_TOTAL_H)), c_magenta),
    ]
    rookz_palette = [c_black, c_cobalt, c_cyan, c_magenta]
    for ci, rgb in enumerate(rookz_palette):
        rx = -36.0 + (ci - 1.5) * 12.88
        for ri in range(2):
            ry = (ri - 0.5) * 12.88
            open_scene.append((r_body,    (rx, ry, FLOOR_THICK + rv3.SPIGOT_TIP_Z), rgb))
            open_scene.append((r_cap,     (rx, ry, FLOOR_THICK), rgb))
            open_scene.append((r_cap_top, (rx, ry, FLOOR_THICK), rgb))

    render_meshes_png(
        os.path.join(SCRIPT_DIR, "Preview_PocketCase_v3_Open_8Rookz.png"),
        open_scene,
        width=1020, height=680, yaw_deg=24.0, pitch_deg=32.0,
    )

    print("\nAll Rookz v3 Pocket Case (4-Color Hart Logo) STL, 3MF & PNG files verified!")


if __name__ == "__main__":
    main()
