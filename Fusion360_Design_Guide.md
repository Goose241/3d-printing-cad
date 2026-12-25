# Kindle Scribe Nightstand Holder — Fusion 360 Blueprint & Build Guide

A 100% support-free, parametric 3D-printable organizer designed to mount with **Command Strips or 3M VHB tape** onto the **right side of a nightstand (facing the left side of the bed)**.

## Target Devices & Fit Summary

| Item | Real-World Dimensions | Holder Pocket (Inner) | Notes |
|---|---|---|---|
| **Kindle Scribe Colorsoft (11") + Premium Leather Folio** | ~194 × 248 × 11.5 mm (+ ~11 mm pen in folio loop) | **208.0 × 15.0 mm**, 145 mm tall | Leaves ~100 mm exposed at top; centered **44 × 13 mm bottom USB-C pass-through** |
| **Kindle Click (Bluetooth Page Turner)** | 111.8 × 34.5 × 11.2 mm (4.4" × 1.36" × 0.44") | **37.0 × 14.5 mm**, 70 mm deep (raised floor at Z=35 mm) | ~42 mm exposed at top + front U-scoop for grab-by-feel |
| **Jabra Bluetooth Earbuds Case** | ~64–70 × 24–29 × 35–47 mm (Elite 2/3/4/7/8/10) | **74.0 × 32.0 mm**, 35 mm deep (raised floor at Z=65 mm) | Fits all Jabra Elite cases + wide front U-scoop |
| **USB-C Cable Parking Clip** | Standard USB-C cord (~3.5–4.0 mm) | **Ø6.5 mm hole + 4.2 mm slit** | On the **left (headboard/wall) side** so unplugged cord never drops behind the nightstand |

- **Overall Print Dimensions**: **226.4 mm (X) × 57.4 mm (Y) × 160.0 mm (Z)**
- **Snapmaker U1 Build Volume**: **270 × 270 × 270 mm** — prints in **one piece**, flat on `Z = 0`, **zero supports**.

---

## Layout Overview (Facing the Holder from the Bed)

```
  (Wall / Headboard Side -X)                   (Foot of Bed Side +X)

                    |<----------- 214.4 mm ----------->|
                    +----------------------------------+  Z = 160 mm (Backplate top)
                    |      Flat Mounting Backplate     |
                    +----------------------------------+  Z = 145 mm (Scribe rim)
                    |                                  |
                    |     KINDLE SCRIBE POCKET         |
                    |     (Inner: 208 x 15 mm)         |
                    |                                  |
                    |     +--------------+-------+     |  Z = 105 mm (Click rim)
                    |     | JABRA BUDS   | CLICK |     |  Z = 100 mm (Buds rim)
                    |     |   \______/   |  \_/  |     |  <- Front U-shaped finger scoops
                    |     | (Floor Z=65) |       |     |
                    |     |              | (Z=35)|     |
          +---------+     |              |       |     |
    Cable | (o) <-- |     |              |       |     |  Z = 12 mm (Cable clip)
    Clip  +---------+-----+------+-------+-------+-----+  Z = 0 mm  (Flat print bed)
                                 | USB-C |
                                 | 44x13 |  <-- Bottom pass-through slot
```

**Top-Down Cross-Section (XY Plane):**
```
  Y = 0.0   +==========================================+  <- Flat backplate (Command Strips / VHB)
  Y = 4.0   |            Backplate (4.0 mm)            |
            |  +------------------------------------+  |
            |  |    Kindle Scribe (208 x 15 mm)     |  |  <- Heavy mass tight to nightstand wall
            |  |          [ USB-C 44x13 ]           |  |
  Y = 19.0  |  +------------------------------------+  |
  Y = 22.2  +=========+--------------------+----+======+  <- 3.2 mm divider wall
                      |  Jabra Earbuds     |    |
                      |  (74.0 x 32.0 mm)  | Cl |  <- Kindle Click (37.0 x 14.5 mm)
  Y = 39.9            |                    +----+
  Y = 57.4            +--------------------+
```

---

## Option A: Auto-Build Instantly with the Fusion 360 Python Script

The companion script is ready to run at:
`KindleScribeNightstandHolder/KindleScribeNightstandHolder.py`

1. Open **Autodesk Fusion 360**.
2. Go to the **Utilities** tab → click **Scripts and Add-Ins** (shortcut: `Shift + S`).
3. Under the **Scripts** tab, click the green **`+`** icon next to **My Scripts**.
4. Browse to and select the folder **`KindleScribeNightstandHolder`** inside your `3D Print` workspace.
5. Select **`KindleScribeNightstandHolder`** in the list and click **Run**.
6. Wait ~2–3 seconds — a new parametric Fusion document will open with the full timeline, named sketches, extrusions, finger scoops, cable clip, fillets, and chamfers.
7. To fine-tune any clearance after measuring your exact Jabra case or folio:
   - Go to **Solid → Modify → Change Parameters** (`fx` icon).
   - Edit any value (e.g., set `scribe_slot_w` to `198 mm` if she does not store the pen in the folio loop, or tighten `earbuds_slot_w` to match her exact Jabra case).
8. To export for the Snapmaker U1:
   - Right-click **`Kindle_Scribe_Nightstand_Holder`** under **Bodies** in the Browser → **Save As Mesh** → choose **3MF** (or STL, Refinement: High) → open in your Snapmaker slicer.

---

## Option B: Step-by-Step Manual Modeling Guide in Fusion 360

Follow these exact steps if you want to build or customize the design manually from scratch.

### Step 1 — Set Up User Parameters (`Modify → Change Parameters`)
Create these millimeter (`mm`) parameters before sketching:

| Parameter | Expression | Purpose |
|---|---|---|
| `wall_t` | `3.2 mm` | Outer walls & dividers |
| `back_t` | `4.0 mm` | Rear adhesive mounting plate |
| `floor_t` | `4.0 mm` | Scribe pocket bottom floor |
| `scribe_slot_w` | `208 mm` | Scribe + leather folio + pen loop clearance |
| `scribe_slot_d` | `15 mm` | Scribe + leather folio thickness + clearance |
| `scribe_pocket_h` | `145 mm` | Scribe pocket height |
| `backplate_extra_h` | `15 mm` | Extra height on backplate for adhesive area & lead-in |
| `usb_slot_w` | `44 mm` | Bottom USB-C slot width |
| `usb_slot_d` | `13 mm` | Bottom USB-C slot depth |
| `click_slot_w` | `37 mm` | Kindle Click inner width |
| `click_slot_d` | `14.5 mm` | Kindle Click inner depth |
| `click_floor_z` | `35 mm` | Click elevated floor height |
| `click_pocket_h` | `70 mm` | Click pocket wall height above its floor |
| `earbuds_slot_w` | `74 mm` | Jabra case inner width |
| `earbuds_slot_d` | `32 mm` | Jabra case inner depth |
| `earbuds_floor_z` | `65 mm` | Earbuds elevated floor height |
| `earbuds_pocket_h` | `35 mm` | Earbuds pocket wall height above its floor |
| `outer_fillet` | `3 mm` | Exterior corner radius |
| `rim_chamfer` | `0.8 mm` | Top Scribe rim chamfer |

### Step 2 — Rear Backplate
1. **Create Sketch** on the **XY Plane** (`Z = 0`).
2. Draw a rectangle centered horizontally on the origin, with its bottom edge coincident with the X-axis (`Y = 0`):
   - Width: `scribe_slot_w + 2 * wall_t` (`214.4 mm`)
   - Height (Y): `back_t` (`4.0 mm`)
3. **Extrude** (`New Body`) upward (`+Z`) by `scribe_pocket_h + backplate_extra_h` (`160 mm`).

### Step 3 — Scribe Outer Pocket Block
1. **Create Sketch** on the **XY Plane**.
2. Draw a rectangle centered on X, bottom edge at `Y = 0`:
   - Width: `scribe_slot_w + 2 * wall_t` (`214.4 mm`)
   - Depth (Y): `back_t + scribe_slot_d + wall_t` (`22.2 mm`)
3. **Extrude** (`Join`) upward by `scribe_pocket_h` (`145 mm`).

### Step 4 — Scribe Inner Pocket Cavity
1. **Construct → Offset Plane** from **XY Plane** upward by `floor_t` (`4.0 mm`).
2. **Create Sketch** on that plane and draw a centered rectangle:
   - Width: `scribe_slot_w` (`208 mm`)
   - Depth (Y): `scribe_slot_d` (`15 mm`), bottom edge at `Y = back_t` (`4.0 mm`).
3. **Extrude** (`Cut`) upward through the top (`scribe_pocket_h + 10 mm`).

### Step 5 — Scribe Bottom USB-C Pass-Through Slot
1. **Create Sketch** on the **XY Plane** (`Z = 0`).
2. Draw a centered **Center-to-Center Slot** (or rectangle + 3 mm corner fillets) centered at `X = 0`, `Y = back_t + scribe_slot_d / 2` (`11.5 mm`):
   - Width: `usb_slot_w` (`44 mm`)
   - Depth: `usb_slot_d` (`13 mm`)
3. **Extrude** (`Cut`) upward by `floor_t + 2 mm`.

### Step 6 — Front Jabra Earbuds Outer Pod (Left Side)
1. **Create Sketch** on the **XY Plane**.
2. Draw a rectangle starting at `Y = back_t + scribe_slot_d` (`19.0 mm`, overlapping the divider wall for a clean join):
   - Left edge distance from Origin (`-X`): `(earbuds_slot_w + click_slot_w + 3 * wall_t) / 2` (`60.3 mm`)
   - Width: `earbuds_slot_w + 2 * wall_t` (`80.4 mm`)
   - Depth (Y): `earbuds_slot_d + 2 * wall_t` (`38.4 mm`)
3. **Extrude** (`Join`) upward by `earbuds_floor_z + earbuds_pocket_h` (`100 mm`).

### Step 7 — Front Kindle Click Outer Pod (Right Side)
1. **Create Sketch** on the **XY Plane**.
2. Draw a rectangle sharing the middle divider wall with the Earbuds pod:
   - Left edge distance from Origin (`+X`): `(earbuds_slot_w - click_slot_w - wall_t) / 2` (`16.9 mm`)
   - Width: `click_slot_w + 2 * wall_t` (`43.4 mm`)
   - Depth (Y): `click_slot_d + 2 * wall_t` (`20.9 mm`), starting at `Y = back_t + scribe_slot_d` (`19.0 mm`)
3. **Extrude** (`Join`) upward by `click_floor_z + click_pocket_h` (`105 mm`).

### Step 8 — Earbuds & Click Inner Cavities
1. **Offset Plane** from XY at `Z = earbuds_floor_z` (`65 mm`) → sketch `earbuds_slot_w × earbuds_slot_d` (`74 × 32 mm`) inside the Earbuds pod → **Extrude Cut** upward through top.
2. **Offset Plane** from XY at `Z = click_floor_z` (`35 mm`) → sketch `click_slot_w × click_slot_d` (`37 × 14.5 mm`) inside the Click pod → **Extrude Cut** upward through top.

### Step 9 — Front U-Shaped Finger Scoops
1. **Create Sketch** directly on the **front face of the Earbuds pocket** (`Y = 57.4 mm`):
   - Draw a U-slot centered horizontally on the Earbuds pocket: `34 mm` wide, dropping `18 mm` below the top rim with a semicircular (`R = 17 mm`) bottom.
   - **Extrude Cut** backward (`-Y`) by `wall_t + 1 mm` (`4.2 mm`).
2. **Create Sketch** directly on the **front face of the Kindle Click pocket** (`Y = 39.9 mm`):
   - Draw a U-slot centered horizontally on the Click pocket: `20 mm` wide, dropping `18 mm` below the top rim (`R = 10 mm` bottom).
   - **Extrude Cut** backward (`-Y`) by `wall_t + 1 mm` (`4.2 mm`).

### Step 10 — Left-Side (Headboard Side) USB-C Cable Parking Clip
1. **Create Sketch** on the **XY Plane** (`Z = 0`) at the left outer wall (`X = -107.2 mm`):
   - Draw a `15.2 × 14.0 mm` rectangle protruding `12 mm` to the left (`-X`), starting at `Y = 4.0 mm`.
   - **Extrude** (`Join`) upward by `12 mm`.
2. **Create Sketch** on the top of that tab:
   - Draw a `Ø6.5 mm` circle centered in the protruding tab (`X = -113.2 mm, Y = 11.0 mm`) and a `4.2 mm` wide slot breaking out the front (`+Y`) edge.
   - **Extrude Cut** downward through the tab.

### Step 11 — Fillets & Leather-Safe Chamfers
1. **Fillet** (`outer_fillet = 3.0 mm`): Select the exterior vertical front corners of the Scribe housing, Earbuds pod, and Click pod. *(Leave the rear `Y = 0` backplate edges sharp/flat so 100% of the adhesive area contacts the nightstand!)*
2. **Chamfer** (`rim_chamfer = 0.8 mm`): Select the inside top lip of the Scribe pocket so the Premium Leather Folio glides in smoothly without scuffing.

---

## Snapmaker U1 Print Settings & Mounting Tips

- **Orientation**: Flat on the bottom face (`Z = 0`) — **Supports: OFF**.
- **Material**: **PLA+ / Matte PLA** (looks great beside furniture) or **PETG** (slightly more flexible & impact-resistant).
- **Nozzle / Layer Height**: `0.4 mm` nozzle, **`0.20 mm` layer height** (or `0.24 mm` for faster print).
- **Walls / Perimeters**: **4 wall loops** (makes all 3.2 mm walls completely solid plastic for maximum strength!).
- **Infill**: **15% Gyroid** (rigid, lightweight under the raised Earbuds & Click floors).
- **Brim**: Not required (base footprint is a stable `214 × 57 mm`).

### Nightstand Mounting (Right Side of Nightstand)
1. Clean both the nightstand side panel and the printed backplate with **isopropyl alcohol** and let dry completely.
2. Apply **3 or 4 Large Command Strips** vertically across the flat `214 × 160 mm` backplate (one near left, one near right, one or two centered) with the **pull-tabs pointing straight down** just past the bottom edge (`Z = 0`) so they stay hidden from view yet easy to stretch-remove later — OR use **3 vertical strips of 3M VHB 5952 tape** for a permanent mount.
3. Press firmly against the nightstand for **30 seconds**, then wait **1 hour** (Command Strips) or **24 hours** (3M VHB) before loading the Kindle Scribe.
