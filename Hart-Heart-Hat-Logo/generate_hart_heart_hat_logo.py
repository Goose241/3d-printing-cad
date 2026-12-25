"""
Hart Midnight Neon — 3D Sculptural Hat Emblem & Magnetic Inner Backer Plate
============================================================================
Generates a true 3D-sculpted (non-flat, deeply contoured) anatomical heart hat
emblem directly from Allen's canonical Hart Midnight Neon master logo
(`hart-heart-master-1024.png`), curved to match a structured baseball/trucker
cap crown and equipped with a hidden magnetic snap-on mounting system using
2x 8x2 mm neodymium disc magnets in the emblem + 2x in a curved inner hat
backer plate (no glue, no holes, zero rotation).

Outputs:
  1. Hart_Heart_Hat_Emblem_4Color_SnapmakerU1.3mf
       Ready-to-slice 4-color Snapmaker U1 plate (Emblem + Inner Backer Plate):
         - T1 (Extruder 1): Midnight Navy / Black (#080d1a) — core, curved back,
                            magnet pockets, deep crevices & inner backer plate
         - T2 (Extruder 2): Cobalt Blue (#2563eb) — sculpted mid-tone body
         - T3 (Extruder 3): Electric Cyan (#00d9ff) — bright glowing crests
         - T4 (Extruder 4): Hot Pink (#ff2a85) — raised coronary arteries & vessel rims
  2. STL_Parts/T1..T4 individual watertight color STLs
  3. Hart_Heart_Hat_Emblem_SingleColor.stl (unified solid sculptural emblem)
  4. Hart_Heart_Hat_Inner_Backer_Plate.stl (curved ergonomic inner hat magnet plate)
  5. Multi-angle 3D mesh renders (Front 3/4 Hero, Side Curvature & Depth Profile, Back & Magnets)

Zero external dependencies (Python 3 standard library only).
"""

import math
import os
import struct
import zlib
import zipfile
from collections import defaultdict, deque

# ==============================================================================
# PARAMETRIC CONFIGURATION
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_PNG = os.path.join(BASE_DIR, "hart-heart-master-1024.png")
STL_DIR = os.path.join(BASE_DIR, "STL_Parts")
STL_3C_DIR = os.path.join(BASE_DIR, "STL_Parts_3Color")

# Emblem overall dimensions
HEART_HEIGHT_MM = 60.0       # Target height (standard structured cap front emblem)
GRID_W = 192                 # Working grid width (~0.23 mm/cell, finer than 0.4 mm nozzle)

# Baseball / trucker cap crown curvature
R_CAP_X = 95.0               # Horizontal forehead/crown curvature radius (mm)
R_CAP_Y = 260.0              # Gentle vertical crown taper radius (mm)
HAT_FABRIC_THICKNESS = 2.0   # Assumed cap buckram + fabric thickness for inner backer curve

# Multi-color surface veneer thickness (opaque, zero bleed-through)
COLOR_VENEER_DEPTH = 1.50    # mm (~10 layers at 0.15 mm)
MIN_CORE_THICKNESS = 1.00    # mm minimum structural core backing

# Magnetic Snap-On System (2x 8x2 mm neodymium disc magnets per side)
# Exact 8.40 x 8.40 x 2.00 mm flat-seated circular magnet pockets!
MAGNET_BORE_DIAM = 8.40      # mm flat pocket seating diameter (exact 8.4 x 8.4 mm)
MAGNET_POCKET_DEPTH = 2.00   # mm exact pocket depth (8.4 x 8.4 x 2.0 mm)
MAGNET_CHAMFER = 0.25        # mm crisp 45-deg lead-in mouth chamfer
MAGNET_Y_UPPER = 1.5         # mm (relative to heart Y center)
MAGNET_Y_LOWER = -16.5       # mm (18.0 mm vertical center-to-center spacing, zero rotation)
MAGNET_X_OFFSET = 0.0        # mm (strictly on horizontal curve apex for flush seating)

# Inner Hat Backer Plate (smooth pill capsule worn inside cap forehead)
BACKER_WIDTH = 17.0          # mm
BACKER_HEIGHT = 36.0         # mm (covers both magnets with generous rounded ends)
BACKER_THICKNESS = 3.30      # mm total thickness (1.30 mm smooth comfort wall behind 2.0 mm magnets)
BACKER_BEVEL = 1.55          # mm ergonomic dome bevel on forehead-facing side


# ==============================================================================
# PNG READER / WRITER (STDLIB ONLY)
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


def write_png(path, w, h, rgb_bytes):
    def chunk(ctype, payload):
        c = ctype + payload
        return struct.pack(">I", len(payload)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb_bytes[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)


# ==============================================================================
# IMAGE PROCESSING & SCULPTURAL DEPTH FIELD
# ==============================================================================
def gaussian_blur(grid, w, h, sigma, mask=None):
    rad = max(1, int(math.ceil(sigma * 2.5)))
    kern = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-rad, rad + 1)]
    tmp = [0.0] * (w * h)
    for y in range(h):
        row = y * w
        for x in range(w):
            if mask is not None and not mask[row + x]:
                continue
            s = 0.0
            sw = 0.0
            for k in range(-rad, rad + 1):
                xx = x + k
                if 0 <= xx < w:
                    idx = row + xx
                    if mask is None or mask[idx]:
                        kv = kern[k + rad]
                        s += grid[idx] * kv
                        sw += kv
            tmp[row + x] = s / sw if sw > 0 else 0.0
    out = [0.0] * (w * h)
    for y in range(h):
        for x in range(w):
            idx0 = y * w + x
            if mask is not None and not mask[idx0]:
                continue
            s = 0.0
            sw = 0.0
            for k in range(-rad, rad + 1):
                yy = y + k
                if 0 <= yy < h:
                    idx = yy * w + x
                    if mask is None or mask[idx]:
                        kv = kern[k + rad]
                        s += tmp[idx] * kv
                        sw += kv
            out[idx0] = s / sw if sw > 0 else 0.0
    return out


def compute_edt(mask, w, h):
    INF = 1e9
    f = [0.0 if not mask[i] else INF for i in range(w * h)]

    def dt1d(arr, n):
        v = [0] * n
        z = [0.0] * (n + 1)
        k = 0
        v[0] = 0
        z[0] = -INF
        z[1] = INF
        for q in range(1, n):
            fq = arr[q]
            while True:
                vk = v[k]
                s = ((fq + q * q) - (arr[vk] + vk * vk)) / (2.0 * (q - vk))
                if s <= z[k]:
                    k -= 1
                else:
                    break
            k += 1
            v[k] = q
            z[k] = s
            z[k + 1] = INF
        out = [0.0] * n
        k = 0
        for q in range(n):
            while z[k + 1] < q:
                k += 1
            d = q - v[k]
            out[q] = d * d + arr[v[k]]
        return out

    tmp = [0.0] * (w * h)
    for x in range(w):
        col = [f[y * w + x] for y in range(h)]
        dcol = dt1d(col, h)
        for y in range(h):
            tmp[y * w + x] = dcol[y]
    out = [0.0] * (w * h)
    for y in range(h):
        row = tmp[y * w : (y + 1) * w]
        drow = dt1d(row, w)
        base = y * w
        for x in range(w):
            out[base + x] = math.sqrt(drow[x])
    return out


def fix_checkerboard_pinches(grid, w, h, target_val, fill_val_fn):
    """
    Remove all 2x2 diagonal-only corner touches (`target_val` on opposite corners
    and non-`target_val` on the other two) so the resulting extruded cell mesh is
    strictly 2-manifold with ZERO pinched non-manifold vertical edges.
    """
    changed = True
    iters = 0
    while changed and iters < 30:
        changed = False
        iters += 1
        for y in range(h - 1):
            row0 = y * w
            row1 = (y + 1) * w
            for x in range(w - 1):
                a = grid[row0 + x] == target_val
                b = grid[row0 + x + 1] == target_val
                c = grid[row1 + x] == target_val
                d = grid[row1 + x + 1] == target_val
                if (a and d and not b and not c) or (b and c and not a and not d):
                    fill_val_fn(grid, row0 + x, row0 + x + 1, row1 + x, row1 + x + 1, a, b, c, d)
                    changed = True
    return iters


def extract_heart_fields():
    sw, sh, bpp, simg = read_png(SRC_PNG)
    cx0, cx1 = 212, 852
    cy0, cy1 = 74, 950
    crop_w = cx1 - cx0
    crop_h = cy1 - cy0

    gw = GRID_W
    gh = int(round(gw * crop_h / crop_w))

    R = [0.0] * (gw * gh)
    G = [0.0] * (gw * gh)
    B = [0.0] * (gw * gh)
    sx_step = crop_w / gw
    sy_step = crop_h / gh
    for y in range(gh):
        sy0 = cy0 + y * sy_step
        sy1 = cy0 + (y + 1) * sy_step
        iy0, iy1 = max(0, int(sy0)), min(sh, int(math.ceil(sy1)))
        for x in range(gw):
            sx0 = cx0 + x * sx_step
            sx1 = cx0 + (x + 1) * sx_step
            ix0, ix1 = max(0, int(sx0)), min(sw, int(math.ceil(sx1)))
            sr = sg = sb = cnt = 0
            for yy in range(iy0, iy1):
                row_off = yy * sw
                for xx in range(ix0, ix1):
                    o = (row_off + xx) * bpp
                    sr += simg[o]
                    sg += simg[o + 1]
                    sb += simg[o + 2]
                    cnt += 1
            idx = y * gw + x
            R[idx] = sr / cnt
            G[idx] = sg / cnt
            B[idx] = sb / cnt

    # 1. Silhouette mask
    bg_r, bg_g, bg_b = 9.0, 13.0, 26.0
    raw_mask = [0] * (gw * gh)
    for y in range(gh):
        yf = y / float(gh)
        thresh = 62.0 if yf < 0.34 else (52.0 if yf < 0.48 else 44.0)
        for x in range(gw):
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
            q = deque([i])
            vis[i] = 1
            comp = [i]
            while q:
                u = q.popleft()
                ux, uy = u % gw, u // gw
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = ux + dx, uy + dy
                    if 0 <= nx < gw and 0 <= ny < gh:
                        ni = ny * gw + nx
                        if raw_mask[ni] and not vis[ni]:
                            vis[ni] = 1
                            q.append(ni)
                            comp.append(ni)
            if len(comp) > len(best_comp):
                best_comp = comp

    mask = [0] * (gw * gh)
    for i in best_comp:
        mask[i] = 1

    # Keep open background gaps between upper vessels; fill all enclosed interior shadows
    ext = [0] * (gw * gh)
    q = deque()
    for x in range(gw):
        for y in (0, gh - 1):
            i = y * gw + x
            if not mask[i] and not ext[i]:
                ext[i] = 1
                q.append(i)
    for y in range(gh):
        for x in (0, gw - 1):
            i = y * gw + x
            if not mask[i] and not ext[i]:
                ext[i] = 1
                q.append(i)
    while q:
        u = q.popleft()
        ux, uy = u % gw, u // gw
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = ux + dx, uy + dy
            if 0 <= nx < gw and 0 <= ny < gh:
                ni = ny * gw + nx
                if not mask[ni] and not ext[ni]:
                    ext[ni] = 1
                    q.append(ni)
    for i in range(gw * gh):
        if not ext[i]:
            mask[i] = 1

    # Smooth organic perimeter
    m_blur = gaussian_blur([float(v) for v in mask], gw, gh, 0.85)
    mask = [1 if v >= 0.48 else 0 for v in m_blur]

    # Ensure silhouette mask has zero border-touching cells and zero checkerboard pinches
    for x in range(gw):
        mask[x] = 0
        mask[(gh - 1) * gw + x] = 0
    for y in range(gh):
        mask[y * gw] = 0
        mask[y * gw + gw - 1] = 0

    def fix_mask_pinch(g, i00, i01, i10, i11, a, b, c, d):
        if a and d:
            g[i01] = 1
        else:
            g[i00] = 1

    fix_checkerboard_pinches(mask, gw, gh, 1, fix_mask_pinch)

    xs = [i % gw for i, v in enumerate(mask) if v]
    ys = [i // gw for i, v in enumerate(mask) if v]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    px_per_mm = (by1 - by0) / HEART_HEIGHT_MM
    cx_px = 0.5 * (bx0 + bx1)
    cy_px = 0.5 * (by0 + by1)
    width_mm = (bx1 - bx0) / px_per_mm
    print(f"Heart footprint: {width_mm:.2f} mm W x {HEART_HEIGHT_MM:.2f} mm H (cell = {1.0/px_per_mm:.3f} mm)")

    # 2. Exact EDT in mm
    edt_mm = [d / px_per_mm for d in compute_edt(mask, gw, gh)]

    # 3. Feature extraction
    pink_score = [0.0] * (gw * gh)
    body_lum = [0.0] * (gw * gh)
    crevice = [0.0] * (gw * gh)

    for i in range(gw * gh):
        if not mask[i]:
            continue
        y = i // gw
        yf = (y - by0) / max(1.0, (by1 - by0))
        r, g, b = R[i] / 255.0, G[i] / 255.0, B[i] / 255.0
        pk = max(0.0, (r - 0.62 * g - 0.12 * b) * 1.65)
        if r < 0.34:
            pk = 0.0
        pink_score[i] = min(1.0, pk)

        rim_w = min(1.0, edt_mm[i] / 2.2)
        lum_cb = 0.56 * g + 0.44 * b
        lum_all = 0.25 * r + 0.45 * g + 0.30 * b
        body_lum[i] = rim_w * lum_cb + (1.0 - rim_w) * min(lum_cb, 0.50)

        if edt_mm[i] > 1.0:
            dark = max(0.0, (0.38 - lum_all) / 0.38)
            zone_w = 1.0 if yf < 0.50 else (0.28 + 0.72 * max(0.0, (0.62 - yf) / 0.12))
            crevice[i] = dark * min(1.0, (edt_mm[i] - 1.0) / 1.4) * zone_w

    lum_macro = gaussian_blur(body_lum, gw, gh, 4.2, mask)
    lum_med = gaussian_blur(body_lum, gw, gh, 1.6, mask)
    crevice_smooth = gaussian_blur(crevice, gw, gh, 2.0, mask)
    pink_smooth = gaussian_blur(pink_score, gw, gh, 0.85, mask)

    # 4. Sculptural 3D Relief Depth H(x, y) in mm above curved cap back
    H = [0.0] * (gw * gh)
    for i in range(gw * gh):
        if not mask[i]:
            continue
        y = i // gw
        yf = (y - by0) / max(1.0, (by1 - by0))
        d = edt_mm[i]

        # Smooth rounded perimeter shoulder: rises from 2.1 mm at edge to full anatomical dome
        shoulder = min(1.0, d / 1.35) ** 0.55
        h_base = 1.85 + 0.45 * shoulder
        dn = min(1.0, d / 16.5)
        h_dome = 5.15 * (1.0 - (1.0 - dn) ** 2.3) ** 0.65
        h_shade = 1.75 * (0.62 * lum_macro[i] + 0.38 * lum_med[i])
        h_crev = -2.20 * crevice_smooth[i]

        vein_edge_w = 1.0 if yf < 0.45 else min(1.0, max(0.0, (d - 0.85) / 1.1))
        pk_v = max(0.0, (pink_smooth[i] - 0.15) / 0.85)
        h_vein = 0.95 * (pk_v ** 0.85) * vein_edge_w

        h_micro = 0.28 * (body_lum[i] - lum_med[i])
        H[i] = max(2.15, min(9.50, h_base + h_dome + h_shade + h_crev + h_vein + h_micro))

    H_s = gaussian_blur(H, gw, gh, 0.70, mask)
    for i in range(gw * gh):
        if mask[i]:
            H[i] = 0.74 * H_s[i] + 0.26 * H[i]

    # 5. Printable 4-Color Snapmaker U1 Segmentation
    col = [0] * (gw * gh)
    pink_raw = [0] * (gw * gh)
    for i in range(gw * gh):
        if not mask[i]:
            continue
        r, g, b = R[i] / 255.0, G[i] / 255.0, B[i] / 255.0
        lum = 0.22 * r + 0.50 * g + 0.28 * b
        is_pink = (r > 0.48 and (r - g) > 0.16) or (r > 0.65 and r > 0.92 * b and (r - g) > 0.08)
        if is_pink:
            pink_raw[i] = 1
            col[i] = 4
        elif lum < 0.22 and b < 0.40:
            col[i] = 1  # T1 Midnight Navy
        elif g > 0.50 and (g + 0.25 * b) > 0.66:
            col[i] = 3  # T3 Electric Cyan
        else:
            col[i] = 2  # T2 Cobalt Blue

    # Gently thicken fine Hot Pink coronary arteries for crisp 0.4 mm nozzle slicing
    col2 = col[:]
    for y in range(1, gh - 1):
        for x in range(1, gw - 1):
            i = y * gw + x
            if not mask[i] or col[i] == 4:
                continue
            if pink_score[i] > 0.18:
                if pink_raw[i - 1] or pink_raw[i + 1] or pink_raw[i - gw] or pink_raw[i + gw]:
                    col2[i] = 4
    col = col2

    # Clean tiny isolated noise pixels
    for _ in range(2):
        nxt = col[:]
        for y in range(1, gh - 1):
            for x in range(1, gw - 1):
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
                if c0 == 4:
                    if counts[4] <= 2:
                        counts[4] = 0
                        nxt[i] = max((1, 2, 3), key=lambda k: counts[k])
                else:
                    if counts[c0] <= 2:
                        nxt[i] = max((1, 2, 3, 4), key=lambda k: counts[k])
        col = nxt

    # Eliminate ALL 2x2 diagonal checkerboard pinches across EVERY color label
    # so all 4 individual color sub-meshes AND T1 are strictly 2-manifold!
    for _pass in range(6):
        any_fix = False
        for c_target in (4, 3, 2, 1):
            def fix_c_pinch(g, i00, i01, i10, i11, a, b, c, d, ct=c_target):
                nonlocal any_fix
                any_fix = True
                # If both off-diagonal cells are inside mask, bridge the stronger candidate;
                # otherwise drop one corner to its mask neighbor
                if a and d:
                    if mask[i01]:
                        g[i01] = ct
                    elif mask[i10]:
                        g[i10] = ct
                    else:
                        g[i00] = g[i01] if mask[i01] else (2 if ct != 2 else 1)
                else:
                    if mask[i00]:
                        g[i00] = ct
                    elif mask[i11]:
                        g[i11] = ct
                    else:
                        g[i01] = g[i00] if mask[i00] else (2 if ct != 2 else 1)

            fix_checkerboard_pinches(col, gw, gh, c_target, fix_c_pinch)
        if not any_fix:
            break

    # Verify zero diagonal pinches remain for mask and each color
    for c_target in (1, 2, 3, 4):
        pinches = 0
        for y in range(gh - 1):
            for x in range(gw - 1):
                a = col[y * gw + x] == c_target
                b = col[y * gw + x + 1] == c_target
                c = col[(y + 1) * gw + x] == c_target
                d = col[(y + 1) * gw + x + 1] == c_target
                if (a and d and not b and not c) or (b and c and not a and not d):
                    pinches += 1
        if pinches:
            print(f"WARNING: color {c_target} still has {pinches} diagonal pinches")

    return {
        "gw": gw,
        "gh": gh,
        "mask": mask,
        "H": H,
        "col": col,
        "edt_mm": edt_mm,
        "px_per_mm": px_per_mm,
        "cx_px": cx_px,
        "cy_px": cy_px,
    }


# ==============================================================================
# CURVED CAP SURFACE & MAGNET POCKET GEOMETRY
# ==============================================================================
def cap_curve_z(x, y, rx=R_CAP_X, ry=R_CAP_Y):
    """
    Concave cap-hugging surface elevation (mm):
    Center (0, 0) sits at 0.0; edges curve smoothly backward (-z) around the cap crown.
    """
    dx = min(abs(x), rx - 1.0)
    dy = min(abs(y), ry - 1.0)
    return -(rx - math.sqrt(rx * rx - dx * dx)) - (ry - math.sqrt(ry * ry - dy * dy))


def magnet_pocket_recess(x, y):
    """
    Returns upward recess (+mm) into the curved back for the 2x 8x2 mm magnet pockets.
    Flat pocket floor perpendicular to Z so rigid disc magnets seat completely flush!
    """
    r_bore = MAGNET_BORE_DIAM * 0.5
    r_chamfer = r_bore + MAGNET_CHAMFER
    base_z = cap_curve_z(x, y)
    recess = 0.0
    for my in (MAGNET_Y_UPPER, MAGNET_Y_LOWER):
        r = math.hypot(x - MAGNET_X_OFFSET, y - my)
        if r <= r_chamfer:
            # Target absolute Z of flat pocket ceiling
            z_floor = cap_curve_z(MAGNET_X_OFFSET, my) + MAGNET_POCKET_DEPTH
            needed = max(0.0, z_floor - base_z)
            if r <= r_bore:
                recess = max(recess, needed)
            else:
                t = (r_chamfer - r) / MAGNET_CHAMFER  # 1 at bore, 0 at outer chamfer rim
                recess = max(recess, needed * t)
    return recess


# ==============================================================================
# WATERTIGHT MANIFOLD MESH BUILDER & VERIFIER
# ==============================================================================
class Mesh:
    def __init__(self, name="Mesh"):
        self.name = name
        self.verts = []
        self.tris = []
        self._vmap = {}

    def add_v(self, x, y, z):
        key = (round(x, 4), round(y, 4), round(z, 4))
        idx = self._vmap.get(key)
        if idx is None:
            idx = len(self.verts)
            self.verts.append((x, y, z))
            self._vmap[key] = idx
        return idx

    def add_tri(self, i0, i1, i2):
        if i0 == i1 or i1 == i2 or i2 == i0:
            return
        self.tris.append((i0, i1, i2))

    def add_quad(self, i0, i1, i2, i3):
        self.add_tri(i0, i1, i2)
        self.add_tri(i0, i2, i3)

    def translate(self, dx, dy, dz):
        self.verts = [(x + dx, y + dy, z + dz) for (x, y, z) in self.verts]
        self._vmap = {}

    def bounds(self):
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    def verify_manifold(self):
        directed = defaultdict(int)
        undirected = defaultdict(int)
        vol6 = 0.0
        for a, b, c in self.tris:
            directed[(a, b)] += 1
            directed[(b, c)] += 1
            directed[(c, a)] += 1
            for u, v in ((a, b), (b, c), (c, a)):
                undirected[(u, v) if u < v else (v, u)] += 1
            ax, ay, az = self.verts[a]
            bx, by, bz = self.verts[b]
            cx, cy, cz = self.verts[c]
            vol6 += (
                ax * (by * cz - bz * cy)
                + ay * (bz * cx - bx * cz)
                + az * (bx * cy - by * cx)
            )
        vol_cm3 = (vol6 / 6.0) / 1000.0
        boundary = sum(1 for cnt in undirected.values() if cnt == 1)
        non_manifold = sum(1 for cnt in undirected.values() if cnt > 2)
        bad_winding = sum(1 for (u, v), cnt in directed.items() if cnt != 1 or directed.get((v, u), 0) != 1)
        ok = (boundary == 0 and non_manifold == 0 and bad_winding == 0 and vol_cm3 > 0.0)
        b = self.bounds()
        print(
            f"  [{self.name}] verts={len(self.verts):,}, tris={len(self.tris):,}, "
            f"vol={vol_cm3:.2f} cm3, size=({b[1]-b[0]:.2f} x {b[3]-b[2]:.2f} x {b[5]-b[4]:.2f} mm), "
            f"boundary={boundary}, non_manifold={non_manifold}, bad_wind={bad_winding} -> {'PASS' if ok else 'FAIL'}"
        )
        return ok

    def write_stl(self, path):
        with open(path, "wb") as f:
            hdr = f"Hart Midnight Neon 3D Hat Emblem - {self.name}".encode("ascii")[:80].ljust(80, b" ")
            f.write(hdr)
            f.write(struct.pack("<I", len(self.tris)))
            verts = self.verts
            buf = bytearray()
            for a, b, c in self.tris:
                x0, y0, z0 = verts[a]
                x1, y1, z1 = verts[b]
                x2, y2, z2 = verts[c]
                ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
                vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nl > 1e-12:
                    nx, ny, nz = nx / nl, ny / nl, nz / nl
                else:
                    nx, ny, nz = 0.0, 0.0, 0.0
                buf.extend(
                    struct.pack(
                        "<12fH",
                        nx, ny, nz,
                        x0, y0, z0,
                        x1, y1, z1,
                        x2, y2, z2,
                        0,
                    )
                )
            f.write(buf)


def build_emblem_meshes(fields):
    gw = fields["gw"]
    gh = fields["gh"]
    mask = fields["mask"]
    H = fields["H"]
    col = fields["col"]
    px_per_mm = fields["px_per_mm"]
    cx_px = fields["cx_px"]
    cy_px = fields["cy_px"]
    cell_mm = 1.0 / px_per_mm

    # Corner grid dimensions: (gw + 1) x (gh + 1)
    vw = gw + 1
    vh = gh + 1
    VX = [0.0] * (vw * vh)
    VY = [0.0] * (vw * vh)
    for vy in range(vh):
        y_mm = (cy_px - (vy - 0.5)) / px_per_mm
        row = vy * vw
        for vx in range(vw):
            x_mm = ((vx - 0.5) - cx_px) / px_per_mm
            VX[row + vx] = x_mm
            VY[row + vx] = y_mm

    # Gently smooth silhouette boundary corner vertices (x, y) for silky curved outer rim!
    is_sil_boundary = [False] * (vw * vh)
    for vy in range(1, vh - 1):
        for vx in range(1, vw - 1):
            c00 = mask[(vy - 1) * gw + (vx - 1)]
            c10 = mask[(vy - 1) * gw + vx]
            c01 = mask[vy * gw + (vx - 1)]
            c11 = mask[vy * gw + vx]
            s = c00 + c10 + c01 + c11
            if 0 < s < 4:
                is_sil_boundary[vy * vw + vx] = True

    for _ in range(3):
        nVX = VX[:]
        nVY = VY[:]
        for vy in range(1, vh - 1):
            for vx in range(1, vw - 1):
                vi = vy * vw + vx
                if not is_sil_boundary[vi]:
                    continue
                sx = sy = cnt = 0.0
                for dvx, dvy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nvi = (vy + dvy) * vw + (vx + dvx)
                    if is_sil_boundary[nvi]:
                        sx += VX[nvi]
                        sy += VY[nvi]
                        cnt += 1.0
                if cnt >= 2.0:
                    tx = 0.55 * VX[vi] + 0.45 * (sx / cnt)
                    ty = 0.55 * VY[vi] + 0.45 * (sy / cnt)
                    # Clamp displacement to prevent any quad inversion
                    ox = ((vx - 0.5) - cx_px) / px_per_mm
                    oy = (cy_px - (vy - 0.5)) / px_per_mm
                    max_d = 0.34 * cell_mm
                    nVX[vi] = max(ox - max_d, min(ox + max_d, tx))
                    nVY[vi] = max(oy - max_d, min(oy + max_d, ty))
        VX, VY = nVX, nVY

    # Compute continuous Z_back, Z_front, Z_split at every corner vertex (vx, vy)
    Z_back = [0.0] * (vw * vh)
    Z_front = [0.0] * (vw * vh)
    Z_split = [0.0] * (vw * vh)

    min_pocket_front_wall = 999.0

    for vy in range(vh):
        for vx in range(vw):
            vi = vy * vw + vx
            x = VX[vi]
            y = VY[vi]
            # Average H across adjacent in-mask cells
            hs = 0.0
            hc = 0
            for dy in (-1, 0):
                cy = vy + dy
                if 0 <= cy < gh:
                    for dx in (-1, 0):
                        cx = vx + dx
                        if 0 <= cx < gw:
                            ci = cy * gw + cx
                            if mask[ci]:
                                hs += H[ci]
                                hc += 1
            if hc == 0:
                continue
            h_avg = hs / hc
            # Subtle rolled shoulder right at outer perimeter vertices (hc < 4)
            if hc < 4:
                h_avg = max(1.90, h_avg - 0.35)

            zc = cap_curve_z(x, y)
            rec = magnet_pocket_recess(x, y)
            zb = zc + rec
            zf = zc + h_avg
            # Keep solid core >= MIN_CORE_THICKNESS above back (including over magnet pockets!)
            zs = max(zb + MIN_CORE_THICKNESS, zf - COLOR_VENEER_DEPTH)
            zs = min(zs, zf - 0.55)  # Guarantee nonzero positive veneer thickness everywhere

            if rec > 0.5:
                wall = zf - zb
                if wall < min_pocket_front_wall:
                    min_pocket_front_wall = wall

            Z_back[vi] = zb
            Z_front[vi] = zf
            Z_split[vi] = zs

    print(f"Minimum solid sculpted wall in front of magnet pockets: {min_pocket_front_wall:.2f} mm")

    # Normalize Z so lowest vertex of heart sits at Z = 0.00 mm
    active_zs = []
    for y in range(gh):
        for x in range(gw):
            if mask[y * gw + x]:
                for dvx, dvy in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    active_zs.append(Z_back[(y + dvy) * vw + (x + dvx)])
    z_shift = -min(active_zs)
    for i in range(vw * vh):
        Z_back[i] += z_shift
        Z_front[i] += z_shift
        Z_split[i] += z_shift

    def build_layer_mesh(name, cell_active_fn, z_bot_arr, z_top_arr_fn):
        """
        Builds a guaranteed watertight 2-manifold solid mesh from an active cell set
        with arbitrary per-cell top/bottom vertex height arrays.
        Note on orientation: in our grid, +vx is +X, +vy is -Y!
        So cell corners in CCW order viewed from +Z are:
          p00=(vx, vy) [top-left], p01=(vx, vy+1) [bottom-left],
          p11=(vx+1, vy+1) [bottom-right], p10=(vx+1, vy) [top-right].
        Wait: check cross product (p01 - p00) x (p11 - p00):
          (0, -dy) x (dx, -dy) = (0, 0, +dx*dy) -> +Z! YES!
        """
        m = Mesh(name)

        def cell_ztop(cx, cy, vx, vy):
            return z_top_arr_fn(cx, cy)[vy * vw + vx]

        def cell_zbot(vx, vy):
            return z_bot_arr[vy * vw + vx]

        # Precompute active grid and per-cell top selector
        act = [False] * (gw * gh)
        for y in range(gh):
            row = y * gw
            for x in range(gw):
                if cell_active_fn(x, y):
                    act[row + x] = True

        # Top & Bottom faces for each active cell
        for y in range(gh):
            row = y * gw
            for x in range(gw):
                if not act[row + x]:
                    continue
                v00 = y * vw + x
                v10 = y * vw + (x + 1)
                v01 = (y + 1) * vw + x
                v11 = (y + 1) * vw + (x + 1)

                zt_arr = z_top_arr_fn(x, y)
                # Top face (+Z normal): CCW = v00 -> v01 -> v11 -> v10
                t00 = m.add_v(VX[v00], VY[v00], zt_arr[v00])
                t01 = m.add_v(VX[v01], VY[v01], zt_arr[v01])
                t11 = m.add_v(VX[v11], VY[v11], zt_arr[v11])
                t10 = m.add_v(VX[v10], VY[v10], zt_arr[v10])
                m.add_quad(t00, t01, t11, t10)

                # Bottom face (-Z normal): CW from +Z = v00 -> v10 -> v11 -> v01
                b00 = m.add_v(VX[v00], VY[v00], z_bot_arr[v00])
                b10 = m.add_v(VX[v10], VY[v10], z_bot_arr[v10])
                b11 = m.add_v(VX[v11], VY[v11], z_bot_arr[v11])
                b01 = m.add_v(VX[v01], VY[v01], z_bot_arr[v01])
                m.add_quad(b00, b10, b11, b01)

                # Vertical perimeter walls & internal step walls (4 neighbors)
                # Directed boundary edge (u -> v) along cell's CCW top loop has outward normal to the right:
                #   Left edge (x-1):   v00 -> v01 (outward = -X)
                #   Bottom edge (y+1): v01 -> v11 (outward = -Y)
                #   Right edge (x+1):  v11 -> v10 (outward = +X)
                #   Top edge (y-1):    v10 -> v00 (outward = +Y)
                edges = (
                    (x - 1, y, v00, v01),
                    (x, y + 1, v01, v11),
                    (x + 1, y, v11, v10),
                    (x, y - 1, v10, v00),
                )
                for nx, ny, va, vb in edges:
                    in_n = (0 <= nx < gw and 0 <= ny < gh and act[ny * gw + nx])
                    if not in_n:
                        # Outer vertical wall from z_bot up to z_top.
                        # If this mesh splits into Z_split + Z_front (like T1), split the outer
                        # wall at Z_split so vertical edges share exact vertices with adjacent Z_split cells (zero T-junctions!).
                        if z_bot_arr is Z_back and zt_arr is Z_front and name.startswith("T1_"):
                            ba = m.add_v(VX[va], VY[va], Z_back[va])
                            bb = m.add_v(VX[vb], VY[vb], Z_back[vb])
                            sb = m.add_v(VX[vb], VY[vb], Z_split[vb])
                            sa = m.add_v(VX[va], VY[va], Z_split[va])
                            tb = m.add_v(VX[vb], VY[vb], Z_front[vb])
                            ta = m.add_v(VX[va], VY[va], Z_front[va])
                            m.add_quad(ba, bb, sb, sa)
                            m.add_quad(sa, sb, tb, ta)
                        else:
                            ba = m.add_v(VX[va], VY[va], z_bot_arr[va])
                            bb = m.add_v(VX[vb], VY[vb], z_bot_arr[vb])
                            tb = m.add_v(VX[vb], VY[vb], zt_arr[vb])
                            ta = m.add_v(VX[va], VY[va], zt_arr[va])
                            m.add_quad(ba, bb, tb, ta)
                    else:
                        # Internal vertical step wall if this cell's top is higher than neighbor's top (used by T1!)
                        n_zt_arr = z_top_arr_fn(nx, ny)
                        if zt_arr is not n_zt_arr:
                            # Emit step wall only from the higher side (Z_front > Z_split)
                            if zt_arr is Z_front and n_zt_arr is Z_split:
                                sa = m.add_v(VX[va], VY[va], Z_split[va])
                                sb = m.add_v(VX[vb], VY[vb], Z_split[vb])
                                tb = m.add_v(VX[vb], VY[vb], Z_front[vb])
                                ta = m.add_v(VX[va], VY[va], Z_front[va])
                                m.add_quad(sa, sb, tb, ta)
        return m

    print("\nBuilding watertight 4-color & single-color emblem meshes...")
    # T1 Midnight Navy: full silhouette core [Z_back .. Z_split], rising to Z_front where col == 1
    m_t1 = build_layer_mesh(
        "T1_MidnightNavy_Core_Crevices",
        lambda x, y: mask[y * gw + x] == 1,
        Z_back,
        lambda x, y: Z_front if col[y * gw + x] == 1 else Z_split,
    )
    # T2 Cobalt Blue: inlaid surface veneer [Z_split .. Z_front]
    m_t2 = build_layer_mesh(
        "T2_CobaltBlue_Body",
        lambda x, y: col[y * gw + x] == 2,
        Z_split,
        lambda x, y: Z_front,
    )
    # T3 Electric Cyan: inlaid glowing front veneer [Z_split .. Z_front]
    m_t3 = build_layer_mesh(
        "T3_ElectricCyan_Highlights",
        lambda x, y: col[y * gw + x] == 3,
        Z_split,
        lambda x, y: Z_front,
    )
    # T4 Hot Pink: raised coronary arteries & vessel rim veneer [Z_split .. Z_front]
    m_t4 = build_layer_mesh(
        "T4_HotPink_Arteries_Rims",
        lambda x, y: col[y * gw + x] == 4,
        Z_split,
        lambda x, y: Z_front,
    )
    # Unified single-color sculptural emblem STL
    m_single = build_layer_mesh(
        "Heart_Emblem_SingleColor",
        lambda x, y: mask[y * gw + x] == 1,
        Z_back,
        lambda x, y: Z_front,
    )

    # 3-Color Edition (for Snapmaker U1 with T4 dedicated to PETG Support Interface!):
    # Merges Midnight Navy crevices (col==1) + Cobalt Blue body (col==2) into one rich
    # Cobalt Blue core/body (T1), keeping Electric Cyan (T2) and Hot Pink (T3) 100% crisp!
    col3 = [0] * (gw * gh)
    for i in range(gw * gh):
        if not mask[i]:
            continue
        c = col[i]
        if c in (1, 2):
            col3[i] = 1  # T1 Cobalt Blue core, curved back, crevices & mid-tones
        elif c == 3:
            col3[i] = 2  # T2 Electric Cyan glowing crests
        else:
            col3[i] = 3  # T3 Hot Pink raised coronary arteries & vessel rims

    # Ensure zero checkerboard pinches in 3-color map
    for _pass in range(4):
        any_fix = False
        for ct in (3, 2, 1):
            def fix_c3(g, i00, i01, i10, i11, a, b, c, d, ct=ct):
                nonlocal any_fix
                any_fix = True
                if a and d:
                    if mask[i01]:
                        g[i01] = ct
                    elif mask[i10]:
                        g[i10] = ct
                    else:
                        g[i00] = 1
                else:
                    if mask[i00]:
                        g[i00] = ct
                    elif mask[i11]:
                        g[i11] = ct
                    else:
                        g[i01] = 1
            fix_checkerboard_pinches(col3, gw, gh, ct, fix_c3)
        if not any_fix:
            break

    print("Building watertight 3-color emblem meshes (T1 Cobalt + T2 Cyan + T3 Hot Pink; T4 free for PETG support)...")
    m3_t1 = build_layer_mesh(
        "T1_CobaltBlue_Core_Body",
        lambda x, y: mask[y * gw + x] == 1,
        Z_back,
        lambda x, y: Z_front if col3[y * gw + x] == 1 else Z_split,
    )
    m3_t2 = build_layer_mesh(
        "T2_ElectricCyan_Highlights",
        lambda x, y: col3[y * gw + x] == 2,
        Z_split,
        lambda x, y: Z_front,
    )
    m3_t3 = build_layer_mesh(
        "T3_HotPink_Arteries_Rims",
        lambda x, y: col3[y * gw + x] == 3,
        Z_split,
        lambda x, y: Z_front,
    )

    # Measure true flat pocket floor diameter & depth on emblem mesh
    for label, my in (("Upper", MAGNET_Y_UPPER), ("Lower", MAGNET_Y_LOWER)):
        z_floor_abs = z_shift + cap_curve_z(MAGNET_X_OFFSET, my) + MAGNET_POCKET_DEPTH
        z_rim_abs = z_shift + cap_curve_z(MAGNET_X_OFFSET, my)
        floor_rs = []
        for vx, vy, vz in m_single.verts:
            r = math.hypot(vx - MAGNET_X_OFFSET, vy - my)
            if r <= 5.2 and abs(vz - z_floor_abs) < 0.08:
                floor_rs.append(r)
        if floor_rs:
            print(
                f"  Emblem {label} magnet pocket verified: flat floor diam = {2.0*max(floor_rs):.2f} mm, "
                f"target = {MAGNET_BORE_DIAM:.2f} mm, depth = {z_floor_abs - z_rim_abs:.2f} mm"
            )

    return m_t1, m_t2, m_t3, m_t4, m_single, (m3_t1, m3_t2, m3_t3), z_shift


# ==============================================================================
# CURVED ERGONOMIC INNER HAT MAGNET BACKER PLATE
# ==============================================================================
def build_inner_backer_plate():
    """
    Smooth curved pill-shaped inner hat backer plate that snaps behind the cap fabric.
    - Matches exact cap curvature (offset inward by HAT_FABRIC_THICKNESS)
    - Two matching 8.25 mm clear-bore x 2.20 mm deep magnet pockets spaced 18.0 mm apart
    - Generously pillowed forehead-facing comfort dome (zero sharp edges!)
    - Subtle recessed UP-arrow indicator on the forehead side for foolproof orientation
    """
    m = Mesh("Inner_Hat_Backer_Plate")
    yc = 0.5 * (MAGNET_Y_UPPER + MAGNET_Y_LOWER)  # -7.5 mm
    half_w = BACKER_WIDTH * 0.5                   # 8.5 mm
    half_h = BACKER_HEIGHT * 0.5                  # 18.0 mm
    straight_half = half_h - half_w               # 9.5 mm (capsule straight segment half-length)

    # Fine 0.25 mm grid over capsule bounding box
    step = 0.25
    nx = int(math.ceil((BACKER_WIDTH + 1.0) / step))
    ny = int(math.ceil((BACKER_HEIGHT + 1.0) / step))
    x0 = -0.5 * nx * step
    y0 = yc - 0.5 * ny * step

    def capsule_sdf(x, y):
        # Negative inside capsule, 0 on boundary
        dy = abs(y - yc) - straight_half
        if dy <= 0.0:
            return abs(x) - half_w
        return math.hypot(x, dy) - half_w

    act = [False] * (nx * ny)
    for j in range(ny):
        ym = y0 + (j + 0.5) * step
        for i in range(nx):
            xm = x0 + (i + 0.5) * step
            if capsule_sdf(xm, ym) <= 0.0:
                act[j * nx + i] = True

    # Ensure zero checkerboard pinches
    def fix_p(g, i00, i01, i10, i11, a, b, c, d):
        if a and d:
            g[i01] = True
        else:
            g[i00] = True

    fix_checkerboard_pinches(act, nx, ny, True, fix_p)

    vw = nx + 1
    vh = ny + 1
    VX = [x0 + i * step for j in range(vh) for i in range(vw)]
    VY = [y0 + j * step for j in range(vh) for i in range(vw)]

    # Smooth outer capsule contour vertices slightly
    is_b = [False] * (vw * vh)
    for j in range(1, vh - 1):
        for i in range(1, vw - 1):
            s = (
                int(act[(j - 1) * nx + (i - 1)])
                + int(act[(j - 1) * nx + i])
                + int(act[j * nx + (i - 1)])
                + int(act[j * nx + i])
            )
            if 0 < s < 4:
                is_b[j * vw + i] = True
                # Snap boundary vertex radially onto exact analytical capsule boundary!
                vx, vy = VX[j * vw + i], VY[j * vw + i]
                dy_c = vy - yc
                cy_clamped = max(-straight_half, min(straight_half, dy_c))
                rx = vx
                ry = dy_c - cy_clamped
                rl = math.hypot(rx, ry)
                if rl > 1e-6:
                    tx = rx / rl * half_w
                    ty = yc + cy_clamped + ry / rl * half_w
                    # Clamp to stay non-inverting
                    ox, oy = x0 + i * step, y0 + j * step
                    VX[j * vw + i] = max(ox - 0.38 * step, min(ox + 0.38 * step, tx))
                    VY[j * vw + i] = max(oy - 0.38 * step, min(oy + 0.38 * step, ty))

    # Inner cap curvature: faces outward (+Z) toward hat fabric & emblem;
    # forehead-facing comfort side is at bottom (-Z).
    # Print orientation: forehead comfort dome DOWN on build plate, magnet pockets UP!
    rx_in = R_CAP_X - HAT_FABRIC_THICKNESS
    ry_in = R_CAP_Y - HAT_FABRIC_THICKNESS
    r_bore = MAGNET_BORE_DIAM * 0.5
    r_chamf = r_bore + MAGNET_CHAMFER

    Z_bot = [0.0] * (vw * vh)
    Z_top = [0.0] * (vw * vh)

    for j in range(vh):
        for i in range(vw):
            vi = j * vw + i
            x = VX[vi]
            y = VY[vi]
            d_in = max(0.0, -capsule_sdf(x, y))
            zc = cap_curve_z(x, y, rx_in, ry_in)

            # Forehead comfort dome bevel along outer 2.2 mm edge
            bev = 0.0
            if d_in < 2.2:
                t = 1.0 - d_in / 2.2
                bev = BACKER_BEVEL * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
            # Subtle top-side UP chevron indicator on forehead side near top (y ~ yc + 13.5..15.5)
            # Small 0.35 mm recessed triangle pointing +Y so you can feel/see which way is UP!
            arrow_y = y - (yc + 13.5)
            if 0.0 <= arrow_y <= 2.4 and abs(x) <= (2.4 - arrow_y) * 0.72:
                bev += 0.35

            zb = zc - BACKER_THICKNESS + bev

            # Outward hat-facing top surface with 2 recessed magnet pockets (pointing +Z!)
            zt = zc
            if d_in < 0.7:
                zt -= 0.30 * (1.0 - d_in / 0.7)

            # Recess magnet pockets downward from +Z hat-facing side
            for my in (MAGNET_Y_UPPER, MAGNET_Y_LOWER):
                r = math.hypot(x - MAGNET_X_OFFSET, y - my)
                if r <= r_chamf:
                    z_floor = cap_curve_z(MAGNET_X_OFFSET, my, rx_in, ry_in) - MAGNET_POCKET_DEPTH
                    drop = max(0.0, zt - z_floor)
                    if r <= r_bore:
                        zt -= drop
                    else:
                        t = (r_chamf - r) / MAGNET_CHAMFER
                        zt -= drop * t

            # Safety floor: minimum 0.85 mm thickness even at outer rounded edge
            if zt - zb < 0.85:
                zb = zt - 0.85

            Z_bot[vi] = zb
            Z_top[vi] = zt

    # Shift to sit cleanly on Z = 0
    az = []
    for j in range(ny):
        for i in range(nx):
            if act[j * nx + i]:
                for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    az.append(Z_bot[(j + dj) * vw + (i + di)])
    z_shift = -min(az)
    for k in range(vw * vh):
        Z_bot[k] += z_shift
        Z_top[k] += z_shift

    # Build watertight mesh (Note: here +j is +Y, +i is +X -> standard right-handed grid!)
    for j in range(ny):
        for i in range(nx):
            if not act[j * nx + i]:
                continue
            v00 = j * vw + i
            v10 = j * vw + (i + 1)
            v11 = (j + 1) * vw + (i + 1)
            v01 = (j + 1) * vw + i

            # Top (+Z normal): CCW = v00 -> v10 -> v11 -> v01
            t00 = m.add_v(VX[v00], VY[v00], Z_top[v00])
            t10 = m.add_v(VX[v10], VY[v10], Z_top[v10])
            t11 = m.add_v(VX[v11], VY[v11], Z_top[v11])
            t01 = m.add_v(VX[v01], VY[v01], Z_top[v01])
            m.add_quad(t00, t10, t11, t01)

            # Bottom (-Z normal): CW from +Z = v00 -> v01 -> v11 -> v10
            b00 = m.add_v(VX[v00], VY[v00], Z_bot[v00])
            b01 = m.add_v(VX[v01], VY[v01], Z_bot[v01])
            b11 = m.add_v(VX[v11], VY[v11], Z_bot[v11])
            b10 = m.add_v(VX[v10], VY[v10], Z_bot[v10])
            m.add_quad(b00, b01, b11, b10)

            # Outward walls along CCW top loop (va -> vb):
            #   Bottom (j-1): v00 -> v10 (outward -Y)
            #   Right  (i+1): v10 -> v11 (outward +X)
            #   Top    (j+1): v11 -> v01 (outward +Y)
            #   Left   (i-1): v01 -> v00 (outward -X)
            edges = (
                (i, j - 1, v00, v10),
                (i + 1, j, v10, v11),
                (i, j + 1, v11, v01),
                (i - 1, j, v01, v00),
            )
            for ni, nj, va, vb in edges:
                if not (0 <= ni < nx and 0 <= nj < ny and act[nj * nx + ni]):
                    ba = m.add_v(VX[va], VY[va], Z_bot[va])
                    bb = m.add_v(VX[vb], VY[vb], Z_bot[vb])
                    tb = m.add_v(VX[vb], VY[vb], Z_top[vb])
                    ta = m.add_v(VX[va], VY[va], Z_top[va])
                    m.add_quad(ba, bb, tb, ta)
    return m


# ==============================================================================
# SNAPMAKER U1 4-COLOR .3MF EXPORTER (WITH EASY-PEEL PLA SUPPORT PRESETS)
# ==============================================================================
def build_cylinder_mesh(name, cx, cy, radius, z0, z1, segs=36):
    """Builds a watertight closed vertical cylinder (used for built-in support blockers)."""
    m = Mesh(name)
    bot_c = m.add_v(cx, cy, z0)
    top_c = m.add_v(cx, cy, z1)
    bot_ring = []
    top_ring = []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        bot_ring.append(m.add_v(x, y, z0))
        top_ring.append(m.add_v(x, y, z1))
    for k in range(segs):
        kn = (k + 1) % segs
        # Bottom (-Z): CW from +Z
        m.add_tri(bot_c, bot_ring[kn], bot_ring[k])
        # Top (+Z): CCW from +Z
        m.add_tri(top_c, top_ring[k], top_ring[kn])
        # Side outward
        m.add_quad(bot_ring[k], bot_ring[kn], top_ring[kn], top_ring[k])
    return m


def write_snapmaker_u1_3mf(path, color_meshes, backer_mesh, blocker_meshes):
    """
    Writes a ready-to-slice 4-color Snapmaker U1 / Snapmaker Orca .3mf build plate
    containing:
      - Object 10: 4-Color Sculpted Hart Heart Hat Emblem (T1..T4 mapped to Extruders 1..4)
        with pre-configured easy-peel PLA support settings (Top Z = 0.26 mm,
        Top interface spacing = 0.5 mm, 3 interface layers, XY distance = 0.55 mm,
        Snug supports on build plate only, Arachne walls) AND two built-in
        `support_blocker` cylinders inside the 2 magnet pockets!
      - Object 6: Curved Magnetic Inner Hat Backer Plate (T1 / Extruder 1, supports OFF)
    """
    materials = [
        ("T1_MidnightNavy_Core_Crevices", "#0A1024FF"),
        ("T2_CobaltBlue_Body", "#2563EBFF"),
        ("T3_ElectricCyan_Highlights", "#00D9FFFF"),
        ("T4_HotPink_Arteries_Rims", "#FF2A85FF"),
    ]

    def mesh_xml(obj_id, name, mesh, pindex=None):
        pid_attr = f' pid="1" pindex="{pindex}"' if pindex is not None else ""
        tri_attr = f' pid="1" p1="{pindex}"' if pindex is not None else ""
        lines = [
            f'  <object id="{obj_id}" name="{name}" type="model"{pid_attr}>',
            "   <mesh>",
            "    <vertices>",
        ]
        for x, y, z in mesh.verts:
            lines.append(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}" />')
        lines.append("    </vertices>")
        lines.append("    <triangles>")
        for a, b, c in mesh.tris:
            lines.append(f'     <triangle v1="{a}" v2="{b}" v3="{c}"{tri_attr} />')
        lines.append("    </triangles>")
        lines.append("   </mesh>")
        lines.append("  </object>")
        return "\n".join(lines)

    model_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06">',
        ' <metadata name="Title">Hart Midnight Neon 3D Hat Emblem + Magnetic Backer (Snapmaker U1 4-Color, Easy-Peel PLA Supports)</metadata>',
        ' <metadata name="Application">Antigravity 3D CAD Generator</metadata>',
        " <resources>",
        '  <basematerials id="1">',
    ]
    for mname, mhex in materials:
        model_parts.append(f'   <base name="{mname}" displaycolor="{mhex}" />')
    model_parts.append("  </basematerials>")

    for idx, m in enumerate(color_meshes):
        model_parts.append(mesh_xml(2 + idx, materials[idx][0], m, idx))

    # Inner backer plate as Object 6 (T1 Midnight Navy)
    model_parts.append(mesh_xml(6, "Inner_Hat_Backer_Plate_T1", backer_mesh, 0))

    # Built-in Support Blockers for the two magnet pockets (Objects 7 & 8)
    for b_idx, bm in enumerate(blocker_meshes):
        model_parts.append(mesh_xml(7 + b_idx, bm.name, bm, None))

    # Composite emblem object id="10" (4 color bodies + 2 magnet-pocket support blockers)
    model_parts.append('  <object id="10" name="Hart_Heart_Hat_Emblem_4Color" type="model">')
    model_parts.append("   <components>")
    for idx in range(len(color_meshes)):
        model_parts.append(f'    <component objectid="{2 + idx}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />')
    for b_idx in range(len(blocker_meshes)):
        model_parts.append(f'    <component objectid="{7 + b_idx}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />')
    model_parts.append("   </components>")
    model_parts.append("  </object>")

    model_parts.append(" </resources>")
    model_parts.append(" <build>")
    # Place emblem at (120, 135, 0) and inner backer plate comfortably beside it at (168, 142, 0)
    model_parts.append('  <item objectid="10" transform="1 0 0 0 1 0 0 0 1 120 135 0" printable="1" />')
    model_parts.append('  <item objectid="6" transform="1 0 0 0 1 0 0 0 1 168 142 0" printable="1" />')
    model_parts.append(" </build>")
    model_parts.append("</model>")
    model_xml = "\n".join(model_parts)

    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
 <Default Extension="config" ContentType="text/xml" />
</Types>
"""
    rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
</Relationships>
"""
    settings = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="10">
    <metadata key="name" value="Hart_Heart_Hat_Emblem_4Color"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="1"/>
    <metadata key="support_type" value="normal(auto)"/>
    <metadata key="support_style" value="snug"/>
    <metadata key="support_threshold_angle" value="30"/>
    <metadata key="support_on_build_plate_only" value="1"/>
    <metadata key="support_top_z_distance" value="0.26"/>
    <metadata key="support_bottom_z_distance" value="0.24"/>
    <metadata key="support_interface_top_layers" value="3"/>
    <metadata key="support_interface_pattern" value="rectilinear"/>
    <metadata key="support_interface_spacing" value="0.5"/>
    <metadata key="support_object_xy_distance" value="0.55"/>
    <metadata key="support_base_pattern_spacing" value="2.8"/>
    <metadata key="wall_generator" value="arachne"/>
    <metadata key="wall_loops" value="3"/>
    <metadata key="sparse_infill_density" value="20%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <part id="2" subtype="normal_part">
      <metadata key="name" value="T1_MidnightNavy_Core_Crevices"/>
      <metadata key="extruder" value="1"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="3" subtype="normal_part">
      <metadata key="name" value="T2_CobaltBlue_Body"/>
      <metadata key="extruder" value="2"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="4" subtype="normal_part">
      <metadata key="name" value="T3_ElectricCyan_Highlights"/>
      <metadata key="extruder" value="3"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="5" subtype="normal_part">
      <metadata key="name" value="T4_HotPink_Arteries_Rims"/>
      <metadata key="extruder" value="4"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="7" subtype="support_blocker">
      <metadata key="name" value="Magnet_Pocket_Upper_Support_Blocker"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="8" subtype="support_blocker">
      <metadata key="name" value="Magnet_Pocket_Lower_Support_Blocker"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
  </object>
  <object id="6">
    <metadata key="name" value="Inner_Hat_Backer_Plate_T1"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_loops" value="3"/>
    <metadata key="sparse_infill_density" value="25%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <metadata key="brim_type" value="outer_only"/>
    <metadata key="brim_width" value="3"/>
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value="Snapmaker_U1_4Color_Hat_Emblem_EasyPeelPLA"/>
    <model_instance>
      <metadata key="object_id" value="10"/>
      <metadata key="instance_id" value="0"/>
    </model_instance>
    <model_instance>
      <metadata key="object_id" value="6"/>
      <metadata key="instance_id" value="0"/>
    </model_instance>
  </plate>
</config>
"""

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model_xml)
        z.writestr("Metadata/model_settings.config", settings)


def write_snapmaker_u1_3color_petg_3mf(path, color3_meshes, backer_mesh, blocker_meshes):
    """
    Writes a ready-to-slice Snapmaker U1 3-Color PLA + T4 PETG Support Interface .3mf:
      - T1 (Extruder 1 — PLA): Cobalt Blue core, curved back, crevices, mid-tones + Inner Backer Plate
      - T2 (Extruder 2 — PLA): Electric Cyan glowing crests
      - T3 (Extruder 3 — PLA): Hot Pink raised coronary arteries & vessel rims
      - T4 (Extruder 4 — PETG): Dedicated NON-STICK Support Interface ONLY!
        (Top Z distance = 0.0 mm, Top interface spacing = 0.0 mm, 3 interface layers ->
         glass-smooth concave back + zero-effort hand pop-off because PETG does not bond to PLA!)
    """
    materials = [
        ("T1_CobaltBlue_Core_Body_PLA", "#2563EBFF"),
        ("T2_ElectricCyan_Highlights_PLA", "#00D9FFFF"),
        ("T3_HotPink_Arteries_Rims_PLA", "#FF2A85FF"),
        ("T4_PETG_Support_Interface_ONLY", "#E5E7EBFF"),
    ]

    def mesh_xml(obj_id, name, mesh, pindex=None):
        pid_attr = f' pid="1" pindex="{pindex}"' if pindex is not None else ""
        tri_attr = f' pid="1" p1="{pindex}"' if pindex is not None else ""
        lines = [
            f'  <object id="{obj_id}" name="{name}" type="model"{pid_attr}>',
            "   <mesh>",
            "    <vertices>",
        ]
        for x, y, z in mesh.verts:
            lines.append(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}" />')
        lines.append("    </vertices>")
        lines.append("    <triangles>")
        for a, b, c in mesh.tris:
            lines.append(f'     <triangle v1="{a}" v2="{b}" v3="{c}"{tri_attr} />')
        lines.append("    </triangles>")
        lines.append("   </mesh>")
        lines.append("  </object>")
        return "\n".join(lines)

    model_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06">',
        ' <metadata name="Title">Hart Midnight Neon 3D Hat Emblem (3-Color PLA + T4 PETG Zero-Stick Support Interface)</metadata>',
        ' <metadata name="Application">Antigravity 3D CAD Generator</metadata>',
        " <resources>",
        '  <basematerials id="1">',
    ]
    for mname, mhex in materials:
        model_parts.append(f'   <base name="{mname}" displaycolor="{mhex}" />')
    model_parts.append("  </basematerials>")

    for idx, m in enumerate(color3_meshes):
        model_parts.append(mesh_xml(2 + idx, materials[idx][0], m, idx))

    # Inner backer plate as Object 6 (T1 Cobalt Blue PLA)
    model_parts.append(mesh_xml(6, "Inner_Hat_Backer_Plate_T1", backer_mesh, 0))

    # Built-in Support Blockers for the two 8.4 x 8.4 x 2.0 mm magnet pockets (Objects 7 & 8)
    for b_idx, bm in enumerate(blocker_meshes):
        model_parts.append(mesh_xml(7 + b_idx, bm.name, bm, None))

    # Composite emblem object id="10"
    model_parts.append('  <object id="10" name="Hart_Heart_Hat_Emblem_3Color_PETG_Support" type="model">')
    model_parts.append("   <components>")
    for idx in range(len(color3_meshes)):
        model_parts.append(f'    <component objectid="{2 + idx}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />')
    for b_idx in range(len(blocker_meshes)):
        model_parts.append(f'    <component objectid="{7 + b_idx}" transform="1 0 0 0 1 0 0 0 1 0 0 0" />')
    model_parts.append("   </components>")
    model_parts.append("  </object>")

    model_parts.append(" </resources>")
    model_parts.append(" <build>")
    model_parts.append('  <item objectid="10" transform="1 0 0 0 1 0 0 0 1 120 135 0" printable="1" />')
    model_parts.append('  <item objectid="6" transform="1 0 0 0 1 0 0 0 1 168 142 0" printable="1" />')
    model_parts.append(" </build>")
    model_parts.append("</model>")
    model_xml = "\n".join(model_parts)

    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
 <Default Extension="config" ContentType="text/xml" />
</Types>
"""
    rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
"""
    rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2015/02/3dmodel" />
</Relationships>
"""
    settings = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="10">
    <metadata key="name" value="Hart_Heart_Hat_Emblem_3Color_PETG_Support"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="1"/>
    <metadata key="support_type" value="normal(auto)"/>
    <metadata key="support_style" value="snug"/>
    <metadata key="support_threshold_angle" value="30"/>
    <metadata key="support_on_build_plate_only" value="1"/>
    <metadata key="support_filament" value="1"/>
    <metadata key="support_interface_filament" value="4"/>
    <metadata key="support_top_z_distance" value="0"/>
    <metadata key="support_bottom_z_distance" value="0"/>
    <metadata key="support_interface_top_layers" value="3"/>
    <metadata key="support_interface_bottom_layers" value="2"/>
    <metadata key="support_interface_pattern" value="rectilinear"/>
    <metadata key="support_interface_spacing" value="0"/>
    <metadata key="support_object_xy_distance" value="0.45"/>
    <metadata key="support_base_pattern_spacing" value="2.5"/>
    <metadata key="wall_generator" value="arachne"/>
    <metadata key="wall_loops" value="3"/>
    <metadata key="sparse_infill_density" value="20%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <part id="2" subtype="normal_part">
      <metadata key="name" value="T1_CobaltBlue_Core_Body_PLA"/>
      <metadata key="extruder" value="1"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="3" subtype="normal_part">
      <metadata key="name" value="T2_ElectricCyan_Highlights_PLA"/>
      <metadata key="extruder" value="2"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="4" subtype="normal_part">
      <metadata key="name" value="T3_HotPink_Arteries_Rims_PLA"/>
      <metadata key="extruder" value="3"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="7" subtype="support_blocker">
      <metadata key="name" value="Magnet_Pocket_Upper_Support_Blocker"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
    <part id="8" subtype="support_blocker">
      <metadata key="name" value="Magnet_Pocket_Lower_Support_Blocker"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
    </part>
  </object>
  <object id="6">
    <metadata key="name" value="Inner_Hat_Backer_Plate_T1"/>
    <metadata key="extruder" value="1"/>
    <metadata key="enable_support" value="0"/>
    <metadata key="wall_loops" value="3"/>
    <metadata key="sparse_infill_density" value="25%"/>
    <metadata key="sparse_infill_pattern" value="gyroid"/>
    <metadata key="brim_type" value="outer_only"/>
    <metadata key="brim_width" value="3"/>
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value="Snapmaker_U1_3Color_PLA_T4_PETG_Support"/>
    <model_instance>
      <metadata key="object_id" value="10"/>
      <metadata key="instance_id" value="0"/>
    </model_instance>
    <model_instance>
      <metadata key="object_id" value="6"/>
      <metadata key="instance_id" value="0"/>
    </model_instance>
  </plate>
</config>
"""

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model_xml)
        z.writestr("Metadata/model_settings.config", settings)


# ==============================================================================
# PURE-PYTHON 3D Z-BUFFER MESH RENDERER FOR MULTI-ANGLE VISUAL VERIFICATION
# ==============================================================================
def render_3d_scene(path, mesh_list, w=720, h=640, yaw_deg=-26.0, pitch_deg=14.0, zoom=1.0, bg=(8, 13, 26)):
    """
    mesh_list: list of (Mesh, (r, g, b), offset_xyz)
    Renders actual 3D triangles with Z-buffer and Phong lighting directly from the exported meshes.
    """
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    # Rotate around Y (yaw) then X (pitch)
    def xform(x, y, z):
        # Yaw around Y axis
        x1 = x * cy + z * sy
        y1 = y
        z1 = -x * sy + z * cy
        # Pitch around X axis
        x2 = x1
        y2 = y1 * cp - z1 * sp
        z2 = y1 * sp + z1 * cp
        return x2, y2, z2

    # Compute scene center & scale
    all_x, all_y, all_z = [], [], []
    for m, _, off in mesh_list:
        ox, oy, oz = off
        b = m.bounds()
        all_x.extend([b[0] + ox, b[1] + ox])
        all_y.extend([b[2] + oy, b[3] + oy])
        all_z.extend([b[4] + oz, b[5] + oz])
    cx = 0.5 * (min(all_x) + max(all_x))
    cy_c = 0.5 * (min(all_y) + max(all_y))
    cz = 0.5 * (min(all_z) + max(all_z))

    # Project all vertices first to auto-fit scale
    proj_meshes = []
    min_px, max_px = 1e9, -1e9
    min_py, max_py = 1e9, -1e9
    for m, col, (ox, oy, oz) in mesh_list:
        pv = []
        for vx, vy, vz in m.verts:
            tx, ty, tz = xform(vx + ox - cx, vy + oy - cy_c, vz + oz - cz)
            pv.append((tx, ty, tz))
            if tx < min_px:
                min_px = tx
            if tx > max_px:
                max_px = tx
            if ty < min_py:
                min_py = ty
            if ty > max_py:
                max_py = ty
        proj_meshes.append((m, col, pv))

    span = max(max_px - min_px, max_py - min_py, 1.0)
    scale = min(w, h) * 0.80 * zoom / span
    mid_x = 0.5 * (min_px + max_px)
    mid_y = 0.5 * (min_py + max_py)

    zbuf = [-1e9] * (w * h)
    fb = bytearray(w * h * 3)
    # Subtle midnight navy vertical gradient backdrop
    for y in range(h):
        t = y / float(h)
        br = int(bg[0] + 4 * t)
        bg_c = int(bg[1] + 6 * t)
        bb = int(bg[2] + 12 * t)
        row = y * w * 3
        for x in range(w):
            o = row + x * 3
            fb[o], fb[o + 1], fb[o + 2] = br, bg_c, bb

    # Two studio lights (key + cyan-tinted rim)
    l1 = (-0.42, 0.45, 0.78)
    l1_len = math.sqrt(sum(v * v for v in l1))
    l1 = tuple(v / l1_len for v in l1)
    l2 = (0.55, -0.25, 0.55)
    l2_len = math.sqrt(sum(v * v for v in l2))
    l2 = tuple(v / l2_len for v in l2)

    for m, (cr, cg, cb), pv in proj_meshes:
        for a, b, c in m.tris:
            x0, y0, z0 = pv[a]
            x1, y1, z1 = pv[b]
            x2, y2, z2 = pv[c]
            # Face normal in camera space
            ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
            vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            if nz <= 0.0:
                continue  # Backface culling
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nl < 1e-12:
                continue
            nx, ny, nz = nx / nl, ny / nl, nz / nl

            # Screen coords
            sx0 = (x0 - mid_x) * scale + w * 0.5
            sy0 = -(y0 - mid_y) * scale + h * 0.5
            sx1 = (x1 - mid_x) * scale + w * 0.5
            sy1 = -(y1 - mid_y) * scale + h * 0.5
            sx2 = (x2 - mid_x) * scale + w * 0.5
            sy2 = -(y2 - mid_y) * scale + h * 0.5

            ix0 = max(0, int(math.floor(min(sx0, sx1, sx2))))
            ix1 = min(w - 1, int(math.ceil(max(sx0, sx1, sx2))))
            iy0 = max(0, int(math.floor(min(sy0, sy1, sy2))))
            iy1 = min(h - 1, int(math.ceil(max(sy0, sy1, sy2))))
            if ix1 < ix0 or iy1 < iy0:
                continue

            denom = (sy1 - sy2) * (sx0 - sx2) + (sx2 - sx1) * (sy0 - sy2)
            if abs(denom) < 1e-9:
                continue
            inv_d = 1.0 / denom

            # Lighting
            d1 = max(0.0, nx * l1[0] + ny * l1[1] + nz * l1[2])
            d2 = max(0.0, nx * l2[0] + ny * l2[1] + nz * l2[2])
            # Blinn-Phong specular from key light
            hx, hy, hz = l1[0], l1[1], l1[2] + 1.0
            hl = math.sqrt(hx * hx + hy * hy + hz * hz)
            spec = max(0.0, (nx * hx + ny * hy + nz * hz) / hl) ** 28
            shade = 0.28 + 0.68 * d1 + 0.20 * d2
            rr = int(min(255, cr * shade + 55 * spec))
            gg = int(min(255, cg * shade + 55 * spec))
            bb = int(min(255, cb * shade + 65 * spec))

            for py in range(iy0, iy1 + 1):
                py_c = py + 0.5
                row_z = py * w
                for px in range(ix0, ix1 + 1):
                    px_c = px + 0.5
                    w0 = ((sy1 - sy2) * (px_c - sx2) + (sx2 - sx1) * (py_c - sy2)) * inv_d
                    if w0 < -1e-4:
                        continue
                    w1 = ((sy2 - sy0) * (px_c - sx2) + (sx0 - sx2) * (py_c - sy2)) * inv_d
                    if w1 < -1e-4:
                        continue
                    w2 = 1.0 - w0 - w1
                    if w2 < -1e-4:
                        continue
                    zp = w0 * z0 + w1 * z1 + w2 * z2
                    idx = row_z + px
                    if zp > zbuf[idx]:
                        zbuf[idx] = zp
                        o = idx * 3
                        fb[o], fb[o + 1], fb[o + 2] = rr, gg, bb

    write_png(path, w, h, fb)


# ==============================================================================
# MAIN PIPELINE
# ==============================================================================
def main():
    os.makedirs(STL_DIR, exist_ok=True)
    os.makedirs(STL_3C_DIR, exist_ok=True)
    fields = extract_heart_fields()
    m_t1, m_t2, m_t3, m_t4, m_single, (m3_t1, m3_t2, m3_t3), z_shift = build_emblem_meshes(fields)
    m_backer = build_inner_backer_plate()

    # Verify Inner Backer Plate magnet pocket clear diameter
    for label, my in (("Upper", MAGNET_Y_UPPER), ("Lower", MAGNET_Y_LOWER)):
        b_all = m_backer.bounds()
        z_top_approx = b_all[5]
        wall_rs = []
        for vx, vy, vz in m_backer.verts:
            r = math.hypot(vx - MAGNET_X_OFFSET, vy - my)
            if 3.2 <= r <= 5.2 and (z_top_approx - MAGNET_POCKET_DEPTH + 0.15) <= vz <= (z_top_approx - 0.55):
                wall_rs.append(r)
        if wall_rs:
            print(
                f"  Backer {label} magnet pocket verified: min clear diam = {2.0*min(wall_rs):.2f} mm, "
                f"median = {2.0*sorted(wall_rs)[len(wall_rs)//2]:.2f} mm, depth = {MAGNET_POCKET_DEPTH:.2f} mm"
            )

    # Build two built-in support-blocker cylinders right inside the 2 magnet pockets (8.4 x 8.4 x 2.0 mm)
    blocker_r = MAGNET_BORE_DIAM * 0.5 + MAGNET_CHAMFER  # 4.63 mm (9.26 mm diam covers bore + chamfer)
    z_up_top = z_shift + cap_curve_z(MAGNET_X_OFFSET, MAGNET_Y_UPPER) + MAGNET_POCKET_DEPTH + 0.35
    z_lo_top = z_shift + cap_curve_z(MAGNET_X_OFFSET, MAGNET_Y_LOWER) + MAGNET_POCKET_DEPTH + 0.35
    m_blk_up = build_cylinder_mesh("Magnet_Pocket_Upper_Support_Blocker", MAGNET_X_OFFSET, MAGNET_Y_UPPER, blocker_r, 0.0, z_up_top)
    m_blk_lo = build_cylinder_mesh("Magnet_Pocket_Lower_Support_Blocker", MAGNET_X_OFFSET, MAGNET_Y_LOWER, blocker_r, 0.0, z_lo_top)

    print("\nVerifying 2-manifold watertightness & volume on all meshes:")
    all_ok = True
    for m in (m_t1, m_t2, m_t3, m_t4, m3_t1, m3_t2, m3_t3, m_single, m_backer, m_blk_up, m_blk_lo):
        if not m.verify_manifold():
            all_ok = False
    if not all_ok:
        raise RuntimeError("Mesh verification FAILED! Aborting export.")

    # Export individual STLs (both 4-color and 3-color sets)
    print("\nExporting STLs & Snapmaker U1 .3mf build plates...")
    m_t1.write_stl(os.path.join(STL_DIR, "T1_MidnightNavy_Core_Crevices.stl"))
    m_t2.write_stl(os.path.join(STL_DIR, "T2_CobaltBlue_Body.stl"))
    m_t3.write_stl(os.path.join(STL_DIR, "T3_ElectricCyan_Highlights.stl"))
    m_t4.write_stl(os.path.join(STL_DIR, "T4_HotPink_Arteries_Rims.stl"))

    m3_t1.write_stl(os.path.join(STL_3C_DIR, "T1_CobaltBlue_Core_Body.stl"))
    m3_t2.write_stl(os.path.join(STL_3C_DIR, "T2_ElectricCyan_Highlights.stl"))
    m3_t3.write_stl(os.path.join(STL_3C_DIR, "T3_HotPink_Arteries_Rims.stl"))

    single_stl = os.path.join(BASE_DIR, "Hart_Heart_Hat_Emblem_SingleColor.stl")
    backer_stl = os.path.join(BASE_DIR, "Hart_Heart_Hat_Inner_Backer_Plate.stl")
    plate_4c_3mf = os.path.join(BASE_DIR, "Hart_Heart_Hat_Emblem_4Color_SnapmakerU1.3mf")
    plate_3c_petg_3mf = os.path.join(BASE_DIR, "Hart_Heart_Hat_Emblem_3Color_PETG_Support_SnapmakerU1.3mf")

    m_single.write_stl(single_stl)
    m_backer.write_stl(backer_stl)
    write_snapmaker_u1_3mf(plate_4c_3mf, [m_t1, m_t2, m_t3, m_t4], m_backer, [m_blk_up, m_blk_lo])
    write_snapmaker_u1_3color_petg_3mf(plate_3c_petg_3mf, [m3_t1, m3_t2, m3_t3], m_backer, [m_blk_up, m_blk_lo])

    print("Exported (3-Color PLA + T4 PETG Support Interface):", plate_3c_petg_3mf)
    print("Exported (4-Color PLA):", plate_4c_3mf)
    print("Exported:", single_stl)
    print("Exported:", backer_stl)

    # Render multi-angle 3D previews directly from the actual exported meshes!
    print("\nRendering multi-angle 3D visual previews...")
    c_t1 = (24, 38, 72)
    c_t2 = (37, 99, 235)
    c_t3 = (0, 217, 255)
    c_t4 = (255, 42, 133)
    c_backer = (42, 62, 102)

    # 1. Hero 3/4 Front Perspective View — 3-Color + PETG Support Edition (T1 Cobalt, T2 Cyan, T3 Hot Pink)
    render_3d_scene(
        os.path.join(BASE_DIR, "Preview_1_Hero_3Color_PETG_Edition.png"),
        [(m3_t1, c_t2, (0, 0, 0)), (m3_t2, c_t3, (0, 0, 0)), (m3_t3, c_t4, (0, 0, 0))],
        w=720, h=720, yaw_deg=-28.0, pitch_deg=12.0, zoom=1.02,
    )

    # 1b. 4-Color Hero View (kept up to date)
    render_3d_scene(
        os.path.join(BASE_DIR, "Preview_1_Hero_Front_3Q.png"),
        [(m_t1, c_t1, (0, 0, 0)), (m_t2, c_t2, (0, 0, 0)), (m_t3, c_t3, (0, 0, 0)), (m_t4, c_t4, (0, 0, 0))],
        w=720, h=720, yaw_deg=-28.0, pitch_deg=12.0, zoom=1.02,
    )

    # 2. Side / Edge Curvature & Relief Profile (Emblem + Inner Backer Plate in magnetic hat-sandwich alignment!)
    # Shift backer plate back by -6.5 mm in Z to show the ~2 mm hat-fabric gap between emblem & inner backer!
    render_3d_scene(
        os.path.join(BASE_DIR, "Preview_2_Side_Depth_and_Cap_Curve.png"),
        [
            (m_t1, c_t1, (0, 0, 0)),
            (m_t2, c_t2, (0, 0, 0)),
            (m_t3, c_t3, (0, 0, 0)),
            (m_t4, c_t4, (0, 0, 0)),
            (m_backer, c_backer, (0, 0, -5.8)),
        ],
        w=720, h=640, yaw_deg=72.0, pitch_deg=10.0, zoom=1.02,
    )

    # 3. Back View (Emblem Curved Back with 2x Recessed Magnet Pockets + Inner Backer Plate Beside It)
    render_3d_scene(
        os.path.join(BASE_DIR, "Preview_3_Back_Magnets_and_Backer.png"),
        [
            (m_t1, c_t1, (-16, 0, 0)),
            (m_t2, c_t2, (-16, 0, 0)),
            (m_t3, c_t3, (-16, 0, 0)),
            (m_t4, c_t4, (-16, 0, 0)),
            # Flip/view inner backer beside emblem showing its magnet pockets too
            (m_backer, c_backer, (22, 0, 0)),
        ],
        w=820, h=640, yaw_deg=158.0, pitch_deg=12.0, zoom=1.05,
    )

    # 4. Inner Backer Plate Magnet Pockets Close-up (Hat-facing side)
    render_3d_scene(
        os.path.join(BASE_DIR, "Preview_4_Inner_Backer_Pockets.png"),
        [(m_backer, c_backer, (0, 0, 0))],
        w=560, h=560, yaw_deg=-22.0, pitch_deg=16.0, zoom=0.95,
    )

    print("All previews rendered successfully!")


if __name__ == "__main__":
    main()
