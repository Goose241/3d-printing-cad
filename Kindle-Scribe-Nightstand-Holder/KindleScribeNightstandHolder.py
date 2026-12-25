# Author: Antigravity CAD Assistant
# Description: Parametric 3D-printable nightstand holder for:
#   - 11" Kindle Scribe Colorsoft in Premium Leather Folio Cover (vertical pocket, bottom USB-C slot)
#   - Kindle Click Bluetooth Page Turner (4.4" x 1.36" x 0.44")
#   - Jabra Bluetooth Earbuds charging case
#   - Side USB-C cable parking clip (left / headboard side)
#   - Flat rigid backplate for Command Strips or 3M VHB tape (mounts on right side of nightstand)
#
# Designed for zero-support printing flat on Z = 0 (fits Snapmaker U1 270x270x270 mm bed in one piece).

import math
import traceback
import adsk.core
import adsk.fusion


# ---------------------------------------------------------------------------
# Default Parametric Values (all units in millimeters)
# Modify any of these inside Fusion 360 via: Modify -> Change Parameters
# ---------------------------------------------------------------------------
PARAM_SPECS = [
    # Structural walls & base
    ("wall_t", 3.2, "Standard wall and divider thickness"),
    ("back_t", 4.0, "Flat rear mounting plate thickness (Command strips / VHB)"),
    ("floor_t", 4.0, "Bottom floor thickness under Kindle Scribe"),
    # Kindle Scribe Colorsoft 11" + Premium Leather Folio Cover (+ pen loop clearance)
    ("scribe_slot_w", 208.0, "Scribe inner width (194mm folio + pen loop + clearance; set ~198mm without pen)"),
    ("scribe_slot_d", 15.0, "Scribe inner depth (~11.5mm folio + smooth slide clearance)"),
    ("scribe_pocket_h", 145.0, "Scribe pocket wall height (~60% of 245mm height)"),
    ("backplate_extra_h", 15.0, "Extra backplate height above Scribe rim for adhesive strength & lead-in"),
    # Scribe bottom USB-C pass-through cutout (centered on bottom short edge)
    ("usb_slot_w", 44.0, "Bottom USB-C charging slot width"),
    ("usb_slot_d", 13.0, "Bottom USB-C charging slot depth"),
    # Kindle Click Bluetooth page turner: 4.4" (111.8mm) H x 1.36" (34.5mm) W x 0.44" (11.2mm) D
    ("click_slot_w", 37.0, "Kindle Click inner width (34.5mm + clearance)"),
    ("click_slot_d", 14.5, "Kindle Click inner depth (11.2mm + clearance)"),
    ("click_floor_z", 35.0, "Height of Click inner floor above base (brings Click top near Scribe rim)"),
    ("click_pocket_h", 70.0, "Click pocket wall depth above its floor (~42mm of Click exposed)"),
    # Jabra Bluetooth Earbuds charging case (fits Elite 2/3/4/7/8/10/Active cases)
    ("earbuds_slot_w", 74.0, "Jabra earbuds case inner width (max ~69.6mm + clearance)"),
    ("earbuds_slot_d", 32.0, "Jabra earbuds case inner depth (max ~28.5mm + clearance)"),
    ("earbuds_floor_z", 65.0, "Height of Earbuds inner floor above base"),
    ("earbuds_pocket_h", 35.0, "Earbuds pocket wall depth above its floor"),
    # Front finger-grab scoops
    ("earbuds_scoop_w", 34.0, "Width of U-shaped finger scoop on Earbuds front wall"),
    ("earbuds_scoop_d", 18.0, "Depth of finger scoop below Earbuds rim"),
    ("click_scoop_w", 20.0, "Width of U-shaped finger scoop on Click front wall"),
    ("click_scoop_d", 18.0, "Depth of finger scoop below Click rim"),
    # Left-side (headboard side) USB-C cable parking clip
    ("clip_proj", 12.0, "Cable parking clip protrusion past left wall"),
    ("clip_depth_y", 14.0, "Cable parking clip depth along Y"),
    ("clip_h", 12.0, "Cable parking clip height from Z=0"),
    ("clip_hole_d", 6.5, "Cable catch inner hole diameter (holds cord, stops USB-C plug)"),
    ("clip_slit_w", 4.2, "Cable catch front entry slit width"),
    # Finishing
    ("outer_fillet", 3.0, "Outer vertical corner fillet radius"),
    ("rim_chamfer", 0.8, "Top rim lead-in chamfer to protect leather folio"),
]


def mm(val_mm: float) -> float:
    """Convert millimeters to Fusion 360 internal centimeters."""
    return val_mm / 10.0


def add_user_parameters(design: adsk.fusion.Design) -> dict:
    """Create (or update) all user parameters and return a name -> value_mm dict."""
    user_params = design.userParameters
    vals = {}
    for name, val_mm, comment in PARAM_SPECS:
        vals[name] = val_mm
        existing = user_params.itemByName(name)
        val_input = adsk.core.ValueInput.createByString(f"{val_mm} mm")
        if existing:
            existing.expression = f"{val_mm} mm"
            existing.comment = comment
        else:
            user_params.add(name, val_input, "mm", comment)
    return vals


def create_offset_plane(
    root_comp: adsk.fusion.Component,
    base_plane: adsk.fusion.ConstructionPlane,
    offset_expr: str,
    name: str,
) -> adsk.fusion.ConstructionPlane:
    planes = root_comp.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByOffset(base_plane, adsk.core.ValueInput.createByString(offset_expr))
    plane = planes.add(plane_input)
    plane.name = name
    return plane


def add_parametric_xy_rect(
    sketch: adsk.fusion.Sketch,
    x0_mm: float,
    y0_mm: float,
    x1_mm: float,
    y1_mm: float,
    x0_expr: str,
    y0_expr: str,
    w_expr: str,
    h_expr: str,
):
    """
    Draw a rectangle on an XY-parallel sketch at exact (x0, y0)-(x1, y1) mm coordinates
    and lock it parametrically to the sketch origin with distance dimensions.
    Assumes x0_mm < x1_mm and y0_mm < y1_mm.
    """
    p0 = adsk.core.Point3D.create(mm(x0_mm), mm(y0_mm), 0)
    p1 = adsk.core.Point3D.create(mm(x1_mm), mm(y1_mm), 0)
    lines = sketch.sketchCurves.sketchLines.addTwoPointRectangle(p0, p1)

    # Identify unique corner sketch points and bottom/left edges by position
    pts = []
    seen = set()
    bottom_line = None
    left_line = None
    for line in lines:
        sp_g = line.startSketchPoint.geometry
        ep_g = line.endSketchPoint.geometry
        if abs(sp_g.y - ep_g.y) < 1e-4 and abs(sp_g.y - mm(y0_mm)) < 1e-3:
            bottom_line = line
        if abs(sp_g.x - ep_g.x) < 1e-4 and abs(sp_g.x - mm(x0_mm)) < 1e-3:
            left_line = line
        for sp in (line.startSketchPoint, line.endSketchPoint):
            key = (round(sp.geometry.x, 5), round(sp.geometry.y, 5))
            if key not in seen:
                seen.add(key)
                pts.append(sp)

    bl = min(pts, key=lambda p: (round(p.geometry.x, 4), round(p.geometry.y, 4)))
    br = max(pts, key=lambda p: (round(p.geometry.x, 4), -round(p.geometry.y, 4)))
    tl = min(pts, key=lambda p: (round(p.geometry.x, 4), -round(p.geometry.y, 4)))

    dims = sketch.sketchDimensions
    constraints = sketch.geometricConstraints
    origin = sketch.originPoint

    horiz = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
    vert = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation

    # Width dimension (BL -> BR)
    d_w = dims.addDistanceDimension(
        bl, br, horiz, adsk.core.Point3D.create(mm((x0_mm + x1_mm) / 2.0), mm(y0_mm - 5.0), 0)
    )
    d_w.parameter.expression = w_expr

    # Height / Depth dimension (BL -> TL)
    d_h = dims.addDistanceDimension(
        bl, tl, vert, adsk.core.Point3D.create(mm(x0_mm - 5.0), mm((y0_mm + y1_mm) / 2.0), 0)
    )
    d_h.parameter.expression = h_expr

    # X position of left edge relative to origin
    if abs(x0_mm) < 1e-4 and left_line is not None:
        constraints.addCoincident(origin, left_line)
    else:
        d_x = dims.addDistanceDimension(
            origin, bl, horiz, adsk.core.Point3D.create(mm(x0_mm / 2.0), mm(y0_mm - 10.0), 0)
        )
        # Fusion distance dimensions are always positive magnitudes
        d_x.parameter.expression = x0_expr

    # Y position of bottom edge relative to origin
    if abs(y0_mm) < 1e-4 and bottom_line is not None:
        constraints.addCoincident(origin, bottom_line)
    else:
        d_y = dims.addDistanceDimension(
            origin, bl, vert, adsk.core.Point3D.create(mm(x0_mm - 10.0), mm(y0_mm / 2.0), 0)
        )
        d_y.parameter.expression = y0_expr

    return lines


def extrude_profile(
    root_comp: adsk.fusion.Component,
    profile: adsk.fusion.Profile,
    dist_expr: str,
    operation: adsk.fusion.FeatureOperations,
    name: str,
    negative_dir: bool = False,
) -> adsk.fusion.ExtrudeFeature:
    extrudes = root_comp.features.extrudeFeatures
    ext_input = extrudes.createInput(profile, operation)
    extent_def = adsk.fusion.DistanceExtentDefinition.create(
        adsk.core.ValueInput.createByString(dist_expr)
    )
    direction = (
        adsk.fusion.ExtentDirections.NegativeExtentDirection
        if negative_dir
        else adsk.fusion.ExtentDirections.PositiveExtentDirection
    )
    ext_input.setOneSideExtent(extent_def, direction)
    feat = extrudes.add(ext_input)
    feat.name = name
    return feat


def add_u_scoop_cut(
    root_comp: adsk.fusion.Component,
    y_face_mm: float,
    y_face_expr: str,
    x_center_mm: float,
    z_top_mm: float,
    scoop_w_mm: float,
    scoop_d_mm: float,
    cut_depth_expr: str,
    name: str,
):
    """
    Create a smooth U-shaped finger-grab scoop on a front-facing XZ plane at Y = y_face_mm,
    extending downward from z_top_mm by scoop_d_mm (with a full semicircular bottom).
    Zero overhangs when printed upright on Z = 0.
    """
    xz_plane = root_comp.xZConstructionPlane
    normal_y = xz_plane.geometry.normal.y
    # Offset in +Y world direction
    plane_offset_expr = y_face_expr if normal_y > 0 else f"-({y_face_expr})"
    scoop_plane = create_offset_plane(root_comp, xz_plane, plane_offset_expr, f"{name} Plane")

    sketch = root_comp.sketches.add(scoop_plane)
    sketch.name = f"{name} Sketch"

    r_mm = scoop_w_mm / 2.0
    z_arc_center_mm = z_top_mm - scoop_d_mm + r_mm
    z_over_top_mm = z_top_mm + 4.0  # extend slightly above rim for clean cut

    def to_sk(x_m: float, z_m: float) -> adsk.core.Point3D:
        return sketch.modelToSketchSpace(adsk.core.Point3D.create(mm(x_m), mm(y_face_mm), mm(z_m)))

    p_tl = to_sk(x_center_mm - r_mm, z_over_top_mm)
    p_tr = to_sk(x_center_mm + r_mm, z_over_top_mm)
    p_bl = to_sk(x_center_mm - r_mm, z_arc_center_mm)
    p_br = to_sk(x_center_mm + r_mm, z_arc_center_mm)
    p_bot = to_sk(x_center_mm, z_top_mm - scoop_d_mm)

    lines = sketch.sketchCurves.sketchLines
    arcs = sketch.sketchCurves.sketchArcs

    lines.addByTwoPoints(p_tl, p_tr)
    lines.addByTwoPoints(p_tr, p_br)
    arcs.addByThreePoints(p_br, p_bot, p_bl)
    lines.addByTwoPoints(p_bl, p_tl)

    # Cut inward toward -Y world direction
    plane_normal_y = scoop_plane.geometry.normal.y
    neg_dir = plane_normal_y > 0
    extrude_profile(
        root_comp,
        sketch.profiles.item(0),
        cut_depth_expr,
        adsk.fusion.FeatureOperations.CutFeatureOperation,
        name,
        negative_dir=neg_dir,
    )


def apply_safe_fillet(
    root_comp: adsk.fusion.Component,
    edges: adsk.core.ObjectCollection,
    radius_expr: str,
    name: str,
):
    if edges.count == 0:
        return
    try:
        fillets = root_comp.features.filletFeatures
        fillet_input = fillets.createInput()
        fillet_input.edgeSetInputs.addConstantRadiusEdgeSet(
            edges, adsk.core.ValueInput.createByString(radius_expr), True
        )
        feat = fillets.add(fillet_input)
        feat.name = name
    except Exception:
        # Try edge-by-edge fallback so one tight corner doesn't block all others
        fillets = root_comp.features.filletFeatures
        for i in range(edges.count):
            try:
                single = adsk.core.ObjectCollection.create()
                single.add(edges.item(i))
                fi = fillets.createInput()
                fi.edgeSetInputs.addConstantRadiusEdgeSet(
                    single, adsk.core.ValueInput.createByString(radius_expr), True
                )
                fillets.add(fi)
            except Exception:
                pass


def apply_safe_chamfer(
    root_comp: adsk.fusion.Component,
    edges: adsk.core.ObjectCollection,
    dist_expr: str,
    name: str,
):
    if edges.count == 0:
        return
    try:
        chamfers = root_comp.features.chamferFeatures
        c_input = chamfers.createInput2()
        c_input.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
            edges, adsk.core.ValueInput.createByString(dist_expr), True
        )
        feat = chamfers.add(c_input)
        feat.name = name
    except Exception:
        pass


def build_holder(design: adsk.fusion.Design):
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    root_comp = design.rootComponent

    p = add_user_parameters(design)

    # Derived numeric values (mm) for exact initial sketch placement
    wall_t = p["wall_t"]
    back_t = p["back_t"]
    floor_t = p["floor_t"]
    scribe_slot_w = p["scribe_slot_w"]
    scribe_slot_d = p["scribe_slot_d"]
    scribe_pocket_h = p["scribe_pocket_h"]
    backplate_extra_h = p["backplate_extra_h"]
    usb_slot_w = p["usb_slot_w"]
    usb_slot_d = p["usb_slot_d"]

    click_slot_w = p["click_slot_w"]
    click_slot_d = p["click_slot_d"]
    click_floor_z = p["click_floor_z"]
    click_pocket_h = p["click_pocket_h"]

    earbuds_slot_w = p["earbuds_slot_w"]
    earbuds_slot_d = p["earbuds_slot_d"]
    earbuds_floor_z = p["earbuds_floor_z"]
    earbuds_pocket_h = p["earbuds_pocket_h"]

    clip_proj = p["clip_proj"]
    clip_depth_y = p["clip_depth_y"]
    clip_hole_d = p["clip_hole_d"]
    clip_slit_w = p["clip_slit_w"]

    # Convenience coordinate math (mm)
    total_w = scribe_slot_w + 2.0 * wall_t
    half_total_w = total_w / 2.0
    y_scribe_front_inner = back_t + scribe_slot_d
    y_scribe_front_outer = y_scribe_front_inner + wall_t

    # Front pockets centered as a pair across X = 0:
    #   Left side (-X, headboard side): Jabra Earbuds pocket
    #   Right side (+X, foot-of-bed side): Kindle Click pocket
    front_pair_w = wall_t + earbuds_slot_w + wall_t + click_slot_w + wall_t
    x_eb_outer_l = -front_pair_w / 2.0
    x_eb_inner_l = x_eb_outer_l + wall_t
    x_eb_inner_r = x_eb_inner_l + earbuds_slot_w
    x_eb_outer_r = x_eb_inner_r + wall_t

    x_cl_outer_l = x_eb_inner_r  # shares center divider wall
    x_cl_inner_l = x_eb_outer_r
    x_cl_inner_r = x_cl_inner_l + click_slot_w
    x_cl_outer_r = x_cl_inner_r + wall_t

    y_eb_front_inner = y_scribe_front_outer + earbuds_slot_d
    y_eb_front_outer = y_eb_front_inner + wall_t

    y_cl_front_inner = y_scribe_front_outer + click_slot_d
    y_cl_front_outer = y_cl_front_inner + wall_t

    xy_plane = root_comp.xYConstructionPlane

    # ------------------------------------------------------------------
    # 1. Rear Flat Mounting Backplate (Y = 0 .. back_t)
    # ------------------------------------------------------------------
    sk_back = root_comp.sketches.add(xy_plane)
    sk_back.name = "01_Backplate_Sketch"
    add_parametric_xy_rect(
        sk_back,
        -half_total_w,
        0.0,
        half_total_w,
        back_t,
        x0_expr="scribe_slot_w / 2 + wall_t",
        y0_expr="0 mm",
        w_expr="scribe_slot_w + 2 * wall_t",
        h_expr="back_t",
    )
    extrude_profile(
        root_comp,
        sk_back.profiles.item(0),
        "scribe_pocket_h + backplate_extra_h",
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
        "01_Backplate_Extrude",
    )

    # ------------------------------------------------------------------
    # 2. Kindle Scribe Outer Housing (Y = back_t .. back_t + scribe_slot_d + wall_t)
    #    Overlaps slightly into backplate (starts at Y = 0) for seamless Join
    # ------------------------------------------------------------------
    sk_scribe_out = root_comp.sketches.add(xy_plane)
    sk_scribe_out.name = "02_Scribe_Outer_Sketch"
    add_parametric_xy_rect(
        sk_scribe_out,
        -half_total_w,
        0.0,
        half_total_w,
        y_scribe_front_outer,
        x0_expr="scribe_slot_w / 2 + wall_t",
        y0_expr="0 mm",
        w_expr="scribe_slot_w + 2 * wall_t",
        h_expr="back_t + scribe_slot_d + wall_t",
    )
    extrude_profile(
        root_comp,
        sk_scribe_out.profiles.item(0),
        "scribe_pocket_h",
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
        "02_Scribe_Outer_Extrude",
    )

    # ------------------------------------------------------------------
    # 3. Kindle Scribe Inner Pocket Cutout (from Z = floor_t upward)
    # ------------------------------------------------------------------
    pl_scribe_floor = create_offset_plane(root_comp, xy_plane, "floor_t", "Scribe_Floor_Plane")
    sk_scribe_in = root_comp.sketches.add(pl_scribe_floor)
    sk_scribe_in.name = "03_Scribe_Cavity_Sketch"
    add_parametric_xy_rect(
        sk_scribe_in,
        -scribe_slot_w / 2.0,
        back_t,
        scribe_slot_w / 2.0,
        y_scribe_front_inner,
        x0_expr="scribe_slot_w / 2",
        y0_expr="back_t",
        w_expr="scribe_slot_w",
        h_expr="scribe_slot_d",
    )
    extrude_profile(
        root_comp,
        sk_scribe_in.profiles.item(0),
        "scribe_pocket_h + 10 mm",
        adsk.fusion.FeatureOperations.CutFeatureOperation,
        "03_Scribe_Cavity_Cut",
    )

    # ------------------------------------------------------------------
    # 4. Kindle Scribe Bottom USB-C Charging Slot (centered on bottom short edge)
    # ------------------------------------------------------------------
    y_usb_0 = back_t + (scribe_slot_d - usb_slot_d) / 2.0
    y_usb_1 = y_usb_0 + usb_slot_d
    sk_usb = root_comp.sketches.add(xy_plane)
    sk_usb.name = "04_Scribe_USBC_Slot_Sketch"
    add_parametric_xy_rect(
        sk_usb,
        -usb_slot_w / 2.0,
        y_usb_0,
        usb_slot_w / 2.0,
        y_usb_1,
        x0_expr="usb_slot_w / 2",
        y0_expr="back_t + (scribe_slot_d - usb_slot_d) / 2",
        w_expr="usb_slot_w",
        h_expr="usb_slot_d",
    )
    extrude_profile(
        root_comp,
        sk_usb.profiles.item(0),
        "floor_t + 2 mm",
        adsk.fusion.FeatureOperations.CutFeatureOperation,
        "04_Scribe_USBC_Slot_Cut",
    )

    # ------------------------------------------------------------------
    # 5. Front Jabra Earbuds Outer Pod (Left side of front pair, flat on Z = 0)
    # ------------------------------------------------------------------
    sk_eb_out = root_comp.sketches.add(xy_plane)
    sk_eb_out.name = "05_Earbuds_Outer_Sketch"
    add_parametric_xy_rect(
        sk_eb_out,
        x_eb_outer_l,
        y_scribe_front_inner,  # overlaps divider wall for clean Boolean Join
        x_eb_outer_r,
        y_eb_front_outer,
        x0_expr="(earbuds_slot_w + click_slot_w + 3 * wall_t) / 2",
        y0_expr="back_t + scribe_slot_d",
        w_expr="earbuds_slot_w + 2 * wall_t",
        h_expr="earbuds_slot_d + 2 * wall_t",
    )
    extrude_profile(
        root_comp,
        sk_eb_out.profiles.item(0),
        "earbuds_floor_z + earbuds_pocket_h",
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
        "05_Earbuds_Outer_Extrude",
    )

    # ------------------------------------------------------------------
    # 6. Front Kindle Click Outer Pod (Right side of front pair, flat on Z = 0)
    # ------------------------------------------------------------------
    sk_cl_out = root_comp.sketches.add(xy_plane)
    sk_cl_out.name = "06_Click_Outer_Sketch"
    add_parametric_xy_rect(
        sk_cl_out,
        x_cl_outer_l,
        y_scribe_front_inner,
        x_cl_outer_r,
        y_cl_front_outer,
        x0_expr="(earbuds_slot_w - click_slot_w - wall_t) / 2",
        y0_expr="back_t + scribe_slot_d",
        w_expr="click_slot_w + 2 * wall_t",
        h_expr="click_slot_d + 2 * wall_t",
    )
    extrude_profile(
        root_comp,
        sk_cl_out.profiles.item(0),
        "click_floor_z + click_pocket_h",
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
        "06_Click_Outer_Extrude",
    )

    # ------------------------------------------------------------------
    # 7. Earbuds Inner Cavity Cutout (from Z = earbuds_floor_z upward)
    # ------------------------------------------------------------------
    pl_eb_floor = create_offset_plane(root_comp, xy_plane, "earbuds_floor_z", "Earbuds_Floor_Plane")
    sk_eb_in = root_comp.sketches.add(pl_eb_floor)
    sk_eb_in.name = "07_Earbuds_Cavity_Sketch"
    add_parametric_xy_rect(
        sk_eb_in,
        x_eb_inner_l,
        y_scribe_front_outer,
        x_eb_inner_r,
        y_eb_front_inner,
        x0_expr="(earbuds_slot_w + click_slot_w + wall_t) / 2",
        y0_expr="back_t + scribe_slot_d + wall_t",
        w_expr="earbuds_slot_w",
        h_expr="earbuds_slot_d",
    )
    extrude_profile(
        root_comp,
        sk_eb_in.profiles.item(0),
        "earbuds_pocket_h + 10 mm",
        adsk.fusion.FeatureOperations.CutFeatureOperation,
        "07_Earbuds_Cavity_Cut",
    )

    # ------------------------------------------------------------------
    # 8. Kindle Click Inner Cavity Cutout (from Z = click_floor_z upward)
    # ------------------------------------------------------------------
    pl_cl_floor = create_offset_plane(root_comp, xy_plane, "click_floor_z", "Click_Floor_Plane")
    sk_cl_in = root_comp.sketches.add(pl_cl_floor)
    sk_cl_in.name = "08_Click_Cavity_Sketch"
    add_parametric_xy_rect(
        sk_cl_in,
        x_cl_inner_l,
        y_scribe_front_outer,
        x_cl_inner_r,
        y_cl_front_inner,
        x0_expr="(earbuds_slot_w - click_slot_w + wall_t) / 2",
        y0_expr="back_t + scribe_slot_d + wall_t",
        w_expr="click_slot_w",
        h_expr="click_slot_d",
    )
    extrude_profile(
        root_comp,
        sk_cl_in.profiles.item(0),
        "click_pocket_h + 10 mm",
        adsk.fusion.FeatureOperations.CutFeatureOperation,
        "08_Click_Cavity_Cut",
    )

    # ------------------------------------------------------------------
    # 9. Front U-Shaped Finger Scoops (Earbuds + Click)
    # ------------------------------------------------------------------
    x_eb_center = (x_eb_inner_l + x_eb_inner_r) / 2.0
    add_u_scoop_cut(
        root_comp,
        y_face_mm=y_eb_front_outer,
        y_face_expr="back_t + scribe_slot_d + earbuds_slot_d + 2 * wall_t",
        x_center_mm=x_eb_center,
        z_top_mm=earbuds_floor_z + earbuds_pocket_h,
        scoop_w_mm=p["earbuds_scoop_w"],
        scoop_d_mm=p["earbuds_scoop_d"],
        cut_depth_expr="wall_t + 1 mm",
        name="09_Earbuds_Finger_Scoop",
    )

    x_cl_center = (x_cl_inner_l + x_cl_inner_r) / 2.0
    add_u_scoop_cut(
        root_comp,
        y_face_mm=y_cl_front_outer,
        y_face_expr="back_t + scribe_slot_d + click_slot_d + 2 * wall_t",
        x_center_mm=x_cl_center,
        z_top_mm=click_floor_z + click_pocket_h,
        scoop_w_mm=p["click_scoop_w"],
        scoop_d_mm=p["click_scoop_d"],
        cut_depth_expr="wall_t + 1 mm",
        name="10_Click_Finger_Scoop",
    )

    # ------------------------------------------------------------------
    # 10. Left-Side (Headboard Side) USB-C Cable Parking Clip (Flat on Z = 0)
    #     Keeps unplugged USB-C cord from falling behind the nightstand.
    # ------------------------------------------------------------------
    x_clip_l = -half_total_w - clip_proj
    x_clip_r = -half_total_w + wall_t  # overlaps left wall for strong Join
    y_clip_0 = back_t
    y_clip_1 = back_t + clip_depth_y

    sk_clip = root_comp.sketches.add(xy_plane)
    sk_clip.name = "11_Cable_Clip_Body_Sketch"
    add_parametric_xy_rect(
        sk_clip,
        x_clip_l,
        y_clip_0,
        x_clip_r,
        y_clip_1,
        x0_expr="scribe_slot_w / 2 + wall_t + clip_proj",
        y0_expr="back_t",
        w_expr="clip_proj + wall_t",
        h_expr="clip_depth_y",
    )
    extrude_profile(
        root_comp,
        sk_clip.profiles.item(0),
        "clip_h",
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
        "11_Cable_Clip_Body_Extrude",
    )

    # Cable retention hole + front entry slit
    x_hole_c = -half_total_w - clip_proj / 2.0
    y_hole_c = back_t + clip_depth_y / 2.0
    sk_clip_cut = root_comp.sketches.add(xy_plane)
    sk_clip_cut.name = "12_Cable_Clip_Cut_Sketch"

    # Center circular hole
    c_pt = adsk.core.Point3D.create(mm(x_hole_c), mm(y_hole_c), 0)
    circle = sk_clip_cut.sketchCurves.sketchCircles.addByCenterRadius(c_pt, mm(clip_hole_d / 2.0))
    d_dia = sk_clip_cut.sketchDimensions.addDiameterDimension(
        circle, adsk.core.Point3D.create(mm(x_hole_c - 6.0), mm(y_hole_c - 6.0), 0)
    )
    d_dia.parameter.expression = "clip_hole_d"

    # Front slit opening toward +Y so cord slips right in
    slit_p0 = adsk.core.Point3D.create(mm(x_hole_c - clip_slit_w / 2.0), mm(y_hole_c), 0)
    slit_p1 = adsk.core.Point3D.create(mm(x_hole_c + clip_slit_w / 2.0), mm(y_clip_1 + 2.0), 0)
    sk_clip_cut.sketchCurves.sketchLines.addTwoPointRectangle(slit_p0, slit_p1)

    cut_profiles = adsk.core.ObjectCollection.create()
    for prof in sk_clip_cut.profiles:
        cut_profiles.add(prof)
    extrude_profile(
        root_comp,
        cut_profiles,
        "clip_h + 2 mm",
        adsk.fusion.FeatureOperations.CutFeatureOperation,
        "12_Cable_Clip_Cut",
    )

    # ------------------------------------------------------------------
    # 11. Finishing Fillets & Lead-In Chamfers
    # ------------------------------------------------------------------
    body = root_comp.bRepBodies.item(0)
    body.name = "Kindle_Scribe_Nightstand_Holder"

    outer_vert_edges = adsk.core.ObjectCollection.create()
    usb_vert_edges = adsk.core.ObjectCollection.create()
    top_rim_edges = adsk.core.ObjectCollection.create()

    for edge in body.edges:
        geom = edge.geometry
        if geom.objectType != adsk.core.Line3D.classType():
            continue
        sp = edge.startVertex.geometry
        ep = edge.endVertex.geometry
        dx = abs(sp.x - ep.x)
        dy = abs(sp.y - ep.y)
        dz = abs(sp.z - ep.z)

        # Vertical edges
        if dx < 1e-4 and dy < 1e-4 and dz > mm(2.0):
            x_mm = sp.x * 10.0
            y_mm = sp.y * 10.0
            z_max_mm = max(sp.z, ep.z) * 10.0

            # USB-C slot inner vertical edges (in bottom floor only)
            if (
                z_max_mm <= floor_t + 0.5
                and abs(abs(x_mm) - usb_slot_w / 2.0) < 0.5
                and y_usb_0 - 0.5 <= y_mm <= y_usb_1 + 0.5
            ):
                usb_vert_edges.add(edge)
                continue

            # Outer front vertical corners (avoid Y = 0 rear mounting plane so back stays 100% flat!)
            is_outer_front_corner = (
                (abs(abs(x_mm) - half_total_w) < 0.5 and abs(y_mm - y_scribe_front_outer) < 0.5)
                or (abs(x_mm - x_eb_outer_l) < 0.5 and abs(y_mm - y_eb_front_outer) < 0.5)
                or (abs(x_mm - x_eb_outer_r) < 0.5 and abs(y_mm - y_eb_front_outer) < 0.5)
                or (abs(x_mm - x_cl_outer_r) < 0.5 and abs(y_mm - y_cl_front_outer) < 0.5)
            )
            if is_outer_front_corner:
                outer_vert_edges.add(edge)

        # Horizontal top-rim edges around Scribe pocket opening (smooth lead-in for leather folio)
        elif dz < 1e-4 and abs(sp.z * 10.0 - scribe_pocket_h) < 0.5:
            y_mid_mm = ((sp.y + ep.y) / 2.0) * 10.0
            if back_t - 0.5 <= y_mid_mm <= y_scribe_front_inner + 0.5:
                top_rim_edges.add(edge)

    apply_safe_fillet(root_comp, usb_vert_edges, "3 mm", "13_USBC_Slot_Fillets")
    apply_safe_fillet(root_comp, outer_vert_edges, "outer_fillet", "14_Outer_Corner_Fillets")
    apply_safe_chamfer(root_comp, top_rim_edges, "rim_chamfer", "15_Scribe_Rim_LeadIn_Chamfer")


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))

        build_holder(design)

        # Frame the completed model nicely in isometric view
        app.activeViewport.goHome()

        ui.messageBox(
            "Kindle Scribe Nightstand Holder generated successfully!\n\n"
            "• Overall footprint: ~226 x 57.4 x 160 mm (fits Snapmaker U1 270x270x270 mm)\n"
            "• Print flat on the bottom face (Z = 0) with ZERO supports.\n"
            "• Tweak any clearance anytime via Modify -> Change Parameters.",
            "Kindle Scribe Nightstand Holder",
        )
    except Exception:
        if ui:
            ui.messageBox(f"Script failed:\n{traceback.format_exc()}")
