import math
import os
import struct
import zipfile
import zlib
from collections import defaultdict

# ==============================================================================
# Einherjar Amtgard Coaster CAD & 3D Print Generator
# ==============================================================================
# Exact translation of the user's OpenSCAD specification into:
#   1. einherjar_coaster.step        - Analytical B-Rep AP214 STEP for Fusion 360
#                                      (exact cylinders, cones, planes, arcs;
#                                       named & color-coded solid bodies)
#   2. einherjar_coaster.3mf         - Multi-color 3MF assembly (Base + Emblem)
#   3. einherjar_coaster_base.stl    - Watertight binary STL (Coaster Base)
#   4. einherjar_coaster_emblem.stl  - Watertight binary STL (Flush Inlay Emblem)
# ==============================================================================

# --- Coaster Dimensions (mm) ---
COASTER_DIAMETER = 98.0
COASTER_RADIUS = COASTER_DIAMETER / 2.0  # 49.0 mm
COASTER_THICKNESS = 4.0
EDGE_CHAMFER = 0.8

# --- Emblem & Style Settings (mm) ---
EMBLEM_RADIUS = 37.0
LINE_WIDTH = 2.4
STROKE_RADIUS = LINE_WIDTH / 2.0  # 1.2 mm
FLUSH_INLAY = True
EMBLEM_DEPTH = 0.8

# --- Mesh Resolution ---
FN_CIRCLE = 120          # Coaster outer perimeter segments ($fn = 120)
MAX_ARC_STEP_DEG = 6.0   # Rounded stroke arc discretization for STL/3MF

# --- Preview / Material Colors ---
COLOR_BASE_HEX = "#0A1F8F"
COLOR_BASE_RGB = (10 / 255.0, 31 / 255.0, 143 / 255.0)
COLOR_EMBLEM_HEX = "#FFFFFF"
COLOR_EMBLEM_RGB = (1.0, 1.0, 1.0)


# ==============================================================================
# 1. EINHERJAR 2D STROKE GEOMETRY & EXACT ANALYTICAL CAPSULE UNION
# ==============================================================================

def get_einherjar_segments(R=EMBLEM_RADIUS):
    """Exact Einherjar emblem geometry matching the original crest:
    outer diamond + diagonal X-dividers forming 4 inner diamonds containing
    Perthro (top), Algiz (left), Uruz (bottom), and Thurisaz (right)."""
    segs = []

    def add_poly(pts, off=(0.0, 0.0)):
        ox, oy = off
        for i in range(len(pts) - 1):
            segs.append((
                (pts[i][0] + ox, pts[i][1] + oy),
                (pts[i + 1][0] + ox, pts[i + 1][1] + oy),
            ))

    # 1. Outer Diamond & Diagonal X-Crossbars (midpoints of opposite sides)
    add_poly([[0, R], [R, 0], [0, -R], [-R, 0], [0, R]])
    add_poly([[-0.5 * R, 0.5 * R], [0.5 * R, -0.5 * R]])
    add_poly([[0.5 * R, 0.5 * R], [-0.5 * R, -0.5 * R]])

    # 2. Top Diamond (0, +0.5*R): Perthro Rune
    top = (0.0, 0.5 * R)
    pw = 0.125 * R
    ph = 0.185 * R
    add_poly([[-pw, -ph], [-pw, ph]], top)
    add_poly([[-pw, ph], [0.0, ph - pw], [pw, ph]], top)
    add_poly([[-pw, -ph], [0.0, -ph + pw], [pw, -ph]], top)

    # 3. Left Diamond (-0.5*R, 0): Algiz Rune
    left = (-0.5 * R, 0.0)
    add_poly([[0.0, -0.235 * R], [0.0, 0.115 * R]], left)
    add_poly([[-0.175 * R, 0.115 * R], [0.0, -0.060 * R], [0.175 * R, 0.115 * R]], left)

    # 4. Bottom Diamond (0, -0.5*R): Uruz Rune
    bot = (0.0, -0.5 * R)
    uw = 0.100 * R
    uh = 0.185 * R
    add_poly([[-uw, -uh], [-uw, uh], [uw, uh - 2.0 * uw], [uw, -uh]], bot)

    # 5. Right Diamond (+0.5*R, 0): Thurisaz Rune
    right = (0.5 * R, 0.0)
    tx0 = -0.060 * R
    tx1 = 0.090 * R
    add_poly([[tx0, -0.225 * R], [tx0, 0.225 * R]], right)
    add_poly([[tx0, 0.125 * R], [tx1, 0.0], [tx0, -0.125 * R]], right)

    return segs


def point_seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-18:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / l2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def norm_angle(a):
    a = math.fmod(a, 2.0 * math.pi)
    if a < 0.0:
        a += 2.0 * math.pi
    return a


def intersect_seg_seg(p1, p2, p3, p4):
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


def intersect_seg_circle(p1, p2, c, rad):
    x1, y1 = p1[0] - c[0], p1[1] - c[1]
    x2, y2 = p2[0] - c[0], p2[1] - c[1]
    dx, dy = x2 - x1, y2 - y1
    a = dx * dx + dy * dy
    if a < 1e-18:
        return []
    # Check perpendicular distance from circle center to line for clean tangency handling
    L = math.sqrt(a)
    t_foot = -(x1 * dx + y1 * dy) / a
    fx, fy = x1 + t_foot * dx, y1 + t_foot * dy
    d_perp = math.hypot(fx, fy)
    if d_perp > rad + 1e-7:
        return []
    if abs(d_perp - rad) <= 1e-7:
        # Exact tangency
        if -1e-7 <= t_foot <= 1.0 + 1e-7:
            tc = max(0.0, min(1.0, t_foot))
            ang = norm_angle(math.atan2(fy, fx))
            return [(tc, ang)]
        return []
    half_chord = math.sqrt(max(0.0, rad * rad - d_perp * d_perp))
    dt = half_chord / L
    res = []
    for t in (t_foot - dt, t_foot + dt):
        if -1e-7 <= t <= 1.0 + 1e-7:
            tc = max(0.0, min(1.0, t))
            ix = x1 + tc * dx
            iy = y1 + tc * dy
            ang = norm_angle(math.atan2(iy, ix))
            res.append((tc, ang))
    return res


def intersect_circle_circle(c1, c2, rad):
    dx = c2[0] - c1[0]
    dy = c2[1] - c1[1]
    d = math.hypot(dx, dy)
    if d < 1e-9 or d > 2.0 * rad + 1e-7:
        return []
    if d >= 2.0 * rad - 1e-9:
        ang1 = norm_angle(math.atan2(dy, dx))
        ang2 = norm_angle(ang1 + math.pi)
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
        a1 = norm_angle(math.atan2(py - c1[1], px - c1[0]))
        a2 = norm_angle(math.atan2(py - c2[1], px - c2[0]))
        res.append((a1, a2))
    return res


def compute_capsule_union(segs, rad):
    """
    Computes the exact analytical 2D boundary of the union of rounded strokes
    (capsules of radius `rad` around each segment in `segs`).

    Returns a list of closed loops; each loop is a list of oriented edges
    keeping the solid emblem interior strictly to the LEFT:
      - {'type': 'line', 'p0': (x,y), 'p1': (x,y)}
      - {'type': 'arc',  'c': (cx,cy), 'r': rad, 'a0': a0, 'da': da, 'p0': (x,y), 'p1': (x,y)}
    Outer boundaries have positive signed area (CCW); inner holes have negative area (CW).
    """
    lines = []
    for (ax, ay), (bx, by) in segs:
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        # Right offset (A -> B): solid interior is +n (LEFT)
        lines.append(((ax - rad * nx, ay - rad * ny), (bx - rad * nx, by - rad * ny)))
        # Left offset (B -> A): solid interior is -n (LEFT)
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
            hit = intersect_seg_seg(lines[i][0], lines[i][1], lines[j][0], lines[j][1])
            if hit is not None:
                t, u = hit
                line_splits[i].append(t)
                line_splits[j].append(u)

    for i in range(len(lines)):
        for m in range(len(centers)):
            for t, ang in intersect_seg_circle(lines[i][0], lines[i][1], centers[m], rad):
                line_splits[i].append(t)
                circle_splits[m].append(ang)

    for m in range(len(centers)):
        for n in range(m + 1, len(centers)):
            for a1, a2 in intersect_circle_circle(centers[m], centers[n], rad):
                circle_splits[m].append(a1)
                circle_splits[n].append(a2)

    def min_dist_all(px, py):
        return min(point_seg_dist(px, py, a[0], a[1], b[0], b[1]) for a, b in segs)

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
        angs = sorted(norm_angle(a) for a in circle_splits[m])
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

    # Chain into closed loops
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
                raise RuntimeError(f"Unclosed edge chain at {cur_end}")
            used[best_j] = True
            loop.append(edges[best_j])
        raw_loops.append(loop)

    # Merge consecutive collinear lines and adjacent arcs on the same circle
    merged_loops = []
    for loop in raw_loops:
        ml = []
        for e in loop:
            if not ml:
                ml.append(dict(e))
                continue
            prev = ml[-1]
            if prev['type'] == 'arc' and e['type'] == 'arc' and math.hypot(prev['c'][0] - e['c'][0], prev['c'][1] - e['c'][1]) < 1e-6:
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
            if prev['type'] == 'arc' and e['type'] == 'arc' and math.hypot(prev['c'][0] - e['c'][0], prev['c'][1] - e['c'][1]) < 1e-6:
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

        # Snap shared corner vertices so every vertex lies on incident circle(s) to machine precision
        n = len(ml)
        for i in range(n):
            e_prev = ml[i]
            e_next = ml[(i + 1) % n]
            if e_prev['type'] == 'arc' and e_next['type'] == 'line':
                v = e_prev['p1']
                e_next['p0'] = v
            elif e_prev['type'] == 'line' and e_next['type'] == 'arc':
                v = e_next['p0']
                e_prev['p1'] = v
            elif e_prev['type'] == 'line' and e_next['type'] == 'line':
                v = (0.5 * (e_prev['p1'][0] + e_next['p0'][0]), 0.5 * (e_prev['p1'][1] + e_next['p0'][1]))
                e_prev['p1'] = v
                e_next['p0'] = v
            else:
                # arc-arc: already exact circle-circle intersection; unify tuple
                v = (0.5 * (e_prev['p1'][0] + e_next['p0'][0]), 0.5 * (e_prev['p1'][1] + e_next['p0'][1]))
                e_prev['p1'] = v
                e_next['p0'] = v
        merged_loops.append(ml)

    return merged_loops


def discretize_loop(loop, max_arc_deg=MAX_ARC_STEP_DEG):
    """Converts an analytical loop (lines + arcs) into an ordered list of 2D points."""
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


def poly_signed_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def point_in_poly(px, py, poly):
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


def classify_loop_hierarchy(loops):
    """
    Determines exact nesting hierarchy of analytical loops:
      - Returns:
          emblem_regions: list of (outer_loop_idx, [hole_loop_indices])
          base_top_islands: list of (outer_loop_idx_in_base_sense, [hole_loop_indices_in_base_sense])
            where loop indices refer to `loops` (remembering that for base top faces,
            the loop orientation is REVERSED relative to emblem orientation!).
    """
    polys = [discretize_loop(lp, 10.0) for lp in loops]
    areas = [poly_signed_area(p) for p in polys]

    # For each loop, find its immediate enclosing parent loop (smallest |area| containing it)
    parents = [None] * len(loops)
    for i in range(len(loops)):
        pt = polys[i][0]
        best_p = None
        best_area = float("inf")
        for j in range(len(loops)):
            if i == j:
                continue
            if abs(areas[j]) > abs(areas[i]) and point_in_poly(pt[0], pt[1], polys[j]):
                if abs(areas[j]) < best_area:
                    best_area = abs(areas[j])
                    best_p = j
        parents[i] = best_p

    children = defaultdict(list)
    for i, p in enumerate(parents):
        children[p].append(i)

    # Outer loops (area > 0) are emblem solid boundaries; their direct children (area < 0) are holes.
    emblem_regions = []
    for i in range(len(loops)):
        if areas[i] > 0:
            emblem_regions.append((i, list(children[i])))

    # For Base Top (Z = COASTER_THICKNESS):
    #   - Outer ring: Coaster top circle minus all top-level emblem outer loops (parents[i] is None)
    #   - Interior blue islands: every hole loop (area < 0) becomes an island outer boundary (when reversed!),
    #     with its direct children (nested emblem outer loops, like Thurisaz!) as holes in that island.
    top_level_emblems = [i for i in range(len(loops)) if parents[i] is None]
    blue_islands = []
    for i in range(len(loops)):
        if areas[i] < 0:
            blue_islands.append((i, list(children[i])))

    return areas, emblem_regions, top_level_emblems, blue_islands


# ==============================================================================
# 2. ANALYTICAL B-REP STEP AP214 WRITER (FUSION 360 NATIVE SOLID QUALITY)
# ==============================================================================

class StepBRepBuilder:
    def __init__(self):
        self.entities = []
        self.eid = 1

    def add(self, text):
        cid = self.eid
        self.entities.append(f"#{cid} = {text};")
        self.eid += 1
        return cid

    def pt(self, x, y, z):
        return self.add(f"CARTESIAN_POINT('',({x:.10f},{y:.10f},{z:.10f}))")

    def direction(self, dx, dy, dz):
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        return self.add(f"DIRECTION('',({dx / L:.12f},{dy / L:.12f},{dz / L:.12f}))")

    def ax2(self, origin, z_dir, x_dir):
        p = self.pt(*origin)
        zd = self.direction(*z_dir)
        xd = self.direction(*x_dir)
        return self.add(f"AXIS2_PLACEMENT_3D('',#{p},#{zd},#{xd})")

    def vertex(self, x, y, z):
        return self.add(f"VERTEX_POINT('',#{self.pt(x, y, z)})")

    def line_edge(self, v0_id, v1_id, p0, p1):
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        d_id = self.direction(dx, dy, dz)
        vec_id = self.add(f"VECTOR('',#{d_id},1.0)")
        ln_id = self.add(f"LINE('',#{self.pt(*p0)},#{vec_id})")
        return self.add(f"EDGE_CURVE('',#{v0_id},#{v1_id},#{ln_id},.T.)")

    def circle_edge(self, v0_id, v1_id, center_xy, z, rad):
        # Circle always oriented CCW around +Z (same_sense = .T. for CCW edges)
        ax = self.ax2((center_xy[0], center_xy[1], z), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
        circ = self.add(f"CIRCLE('',#{ax},{rad:.10f})")
        return self.add(f"EDGE_CURVE('',#{v0_id},#{v1_id},#{circ},.T.)")

    def face_from_loops(self, surf_id, outer_oriented_edges, inner_oriented_edges_list, same_sense=True):
        bounds = []
        o_str = ",".join(f"#{self.add(f'ORIENTED_EDGE(\'\',*,*,#{eid},.{flag}.)')}" for eid, flag in outer_oriented_edges)
        eloop = self.add(f"EDGE_LOOP('',({o_str}))")
        bounds.append(self.add(f"FACE_OUTER_BOUND('',#{eloop},.T.)"))
        for inner_edges in inner_oriented_edges_list:
            i_str = ",".join(f"#{self.add(f'ORIENTED_EDGE(\'\',*,*,#{eid},.{flag}.)')}" for eid, flag in inner_edges)
            iloop = self.add(f"EDGE_LOOP('',({i_str}))")
            bounds.append(self.add(f"FACE_BOUND('',#{iloop},.T.)"))
        b_str = ",".join(f"#{b}" for b in bounds)
        ss = "T" if same_sense else "F"
        return self.add(f"ADVANCED_FACE('',({b_str}),#{surf_id},.{ss}.)")


def build_loop_prism_topology(sb, loop, z_bot, z_top):
    """
    Creates shared vertices and horizontal/vertical EDGE_CURVEs for one analytical 2D loop
    between z_bot and z_top.

    Returns dict with:
      - bot_edges: list of (edge_id, edge_dict) oriented along the loop (emblem-interior-LEFT)
      - top_edges: list of (edge_id, edge_dict) oriented along the loop
      - vert_edges: list of edge_id going UP (bot -> top) at vertex i
      - coords_2d: list of (x, y) at vertex i
    """
    n = len(loop)
    coords_2d = [e['p0'] for e in loop]
    v_bot = [sb.vertex(x, y, z_bot) for (x, y) in coords_2d]
    v_top = [sb.vertex(x, y, z_top) for (x, y) in coords_2d]

    bot_edges = []
    top_edges = []
    vert_edges = []

    for i in range(n):
        ni = (i + 1) % n
        e = loop[i]
        p0 = coords_2d[i]
        p1 = coords_2d[ni]
        if e['type'] == 'line':
            eb = sb.line_edge(v_bot[i], v_bot[ni], (p0[0], p0[1], z_bot), (p1[0], p1[1], z_bot))
            et = sb.line_edge(v_top[i], v_top[ni], (p0[0], p0[1], z_top), (p1[0], p1[1], z_top))
        else:
            # All arcs in compute_capsule_union are strictly CCW!
            eb = sb.circle_edge(v_bot[i], v_bot[ni], e['c'], z_bot, e['r'])
            et = sb.circle_edge(v_top[i], v_top[ni], e['c'], z_top, e['r'])
        ev = sb.line_edge(v_bot[i], v_top[i], (p0[0], p0[1], z_bot), (p0[0], p0[1], z_top))
        bot_edges.append((eb, e))
        top_edges.append((et, e))
        vert_edges.append(ev)

    return {
        'bot_edges': bot_edges,
        'top_edges': top_edges,
        'vert_edges': vert_edges,
        'coords_2d': coords_2d,
    }


def add_loop_side_walls(sb, topo, z_bot, z_top, outward_from_emblem, edge_usage):
    """
    Adds all vertical side ADVANCED_FACEs for a loop between z_bot and z_top.
    - outward_from_emblem = True: solid is to the LEFT of the loop (for Coaster_Emblem).
      Outward wall normal points to the RIGHT of edge direction (dx, dy) -> (dy, -dx, 0).
      For circular arcs (convex), outward normal is +r -> same_sense = True.
    - outward_from_emblem = False: solid is to the RIGHT of the loop (for Coaster_Base pocket walls).
      Outward wall normal points to the LEFT of edge direction (dx, dy) -> (-dy, dx, 0).
      For circular arcs (concave cavity), outward normal is -r -> same_sense = False.
    """
    faces = []
    n = len(topo['bot_edges'])
    for i in range(n):
        ni = (i + 1) % n
        eb, e = topo['bot_edges'][i]
        et, _ = topo['top_edges'][i]
        ev0 = topo['vert_edges'][i]
        ev1 = topo['vert_edges'][ni]
        p0 = topo['coords_2d'][i]
        p1 = topo['coords_2d'][ni]

        if e['type'] == 'line':
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            if outward_from_emblem:
                # Outward normal = (dy, -dx, 0), X-axis along (dx, dy, 0)
                ax = sb.ax2((p0[0], p0[1], z_bot), (dy, -dx, 0.0), (dx, dy, 0.0))
                surf = sb.add(f"PLANE('',#{ax})")
                oe = [(eb, 'T'), (ev1, 'T'), (et, 'F'), (ev0, 'F')]
            else:
                # Outward normal = (-dy, dx, 0), X-axis along (-dx, -dy, 0)
                ax = sb.ax2((p1[0], p1[1], z_bot), (-dy, dx, 0.0), (-dx, -dy, 0.0))
                surf = sb.add(f"PLANE('',#{ax})")
                oe = [(eb, 'F'), (ev0, 'T'), (et, 'T'), (ev1, 'F')]
            f = sb.face_from_loops(surf, oe, [], same_sense=True)
        else:
            cx, cy = e['c']
            ax = sb.ax2((cx, cy, z_bot), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
            surf = sb.add(f"CYLINDRICAL_SURFACE('',#{ax},{e['r']:.10f})")
            if outward_from_emblem:
                # Convex cylinder: outward normal = +r -> same_sense = True
                oe = [(eb, 'T'), (ev1, 'T'), (et, 'F'), (ev0, 'F')]
                f = sb.face_from_loops(surf, oe, [], same_sense=True)
            else:
                # Concave cylinder: outward normal = -r -> same_sense = False
                oe = [(eb, 'F'), (ev0, 'T'), (et, 'T'), (ev1, 'F')]
                f = sb.face_from_loops(surf, oe, [], same_sense=False)

        for eid, flag in oe:
            edge_usage[eid].append(flag)
        faces.append(f)
    return faces


def orient_loop_edges(edges_list, forward=True):
    if forward:
        return [(eid, 'T') for eid, _ in edges_list]
    else:
        return [(eid, 'F') for eid, _ in reversed(edges_list)]


def write_step_ap214(filename, loops, emblem_regions, top_level_emblems, blue_islands):
    """
    Writes a 100% analytical ISO-10303-21 STEP AP214 file containing:
      - Coaster_Base (chamfered disk with exact recessed flush-inlay pocket, #0A1F8F)
      - Emblem_Main  (diamond + crossbars + merged runes, #FFFFFF)
      - Emblem_Thurisaz (bottom-right rune with interior hole, #FFFFFF)
    Also verifies manifold edge-pairing (every edge used exactly once .T. and once .F.).
    """
    sb = StepBRepBuilder()

    # Standard AP214 Product & Geometric Context
    app_ctx = sb.add("APPLICATION_CONTEXT('automotive_design')")
    sb.add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app_ctx})")
    prod_ctx = sb.add(f"PRODUCT_CONTEXT('',#{app_ctx},'mechanical')")
    prod = sb.add(f"PRODUCT('Einherjar_Coaster','Einherjar_Coaster','Einherjar Amtgard Multi-Color Coaster',(#{prod_ctx}))")
    pdf = sb.add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdc = sb.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app_ctx},'design')")
    pd = sb.add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
    pds = sb.add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")

    u_len = sb.add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    u_ang = sb.add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    u_sol = sb.add("( NAMED_UNIT(*) SOLID_ANGLE_UNIT() SI_UNIT($,.STERADIAN.) )")
    unc = sb.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-06),#{u_len},'distance_accuracy_value','confusion accuracy')")
    geom_ctx = sb.add(
        f"( GEOMETRIC_REPRESENTATION_CONTEXT(3) "
        f"GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc})) "
        f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{u_len},#{u_ang},#{u_sol})) "
        f"REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY') )"
    )
    origin_ax = sb.ax2((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))

    z_p = COASTER_THICKNESS - EMBLEM_DEPTH if FLUSH_INLAY else COASTER_THICKNESS
    z_t = COASTER_THICKNESS if FLUSH_INLAY else COASTER_THICKNESS + EMBLEM_DEPTH

    # Reusable horizontal planes (normal +Z and -Z)
    pl_z0_down = sb.add(f"PLANE('',#{sb.ax2((0.0, 0.0, 0.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))})")
    pl_zp_up = sb.add(f"PLANE('',#{sb.ax2((0.0, 0.0, z_p), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))})")
    pl_zp_down = sb.add(f"PLANE('',#{sb.ax2((0.0, 0.0, z_p), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))})")
    pl_zt_up = sb.add(f"PLANE('',#{sb.ax2((0.0, 0.0, z_t), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))})")

    solids_with_color = []

    def verify_manifold(name, usage):
        bad = {eid: flags for eid, flags in usage.items() if sorted(flags) != ['F', 'T']}
        if bad:
            raise RuntimeError(f"STEP manifold violation in {name}: {len(bad)} bad edges! Sample: {list(bad.items())[:5]}")
        print(f"  [STEP Verified] {name}: {len(usage)} edges, 100% manifold (every edge shared exactly 1x .T. & 1x .F.)")

    # ------------------------------------------------------------------
    # PART A: Coaster_Base (Z = 0.0 .. 4.0 with recessed pocket at Z = 3.2 .. 4.0)
    # ------------------------------------------------------------------
    base_usage = defaultdict(list)
    base_faces = []

    r_out = COASTER_RADIUS
    c = EDGE_CHAMFER
    h = COASTER_THICKNESS
    r_cham = r_out - c

    # 4 horizontal levels of the chamfered cylinder, each split into 2 semicircles (0..pi, pi..2pi)
    levels = [
        (0.0, r_cham),
        (c, r_out),
        (h - c, r_out),
        (h, r_cham),
    ]
    lvl_v = []     # [(v_pos_x, v_neg_x), ...]
    lvl_arcs = []  # [(arc_upper_0_pi, arc_lower_pi_2pi), ...]
    for z_val, r_val in levels:
        vp = sb.vertex(r_val, 0.0, z_val)
        vn = sb.vertex(-r_val, 0.0, z_val)
        a_up = sb.circle_edge(vp, vn, (0.0, 0.0), z_val, r_val)
        a_lo = sb.circle_edge(vn, vp, (0.0, 0.0), z_val, r_val)
        lvl_v.append((vp, vn))
        lvl_arcs.append((a_up, a_lo))

    # Meridional edges between consecutive levels
    meridians = []  # [(m_pos_x, m_neg_x), ...]
    for k in range(3):
        z0, r0 = levels[k]
        z1, r1 = levels[k + 1]
        mp = sb.line_edge(lvl_v[k][0], lvl_v[k + 1][0], (r0, 0.0, z0), (r1, 0.0, z1))
        mn = sb.line_edge(lvl_v[k][1], lvl_v[k + 1][1], (-r0, 0.0, z0), (-r1, 0.0, z1))
        meridians.append((mp, mn))

    # Bottom planar face (Z = 0.0, normal -Z -> outer bound CW viewed from +Z = reverse of CCW arcs)
    oe_bot = [(lvl_arcs[0][1], 'F'), (lvl_arcs[0][0], 'F')]
    for eid, fl in oe_bot:
        base_usage[eid].append(fl)
    base_faces.append(sb.face_from_loops(pl_z0_down, oe_bot, [], same_sense=True))

    # Bottom chamfer: CONICAL_SURFACE (origin (0,0,0), axis +Z, R=r_cham, semi_angle=pi/4, same_sense=T)
    ax_bc = sb.ax2((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
    surf_bc = sb.add(f"CONICAL_SURFACE('',#{ax_bc},{r_cham:.10f},{math.pi / 4.0:.12f})")
    for oe in (
        [(lvl_arcs[0][0], 'T'), (meridians[0][1], 'T'), (lvl_arcs[1][0], 'F'), (meridians[0][0], 'F')],
        [(lvl_arcs[0][1], 'T'), (meridians[0][0], 'T'), (lvl_arcs[1][1], 'F'), (meridians[0][1], 'F')],
    ):
        for eid, fl in oe:
            base_usage[eid].append(fl)
        base_faces.append(sb.face_from_loops(surf_bc, oe, [], same_sense=True))

    # Outer cylindrical wall: CYLINDRICAL_SURFACE (origin (0,0,c), axis +Z, R=r_out, same_sense=T)
    ax_cyl = sb.ax2((0.0, 0.0, c), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
    surf_cyl = sb.add(f"CYLINDRICAL_SURFACE('',#{ax_cyl},{r_out:.10f})")
    for oe in (
        [(lvl_arcs[1][0], 'T'), (meridians[1][1], 'T'), (lvl_arcs[2][0], 'F'), (meridians[1][0], 'F')],
        [(lvl_arcs[1][1], 'T'), (meridians[1][0], 'T'), (lvl_arcs[2][1], 'F'), (meridians[1][1], 'F')],
    ):
        for eid, fl in oe:
            base_usage[eid].append(fl)
        base_faces.append(sb.face_from_loops(surf_cyl, oe, [], same_sense=True))

    # Top chamfer: CONICAL_SURFACE (origin (0,0,h), axis -Z, R=r_cham, semi_angle=pi/4, same_sense=T)
    ax_tc = sb.ax2((0.0, 0.0, h), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))
    surf_tc = sb.add(f"CONICAL_SURFACE('',#{ax_tc},{r_cham:.10f},{math.pi / 4.0:.12f})")
    for oe in (
        [(lvl_arcs[2][0], 'T'), (meridians[2][1], 'T'), (lvl_arcs[3][0], 'F'), (meridians[2][0], 'F')],
        [(lvl_arcs[2][1], 'T'), (meridians[2][0], 'T'), (lvl_arcs[3][1], 'F'), (meridians[2][1], 'F')],
    ):
        for eid, fl in oe:
            base_usage[eid].append(fl)
        base_faces.append(sb.face_from_loops(surf_tc, oe, [], same_sense=True))

    # Pocket topology for Coaster_Base (independent vertices/edges so Base and Emblem are cleanly separate solids)
    base_loop_topos = [build_loop_prism_topology(sb, lp, z_p, z_t) for lp in loops]

    # Top outer ring face (Z = h, normal +Z): outer circle CCW, inner holes = reversed top-level emblem loops (CW)
    oe_top_ring_outer = [(lvl_arcs[3][0], 'T'), (lvl_arcs[3][1], 'T')]
    oe_top_ring_holes = [orient_loop_edges(base_loop_topos[idx]['top_edges'], forward=False) for idx in top_level_emblems]
    for eid, fl in oe_top_ring_outer:
        base_usage[eid].append(fl)
    for h_oe in oe_top_ring_holes:
        for eid, fl in h_oe:
            base_usage[eid].append(fl)
    base_faces.append(sb.face_from_loops(pl_zt_up, oe_top_ring_outer, oe_top_ring_holes, same_sense=True))

    # Blue quadrant islands at Z = h (normal +Z): outer = reversed CW hole loop (now CCW), inner = reversed nested emblem loops (CW)
    for isl_outer_idx, isl_hole_indices in blue_islands:
        oe_out = orient_loop_edges(base_loop_topos[isl_outer_idx]['top_edges'], forward=False)
        oe_in_list = [orient_loop_edges(base_loop_topos[h_idx]['top_edges'], forward=False) for h_idx in isl_hole_indices]
        for eid, fl in oe_out:
            base_usage[eid].append(fl)
        for h_oe in oe_in_list:
            for eid, fl in h_oe:
                base_usage[eid].append(fl)
        base_faces.append(sb.face_from_loops(pl_zt_up, oe_out, oe_in_list, same_sense=True))

    # Recessed pocket floor faces at Z = z_p (normal +Z): exact emblem regions!
    for reg_outer_idx, reg_hole_indices in emblem_regions:
        oe_out = orient_loop_edges(base_loop_topos[reg_outer_idx]['bot_edges'], forward=True)
        oe_in_list = [orient_loop_edges(base_loop_topos[h_idx]['bot_edges'], forward=True) for h_idx in reg_hole_indices]
        for eid, fl in oe_out:
            base_usage[eid].append(fl)
        for h_oe in oe_in_list:
            for eid, fl in h_oe:
                base_usage[eid].append(fl)
        base_faces.append(sb.face_from_loops(pl_zp_up, oe_out, oe_in_list, same_sense=True))

    # Vertical pocket walls for all 7 loops (solid is OUTSIDE emblem -> outward_from_emblem = False)
    for topo in base_loop_topos:
        base_faces.extend(add_loop_side_walls(sb, topo, z_p, z_t, outward_from_emblem=False, edge_usage=base_usage))

    verify_manifold("Coaster_Base", base_usage)
    base_shell = sb.add(f"CLOSED_SHELL('',({','.join(f'#{f}' for f in base_faces)}))")
    base_solid = sb.add(f"MANIFOLD_SOLID_BREP('Coaster_Base',#{base_shell})")
    solids_with_color.append((base_solid, "Coaster_Base", COLOR_BASE_RGB))

    # ------------------------------------------------------------------
    # PART B: Coaster_Emblem (Z = 3.2 .. 4.0) - 2 solid bodies (Emblem_Main, Emblem_Thurisaz)
    # ------------------------------------------------------------------
    emblem_loop_topos = [build_loop_prism_topology(sb, lp, z_p, z_t) for lp in loops]
    # Sort regions largest-first so Main is body 1 and Thurisaz is body 2
    sorted_regions = sorted(
        emblem_regions,
        key=lambda reg: abs(poly_signed_area(discretize_loop(loops[reg[0]], 10.0))),
        reverse=True,
    )
    region_names = ["Emblem_Main", "Emblem_Thurisaz"]
    for r_idx, (reg_outer_idx, reg_hole_indices) in enumerate(sorted_regions):
        r_name = region_names[r_idx] if r_idx < len(region_names) else f"Emblem_Part_{r_idx + 1}"
        e_usage = defaultdict(list)
        e_faces = []

        # Top face at Z = z_t (normal +Z): outer CCW (forward), holes CW (forward)
        oe_top_out = orient_loop_edges(emblem_loop_topos[reg_outer_idx]['top_edges'], forward=True)
        oe_top_holes = [orient_loop_edges(emblem_loop_topos[h_idx]['top_edges'], forward=True) for h_idx in reg_hole_indices]
        for eid, fl in oe_top_out:
            e_usage[eid].append(fl)
        for h_oe in oe_top_holes:
            for eid, fl in h_oe:
                e_usage[eid].append(fl)
        e_faces.append(sb.face_from_loops(pl_zt_up, oe_top_out, oe_top_holes, same_sense=True))

        # Bottom face at Z = z_p (normal -Z): reverse all loops!
        oe_bot_out = orient_loop_edges(emblem_loop_topos[reg_outer_idx]['bot_edges'], forward=False)
        oe_bot_holes = [orient_loop_edges(emblem_loop_topos[h_idx]['bot_edges'], forward=False) for h_idx in reg_hole_indices]
        for eid, fl in oe_bot_out:
            e_usage[eid].append(fl)
        for h_oe in oe_bot_holes:
            for eid, fl in h_oe:
                e_usage[eid].append(fl)
        e_faces.append(sb.face_from_loops(pl_zp_down, oe_bot_out, oe_bot_holes, same_sense=True))

        # Side walls for outer loop + hole loops (solid is INSIDE emblem -> outward_from_emblem = True)
        for l_idx in [reg_outer_idx] + reg_hole_indices:
            e_faces.extend(add_loop_side_walls(sb, emblem_loop_topos[l_idx], z_p, z_t, outward_from_emblem=True, edge_usage=e_usage))

        verify_manifold(r_name, e_usage)
        sh = sb.add(f"CLOSED_SHELL('',({','.join(f'#{f}' for f in e_faces)}))")
        sol = sb.add(f"MANIFOLD_SOLID_BREP('{r_name}',#{sh})")
        solids_with_color.append((sol, r_name, COLOR_EMBLEM_RGB))

    # Shape representation
    items_str = ",".join(f"#{s}" for s, _, _ in solids_with_color) + f",#{origin_ax}"
    shape_rep = sb.add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('Einherjar_Coaster',({items_str}),#{geom_ctx})")
    sb.add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{shape_rep})")

    # AP214 Visual Presentation Colors (Royal Blue Base + White Emblem in Fusion 360)
    styled_items = []
    color_style_cache = {}
    for sol_id, name, rgb in solids_with_color:
        if rgb not in color_style_cache:
            cr = sb.add(f"COLOUR_RGB('',{rgb[0]:.5f},{rgb[1]:.5f},{rgb[2]:.5f})")
            fas = sb.add(f"FILL_AREA_STYLE_COLOUR('',#{cr})")
            fa = sb.add(f"FILL_AREA_STYLE('',(#{fas}))")
            sfa = sb.add(f"SURFACE_STYLE_FILL_AREA(#{fa})")
            ss = sb.add(f"SURFACE_SIDE_STYLE('',(#{sfa}))")
            su = sb.add(f"SURFACE_STYLE_USAGE(.BOTH.,#{ss})")
            psa = sb.add(f"PRESENTATION_STYLE_ASSIGNMENT((#{su}))")
            color_style_cache[rgb] = psa
        psa = color_style_cache[rgb]
        styled_items.append(sb.add(f"STYLED_ITEM('',(#{psa}),#{sol_id})"))

    sb.add(
        f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',"
        f"({','.join(f'#{si}' for si in styled_items)}),#{geom_ctx})"
    )

    header = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('Einherjar Amtgard Multi-Color Coaster - Analytical B-Rep for Fusion 360'),'2;1');
FILE_NAME('einherjar_coaster.step','2026-11-26T06:25:00',('Antigravity'),(''),
  'Antigravity Analytical B-Rep CAD Generator','Antigravity','');
FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));
ENDSEC;
DATA;
"""
    footer = "\nENDSEC;\nEND-ISO-10303-21;\n"
    with open(filename, "w", encoding="ascii") as f:
        f.write(header)
        f.write("\n".join(sb.entities))
        f.write(footer)
    print(f"Saved analytical B-Rep STEP: {filename} ({os.path.getsize(filename) / 1024:.1f} KB, {len(sb.entities)} entities)")


# ==============================================================================
# 3. 2D TRIANGULATION WITH HOLES + WATERTIGHT STL & 3MF EXPORTERS
# ==============================================================================

def cross2d(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def point_in_tri(p, a, b, c):
    c1 = cross2d(a, b, p)
    c2 = cross2d(b, c, p)
    c3 = cross2d(c, a, p)
    return c1 >= -1e-10 and c2 >= -1e-10 and c3 >= -1e-10


def bridge_holes_into_outer(outer_ccw, holes_cw):
    """
    Merges CW holes into a CCW outer polygon using Eberly's mutually-visible vertex bridging.
    Returns a single simple CCW polygon (using exact original vertices, preserving shared vertices!).
    """
    poly = list(outer_ccw)
    if not holes_cw:
        return poly

    # Sort holes by rightmost vertex X descending
    hole_items = []
    for h in holes_cw:
        rm_idx = max(range(len(h)), key=lambda i: (h[i][0], h[i][1]))
        hole_items.append((h[rm_idx][0], rm_idx, list(h)))
    hole_items.sort(key=lambda item: item[0], reverse=True)

    for _, rm_idx, hole in hole_items:
        M = hole[rm_idx]
        mx, my = M

        # Cast ray +X from M to find closest intersection with edges of `poly`
        best_x = float("inf")
        best_edge_i = -1
        n = len(poly)
        for i in range(n):
            a = poly[i]
            b = poly[(i + 1) % n]
            # Edge must straddle y = my with solid interior to the left (edge going UP or crossing)
            if (a[1] <= my < b[1]) or (b[1] <= my < a[1]):
                t = (my - a[1]) / (b[1] - a[1])
                ix = a[0] + t * (b[0] - a[0])
                if ix >= mx - 1e-9 and ix < best_x:
                    best_x = ix
                    best_edge_i = i

        if best_edge_i == -1:
            # Fallback: nearest visible vertex to the right
            best_v = min(range(n), key=lambda i: math.hypot(poly[i][0] - mx, poly[i][1] - my))
        else:
            a = poly[best_edge_i]
            b = poly[(best_edge_i + 1) % n]
            I = (best_x, my)
            # Pick endpoint of intersected edge with larger X
            P_idx = best_edge_i if a[0] >= b[0] else (best_edge_i + 1) % n
            P = poly[P_idx]

            # Check if any reflex vertex of `poly` lies strictly inside triangle (M, I, P)
            # Ensure triangle orientation for point_in_tri
            t_area = cross2d(M, I, P)
            best_v = P_idx
            best_ang = float("inf")
            best_dist = float("inf")
            if abs(t_area) > 1e-11:
                tri = (M, I, P) if t_area > 0 else (M, P, I)
                for i in range(n):
                    if i == P_idx:
                        continue
                    v = poly[i]
                    if math.hypot(v[0] - M[0], v[1] - M[1]) < 1e-9:
                        continue
                    if point_in_tri(v, tri[0], tri[1], tri[2]):
                        # Check reflex
                        vp = poly[(i - 1) % n]
                        vn = poly[(i + 1) % n]
                        if cross2d(vp, v, vn) <= 1e-10:
                            ang = abs(math.atan2(v[1] - my, v[0] - mx))
                            dist = math.hypot(v[0] - mx, v[1] - my)
                            if ang < best_ang - 1e-9 or (abs(ang - best_ang) <= 1e-9 and dist < best_dist):
                                best_ang = ang
                                best_dist = dist
                                best_v = i

        # Splice hole into poly at best_v <-> rm_idx
        rotated_hole = hole[rm_idx:] + hole[:rm_idx]
        poly = poly[:best_v + 1] + rotated_hole + [rotated_hole[0], poly[best_v]] + poly[best_v + 1:]

    return poly


def ear_clip_ccw(poly):
    """Triangulates a simple (possibly bridge-slit) CCW polygon via ear clipping."""
    n = len(poly)
    if n < 3:
        return []
    idxs = list(range(n))
    tris = []
    guard = n * n + 100
    step = 0
    while len(idxs) > 3 and step < guard:
        step += 1
        m = len(idxs)
        clipped = False
        for k in range(m):
            ip = idxs[(k - 1) % m]
            ic = idxs[k]
            inext = idxs[(k + 1) % m]
            a, b, c = poly[ip], poly[ic], poly[inext]
            cr = cross2d(a, b, c)
            if cr <= 1e-12:
                continue
            # Check no other vertex lies inside (a, b, c)
            ok = True
            for j in range(m):
                ij = idxs[j]
                if ij == ip or ij == ic or ij == inext:
                    continue
                p = poly[ij]
                # Skip duplicate bridge vertices coinciding with triangle corners
                if (p[0] == a[0] and p[1] == a[1]) or (p[0] == b[0] and p[1] == b[1]) or (p[0] == c[0] and p[1] == c[1]):
                    continue
                if point_in_tri(p, a, b, c):
                    ok = False
                    break
            if ok:
                tris.append((a, b, c))
                idxs.pop(k)
                clipped = True
                break
        if not clipped:
            # Remove collinear / zero-area spike
            removed = False
            for k in range(m):
                ip = idxs[(k - 1) % m]
                ic = idxs[k]
                inext = idxs[(k + 1) % m]
                if abs(cross2d(poly[ip], poly[ic], poly[inext])) <= 1e-10:
                    idxs.pop(k)
                    removed = True
                    break
            if not removed:
                # Fallback: pick largest positive ear
                best_k = max(range(m), key=lambda k: cross2d(poly[idxs[(k - 1) % m]], poly[idxs[k]], poly[idxs[(k + 1) % m]]))
                ip = idxs[(best_k - 1) % m]
                ic = idxs[best_k]
                inext = idxs[(best_k + 1) % m]
                if abs(cross2d(poly[ip], poly[ic], poly[inext])) > 1e-12:
                    tris.append((poly[ip], poly[ic], poly[inext]))
                idxs.pop(best_k)
    if len(idxs) == 3:
        a, b, c = poly[idxs[0]], poly[idxs[1]], poly[idxs[2]]
        if abs(cross2d(a, b, c)) > 1e-12:
            tris.append((a, b, c))
    return tris


def triangulate_region(outer_ccw, holes_cw):
    merged = bridge_holes_into_outer(outer_ccw, holes_cw)
    return ear_clip_ccw(merged)


def circle_poly(rad, n=FN_CIRCLE):
    return [(rad * math.cos(2.0 * math.pi * i / n), rad * math.sin(2.0 * math.pi * i / n)) for i in range(n)]


def add_vertical_strip(tris, loop_pts, z_bot, z_top, reverse_winding=False):
    """
    Adds side quads for a closed 2D loop between z_bot and z_top.
    - reverse_winding=False: outward normal is to the RIGHT of loop direction (for CCW outer / CW hole of emblem).
    - reverse_winding=True: outward normal is to the LEFT of loop direction (for Base pocket walls).
    """
    n = len(loop_pts)
    for i in range(n):
        p0 = loop_pts[i]
        p1 = loop_pts[(i + 1) % n]
        b0 = (p0[0], p0[1], z_bot)
        b1 = (p1[0], p1[1], z_bot)
        t0 = (p0[0], p0[1], z_top)
        t1 = (p1[0], p1[1], z_top)
        if not reverse_winding:
            tris.append((b0, b1, t1))
            tris.append((b0, t1, t0))
        else:
            tris.append((b1, b0, t0))
            tris.append((b1, t0, t1))


def add_revolve_strip(tris, ring_bot, z_bot, ring_top, z_top):
    """Connects two concentric CCW rings (same N) with outward-facing triangles."""
    n = len(ring_bot)
    for i in range(n):
        ni = (i + 1) % n
        b0 = (ring_bot[i][0], ring_bot[i][1], z_bot)
        b1 = (ring_bot[ni][0], ring_bot[ni][1], z_bot)
        t0 = (ring_top[i][0], ring_top[i][1], z_top)
        t1 = (ring_top[ni][0], ring_top[ni][1], z_top)
        tris.append((b0, b1, t1))
        tris.append((b0, t1, t0))


def verify_watertight_mesh(name, tris):
    """Verifies 0 open edges, 0 non-manifold edges, and computes exact signed volume (mm^3)."""
    def qpt(p):
        return (round(p[0], 6), round(p[1], 6), round(p[2], 6))

    directed = defaultdict(int)
    vol6 = 0.0
    for a, b, c in tris:
        qa, qb, qc = qpt(a), qpt(b), qpt(c)
        directed[(qa, qb)] += 1
        directed[(qb, qc)] += 1
        directed[(qc, qa)] += 1
        vol6 += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        )
    open_edges = 0
    non_manifold = 0
    for (u, v), cnt in directed.items():
        if cnt != 1:
            non_manifold += 1
        if directed.get((v, u), 0) != cnt:
            open_edges += 1
    vol = vol6 / 6.0
    if open_edges != 0 or non_manifold != 0 or vol <= 0.0:
        raise RuntimeError(f"Mesh {name} failed watertight check: open={open_edges}, non_manifold={non_manifold}, vol={vol:.2f}")
    print(f"  [Mesh Verified] {name}: {len(tris)} tris, 0 open edges, 0 non-manifold edges, volume={vol:.2f} mm^3")
    return vol


def build_coaster_meshes(loops, emblem_regions, top_level_emblems, blue_islands):
    poly_loops = [discretize_loop(lp, MAX_ARC_STEP_DEG) for lp in loops]
    z_p = COASTER_THICKNESS - EMBLEM_DEPTH if FLUSH_INLAY else COASTER_THICKNESS
    z_t = COASTER_THICKNESS if FLUSH_INLAY else COASTER_THICKNESS + EMBLEM_DEPTH

    # --- EMBLEM MESH ---
    emblem_tris = []
    for reg_outer, reg_holes in emblem_regions:
        t2d = triangulate_region(poly_loops[reg_outer], [poly_loops[h] for h in reg_holes])
        for a, b, c in t2d:
            # Top cap (+Z)
            emblem_tris.append(((a[0], a[1], z_t), (b[0], b[1], z_t), (c[0], c[1], z_t)))
            # Bottom cap (-Z)
            emblem_tris.append(((a[0], a[1], z_p), (c[0], c[1], z_p), (b[0], b[1], z_p)))
        for idx in [reg_outer] + reg_holes:
            add_vertical_strip(emblem_tris, poly_loops[idx], z_p, z_t, reverse_winding=False)

    # --- BASE MESH ---
    base_tris = []
    r_out = COASTER_RADIUS
    c = EDGE_CHAMFER
    h = COASTER_THICKNESS
    r_cham = r_out - c

    ring_cham = circle_poly(r_cham, FN_CIRCLE)
    ring_out = circle_poly(r_out, FN_CIRCLE)

    # Bottom flat disk (Z = 0, normal -Z) using fan from center (0,0,0)
    for i in range(FN_CIRCLE):
        ni = (i + 1) % FN_CIRCLE
        p0 = ring_cham[i]
        p1 = ring_cham[ni]
        base_tris.append(((0.0, 0.0, 0.0), (p1[0], p1[1], 0.0), (p0[0], p0[1], 0.0)))

    # Bottom chamfer, outer cylinder, top chamfer
    add_revolve_strip(base_tris, ring_cham, 0.0, ring_out, c)
    add_revolve_strip(base_tris, ring_out, c, ring_out, h - c)
    add_revolve_strip(base_tris, ring_out, h - c, ring_cham, h)

    # Top outer ring (Z = h, normal +Z): ring_cham minus reversed top-level emblem loops
    ring_holes = [list(reversed(poly_loops[idx])) for idx in top_level_emblems]
    for a, b, c_pt in triangulate_region(ring_cham, ring_holes):
        base_tris.append(((a[0], a[1], h), (b[0], b[1], h), (c_pt[0], c_pt[1], h)))

    # Blue quadrant islands (Z = h, normal +Z)
    for isl_outer, isl_holes in blue_islands:
        o_ccw = list(reversed(poly_loops[isl_outer]))
        h_cw = [list(reversed(poly_loops[idx])) for idx in isl_holes]
        for a, b, c_pt in triangulate_region(o_ccw, h_cw):
            base_tris.append(((a[0], a[1], h), (b[0], b[1], h), (c_pt[0], c_pt[1], h)))

    # Pocket floor faces (Z = z_p, normal +Z)
    for reg_outer, reg_holes in emblem_regions:
        for a, b, c_pt in triangulate_region(poly_loops[reg_outer], [poly_loops[idx] for idx in reg_holes]):
            base_tris.append(((a[0], a[1], z_p), (b[0], b[1], z_p), (c_pt[0], c_pt[1], z_p)))

    # Pocket vertical walls (reversed winding relative to emblem)
    for lp in poly_loops:
        add_vertical_strip(base_tris, lp, z_p, z_t, reverse_winding=True)

    vol_base = verify_watertight_mesh("Coaster_Base", base_tris)
    vol_emblem = verify_watertight_mesh("Coaster_Emblem", emblem_tris)

    # Exact analytical volume of uncarved chamfered coaster (using 120-gon area)
    area_cham = 0.5 * FN_CIRCLE * r_cham * r_cham * math.sin(2.0 * math.pi / FN_CIRCLE)
    area_out = 0.5 * FN_CIRCLE * r_out * r_out * math.sin(2.0 * math.pi / FN_CIRCLE)
    vol_frustum = (c / 3.0) * (area_cham + area_out + math.sqrt(area_cham * area_out))
    vol_expected = area_out * (h - 2.0 * c) + 2.0 * vol_frustum
    diff = abs((vol_base + vol_emblem) - vol_expected)
    print(f"  [Volume Check] Base + Emblem = {vol_base + vol_emblem:.2f} mm^3 vs Solid Coaster = {vol_expected:.2f} mm^3 (delta={diff:.4f} mm^3)")
    assert diff < 0.05, f"Volume mismatch: {diff}"

    return base_tris, emblem_tris


def write_binary_stl(filename, tris, header_label):
    with open(filename, "wb") as f:
        f.write(header_label.encode("ascii")[:80].ljust(80, b"\x00"))
        f.write(struct.pack("<I", len(tris)))
        pack_tri = struct.Struct("<12fH").pack
        buf = bytearray()
        for v0, v1, v2 in tris:
            ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
            vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            L = math.sqrt(nx * nx + ny * ny + nz * nz)
            if L > 1e-12:
                nx /= L
                ny /= L
                nz /= L
            buf.extend(pack_tri(nx, ny, nz, v0[0], v0[1], v0[2], v1[0], v1[1], v1[2], v2[0], v2[1], v2[2], 0))
        f.write(buf)
    print(f"Saved binary STL: {filename} ({os.path.getsize(filename) / 1024:.1f} KB, {len(tris)} tris)")


def tris_to_indexed_mesh(tris):
    v_map = {}
    verts = []
    faces = []
    for tri in tris:
        idx = []
        for p in tri:
            key = (round(p[0], 6), round(p[1], 6), round(p[2], 6))
            vi = v_map.get(key)
            if vi is None:
                vi = len(verts)
                v_map[key] = vi
                verts.append(p)
            idx.append(vi)
        faces.append((idx[0], idx[1], idx[2]))
    return verts, faces


def write_multicolor_3mf(filename, base_tris, emblem_tris):
    """
    Writes a standard 3MF 1.2.3 archive containing a single multi-color composite assembly:
      - Object 2: Coaster_Base   (#0A1F8F Royal Blue)
      - Object 3: Coaster_Emblem (#FFFFFF White)
      - Object 4: Einherjar_Coaster assembly referencing Objects 2 & 3 (aligned at origin)
    """
    bv, bf = tris_to_indexed_mesh(base_tris)
    ev, ef = tris_to_indexed_mesh(emblem_tris)

    def mesh_xml(obj_id, name, mat_idx, verts, faces):
        lines = [f'    <object id="{obj_id}" name="{name}" type="model" pid="1" pindex="{mat_idx}">', '      <mesh>', '        <vertices>']
        for x, y, z in verts:
            lines.append(f'          <vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}" />')
        lines.append('        </vertices>')
        lines.append('        <triangles>')
        for i0, i1, i2 in faces:
            lines.append(f'          <triangle v1="{i0}" v2="{i1}" v3="{i2}" />')
        lines.append('        </triangles>')
        lines.append('      </mesh>')
        lines.append('    </object>')
        return "\n".join(lines)

    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">Einherjar Amtgard Coaster</metadata>
  <metadata name="Application">Antigravity CAD Generator</metadata>
  <resources>
    <basematerials id="1">
      <base name="Base_RoyalBlue" displaycolor="{COLOR_BASE_HEX}FF" />
      <base name="Emblem_White" displaycolor="{COLOR_EMBLEM_HEX}FF" />
    </basematerials>
{mesh_xml(2, "Coaster_Base", 0, bv, bf)}
{mesh_xml(3, "Coaster_Emblem", 1, ev, ef)}
    <object id="4" name="Einherjar_Coaster" type="model">
      <components>
        <component objectid="2" />
        <component objectid="3" />
      </components>
    </object>
  </resources>
  <build>
    <item objectid="4" />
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
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />
</Relationships>
'''

    with zipfile.ZipFile(filename, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)
    print(f"Saved multi-color 3MF: {filename} ({os.path.getsize(filename) / 1024:.1f} KB)")


# ==============================================================================
# 4. 3D SHADED SOFTWARE RENDERER (VISUAL VERIFICATION OF GENERATED MESHES)
# ==============================================================================

def render_isometric_preview(base_tris, emblem_tris, out_png, width=800, height=520):
    """Renders a 3D perspective shaded preview directly from the generated STL triangles."""
    bg = (242, 244, 248)
    rgb = bytearray(width * height * 3)
    for i in range(width * height):
        rgb[3 * i:3 * i + 3] = bytes(bg)
    zbuf = [float("-inf")] * (width * height)

    # Isometric camera angled at 38 deg elevation, -25 deg azimuth
    yaw = math.radians(-22.0)
    pitch = math.radians(52.0)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    scale = 6.3
    ox, oy = width * 0.5, height * 0.54
    light = (0.35, -0.45, 0.82)
    lL = math.sqrt(sum(c * c for c in light))
    light = tuple(c / lL for c in light)

    def xform(p):
        x, y, z = p[0], p[1], p[2] - 2.0
        x1 = x * cy - y * sy
        y1 = x * sy + y * cy
        z1 = z
        y2 = y1 * cp - z1 * sp
        z2 = y1 * sp + z1 * cp
        return (ox + x1 * scale, oy - y2 * scale, z2)

    def draw_mesh(tris, base_col):
        for v0, v1, v2 in tris:
            ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
            vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            L = math.sqrt(nx * nx + ny * ny + nz * nz)
            if L < 1e-12:
                continue
            nx /= L
            ny /= L
            nz /= L
            # Transform normal for shading
            ndotl = max(0.0, nx * light[0] + ny * light[1] + nz * light[2])
            shade = 0.32 + 0.68 * ndotl
            cr = min(255, int(base_col[0] * shade))
            cg = min(255, int(base_col[1] * shade))
            cb = min(255, int(base_col[2] * shade))

            p0, p1, p2 = xform(v0), xform(v1), xform(v2)
            # Backface cull in screen space (Y is flipped)
            area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
            if area >= 0.0:
                continue

            min_x = max(0, int(math.floor(min(p0[0], p1[0], p2[0]))))
            max_x = min(width - 1, int(math.ceil(max(p0[0], p1[0], p2[0]))))
            min_y = max(0, int(math.floor(min(p0[1], p1[1], p2[1]))))
            max_y = min(height - 1, int(math.ceil(max(p0[1], p1[1], p2[1]))))
            inv_a = 1.0 / area
            for py in range(min_y, max_y + 1):
                fy = py + 0.5
                row_off = py * width
                for px in range(min_x, max_x + 1):
                    fx = px + 0.5
                    w0 = ((p1[0] - fx) * (p2[1] - fy) - (p1[1] - fy) * (p2[0] - fx)) * inv_a
                    if w0 < -1e-6:
                        continue
                    w1 = ((p2[0] - fx) * (p0[1] - fy) - (p2[1] - fy) * (p0[0] - fx)) * inv_a
                    if w1 < -1e-6:
                        continue
                    w2 = 1.0 - w0 - w1
                    if w2 < -1e-6:
                        continue
                    z_val = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]
                    idx = row_off + px
                    if z_val > zbuf[idx]:
                        zbuf[idx] = z_val
                        rgb[3 * idx] = cr
                        rgb[3 * idx + 1] = cg
                        rgb[3 * idx + 2] = cb

    draw_mesh(base_tris, (16, 46, 178))
    draw_mesh(emblem_tris, (250, 250, 252))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    raw = bytearray()
    row_len = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * row_len:(y + 1) * row_len])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(out_png, "wb") as f:
        f.write(png)
    print(f"Saved 3D verification render: {out_png}")


def main():
    out_dir = r"c:\Users\me\OneDrive\Documents\AntiGravity\unraid"
    segs = get_einherjar_segments(EMBLEM_RADIUS)
    loops = compute_capsule_union(segs, STROKE_RADIUS)
    areas, emblem_regions, top_level_emblems, blue_islands = classify_loop_hierarchy(loops)

    print(f"Computed exact analytical capsule union: {len(loops)} loops, {len(emblem_regions)} emblem bodies, {len(blue_islands)} blue islands")
    for i, lp in enumerate(loops):
        max_gap = max(
            math.hypot(lp[k]['p1'][0] - lp[(k + 1) % len(lp)]['p0'][0], lp[k]['p1'][1] - lp[(k + 1) % len(lp)]['p0'][1])
            for k in range(len(lp))
        )
        print(f"  Loop {i}: area={areas[i]:8.2f} mm^2, edges={len(lp):2d}, max_gap={max_gap:.2e} mm")

    # 1. Analytical B-Rep STEP for Fusion 360
    step_path = os.path.join(out_dir, "einherjar_coaster.step")
    write_step_ap214(step_path, loops, emblem_regions, top_level_emblems, blue_islands)

    # 2. Watertight STL + Multi-color 3MF
    base_tris, emblem_tris = build_coaster_meshes(loops, emblem_regions, top_level_emblems, blue_islands)
    write_binary_stl(os.path.join(out_dir, "einherjar_coaster_base.stl"), base_tris, "Einherjar Amtgard Coaster Base (Flush Inlay Pocket)")
    write_binary_stl(os.path.join(out_dir, "einherjar_coaster_emblem.stl"), emblem_tris, "Einherjar Amtgard Coaster Emblem (Flush Inlay)")
    write_multicolor_3mf(os.path.join(out_dir, "einherjar_coaster.3mf"), base_tris, emblem_tris)

    # 3. Render 3D visual check in scratch
    preview_png = r"C:\Users\me\.gemini\antigravity\brain\16ada305-9b45-409b-be94-c079d7a66e0c\scratch\coaster_3d_preview.png"
    os.makedirs(os.path.dirname(preview_png), exist_ok=True)
    render_isometric_preview(base_tris, emblem_tris, preview_png)


if __name__ == "__main__":
    main()
