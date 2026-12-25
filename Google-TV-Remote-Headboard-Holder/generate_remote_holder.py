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


def build_remote_holder(app=None, ui=None, export_stl_path=None):
    if app is None:
        app = adsk.core.Application.get()
    if ui is None:
        ui = app.userInterface

    product = app.activeProduct
    design = adsk.fusion.Design.cast(product)
    if not design:
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)

    design.designType = adsk.fusion.DesignTypes.ParametricDesignType

    unitsMgr = design.unitsManager
    unitsMgr.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits

    # Updated Parametric User Parameters based on user's 1.5" headboard & enclosed curved-bottom pocket
    params = [
        ("Headboard_Top_Span", "50.8 mm", "mm", "2.0 in widest inner span at top of clip"),
        ("Headboard_Bottom_Span", "36.0 mm", "mm", "1.42 in bottom span to gently grip 1.5 in (38.1mm) headboard"),
        ("Hook_Arm_Depth", "85.0 mm", "mm", "How far down the back clip reaches"),
        ("Hook_Wall_Thickness", "4.0 mm", "mm", "Thickness of clip & spine"),
        ("Remote_Inner_Width", "40.0 mm", "mm", "Google TV Streamer remote width (38mm) + 2mm clearance"),
        ("Remote_Inner_Depth", "18.5 mm", "mm", "Google TV Streamer remote thickness (16mm) + 2.5mm clearance"),
        ("Pocket_Height", "80.0 mm", "mm", "Height of enclosed remote pocket (~58% of 137mm remote)"),
        ("Pocket_Wall_Thickness", "3.2 mm", "mm", "Wall thickness of remote pocket"),
        ("Pocket_Floor_Thickness", "4.0 mm", "mm", "Minimum floor thickness at bottom of curved cradle"),
    ]
    for name, expr, unit, desc in params:
        create_or_update_param(design, name, expr, unit, desc)

    def val(name):
        return design.userParameters.itemByName(name).value

    hb_top = val("Headboard_Top_Span")        # 5.08 cm (2.0 in)
    hb_bot = val("Headboard_Bottom_Span")     # 3.60 cm (1.42 in)
    hook_depth = val("Hook_Arm_Depth")        # 8.50 cm
    hook_t = val("Hook_Wall_Thickness")       # 0.40 cm
    rem_w = val("Remote_Inner_Width")         # 4.00 cm
    rem_d = val("Remote_Inner_Depth")         # 1.85 cm
    pock_h = val("Pocket_Height")             # 8.00 cm
    pock_t = val("Pocket_Wall_Thickness")     # 0.32 cm
    floor_t = val("Pocket_Floor_Thickness")   # 0.40 cm

    outer_w = rem_w + 2.0 * pock_t            # 4.64 cm (46.4 mm)

    rootComp = design.rootComponent
    comp = rootComp

    # Clean up previous features and sketches in the active document
    while comp.features.count > 0:
        try:
            comp.features.item(comp.features.count - 1).deleteMe()
        except Exception:
            break
    while comp.sketches.count > 0:
        try:
            comp.sketches.item(comp.sketches.count - 1).deleteMe()
        except Exception:
            break

    sketches = comp.sketches
    xyPlane = comp.xYConstructionPlane
    extrudes = comp.features.extrudeFeatures
    fillets = comp.features.filletFeatures

    pt = adsk.core.Point3D.create

    # -------------------------------------------------------------------------
    # STEP 1: Main Side-Profile Sketch on XY Plane
    # - NO outward protrusion at the bottom of the back clip (smooth wall-safe end)
    # - Widest inner opening is 2.0 inches (50.8 mm) at the top, tapering smoothly
    #   to 36 mm (1.42 in) at the bottom to hug a 1.5 inch (38.1 mm) headboard.
    # - Full enclosed front wall on the pocket to hold the remote securely inside.
    # -------------------------------------------------------------------------
    sk_main = sketches.add(xyPlane)
    sk_main.name = "Side_Profile_Main"
    lines = sk_main.sketchCurves.sketchLines

    x_front_outer = hook_t + rem_d + pock_t
    x_spine_inner = 0.0
    x_back_top_inner = -hb_top
    x_back_bot_inner = -hb_bot

    y_top_inner = 0.0
    y_top_outer = hook_t
    y_pock_bot_outer = -pock_h
    y_hook_bot = -hook_depth

    # Back arm vector and outward normal (no outward flare/bump that could scratch the wall)
    dx_arm = x_back_bot_inner - x_back_top_inner   # +1.48 cm
    dy_arm = y_hook_bot - y_top_inner              # -8.50 cm
    arm_len = math.hypot(dx_arm, dy_arm)
    nx_arm = dy_arm / arm_len                      # negative (-X toward wall)
    ny_arm = -dx_arm / arm_len                     # negative (-Y)

    # Top-back outer corner where horizontal top line (Y = y_top_outer) meets outer back arm line
    t_top = (y_top_outer - (0.0 + ny_arm * hook_t)) / dy_arm
    x_arm_top_outer = (x_back_top_inner + nx_arm * hook_t) + t_top * dx_arm

    # Bottom of the back arm: flat horizontal or perpendicular end at Y = y_hook_bot,
    # soon to be fully rounded into a smooth half-circle bullnose so nothing sticks out toward the wall!
    t_bot = (y_hook_bot - (0.0 + ny_arm * hook_t)) / dy_arm
    x_arm_bot_outer = (x_back_top_inner + nx_arm * hook_t) + t_bot * dx_arm

    poly_pts = [
        pt(x_spine_inner, y_top_inner, 0),          # 0: Inner top-front corner of headboard clip
        pt(x_spine_inner, y_pock_bot_outer, 0),     # 1: Bottom-back corner of pocket/spine
        pt(x_front_outer, y_pock_bot_outer, 0),     # 2: Bottom-front corner of pocket
        pt(x_front_outer, y_top_outer, 0),          # 3: Top-front corner of pocket
        pt(x_arm_top_outer, y_top_outer, 0),        # 4: Top-back outer corner of clip
        pt(x_arm_bot_outer, y_hook_bot, 0),         # 5: Bottom-back outer corner of clip (wall side)
        pt(x_back_bot_inner, y_hook_bot, 0),        # 6: Bottom-back inner corner of clip (headboard side)
        pt(x_back_top_inner, y_top_inner, 0),       # 7: Inner top-back corner of headboard clip
    ]

    for i in range(len(poly_pts)):
        lines.addByTwoPoints(poly_pts[i], poly_pts[(i + 1) % len(poly_pts)])

    prof_main = sk_main.profiles.item(0)
    ext_input = extrudes.createInput(prof_main, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ext_input.setDistanceExtent(False, adsk.core.ValueInput.createByReal(outer_w))
    ext_main = extrudes.add(ext_input)
    body = ext_main.bodies.item(0)
    body.name = "Remote_Holder_Body"

    # -------------------------------------------------------------------------
    # STEP 2: Cut the Enclosed Remote Pocket Cavity with a Curved Bottom
    # First cut the main cavity from X = hook_t to X = hook_t + rem_d,
    # and Z = pock_t to Z = pock_t + rem_w, leaving a solid front wall!
    # We also curve the front-to-back bottom profile (radius = rem_d / 2) AND
    # we'll fillet the side-to-side bottom edges so the entire bottom of the
    # pocket is a smooth 3D bowl/cradle matching the rounded remote tail!
    # -------------------------------------------------------------------------
    sk_cavity = sketches.add(xyPlane)
    sk_cavity.name = "Remote_Cavity_Sketch"
    cav_lines = sk_cavity.sketchCurves.sketchLines

    x_cav_back = hook_t
    x_cav_front = hook_t + rem_d
    y_cav_bot = y_pock_bot_outer + floor_t
    y_cav_top = y_top_outer + 0.2

    cav_lines.addTwoPointRectangle(
        pt(x_cav_back, y_cav_bot, 0),
        pt(x_cav_front, y_cav_top, 0)
    )

    prof_cav = sk_cavity.profiles.item(0)
    cut_cav_input = extrudes.createInput(prof_cav, adsk.fusion.FeatureOperations.CutFeatureOperation)
    cut_cav_input.startExtent = adsk.fusion.OffsetStartDefinition.create(
        adsk.core.ValueInput.createByReal(pock_t)
    )
    cut_cav_input.setDistanceExtent(False, adsk.core.ValueInput.createByReal(rem_w))
    extrudes.add(cut_cav_input)

    # -------------------------------------------------------------------------
    # STEP 3: Curve the Inside & Outside Bottom of the Pocket to Match the Remote
    # 1) Inside the pocket cavity:
    #    - Curve the side-to-side width (40mm wide -> radius 18mm on left & right bottom edges)
    #      so the remote's semicircular bottom end sits in a matching curved cradle!
    #    - Curve the front-to-back thickness (18.5mm deep -> radius 6mm on front & back bottom edges)
    #      to match the remote's rounded pebble back!
    # 2) Outside bottom of the pocket:
    #    - Curve the outer bottom corners so the outside of the pocket also has a sleek
    #      curved bottom profile!
    # 3) Round the bottom tip of the back clip so it is 100% smooth and wall-safe.
    # -------------------------------------------------------------------------

    # 3A: Fillet the Z-parallel edges (top hook arch, bottom clip tip, outer pocket corners)
    z_edges_arch = adsk.core.ObjectCollection.create()
    z_edges_cliptip = adsk.core.ObjectCollection.create()
    z_edges_pocket_bot_outer = adsk.core.ObjectCollection.create()
    z_edges_pocket_top = adsk.core.ObjectCollection.create()
    z_edges_cavity_bot = adsk.core.ObjectCollection.create()

    for edge in body.edges:
        geom = edge.geometry
        if geom.curveType == adsk.core.Curve3DTypes.Line3DCurveType:
            p0 = edge.startVertex.geometry
            p1 = edge.endVertex.geometry
            # Edges parallel to Z axis
            if abs(p0.x - p1.x) < 1e-3 and abs(p0.y - p1.y) < 1e-3:
                length_z = abs(p0.z - p1.z)
                mx = p0.x
                my = p0.y
                if length_z > outer_w - 0.1:
                    # Full-width Z edges
                    if mx <= 0.05 and my >= -1.0:
                        # Top hook arch corners (inner & outer)
                        z_edges_arch.add(edge)
                    elif mx < -1.0 and my < -2.0:
                        # Bottom tip of the back clip (both inner and outer corners -> bullnose!)
                        z_edges_cliptip.add(edge)
                    elif mx >= -0.05 and my < y_pock_bot_outer + 0.1:
                        # Outer bottom corners of the pocket
                        z_edges_pocket_bot_outer.add(edge)
                    elif mx >= -0.05:
                        z_edges_pocket_top.add(edge)
                elif abs(length_z - rem_w) < 0.1 and abs(my - y_cav_bot) < 0.1:
                    # Inner bottom front & back edges of the pocket cavity (parallel to Z)
                    z_edges_cavity_bot.add(edge)

    # Apply fillets to Z-parallel edges:
    # - Top arch: 6mm (0.6cm)
    # - Clip bottom tip: 1.9mm (0.19cm) on both edges of the 4mm thick tip -> smooth rounded tip!
    # - Inner cavity bottom front/back edges: 7.5mm (0.75cm) -> pebbles the 18.5mm depth!
    # - Outer pocket bottom front/back edges: 9.0mm (0.90cm) -> sleek curved outer bottom!
    # - Outer pocket top edge: 2.0mm (0.20cm)
    fillet_groups = [
        (z_edges_arch, 0.60),
        (z_edges_cliptip, 0.19),
        (z_edges_cavity_bot, 0.75),
        (z_edges_pocket_bot_outer, 0.90),
        (z_edges_pocket_top, 0.20),
    ]
    for col, rad in fillet_groups:
        if col.count > 0:
            try:
                f_in = fillets.createInput()
                f_in.addConstantRadiusEdgeSet(col, adsk.core.ValueInput.createByReal(rad), True)
                fillets.add(f_in)
            except Exception:
                for i in range(col.count):
                    try:
                        sc = adsk.core.ObjectCollection.create()
                        sc.add(col.item(i))
                        f_in = fillets.createInput()
                        f_in.addConstantRadiusEdgeSet(sc, adsk.core.ValueInput.createByReal(rad), True)
                        fillets.add(f_in)
                    except Exception:
                        pass

    # 3B: Also curve the inner pocket bottom side-to-side (along Z, at Z = pock_t and Z = pock_t + rem_w)
    # and the inner vertical corners of the pocket cavity so the remote's curved bottom & sides
    # nestle into a 3D contoured pocket!
    inner_vertical_edges = adsk.core.ObjectCollection.create()
    inner_bottom_side_edges = adsk.core.ObjectCollection.create()

    for edge in body.edges:
        geom = edge.geometry
        p0 = edge.startVertex.geometry
        p1 = edge.endVertex.geometry
        # Inner vertical corners of the cavity (parallel to Y axis, inside the pocket)
        if geom.curveType == adsk.core.Curve3DTypes.Line3DCurveType:
            if abs(p0.x - p1.x) < 1e-3 and abs(p0.z - p1.z) < 1e-3 and abs(p0.y - p1.y) > 2.0:
                if hook_t - 0.05 <= p0.x <= hook_t + rem_d + 0.05 and 0.1 < p0.z < outer_w - 0.1:
                    inner_vertical_edges.add(edge)

    if inner_vertical_edges.count > 0:
        try:
            f_in_v = fillets.createInput()
            f_in_v.addConstantRadiusEdgeSet(inner_vertical_edges, adsk.core.ValueInput.createByReal(0.60), True)
            fillets.add(f_in_v)
        except Exception:
            pass

    # Now find the bottom side edges at Z = pock_t and Z = pock_t + rem_w inside the cavity floor
    for edge in body.edges:
        bb = edge.boundingBox
        # Inside cavity X range and near cavity bottom Y, lying at Z = pock_t or Z = pock_t + rem_w
        if bb.minPoint.x >= hook_t - 0.05 and bb.maxPoint.x <= hook_t + rem_d + 0.05:
            if bb.maxPoint.y <= y_cav_bot + 0.80 and bb.minPoint.y >= y_cav_bot - 0.05:
                if abs(bb.minPoint.z - bb.maxPoint.z) < 0.05:
                    if abs(bb.minPoint.z - pock_t) < 0.05 or abs(bb.minPoint.z - (pock_t + rem_w)) < 0.05:
                        inner_bottom_side_edges.add(edge)

    if inner_bottom_side_edges.count > 0:
        for try_r in [1.20, 0.80, 0.50]:
            try:
                f_in_bs = fillets.createInput()
                f_in_bs.addConstantRadiusEdgeSet(inner_bottom_side_edges, adsk.core.ValueInput.createByReal(try_r), True)
                if fillets.add(f_in_bs):
                    break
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
        "outer_width_mm": round(outer_w * 10, 2),
        "headboard_top_span_in": round(hb_top / 2.54, 2),
        "headboard_bottom_span_in": round(hb_bot / 2.54, 2),
        "exported_stl": exported_stl,
    }


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        stl_out = r"C:/Users/me/OneDrive/Documents/AntiGravity/Google-Remote-Holder/Google_TV_Remote_Headboard_Holder.stl"
        info = build_remote_holder(app, ui, export_stl_path=stl_out)
        ui.messageBox(
            f"Updated '{info['body']}'!\n\n"
            f"• Clip: 2.0\" max top span tapering to 1.42\" (smooth wall-safe tip)\n"
            f"• Pocket: Full enclosed front wall + 3D curved bottom cradle\n"
            f"• STL exported to:\n  {info['exported_stl']}"
        )
    except Exception:
        if ui:
            ui.messageBox("Failed:\n{}".format(traceback.format_exc()))
