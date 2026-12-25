import adsk.core
import adsk.fusion
import traceback
import math


def create_or_update_param(design, name, value_expr, units, comment):
    user_params = design.userParameters
    existing = user_params.itemByName(name)
    if existing:
        existing.expression = value_expr
        return existing
    else:
        val_input = adsk.core.ValueInput.createByString(value_expr)
        return user_params.add(name, val_input, units, comment)


def add_ellipse_sketch(comp, plane, half_x_cm, half_y_cm, name=None):
    """Creates a sketch on `plane` with a single centered ellipse (single closed profile)."""
    sk = comp.sketches.add(plane)
    if name:
        sk.name = name
    center = adsk.core.Point3D.create(0, 0, 0)
    if half_y_cm >= half_x_cm:
        major_pt = adsk.core.Point3D.create(0, half_y_cm, 0)
        minor_pt = adsk.core.Point3D.create(half_x_cm, 0, 0)
    else:
        major_pt = adsk.core.Point3D.create(half_x_cm, 0, 0)
        minor_pt = adsk.core.Point3D.create(0, half_y_cm, 0)
    sk.sketchCurves.sketchEllipses.add(center, major_pt, minor_pt)
    return sk


def add_sector_wedge_sketch(comp, plane, r_in_cm, r_out_cm, deg_start, deg_end, name=None):
    """Creates a single closed 4-sided radial sector polygon between deg_start and deg_end."""
    sk = comp.sketches.add(plane)
    if name:
        sk.name = name
    a0 = math.radians(deg_start)
    a1 = math.radians(deg_end)
    am = 0.5 * (a0 + a1)
    # Expand outer radius slightly at midpoint to ensure full coverage of curved arc
    r_out_eff = r_out_cm / max(0.5, math.cos(0.5 * (a1 - a0)))

    pts = [
        adsk.core.Point3D.create(r_in_cm * math.cos(a0), r_in_cm * math.sin(a0), 0),
        adsk.core.Point3D.create(r_out_eff * math.cos(a0), r_out_eff * math.sin(a0), 0),
        adsk.core.Point3D.create(r_out_eff * math.cos(a1), r_out_eff * math.sin(a1), 0),
        adsk.core.Point3D.create(r_in_cm * math.cos(a1), r_in_cm * math.sin(a1), 0),
    ]
    lines = sk.sketchCurves.sketchLines
    for i in range(4):
        lines.addByTwoPoints(pts[i], pts[(i + 1) % 4])
    return sk


def offset_xy_plane(comp, z_cm, name=None):
    planes = comp.constructionPlanes
    p_in = planes.createInput()
    p_in.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(z_cm))
    pl = planes.add(p_in)
    if name:
        pl.name = name
    return pl


def extrude_single_profile(comp, sketch, dist_cm, operation):
    extrudes = comp.features.extrudeFeatures
    prof = sketch.profiles.item(0)
    ext_in = extrudes.createInput(prof, operation)
    ext_in.setDistanceExtent(False, adsk.core.ValueInput.createByReal(dist_cm))
    return extrudes.add(ext_in)


def loft_two_sketches(comp, sk1, sk2, operation):
    lofts = comp.features.loftFeatures
    loft_in = lofts.createInput(operation)
    loft_in.loftSections.add(sk1.profiles.item(0))
    loft_in.loftSections.add(sk2.profiles.item(0))
    loft_in.isSolid = True
    return lofts.add(loft_in)


def build_earpad_adapter(app=None, ui=None, export_stl_path=None):
    if app is None:
        app = adsk.core.Application.get()
    if ui is None:
        ui = app.userInterface

    product = app.activeProduct
    design = adsk.fusion.Design.cast(product)
    if not design:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)

    design.designType = adsk.fusion.DesignTypes.ParametricDesignType

    unitsMgr = design.unitsManager
    unitsMgr.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits

    # Updated Parametric User Parameters:
    # - 68.0 x 63.5 mm Starkey oval (+0.4 mm slip-fit clearance = 68.4 x 63.9 mm)
    # - Easy-snap 4 narrow spring tabs (8mm wide, 1.5mm thick, 0.65mm gentle two-way bump)
    # - 1.6mm low non-snapping centering cradle rim
    params = [
        ("Pad_Outer_Length", "102.0 mm", "mm", "SOULWIT HyperX Cloud earpad mounting flange outer height (Y)"),
        ("Pad_Outer_Width", "82.0 mm", "mm", "SOULWIT HyperX Cloud earpad mounting flange outer width (X)"),
        ("Flange_Thickness", "2.0 mm", "mm", "Bottom earpad flange thickness (print bed side)"),
        ("Groove_Depth", "4.5 mm", "mm", "Radial undercut depth for SOULWIT earpad mounting lip"),
        ("Groove_Height", "2.8 mm", "mm", "Axial height of the earpad lip retention groove"),
        ("Keeper_Thickness", "1.8 mm", "mm", "Upper 45-deg keeper rim & structural baffle thickness"),
        ("Headset_Length", "68.4 mm", "mm", "Starkey SM5400 oval length (68.0mm measured + 0.4mm clearance)"),
        ("Headset_Width", "63.9 mm", "mm", "Starkey SM5400 oval width (63.5mm measured + 0.4mm clearance)"),
        ("Headset_Rim_Thickness", "3.8 mm", "mm", "Starkey SM5400 earcup rim thickness under snap bump"),
        ("Cradle_Rim_Height", "1.6 mm", "mm", "Height of passive non-snapping centering lip around earcup"),
        ("Clip_Wall_Thickness", "1.5 mm", "mm", "Thin 1.5mm flexible cantilever wall for easy clip on/off"),
        ("Clip_Snap_Overhang", "0.65 mm", "mm", "Gentle 0.65mm snap bump depth for easy hand installation/removal"),
        ("Clip_Head_Height", "2.7 mm", "mm", "Height of snap bump + angled finger-release lead-in ramp"),
        ("Clip_Tab_Angle_Deg", "14.0 deg", "deg", "Angular width of each of the 4 narrow spring tabs (~8mm arc)"),
        ("Acoustic_Bore_Length", "56.0 mm", "mm", "Central oval acoustic sound opening length (Y)"),
        ("Acoustic_Bore_Width", "51.5 mm", "mm", "Central oval acoustic sound opening width (X)"),
    ]
    for name, expr, unit, desc in params:
        create_or_update_param(design, name, expr, unit, desc)

    def val(name):
        return design.userParameters.itemByName(name).value

    # Values in Fusion internal units (cm for lengths, radians for angles)
    pad_len = val("Pad_Outer_Length")
    pad_wid = val("Pad_Outer_Width")
    flange_t = val("Flange_Thickness")
    groove_d = val("Groove_Depth")
    groove_h = val("Groove_Height")
    keeper_t = val("Keeper_Thickness")

    hs_len = val("Headset_Length")
    hs_wid = val("Headset_Width")
    rim_t = val("Headset_Rim_Thickness")
    cradle_h = val("Cradle_Rim_Height")
    clip_w = val("Clip_Wall_Thickness")
    snap_ov = val("Clip_Snap_Overhang")
    clip_head_h = val("Clip_Head_Height")
    tab_deg = math.degrees(val("Clip_Tab_Angle_Deg"))

    bore_len = val("Acoustic_Bore_Length")
    bore_wid = val("Acoustic_Bore_Width")

    rootComp = design.rootComponent

    # Remove previous adapter occurrence if re-running
    for occ in list(rootComp.occurrences):
        if occ.component.name.startswith("Starkey_HyperX_Adapter"):
            occ.deleteMe()

    occ = rootComp.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = "Starkey_HyperX_Adapter"

    # Key Z elevations (cm)
    # Gentle 1.5 mm vertical release ramp (z4 -> z5) so pulling the clip off is smooth
    release_ramp_h = min(0.15, rim_t * 0.45)
    z0 = 0.0
    z1 = flange_t
    z2 = z1 + groove_h
    z3 = z2 + keeper_t
    z_cradle = z3 + cradle_h
    z4 = z3 + (rim_t - release_ramp_h)
    z5 = z3 + rim_t
    barb_flat = 0.05  # 0.5 mm smooth crest at snap bump
    z6 = z5 + barb_flat
    z7 = z3 + rim_t + clip_head_h

    p0 = comp.xYConstructionPlane
    p1 = offset_xy_plane(comp, z1, "Plane_Groove_Bottom")
    p2 = offset_xy_plane(comp, z2, "Plane_Groove_Top")
    p3 = offset_xy_plane(comp, z3, "Plane_Headset_Deck")
    p_cradle = offset_xy_plane(comp, z_cradle, "Plane_Cradle_Top")
    p4 = offset_xy_plane(comp, z4, "Plane_Bump_Ramp_Start")
    p5 = offset_xy_plane(comp, z5, "Plane_Bump_Crest_Low")
    p6 = offset_xy_plane(comp, z6, "Plane_Bump_Crest_High")
    p7 = offset_xy_plane(comp, z7, "Plane_Clip_Top")

    # 1. Base Earpad Mounting Flange (Z = 0 -> z1, 102 x 82 mm)
    sk_flange = add_ellipse_sketch(comp, p0, pad_wid / 2.0, pad_len / 2.0, "Sketch_Pad_Flange")
    ext_flange = extrude_single_profile(
        comp, sk_flange, flange_t, adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    )
    body = ext_flange.bodies.item(0)
    body.name = "Starkey_SM5400_to_HyperX_Adapter"

    # 2. Earpad Lip Retention Groove Neck (Z = z1 -> z2, 93 x 73 mm)
    groove_rx = (pad_wid / 2.0) - groove_d
    groove_ry = (pad_len / 2.0) - groove_d
    sk_groove = add_ellipse_sketch(comp, p1, groove_rx, groove_ry, "Sketch_Lip_Groove")
    extrude_single_profile(
        comp, sk_groove, groove_h, adsk.fusion.FeatureOperations.JoinFeatureOperation
    )

    # 3. Upper 45-deg Keeper Rim & Baffle Deck (Z = z2 -> z3, 93x73 -> 96.6x76.6 mm)
    keeper_rx = groove_rx + keeper_t
    keeper_ry = groove_ry + keeper_t
    sk_keeper_bot = add_ellipse_sketch(comp, p2, groove_rx, groove_ry, "Sketch_Keeper_Bottom")
    sk_keeper_top = add_ellipse_sketch(comp, p3, keeper_rx, keeper_ry, "Sketch_Keeper_Top")
    loft_two_sketches(
        comp, sk_keeper_bot, sk_keeper_top, adsk.fusion.FeatureOperations.JoinFeatureOperation
    )

    # 4. Clip & Cradle Outer Wall (Z = z3 -> z7)
    clip_out_rx = (hs_wid / 2.0) + clip_w
    clip_out_ry = (hs_len / 2.0) + clip_w
    sk_clip_outer = add_ellipse_sketch(comp, p3, clip_out_rx, clip_out_ry, "Sketch_Clip_Outer")
    extrude_single_profile(
        comp, sk_clip_outer, (z7 - z3), adsk.fusion.FeatureOperations.JoinFeatureOperation
    )

    # 5. Cut Starkey SM5400 68.4 x 63.9 mm Pocket & Gentle 0.65 mm Snap Bump (Z = z3 -> z7)
    hs_rx = hs_wid / 2.0
    hs_ry = hs_len / 2.0
    barb_rx = hs_rx - snap_ov
    barb_ry = hs_ry - snap_ov
    lead_rx = hs_rx + 0.08  # +0.8 mm outward finger-release & entry funnel flare
    lead_ry = hs_ry + 0.08

    # 5a. Vertical pocket wall from deck (z3) to start of gentle release ramp (z4)
    sk_pocket = add_ellipse_sketch(comp, p3, hs_rx, hs_ry, "Sketch_Headset_Pocket")
    extrude_single_profile(
        comp, sk_pocket, (z4 - z3), adsk.fusion.FeatureOperations.CutFeatureOperation
    )

    # 5b. Gentle 23-deg release ramp into 0.65 mm snap bump (z4 -> z5)
    sk_ramp_start = add_ellipse_sketch(comp, p4, hs_rx, hs_ry, "Sketch_Bump_Ramp_Start")
    sk_barb_low = add_ellipse_sketch(comp, p5, barb_rx, barb_ry, "Sketch_Bump_Low")
    loft_two_sketches(
        comp, sk_ramp_start, sk_barb_low, adsk.fusion.FeatureOperations.CutFeatureOperation
    )

    # 5c. Snap bump crest (z5 -> z6)
    sk_barb_flat = add_ellipse_sketch(comp, p5, barb_rx, barb_ry, "Sketch_Bump_Flat")
    extrude_single_profile(
        comp, sk_barb_flat, (z6 - z5), adsk.fusion.FeatureOperations.CutFeatureOperation
    )

    # 5d. Upper entry ramp & finger-release flare (z6 -> z7)
    sk_barb_high = add_ellipse_sketch(comp, p6, barb_rx, barb_ry, "Sketch_Bump_High")
    sk_lead_top = add_ellipse_sketch(comp, p7, lead_rx, lead_ry, "Sketch_Clip_Lead_In")
    loft_two_sketches(
        comp, sk_barb_high, sk_lead_top, adsk.fusion.FeatureOperations.CutFeatureOperation
    )

    # 6. Central Acoustic Bore (Z = 0 -> z4, 56.0 x 51.5 mm oval)
    sk_bore = add_ellipse_sketch(comp, p0, bore_wid / 2.0, bore_len / 2.0, "Sketch_Acoustic_Bore")
    extrude_single_profile(
        comp, sk_bore, z4 + 0.1, adsk.fusion.FeatureOperations.CutFeatureOperation
    )

    # 7. Sculpt 4 Narrow Easy-Flex Spring Tabs (at 26, 154, 206, 334 deg) + 1.6mm Centering Cradle
    half_tab = tab_deg / 2.0     # 7.0 deg (~8.0 mm tab width)
    relief_deg = 6.0             # 6.0 deg (~3.5 mm full-depth flex relief slot on each side of tab)
    tab_centers = [26.0, 154.0, 206.0, 334.0]

    r_in_cut = min(bore_wid, bore_len) * 0.4
    r_out_cut = max(hs_len, hs_wid) * 0.65
    full_cut_h = (z7 - z3) + 0.2
    upper_cut_h = (z7 - z_cradle) + 0.2

    # 7a. Full-depth cuts down to Z = z3 (6.6 mm deck):
    # - Top (62..118 deg) & Bottom (242..298 deg) clearance for yoke, mic boom & cable
    # - 8 Flex relief slots immediately flanking each of the 4 spring tabs so each tab flexes from its base
    full_depth_sectors = [
        (62.0, 118.0, "Cut_Top_Yoke_Clearance"),
        (242.0, 298.0, "Cut_Bottom_Cable_Clearance"),
    ]
    for idx, tc in enumerate(tab_centers):
        full_depth_sectors.append((tc - half_tab - relief_deg, tc - half_tab, f"Cut_Relief_Low_{idx+1}"))
        full_depth_sectors.append((tc + half_tab, tc + half_tab + relief_deg, f"Cut_Relief_High_{idx+1}"))

    for a0, a1, sname in full_depth_sectors:
        sk_sec = add_sector_wedge_sketch(comp, p3, r_in_cut, r_out_cut, a0, a1, sname)
        extrude_single_profile(
            comp, sk_sec, full_cut_h, adsk.fusion.FeatureOperations.CutFeatureOperation
        )

    # 7b. Trim passive centering cradle segments down to Z = z_cradle (1.6 mm tall, non-snapping):
    # Everything between the 4 spring tabs (and outside top/bottom cutouts) becomes a 1.6 mm alignment lip
    cradle_trim_sectors = [
        (-26.0 + half_tab + relief_deg, 26.0 - half_tab - relief_deg, "Trim_Right_Mid_Cradle"),
        (26.0 + half_tab + relief_deg, 62.0, "Trim_TopRight_Cradle"),
        (118.0, 154.0 - half_tab - relief_deg, "Trim_TopLeft_Cradle"),
        (154.0 + half_tab + relief_deg, 206.0 - half_tab - relief_deg, "Trim_Left_Mid_Cradle"),
        (206.0 + half_tab + relief_deg, 242.0, "Trim_BotLeft_Cradle"),
        (298.0, 334.0 - half_tab - relief_deg, "Trim_BotRight_Cradle"),
    ]
    for a0, a1, sname in cradle_trim_sectors:
        sk_trim = add_sector_wedge_sketch(comp, p_cradle, r_in_cut, r_out_cut, a0, a1, sname)
        extrude_single_profile(
            comp, sk_trim, upper_cut_h, adsk.fusion.FeatureOperations.CutFeatureOperation
        )

    # Apply dark matte appearance if available
    try:
        lib = app.materialLibraries.itemByName("Fusion 360 Appearance Library")
        if lib:
            appear = lib.appearances.itemByName("Plastic - Matte (Black)")
            if appear:
                body.appearance = appear
    except Exception:
        pass

    app.activeViewport.fit()

    exported_stl = None
    if export_stl_path:
        exportMgr = design.exportManager
        stlOptions = exportMgr.createSTLExportOptions(comp, export_stl_path)
        stlOptions.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        stlOptions.isBinaryFormat = True
        exportMgr.execute(stlOptions)
        exported_stl = export_stl_path

    return {
        "component": comp.name,
        "body": body.name,
        "pad_outer_mm": f"{round(pad_len * 10, 1)} x {round(pad_wid * 10, 1)} mm",
        "headset_seat_mm": f"{round(hs_len * 10, 1)} x {round(hs_wid * 10, 1)} mm",
        "total_height_mm": round(z7 * 10, 2),
        "exported_stl": exported_stl,
    }


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        stl_out = r"C:/Users/me/OneDrive/Documents/AntiGravity/Fusion360/Starkey_SM5400_to_HyperX_Earpad_Adapter.stl"
        info = build_earpad_adapter(app, ui, export_stl_path=stl_out)
        ui.messageBox(
            f"Updated '{info['body']}'!\n\n"
            f"• Starkey Oval Seat: {info['headset_seat_mm']} (fits 68.0 x 63.5 mm oval)\n"
            f"• Easy-Flex Clips: 4 narrow 8mm spring tabs (1.5mm wall, gentle 0.65mm snap bump) + 1.6mm centering cradle\n"
            f"• SOULWIT HyperX Flange: {info['pad_outer_mm']} with 4.5 mm undercut lip channel\n"
            f"• STL exported to:\n  {info['exported_stl']}"
        )
    except Exception:
        if ui:
            ui.messageBox("Failed:\n{}".format(traceback.format_exc()))
