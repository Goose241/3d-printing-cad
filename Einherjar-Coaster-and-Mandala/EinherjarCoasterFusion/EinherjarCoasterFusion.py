# ==============================================================================
# Einherjar Amtgard Coaster Generator for Autodesk Fusion (Fusion 360)
# ==============================================================================
# Native Fusion 360 Python API script translated from the OpenSCAD specification.
#
# How to run in Autodesk Fusion (Fusion 360):
#   1. Go to Utilities -> Scripts and Add-Ins (Shift+S)
#   2. Select the "Scripts" tab -> click the "+" icon ("Add from my computer")
#   3. Select this folder: EinherjarCoasterFusion
#   4. Select "EinherjarCoasterFusion" and click "Run"
#   5. Adjust dimensions in the dialog (defaults match the OpenSCAD script)
#      and click OK.
#
# Output inside Fusion 360:
#   - Parametric User Parameters (coaster_diameter, coaster_thickness,
#     edge_chamfer, emblem_radius, line_width, emblem_depth)
#   - Solid body "Coaster_Base" (#0A1F8F Royal Blue) with top/bottom chamfers
#     and an exact flush inlay pocket (or flat top if raised relief)
#   - Solid body/bodies "Emblem_*" (#FFFFFF White) with exact rounded strokes
#   - Optional automatic export of multi-color .3mf and separate .stl files
# ==============================================================================

import math
import os
import traceback
from collections import defaultdict

import adsk.core
import adsk.fusion

# Keep command event handlers alive while the dialog is open
_handlers = []

CMD_ID = 'EinherjarAmtgardCoasterCmd'
CMD_NAME = 'Einherjar Amtgard Coaster Generator'
CMD_DESC = 'Generate a parametric multi-color Einherjar Amtgard coaster for 3D printing.'

# Fusion 360 internal length unit is centimeters (1 mm = 0.1 cm)
MM_TO_CM = 0.1
CM_TO_MM = 10.0


# ==============================================================================
# 1. Exact Analytical 2D Capsule Union Geometry (Matches OpenSCAD hull() strokes)
# ==============================================================================

def get_einherjar_segments(emblem_radius_mm):
    """Exact Einherjar emblem geometry matching the original crest:
    outer diamond + diagonal X-dividers forming 4 inner diamonds containing
    Perthro (top), Algiz (left), Uruz (bottom), and Thurisaz (right)."""
    r = emblem_radius_mm
    segs = []

    def add_poly(pts, off=(0.0, 0.0)):
        ox, oy = off
        for i in range(len(pts) - 1):
            segs.append((
                (pts[i][0] + ox, pts[i][1] + oy),
                (pts[i + 1][0] + ox, pts[i + 1][1] + oy),
            ))

    # 1. Outer Diamond & Diagonal X-Crossbars (midpoints of opposite sides)
    add_poly([[0, r], [r, 0], [0, -r], [-r, 0], [0, r]])
    add_poly([[-0.5 * r, 0.5 * r], [0.5 * r, -0.5 * r]])
    add_poly([[0.5 * r, 0.5 * r], [-0.5 * r, -0.5 * r]])

    # 2. Top Diamond (0, +0.5*R): Perthro Rune
    top = (0.0, 0.5 * r)
    pw = 0.125 * r
    ph = 0.185 * r
    add_poly([[-pw, -ph], [-pw, ph]], top)
    add_poly([[-pw, ph], [0.0, ph - pw], [pw, ph]], top)
    add_poly([[-pw, -ph], [0.0, -ph + pw], [pw, -ph]], top)

    # 3. Left Diamond (-0.5*R, 0): Algiz Rune
    left = (-0.5 * r, 0.0)
    add_poly([[0.0, -0.235 * r], [0.0, 0.115 * r]], left)
    add_poly([[-0.175 * r, 0.115 * r], [0.0, -0.060 * r], [0.175 * r, 0.115 * r]], left)

    # 4. Bottom Diamond (0, -0.5*R): Uruz Rune
    bot = (0.0, -0.5 * r)
    uw = 0.100 * r
    uh = 0.185 * r
    add_poly([[-uw, -uh], [-uw, uh], [uw, uh - 2.0 * uw], [uw, -uh]], bot)

    # 5. Right Diamond (+0.5*R, 0): Thurisaz Rune
    right = (0.5 * r, 0.0)
    tx0 = -0.060 * r
    tx1 = 0.090 * r
    add_poly([[tx0, -0.225 * r], [tx0, 0.225 * r]], right)
    add_poly([[tx0, 0.125 * r], [tx1, 0.0], [tx0, -0.125 * r]], right)

    return segs


def _point_seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-18:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / l2
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _norm_angle(a):
    a = math.fmod(a, 2.0 * math.pi)
    if a < 0.0:
        a += 2.0 * math.pi
    return a


def _intersect_seg_seg(p1, p2, p3, p4):
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    dx1, dy1 = x2 - x1, y2 - y1
    dx2, dy2 = x4 - x3, y4 - y3
    denom = dx1 * dy2 - dy1 * dx2
    if abs(denom) < 1e-12:
        return None
    t = ((x3 - x1) * dy2 - (y3 - y1) * dx2) / denom
    u = ((x3 - x1) * dy1 - (y3 - y1) * dx1) / denom
    if -1e-9 <= t <= 1.0 + 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:
        return max(0.0, min(1.0, t)), max(0.0, min(1.0, u))
    return None


def _intersect_seg_circle(p1, p2, c, rad):
    x1, y1 = p1[0] - c[0], p1[1] - c[1]
    x2, y2 = p2[0] - c[0], p2[1] - c[1]
    dx, dy = x2 - x1, y2 - y1
    a = dx * dx + dy * dy
    if a < 1e-18:
        return []
    length = math.sqrt(a)
    t_foot = -(x1 * dx + y1 * dy) / a
    fx, fy = x1 + t_foot * dx, y1 + t_foot * dy
    d_perp = math.hypot(fx, fy)
    if d_perp > rad + 1e-7:
        return []
    if abs(d_perp - rad) <= 1e-7:
        if -1e-7 <= t_foot <= 1.0 + 1e-7:
            tc = max(0.0, min(1.0, t_foot))
            ang = _norm_angle(math.atan2(fy, fx))
            return [(tc, ang)]
        return []
    half_chord = math.sqrt(max(0.0, rad * rad - d_perp * d_perp))
    dt = half_chord / length
    res = []
    for t in (t_foot - dt, t_foot + dt):
        if -1e-7 <= t <= 1.0 + 1e-7:
            tc = max(0.0, min(1.0, t))
            ix = x1 + tc * dx
            iy = y1 + tc * dy
            ang = _norm_angle(math.atan2(iy, ix))
            res.append((tc, ang))
    return res


def _intersect_circle_circle(c1, c2, rad):
    dx = c2[0] - c1[0]
    dy = c2[1] - c1[1]
    d = math.hypot(dx, dy)
    if d < 1e-9 or d > 2.0 * rad + 1e-7:
        return []
    if d >= 2.0 * rad - 1e-9:
        ang1 = _norm_angle(math.atan2(dy, dx))
        ang2 = _norm_angle(ang1 + math.pi)
        return [(ang1, ang2)]
    a = d / 2.0
    h = math.sqrt(max(0.0, rad * rad - a * a))
    mx = c1[0] + 0.5 * dx
    my = c1[1] + 0.5 * dy
    rx = -dy * (h / d)
    ry = dx * (h / d)
    res = []
    for sgn in (1.0, -1.0):
        px = mx + sgn * rx
        py = my + sgn * ry
        a1 = _norm_angle(math.atan2(py - c1[1], px - c1[0]))
        a2 = _norm_angle(math.atan2(py - c2[1], px - c2[0]))
        res.append((a1, a2))
    return res


def compute_capsule_union(segs, rad):
    """
    Compute exact analytical 2D boundary loops (lines + circular arcs) of the
    union of rounded strokes (capsules of radius `rad` around each segment).
    Returns closed loops oriented with the solid interior strictly to the LEFT.
    """
    lines = []
    for (ax, ay), (bx, by) in segs:
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if length < 1e-9:
            continue
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        lines.append(((ax - rad * nx, ay - rad * ny), (bx - rad * nx, by - rad * ny)))
        lines.append(((bx + rad * nx, by + rad * ny), (ax + rad * nx, ay + rad * ny)))

    centers = []
    for p0, p1 in segs:
        for p in (p0, p1):
            if not any(math.hypot(p[0] - c[0], p[1] - c[1]) < 1e-7 for c in centers):
                centers.append(p)

    line_splits = [[0.0, 1.0] for _ in lines]
    circle_splits = [[] for _ in centers]

    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            hit = _intersect_seg_seg(lines[i][0], lines[i][1], lines[j][0], lines[j][1])
            if hit is not None:
                t, u = hit
                line_splits[i].append(t)
                line_splits[j].append(u)

    for i in range(len(lines)):
        for m in range(len(centers)):
            for t, ang in _intersect_seg_circle(lines[i][0], lines[i][1], centers[m], rad):
                line_splits[i].append(t)
                circle_splits[m].append(ang)

    for m in range(len(centers)):
        for n in range(m + 1, len(centers)):
            for a1, a2 in _intersect_circle_circle(centers[m], centers[n], rad):
                circle_splits[m].append(a1)
                circle_splits[n].append(a2)

    def min_dist_all(px, py):
        return min(_point_seg_dist(px, py, a[0], a[1], b[0], b[1]) for a, b in segs)

    edges = []
    for i, (p0, p1) in enumerate(lines):
        ts = sorted(line_splits[i])
        uniq = []
        for t in ts:
            if not uniq or t - uniq[-1] > 1e-7:
                uniq.append(t)
        for k in range(len(uniq) - 1):
            t0, t1 = uniq[k], uniq[k + 1]
            q0 = (p0[0] + t0 * (p1[0] - p0[0]), p0[1] + t0 * (p1[1] - p0[1]))
            q1 = (p0[0] + t1 * (p1[0] - p0[0]), p0[1] + t1 * (p1[1] - p0[1]))
            if math.hypot(q1[0] - q0[0], q1[1] - q0[1]) < 1e-6:
                continue
            mx, my = 0.5 * (q0[0] + q1[0]), 0.5 * (q0[1] + q1[1])
            if min_dist_all(mx, my) >= rad - 1e-5:
                edges.append({'type': 'line', 'p0': q0, 'p1': q1})

    for m, c in enumerate(centers):
        angs = sorted(_norm_angle(a) for a in circle_splits[m])
        uniq = []
        for a in angs:
            if not uniq or a - uniq[-1] > 1e-7:
                uniq.append(a)
        if len(uniq) > 1 and (uniq[0] + 2.0 * math.pi - uniq[-1]) < 1e-7:
            uniq.pop()
        for k in range(len(uniq)):
            a0 = uniq[k]
            a1 = uniq[(k + 1) % len(uniq)]
            da = a1 - a0
            if da <= 0.0:
                da += 2.0 * math.pi
            if da < 1e-6:
                continue
            amid = a0 + 0.5 * da
            mx = c[0] + rad * math.cos(amid)
            my = c[1] + rad * math.sin(amid)
            if min_dist_all(mx, my) >= rad - 1e-5:
                p0 = (c[0] + rad * math.cos(a0), c[1] + rad * math.sin(a0))
                p1 = (c[0] + rad * math.cos(a1), c[1] + rad * math.sin(a1))
                edges.append({'type': 'arc', 'c': c, 'r': rad, 'a0': a0, 'da': da, 'p0': p0, 'p1': p1})

    # Chain boundary edges into closed loops
    used = [False] * len(edges)
    raw_loops = []
    for start_idx in range(len(edges)):
        if used[start_idx]:
            continue
        loop = [edges[start_idx]]
        used[start_idx] = True
        while True:
            cur_end = loop[-1]['p1']
            start_pt = loop[0]['p0']
            if math.hypot(cur_end[0] - start_pt[0], cur_end[1] - start_pt[1]) < 1e-4:
                break
            best_j = -1
            best_d = 1e-3
            for j in range(len(edges)):
                if not used[j]:
                    d = math.hypot(edges[j]['p0'][0] - cur_end[0], edges[j]['p0'][1] - cur_end[1])
                    if d < best_d:
                        best_d = d
                        best_j = j
            if best_j == -1:
                raise RuntimeError(f'Unclosed emblem edge chain near {cur_end}')
            used[best_j] = True
            loop.append(edges[best_j])
        raw_loops.append(loop)

    # Merge consecutive collinear lines and adjacent same-circle arcs
    merged_loops = []
    for loop in raw_loops:
        ml = []
        for e in loop:
            if not ml:
                ml.append(dict(e))
                continue
            prev = ml[-1]
            if (prev['type'] == 'arc' and e['type'] == 'arc' and
                    math.hypot(prev['c'][0] - e['c'][0], prev['c'][1] - e['c'][1]) < 1e-6):
                prev['da'] += e['da']
                prev['p1'] = e['p1']
            elif prev['type'] == 'line' and e['type'] == 'line':
                dx1, dy1 = prev['p1'][0] - prev['p0'][0], prev['p1'][1] - prev['p0'][1]
                dx2, dy2 = e['p1'][0] - e['p0'][0], e['p1'][1] - e['p0'][1]
                l1, l2 = math.hypot(dx1, dy1), math.hypot(dx2, dy2)
                if abs(dx1 * dy2 - dy1 * dx2) < 1e-6 * l1 * l2 and (dx1 * dx2 + dy1 * dy2) > 0:
                    prev['p1'] = e['p1']
                else:
                    ml.append(dict(e))
            else:
                ml.append(dict(e))

        if len(ml) > 1:
            prev, e = ml[-1], ml[0]
            if (prev['type'] == 'arc' and e['type'] == 'arc' and
                    math.hypot(prev['c'][0] - e['c'][0], prev['c'][1] - e['c'][1]) < 1e-6):
                prev['da'] += e['da']
                prev['p1'] = e['p1']
                ml.pop(0)
            elif prev['type'] == 'line' and e['type'] == 'line':
                dx1, dy1 = prev['p1'][0] - prev['p0'][0], prev['p1'][1] - prev['p0'][1]
                dx2, dy2 = e['p1'][0] - e['p0'][0], e['p1'][1] - e['p0'][1]
                l1, l2 = math.hypot(dx1, dy1), math.hypot(dx2, dy2)
                if abs(dx1 * dy2 - dy1 * dx2) < 1e-6 * l1 * l2 and (dx1 * dx2 + dy1 * dy2) > 0:
                    prev['p1'] = e['p1']
                    ml.pop(0)

        # Snap shared vertices so sketch loops close to machine precision
        n = len(ml)
        for i in range(n):
            e_prev = ml[i]
            e_next = ml[(i + 1) % n]
            if e_prev['type'] == 'arc' and e_next['type'] == 'line':
                e_next['p0'] = e_prev['p1']
            elif e_prev['type'] == 'line' and e_next['type'] == 'arc':
                e_prev['p1'] = e_next['p0']
            else:
                v = (0.5 * (e_prev['p1'][0] + e_next['p0'][0]),
                     0.5 * (e_prev['p1'][1] + e_next['p0'][1]))
                e_prev['p1'] = v
                e_next['p0'] = v
        merged_loops.append(ml)

    return merged_loops


def _discretize_loop(loop, max_arc_deg=10.0):
    pts = []
    max_step = math.radians(max_arc_deg)
    for e in loop:
        if e['type'] == 'line':
            pts.append(e['p0'])
        else:
            steps = max(3, int(math.ceil(e['da'] / max_step)))
            cx, cy = e['c']
            rad = e['r']
            for k in range(steps):
                if k == 0:
                    pts.append(e['p0'])
                else:
                    ang = e['a0'] + e['da'] * (k / steps)
                    pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    return pts


def _poly_signed_area(pts):
    area = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def _point_in_poly(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def get_emblem_outer_loop_indices(loops):
    """
    Classify loop nesting depth and return the set of loop indices that form
    outer boundaries of solid emblem regions (even depth: 0, 2, 4, ...).
    """
    polys = [_discretize_loop(lp, 10.0) for lp in loops]
    areas = [_poly_signed_area(p) for p in polys]

    parents = [None] * len(loops)
    for i in range(len(loops)):
        pt = polys[i][0]
        best_p = None
        best_area = float('inf')
        for j in range(len(loops)):
            if i == j:
                continue
            if abs(areas[j]) > abs(areas[i]) and _point_in_poly(pt[0], pt[1], polys[j]):
                if abs(areas[j]) < best_area:
                    best_area = abs(areas[j])
                    best_p = j
        parents[i] = best_p

    emblem_outers = set()
    for i in range(len(loops)):
        depth = 0
        cur = parents[i]
        while cur is not None:
            depth += 1
            cur = parents[cur]
        if depth % 2 == 0:
            emblem_outers.add(i)
    return emblem_outers


def _dist_point_to_loop(px, py, loop):
    """Minimum distance from 2D point (px, py) [mm] to any edge in `loop`."""
    best = float('inf')
    for e in loop:
        if e['type'] == 'line':
            d = _point_seg_dist(px, py, e['p0'][0], e['p0'][1], e['p1'][0], e['p1'][1])
        else:
            cx, cy = e['c']
            rad = e['r']
            a0 = e['a0']
            da = e['da']
            ang = _norm_angle(math.atan2(py - cy, px - cx))
            rel = _norm_angle(ang - a0)
            if rel <= da + 1e-6:
                d = abs(math.hypot(px - cx, py - cy) - rad)
            else:
                d = min(
                    math.hypot(px - e['p0'][0], py - e['p0'][1]),
                    math.hypot(px - e['p1'][0], py - e['p1'][1]),
                )
        if d < best:
            best = d
    return best


# ==============================================================================
# 2. Fusion 360 Sketch & Feature Builder Helpers
# ==============================================================================

def _draw_loops_on_sketch(sketch, loops):
    """
    Draw exact analytical boundary loops (lines + arcs) on a Fusion 360 sketch
    using shared SketchPoints so every closed loop is guaranteed watertight.
    Any arc spanning > 170 degrees is split into two sub-arcs so 3-point arc
    construction is always well-conditioned.
    """
    sketch.isComputeDeferred = True
    try:
        sketch_pts = sketch.sketchPoints
        sketch_lines = sketch.sketchCurves.sketchLines
        sketch_arcs = sketch.sketchCurves.sketchArcs
        max_arc_rad = math.radians(170.0)

        for loop in loops:
            # Expand any large arc (> 170 deg) into 2 smaller arcs
            expanded = []
            for e in loop:
                if e['type'] == 'arc' and e['da'] > max_arc_rad:
                    half_da = 0.5 * e['da']
                    amid = e['a0'] + half_da
                    cx, cy = e['c']
                    rad = e['r']
                    pmid = (cx + rad * math.cos(amid), cy + rad * math.sin(amid))
                    expanded.append({
                        'type': 'arc', 'c': e['c'], 'r': rad,
                        'a0': e['a0'], 'da': half_da,
                        'p0': e['p0'], 'p1': pmid,
                    })
                    expanded.append({
                        'type': 'arc', 'c': e['c'], 'r': rad,
                        'a0': amid, 'da': half_da,
                        'p0': pmid, 'p1': e['p1'],
                    })
                else:
                    expanded.append(e)

            # Create one shared SketchPoint per loop vertex
            n = len(expanded)
            v_pts = []
            for e in expanded:
                x_mm, y_mm = e['p0']
                sp = sketch_pts.add(adsk.core.Point3D.create(x_mm * MM_TO_CM, y_mm * MM_TO_CM, 0.0))
                v_pts.append(sp)

            # Draw edges between consecutive shared SketchPoints
            for i, e in enumerate(expanded):
                sp0 = v_pts[i]
                sp1 = v_pts[(i + 1) % n]
                if e['type'] == 'line':
                    sketch_lines.addByTwoPoints(sp0, sp1)
                else:
                    cx, cy = e['c']
                    rad = e['r']
                    amid = e['a0'] + 0.5 * e['da']
                    mx_mm = cx + rad * math.cos(amid)
                    my_mm = cy + rad * math.sin(amid)
                    mid_pt = adsk.core.Point3D.create(mx_mm * MM_TO_CM, my_mm * MM_TO_CM, 0.0)
                    sketch_arcs.addByThreePoints(sp0, mid_pt, sp1)
    finally:
        sketch.isComputeDeferred = False


def _select_emblem_profiles(sketch, loops, emblem_outer_indices):
    """
    Identify and collect the exact Fusion 360 Profile objects belonging to the
    solid emblem regions (excluding the blue coaster quadrant/hole regions).
    """
    selected = adsk.core.ObjectCollection.create()
    for i in range(sketch.profiles.count):
        prof = sketch.profiles.item(i)
        outer_loop = None
        for j in range(prof.profileLoops.count):
            pl = prof.profileLoops.item(j)
            if pl.isOuter:
                outer_loop = pl
                break
        if outer_loop is None or outer_loop.profileCurves.count == 0:
            continue

        # Sample the midpoint of the first curve on the outer ProfileLoop
        curve_geom = outer_loop.profileCurves.item(0).geometry
        evaluator = curve_geom.evaluator
        ok_ext, p_start, p_end = evaluator.getParameterExtents()
        if not ok_ext:
            continue
        ok_pt, pt3d = evaluator.getPointAtParameter(0.5 * (p_start + p_end))
        if not ok_pt:
            continue

        px_mm = pt3d.x * CM_TO_MM
        py_mm = pt3d.y * CM_TO_MM

        # Match this outer ProfileLoop to the nearest analytical union loop
        best_idx = -1
        best_dist = float('inf')
        for idx, lp in enumerate(loops):
            d = _dist_point_to_loop(px_mm, py_mm, lp)
            if d < best_dist:
                best_dist = d
                best_idx = idx

        if best_idx in emblem_outer_indices:
            selected.add(prof)

    return selected


def _set_or_add_user_param(design, name, value_mm, comment=''):
    user_params = design.userParameters
    num_str = f'{value_mm:.4f}'.rstrip('0').rstrip('.')
    expr = f'{num_str} mm'
    existing = user_params.itemByName(name)
    if existing:
        existing.expression = expr
        return existing
    return user_params.add(name, adsk.core.ValueInput.createByString(expr), 'mm', comment)


def _apply_custom_color_appearance(app, design, bodies, name, r, g, b):
    """Best-effort custom plastic appearance matching OpenSCAD preview colors."""
    try:
        existing = design.appearances.itemByName(name)
        if existing:
            for body in bodies:
                body.appearance = existing
            return

        lib = app.materialLibraries.itemByName('Fusion 360 Appearance Library')
        if not lib:
            lib = app.materialLibraries.itemByName('Fusion Appearance Library')
        if not lib:
            return

        base_app = None
        for candidate in (
            'Plastic - Matte (White)',
            'ABS (White)',
            'Plastic - Glossy (White)',
            'Paint - Enamel Glossy (White)',
        ):
            base_app = lib.appearances.itemByName(candidate)
            if base_app:
                break
        if not base_app and lib.appearances.count > 0:
            base_app = lib.appearances.item(0)
        if not base_app:
            return

        new_app = design.appearances.addByCopy(base_app, name)
        color_prop = adsk.core.ColorProperty.cast(
            new_app.appearanceProperties.itemByName('Color')
        )
        if color_prop:
            color_prop.value = adsk.core.Color.create(r, g, b, 255)
        for body in bodies:
            body.appearance = new_app
    except Exception:
        # Never fail model generation because of appearance library differences
        pass


def build_einherjar_coaster(
    coaster_diameter=98.0,
    coaster_thickness=4.0,
    edge_chamfer=0.8,
    emblem_radius=37.0,
    line_width=2.4,
    flush_inlay=True,
    emblem_depth=0.8,
    inlay_clearance=0.0,
    new_design=True,
    export_dir=None,
):
    """
    Build the parametric Einherjar Amtgard Coaster in Autodesk Fusion.
    All dimensional arguments are in millimeters (mm).
    """
    app = adsk.core.Application.get()

    if new_design:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)

    design = adsk.fusion.Design.cast(app.activeProduct)
    if not design:
        raise RuntimeError('No active Fusion 360 Design document.')

    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    try:
        design.fusionUnitsManager.distanceDisplayUnits = (
            adsk.fusion.DistanceDisplayUnits.MillimeterDistanceUnits
        )
    except Exception:
        pass

    root = design.rootComponent

    # 1. Create User Parameters (mm)
    _set_or_add_user_param(design, 'coaster_diameter', coaster_diameter, 'Outer coaster diameter')
    _set_or_add_user_param(design, 'coaster_thickness', coaster_thickness, 'Total coaster thickness')
    _set_or_add_user_param(design, 'edge_chamfer', edge_chamfer, 'Top & bottom edge bevel')
    _set_or_add_user_param(design, 'emblem_radius', emblem_radius, 'Center-to-point diamond radius')
    _set_or_add_user_param(design, 'line_width', line_width, 'Emblem stroke width')
    _set_or_add_user_param(design, 'emblem_depth', emblem_depth, 'Inlay depth or relief height')

    # 2. Build Coaster Base (Extruded Cylinder + Equal-Distance Top/Bottom Chamfers)
    base_sketch = root.sketches.add(root.xYConstructionPlane)
    base_sketch.name = 'Coaster_Base_Sketch'
    origin_pt = adsk.core.Point3D.create(0.0, 0.0, 0.0)
    base_circle = base_sketch.sketchCurves.sketchCircles.addByCenterRadius(
        origin_pt, (coaster_diameter * 0.5) * MM_TO_CM
    )
    try:
        dim = base_sketch.sketchDimensions.addDiameterDimension(
            base_circle,
            adsk.core.Point3D.create((coaster_diameter * 0.6) * MM_TO_CM, 0.0, 0.0),
        )
        dim.parameter.expression = 'coaster_diameter'
    except Exception:
        pass

    extrudes = root.features.extrudeFeatures
    base_ext_input = extrudes.createInput(
        base_sketch.profiles.item(0),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    base_ext_input.setDistanceExtent(
        False, adsk.core.ValueInput.createByString('coaster_thickness')
    )
    base_ext = extrudes.add(base_ext_input)
    base_ext.name = 'Coaster_Base_Extrude'
    base_body = base_ext.bodies.item(0)
    base_body.name = 'Coaster_Base'

    # Apply top and bottom circular edge chamfers (matches OpenSCAD rotate_extrude bevel)
    if edge_chamfer > 1e-4:
        chamfer_edges = adsk.core.ObjectCollection.create()
        for idx in range(base_body.edges.count):
            edge = base_body.edges.item(idx)
            if edge.geometry.curveType == adsk.core.Curve3DTypes.Circle3DCurveType:
                chamfer_edges.add(edge)
        if chamfer_edges.count > 0:
            chamfers = root.features.chamferFeatures
            if hasattr(chamfers, 'createInput2'):
                chamfer_input = chamfers.createInput2()
                chamfer_input.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
                    chamfer_edges,
                    adsk.core.ValueInput.createByString('edge_chamfer'),
                    True,
                )
            else:
                chamfer_input = chamfers.createInput(chamfer_edges, True)
                chamfer_input.setToEqualDistance(
                    adsk.core.ValueInput.createByString('edge_chamfer')
                )
            chamfer_feat = chamfers.add(chamfer_input)
            chamfer_feat.name = 'Coaster_Edge_Chamfer'

    # 3. Create Emblem Construction Plane
    planes = root.constructionPlanes
    plane_input = planes.createInput()
    plane_expr = 'coaster_thickness - emblem_depth' if flush_inlay else 'coaster_thickness'
    plane_input.setByOffset(
        root.xYConstructionPlane,
        adsk.core.ValueInput.createByString(plane_expr),
    )
    emblem_plane = planes.add(plane_input)
    emblem_plane.name = 'Emblem_Plane'

    # 4. Compute & Draw Exact Rounded-Stroke Emblem Sketch
    segs = get_einherjar_segments(emblem_radius)
    stroke_radius = line_width * 0.5
    emblem_loops = compute_capsule_union(segs, stroke_radius)
    emblem_outer_indices = get_emblem_outer_loop_indices(emblem_loops)

    emblem_sketch = root.sketches.add(emblem_plane)
    emblem_sketch.name = 'Einherjar_Emblem_Sketch'
    _draw_loops_on_sketch(emblem_sketch, emblem_loops)

    emblem_profiles = _select_emblem_profiles(emblem_sketch, emblem_loops, emblem_outer_indices)
    if emblem_profiles.count == 0:
        raise RuntimeError('Failed to detect closed emblem profiles in Einherjar_Emblem_Sketch.')

    # 5. Extrude Emblem as Separate Solid Bodies
    emb_ext_input = extrudes.createInput(
        emblem_profiles,
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    emb_ext_input.setDistanceExtent(
        False, adsk.core.ValueInput.createByString('emblem_depth')
    )
    emb_ext = extrudes.add(emb_ext_input)
    emb_ext.name = 'Einherjar_Emblem_Extrude'

    emblem_bodies = []
    for i in range(emb_ext.bodies.count):
        b = emb_ext.bodies.item(i)
        b.name = 'Emblem' if emb_ext.bodies.count == 1 else f'Emblem_{i + 1}'
        emblem_bodies.append(b)

    # 6. Cut Flush Inlay Pocket Out of Coaster Base
    if flush_inlay:
        if inlay_clearance <= 1e-4:
            # Zero-clearance exact multi-color inlay (AMS / MMU / toolchanger)
            tool_bodies = adsk.core.ObjectCollection.create()
            for b in emblem_bodies:
                tool_bodies.add(b)
            combines = root.features.combineFeatures
            comb_input = combines.createInput(base_body, tool_bodies)
            comb_input.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
            comb_input.isKeepToolBodies = True
            comb_feat = combines.add(comb_input)
            comb_feat.name = 'Flush_Inlay_Pocket_Cut'
        else:
            # Press-fit clearance pocket cut (for printing base & emblem separately)
            pocket_loops = compute_capsule_union(segs, stroke_radius + inlay_clearance)
            pocket_outers = get_emblem_outer_loop_indices(pocket_loops)
            pocket_sketch = root.sketches.add(emblem_plane)
            pocket_sketch.name = 'Inlay_Pocket_Clearance_Sketch'
            _draw_loops_on_sketch(pocket_sketch, pocket_loops)
            pocket_profiles = _select_emblem_profiles(pocket_sketch, pocket_loops, pocket_outers)
            if pocket_profiles.count == 0:
                raise RuntimeError('Failed to detect clearance pocket profiles.')
            cut_input = extrudes.createInput(
                pocket_profiles,
                adsk.fusion.FeatureOperations.CutFeatureOperation,
            )
            cut_input.setDistanceExtent(
                False, adsk.core.ValueInput.createByString('emblem_depth')
            )
            cut_input.participantBodies = [base_body]
            cut_feat = extrudes.add(cut_input)
            cut_feat.name = 'Flush_Inlay_Pocket_Cut'

    # 7. Apply Appearances (#0A1F8F Royal Blue Base & #FFFFFF White Emblem)
    _apply_custom_color_appearance(app, design, [base_body], 'Einherjar_Blue', 10, 31, 143)
    _apply_custom_color_appearance(app, design, emblem_bodies, 'Einherjar_White', 255, 255, 255)

    # Fit viewport nicely
    try:
        if app.activeViewport:
            app.activeViewport.fit()
    except Exception:
        pass

    # 8. Optional 3D Print Export (.3mf + .stl)
    exported_files = []
    if export_dir:
        os.makedirs(export_dir, exist_ok=True)
        export_mgr = design.exportManager

        # Multi-body 3MF (all bodies aligned for multi-color slicers)
        path_3mf = os.path.join(export_dir, 'einherjar_coaster.3mf')
        if hasattr(export_mgr, 'createC3MFExportOptions'):
            opts_3mf = export_mgr.createC3MFExportOptions(root, path_3mf)
            opts_3mf.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
            export_mgr.execute(opts_3mf)
            exported_files.append(path_3mf)

        # Base STL
        path_base_stl = os.path.join(export_dir, 'einherjar_coaster_base.stl')
        opts_base = export_mgr.createSTLExportOptions(base_body, path_base_stl)
        opts_base.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        export_mgr.execute(opts_base)
        exported_files.append(path_base_stl)

        # Emblem STL(s)
        for idx, b in enumerate(emblem_bodies):
            suffix = '' if len(emblem_bodies) == 1 else f'_{idx + 1}'
            path_emb_stl = os.path.join(export_dir, f'einherjar_coaster_emblem{suffix}.stl')
            opts_emb = export_mgr.createSTLExportOptions(b, path_emb_stl)
            opts_emb.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
            export_mgr.execute(opts_emb)
            exported_files.append(path_emb_stl)

    return base_body, emblem_bodies, exported_files


# ==============================================================================
# 3. Fusion 360 Interactive Command Dialog
# ==============================================================================

class _CoasterCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            cmd = adsk.core.Command.cast(args.command)
            inputs = cmd.commandInputs

            inputs.addValueInput(
                'coaster_diameter', 'Coaster Diameter', 'mm',
                adsk.core.ValueInput.createByString('98 mm')
            )
            inputs.addValueInput(
                'coaster_thickness', 'Coaster Thickness', 'mm',
                adsk.core.ValueInput.createByString('4.0 mm')
            )
            inputs.addValueInput(
                'edge_chamfer', 'Edge Chamfer (0 = none)', 'mm',
                adsk.core.ValueInput.createByString('0.8 mm')
            )
            inputs.addValueInput(
                'emblem_radius', 'Emblem Radius', 'mm',
                adsk.core.ValueInput.createByString('37 mm')
            )
            inputs.addValueInput(
                'line_width', 'Emblem Line Width', 'mm',
                adsk.core.ValueInput.createByString('2.4 mm')
            )
            inputs.addBoolValueInput(
                'flush_inlay', 'Flush Inlay (unchecked = Raised Relief)', True, '', True
            )
            inputs.addValueInput(
                'emblem_depth', 'Emblem Depth / Relief Height', 'mm',
                adsk.core.ValueInput.createByString('0.8 mm')
            )
            inputs.addValueInput(
                'inlay_clearance', 'Inlay XY Clearance (0 = Multi-Color)', 'mm',
                adsk.core.ValueInput.createByString('0.0 mm')
            )
            app = adsk.core.Application.get()
            active_design = adsk.fusion.Design.cast(app.activeProduct)
            default_new_doc = (
                active_design is None
                or active_design.rootComponent.bRepBodies.count > 0
            )
            inputs.addBoolValueInput(
                'new_design', 'Create in New Design Document', True, '', default_new_doc
            )
            inputs.addBoolValueInput(
                'export_meshes', 'Export 3MF & STL After Build', True, '', False
            )

            on_validate = _CoasterValidateInputsHandler()
            cmd.validateInputs.add(on_validate)
            _handlers.append(on_validate)

            on_execute = _CoasterExecuteHandler()
            cmd.execute.add(on_execute)
            _handlers.append(on_execute)

            on_destroy = _CoasterDestroyHandler()
            cmd.destroy.add(on_destroy)
            _handlers.append(on_destroy)
        except Exception:
            app = adsk.core.Application.get()
            if app and app.userInterface:
                app.userInterface.messageBox(f'Dialog creation failed:\n{traceback.format_exc()}')


class _CoasterValidateInputsHandler(adsk.core.ValidateInputsEventHandler):
    def notify(self, args):
        try:
            inputs = args.inputs
            diam = adsk.core.ValueCommandInput.cast(inputs.itemById('coaster_diameter')).value * CM_TO_MM
            thick = adsk.core.ValueCommandInput.cast(inputs.itemById('coaster_thickness')).value * CM_TO_MM
            chamf = adsk.core.ValueCommandInput.cast(inputs.itemById('edge_chamfer')).value * CM_TO_MM
            emb_r = adsk.core.ValueCommandInput.cast(inputs.itemById('emblem_radius')).value * CM_TO_MM
            line_w = adsk.core.ValueCommandInput.cast(inputs.itemById('line_width')).value * CM_TO_MM
            flush = adsk.core.BoolValueCommandInput.cast(inputs.itemById('flush_inlay')).value
            depth = adsk.core.ValueCommandInput.cast(inputs.itemById('emblem_depth')).value * CM_TO_MM
            clear = adsk.core.ValueCommandInput.cast(inputs.itemById('inlay_clearance')).value * CM_TO_MM

            valid = True
            if diam < 20.0 or thick < 0.6:
                valid = False
            if chamf < 0.0 or chamf >= thick * 0.49:
                valid = False
            if emb_r < 5.0 or line_w < 0.4 or clear < 0.0:
                valid = False
            if emb_r + (line_w * 0.5) + clear >= (diam * 0.5) - chamf:
                valid = False
            if depth < 0.1 or (flush and depth >= thick - 0.1):
                valid = False

            args.areInputsValid = valid
        except Exception:
            args.areInputsValid = False


class _CoasterExecuteHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        app = adsk.core.Application.get()
        ui = app.userInterface
        try:
            inputs = args.command.commandInputs
            diam = adsk.core.ValueCommandInput.cast(inputs.itemById('coaster_diameter')).value * CM_TO_MM
            thick = adsk.core.ValueCommandInput.cast(inputs.itemById('coaster_thickness')).value * CM_TO_MM
            chamf = adsk.core.ValueCommandInput.cast(inputs.itemById('edge_chamfer')).value * CM_TO_MM
            emb_r = adsk.core.ValueCommandInput.cast(inputs.itemById('emblem_radius')).value * CM_TO_MM
            line_w = adsk.core.ValueCommandInput.cast(inputs.itemById('line_width')).value * CM_TO_MM
            flush = adsk.core.BoolValueCommandInput.cast(inputs.itemById('flush_inlay')).value
            depth = adsk.core.ValueCommandInput.cast(inputs.itemById('emblem_depth')).value * CM_TO_MM
            clear = adsk.core.ValueCommandInput.cast(inputs.itemById('inlay_clearance')).value * CM_TO_MM
            new_doc = adsk.core.BoolValueCommandInput.cast(inputs.itemById('new_design')).value
            do_export = adsk.core.BoolValueCommandInput.cast(inputs.itemById('export_meshes')).value

            export_dir = None
            if do_export:
                dlg = ui.createFolderDialog()
                dlg.title = 'Choose Folder for 3MF & STL Export'
                if dlg.showDialog() == adsk.core.DialogResults.DialogOK:
                    export_dir = dlg.folder

            base_body, emblem_bodies, exported = build_einherjar_coaster(
                coaster_diameter=diam,
                coaster_thickness=thick,
                edge_chamfer=chamf,
                emblem_radius=emb_r,
                line_width=line_w,
                flush_inlay=flush,
                emblem_depth=depth,
                inlay_clearance=clear,
                new_design=new_doc,
                export_dir=export_dir,
            )

            mode_label = 'Flush Inlay (best printed face-down)' if flush else 'Raised Relief'
            msg = (
                f'Einherjar Amtgard Coaster created!\n\n'
                f'Mode: {mode_label}\n'
                f'Bodies: {base_body.name} + {", ".join(b.name for b in emblem_bodies)}\n'
                f'Size: {diam:.1f} mm dia x {thick:.1f} mm thick'
            )
            if exported:
                msg += '\n\nExported:\n' + '\n'.join(f'  - {os.path.basename(p)}' for p in exported)
            else:
                msg += '\n\nTip for Multi-Color 3D Print:\nRight-click the top component in the Browser -> Save As Mesh -> Format: 3MF (keeps all bodies aligned).'
            ui.messageBox(msg, CMD_NAME)
        except Exception:
            if ui:
                ui.messageBox(f'Coaster generation failed:\n{traceback.format_exc()}', CMD_NAME)


class _CoasterDestroyHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        try:
            app = adsk.core.Application.get()
            ui = app.userInterface
            cmd_def = ui.commandDefinitions.itemById(CMD_ID)
            if cmd_def:
                cmd_def.deleteMe()
        except Exception:
            pass
        finally:
            adsk.terminate()


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface

        # Prevent script from terminating while the interactive dialog is open
        adsk.autoTerminate(False)

        cmd_def = ui.commandDefinitions.itemById(CMD_ID)
        if cmd_def:
            cmd_def.deleteMe()

        cmd_def = ui.commandDefinitions.addButtonDefinition(CMD_ID, CMD_NAME, CMD_DESC)
        on_created = _CoasterCommandCreatedHandler()
        cmd_def.commandCreated.add(on_created)
        _handlers.append(on_created)

        cmd_def.execute()
    except Exception:
        if ui:
            ui.messageBox(f'Failed to launch {CMD_NAME}:\n{traceback.format_exc()}')
        adsk.terminate()


def stop(context):
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        cmd_def = ui.commandDefinitions.itemById(CMD_ID)
        if cmd_def:
            cmd_def.deleteMe()
    except Exception:
        pass
    _handlers.clear()
