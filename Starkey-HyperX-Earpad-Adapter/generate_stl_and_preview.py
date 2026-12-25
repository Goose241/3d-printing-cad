import math
import struct
import os


def get_adapter_params():
    return {
        "Pad_Outer_Length": 102.0,       # Y major outer diameter (mm)
        "Pad_Outer_Width": 82.0,         # X minor outer diameter (mm)
        "Flange_Thickness": 2.0,         # Z = 0.0 -> 2.0 mm
        "Groove_Depth": 4.5,             # Radial undercut depth (mm)
        "Groove_Height": 2.8,            # Z = 2.0 -> 4.8 mm
        "Keeper_Thickness": 1.8,         # Z = 4.8 -> 6.6 mm (45-deg outward draft)
        "Headset_Length": 68.4,          # Starkey SM5400 Y seat diameter (68.0 + 0.4 mm clearance)
        "Headset_Width": 63.9,           # Starkey SM5400 X seat diameter (63.5 + 0.4 mm clearance)
        "Headset_Rim_Thickness": 3.8,    # Z = 6.6 -> 10.4 mm pocket height
        "Cradle_Rim_Height": 1.6,        # Z = 6.6 -> 8.2 mm passive non-snapping centering lip
        "Clip_Wall_Thickness": 1.5,      # Thin 1.5 mm radial wall for easy flex on/off
        "Clip_Snap_Overhang": 0.65,      # Gentle 0.65 mm two-way snap bump
        "Clip_Head_Height": 2.7,         # Z = 10.4 -> 13.1 mm bump + finger-release flare
        "Clip_Tab_Angle_Deg": 14.0,      # ~8.0 mm wide spring tab (14 deg angular width)
        "Acoustic_Bore_Length": 56.0,    # Y bore diameter (mm)
        "Acoustic_Bore_Width": 51.5,     # X bore diameter (mm)
    }


def classify_wall_zone(theta_rad, p):
    """
    Classifies angle `theta_rad` into one of 3 zones on the Z = 6.6 mm headset deck:
      - 'tab':    One of the 4 narrow (14 deg / ~8 mm) easy-flex spring tabs (Z = 6.6 -> 13.1 mm)
      - 'cradle': Low 1.6 mm tall non-snapping centering cradle lip (Z = 6.6 -> 8.2 mm)
      - 'open':   Full-depth clearance opening (Z = 6.6 mm flat deck) at top/bottom yoke & flex slots
    """
    deg = math.degrees(theta_rad) % 360.0
    half_tab = p["Clip_Tab_Angle_Deg"] / 2.0  # 7.0 deg
    relief_deg = 6.0                          # 6.0 deg (~3.5 mm flex relief slot on each side of tab)
    tab_centers = [26.0, 154.0, 206.0, 334.0]

    def ang_diff(a, b):
        d = (a - b) % 360.0
        if d > 180.0:
            d -= 360.0
        return abs(d)

    # 1. Top (62..118 deg) & Bottom (242..298 deg) yoke / mic boom / cable cutouts
    if (62.0 <= deg <= 118.0) or (242.0 <= deg <= 298.0):
        return "open"

    # 2. Check proximity to the 4 spring tab centers
    for tc in tab_centers:
        d = ang_diff(deg, tc)
        if d <= half_tab:
            return "tab"
        elif d <= (half_tab + relief_deg):
            return "open"

    # 3. Remaining side segments form the 1.6 mm passive centering cradle
    return "cradle"


def build_watertight_mesh(p, n_theta=360):
    """
    Builds a 100% manifold, watertight triangle mesh of the updated 68.0 x 63.5 mm
    Starkey-to-HyperX adapter ring with 4 narrow spring tabs and 1.6 mm centering cradle.
    """
    pad_rx = p["Pad_Outer_Width"] / 2.0             # 41.0
    pad_ry = p["Pad_Outer_Length"] / 2.0            # 51.0
    groove_rx = pad_rx - p["Groove_Depth"]          # 36.5
    groove_ry = pad_ry - p["Groove_Depth"]          # 46.5
    keeper_rx = groove_rx + p["Keeper_Thickness"]   # 38.3
    keeper_ry = groove_ry + p["Keeper_Thickness"]   # 48.3

    hs_rx = p["Headset_Width"] / 2.0                # 31.95
    hs_ry = p["Headset_Length"] / 2.0               # 34.20
    clip_out_rx = hs_rx + p["Clip_Wall_Thickness"]  # 33.45
    clip_out_ry = hs_ry + p["Clip_Wall_Thickness"]  # 35.70
    barb_rx = hs_rx - p["Clip_Snap_Overhang"]       # 31.30
    barb_ry = hs_ry - p["Clip_Snap_Overhang"]       # 33.55
    lead_rx = hs_rx + 0.8                           # 32.75
    lead_ry = hs_ry + 0.8                           # 35.00

    bore_rx = p["Acoustic_Bore_Width"] / 2.0        # 25.75
    bore_ry = p["Acoustic_Bore_Length"] / 2.0       # 28.00

    release_ramp_h = 1.5                            # Gentle 1.5 mm release ramp
    z0 = 0.0
    z1 = p["Flange_Thickness"]                      # 2.0
    z2 = z1 + p["Groove_Height"]                    # 4.8
    z3 = z2 + p["Keeper_Thickness"]                 # 6.6
    z_cradle = z3 + p["Cradle_Rim_Height"]          # 8.2
    z4 = z3 + (p["Headset_Rim_Thickness"] - release_ramp_h)  # 8.9
    z5 = z3 + p["Headset_Rim_Thickness"]            # 10.4
    z6 = z5 + 0.5                                   # 10.9
    z7 = z3 + p["Headset_Rim_Thickness"] + p["Clip_Head_Height"]  # 13.1

    thetas = [2.0 * math.pi * i / n_theta for i in range(n_theta)]
    zones = [classify_wall_zone(th, p) for th in thetas]

    def pt(rx, ry, z, th):
        return (round(rx * math.cos(th), 6), round(ry * math.sin(th), 6), round(z, 6))

    def base_ring_pts(th):
        return [
            pt(bore_rx, bore_ry, z0, th),         # 0
            pt(pad_rx, pad_ry, z0, th),           # 1
            pt(pad_rx, pad_ry, z1, th),           # 2
            pt(groove_rx, groove_ry, z1, th),     # 3
            pt(groove_rx, groove_ry, z2, th),     # 4
            pt(keeper_rx, keeper_ry, z3, th),     # 5
            pt(clip_out_rx, clip_out_ry, z3, th), # 6
            pt(hs_rx, hs_ry, z3, th),             # 7
            pt(bore_rx, bore_ry, z3, th),         # 8
        ]

    def tab_pts(th):
        return [
            pt(clip_out_rx, clip_out_ry, z3, th), # c0
            pt(clip_out_rx, clip_out_ry, z7, th), # c1
            pt(lead_rx, lead_ry, z7, th),         # c2
            pt(barb_rx, barb_ry, z6, th),         # c3
            pt(barb_rx, barb_ry, z5, th),         # c4
            pt(hs_rx, hs_ry, z4, th),             # c5
            pt(hs_rx, hs_ry, z3, th),             # c6
        ]

    def cradle_pts(th):
        return [
            pt(clip_out_rx, clip_out_ry, z3, th),       # d0
            pt(clip_out_rx, clip_out_ry, z_cradle, th), # d1
            pt(hs_rx, hs_ry, z_cradle, th),             # d2
            pt(hs_rx, hs_ry, z3, th),                   # d3
        ]

    triangles = []

    def add_quad(p00, p10, p11, p01):
        triangles.append((p00, p10, p11))
        triangles.append((p00, p11, p01))

    def cap_tab_section(th, outward_positive_theta):
        c = tab_pts(th)
        local_tris = [
            (c[0], c[6], c[5]),
            (c[0], c[5], c[4]),
            (c[0], c[4], c[1]),
            (c[1], c[4], c[3]),
            (c[1], c[3], c[2]),
        ]
        for t0, t1, t2 in local_tris:
            if outward_positive_theta:
                triangles.append((t0, t1, t2))
            else:
                triangles.append((t0, t2, t1))

    def cap_cradle_section(th, outward_positive_theta):
        d = cradle_pts(th)
        local_tris = [
            (d[0], d[3], d[2]),
            (d[0], d[2], d[1]),
        ]
        for t0, t1, t2 in local_tris:
            if outward_positive_theta:
                triangles.append((t0, t1, t2))
            else:
                triangles.append((t0, t2, t1))

    for i in range(n_theta):
        j = (i + 1) % n_theta
        th0 = thetas[i]
        th1 = thetas[j]
        b0 = base_ring_pts(th0)
        b1 = base_ring_pts(th1)

        base_only_edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (7, 8), (8, 0)]
        for u, v in base_only_edges:
            add_quad(b0[u], b1[u], b1[v], b0[v])

        zi = zones[i]
        zj = zones[j]

        if zi == "tab":
            c0 = tab_pts(th0)
            c1 = tab_pts(th1)
            for u in range(len(c0) - 1):
                add_quad(c0[u], c1[u], c1[u + 1], c0[u + 1])
        elif zi == "cradle":
            d0 = cradle_pts(th0)
            d1 = cradle_pts(th1)
            for u in range(len(d0) - 1):
                add_quad(d0[u], d1[u], d1[u + 1], d0[u + 1])
        else:
            # 'open' flat deck bridge 6->7 at z3
            add_quad(b0[6], b1[6], b1[7], b0[7])

        # Cap transitions at th1 (note: 'tab' and 'cradle' are always separated by 'open' relief slots)
        if zi == "tab" and zj == "open":
            cap_tab_section(th1, outward_positive_theta=True)
        elif zi == "open" and zj == "tab":
            cap_tab_section(th1, outward_positive_theta=False)
        elif zi == "cradle" and zj == "open":
            cap_cradle_section(th1, outward_positive_theta=True)
        elif zi == "open" and zj == "cradle":
            cap_cradle_section(th1, outward_positive_theta=False)

    return triangles, thetas, zones


def verify_watertight(triangles):
    directed_edges = {}
    for t in triangles:
        for k in range(3):
            e = (t[k], t[(k + 1) % 3])
            directed_edges[e] = directed_edges.get(e, 0) + 1

    open_edges = 0
    non_manifold = 0
    for (u, v), count in directed_edges.items():
        if count != 1:
            non_manifold += 1
        if directed_edges.get((v, u), 0) != 1:
            open_edges += 1
    return len(triangles), open_edges, non_manifold


def write_binary_stl(path, triangles):
    header = b"Starkey 68x63.5mm to SOULWIT HyperX Easy-Snap Adapter"
    header = header.ljust(80, b"\x00")
    with open(path, "wb") as f:
        f.write(header)
        f.write(struct.pack("<I", len(triangles)))
        for v0, v1, v2 in triangles:
            ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
            vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length > 1e-12:
                nx, ny, nz = nx / length, ny / length, nz / length
            else:
                nx, ny, nz = 0.0, 0.0, 1.0
            f.write(struct.pack("<12fH", nx, ny, nz, *v0, *v1, *v2, 0))


if __name__ == "__main__":
    p = get_adapter_params()
    tris, thetas, zones = build_watertight_mesh(p, n_theta=360)
    n_tris, open_e, non_man = verify_watertight(tris)
    stl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Starkey_SM5400_to_HyperX_Earpad_Adapter.stl")
    write_binary_stl(stl_path, tris)
    print(f"Generated STL: {stl_path}")
    print(f"Triangles: {n_tris} | Open edges: {open_e} | Non-manifold edges: {non_man}")
