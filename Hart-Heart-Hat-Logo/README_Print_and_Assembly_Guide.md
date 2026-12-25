# Hart Midnight Neon — 3D Sculptural Hat Emblem (Magnetic Snap-On, Snapmaker U1)

A true **3D-sculpted (non-flat, deeply contoured)** hat emblem built directly from your canonical **Hart Midnight Neon** anatomical heart logo (`hart-heart-master-1024.png`), curved to hug a structured baseball/trucker cap crown and fitted with a **hidden magnetic snap-on mounting system** (`8.4 × 8.4 × 2.0 mm` pockets, no glue on the hat, no holes, zero rotation).

---

## Recommended Edition: 3-Color PLA + T4 PETG Zero-Stick Support Interface

Because **PLA and PETG do not bond chemically**, dedicating Toolhead 4 (`T4`) on your Snapmaker U1 to a **PETG support interface** gives you a glass-smooth curved concave underside where the entire support cradle **pops off cleanly by hand in 1 second** — with zero purge contamination between toolheads!

### Snapmaker U1 Toolhead Setup (3-Color PLA + T4 PETG Edition)

| Toolhead | Material | Brand Role | Recommended Color |
| :--- | :--- | :--- | :--- |
| **T1 (Extruder 1)** | **PLA** | Core, curved back, crevices, mid-tones, Inner Backer Plate & support base | Cobalt / Royal Blue (`#2563eb`) |
| **T2 (Extruder 2)** | **PLA** | Bright glowing front chamber & vessel highlights | Electric Cyan (`#00d9ff`) |
| **T3 (Extruder 3)** | **PLA** | Raised coronary arteries & vessel mouth rims | Hot Pink / Neon Magenta (`#ff2a85`) |
| **T4 (Extruder 4)** | **PETG** | **Zero-Stick Support Interface ONLY** (snaps off & discarded) | Any PETG spool on hand |

### Critical Snapmaker Orca Checklist (Before Clicking Slice!)
1. Open **`Hart_Heart_Hat_Emblem_3Color_PETG_Support_SnapmakerU1.3mf`** via **`File → Open Project...`**.
2. **Set Filament Slot #4 to PETG** in the left Filament sidebar (so T4 prints at `~240 °C` PETG temp while T1–T3 print at `~205–210 °C` PLA temp!).
3. **Verify the Support tab (Process → Global or Object `Hart_Heart_Hat_Emblem_3Color_PETG_Support`):**
   - **Enable support:** Checked · **Type:** `Normal (auto)` · **Style:** `Snug` · **On build plate only:** Checked
   - **Filament for Supports → Support/raft base:** `T1 (PLA)` *(sticks reliably to the build plate — NO PETG on Layer 1!)*
   - **Filament for Supports → Support/raft interface:** **`T4 (PETG)`** *(only the top 3 contact layers touching the underside of the heart!)*
   - **Top Z distance:** **`0 mm`** *(yes, literally zero! Because PETG won't stick to PLA, `0 mm` makes the curved back mirror-smooth AND pops off effortlessly!)*
   - **Bottom Z distance:** **`0 mm`**
   - **Top interface layers:** **`3`** · **Bottom interface layers:** **`2`**
   - **Top interface pattern:** `Rectilinear` · **Top interface spacing:** **`0 mm`** (solid PETG release skin!)
   - **Support/object XY distance:** `0.45 mm`
4. **Confirm in Preview Tab:** Flip underneath the sliced model — you should see `T1` PLA support base on the bed, a **solid `T4` PETG skin** right underneath the curved back, **completely empty `8.4 × 8.4 × 2.0 mm` magnet pockets** (blocked automatically by built-in support blockers), and **zero supports** on the Inner Hat Backer Plate.

---

## Included Files

| File | Description |
| :--- | :--- |
| **`Hart_Heart_Hat_Emblem_3Color_PETG_Support_SnapmakerU1.3mf`** | **(Recommended)** 3-color PLA Heart Emblem (`T1` Cobalt, `T2` Cyan, `T3` Hot Pink) + Inner Backer Plate (`T1`), pre-configured for **`T4` PETG zero-stick support interface** + built-in magnet-pocket support blockers (`8.4 × 8.4 × 2.0 mm` pockets). |
| `Hart_Heart_Hat_Emblem_4Color_SnapmakerU1.3mf` | Optional 4-color PLA version (`T1` Navy, `T2` Cobalt, `T3` Cyan, `T4` Hot Pink) updated with `8.4 × 8.4 × 2.0 mm` magnet pockets. |
| `Hart_Heart_Hat_Emblem_SingleColor.stl` | Unified single-solid sculptural emblem (`8.4 × 8.4 × 2.0 mm` pockets). |
| `Hart_Heart_Hat_Inner_Backer_Plate.stl` | Curved ergonomic inner hat magnet backer plate (`8.4 × 8.4 × 2.0 mm` pockets, `▲` UP arrow). |
| `STL_Parts_3Color/T1..T3*.stl` | Individual watertight 3-color STLs. |
| `STL_Parts/T1..T4*.stl` | Individual watertight 4-color STLs. |
| `Preview_1_Hero_3Color_PETG_Edition.png` | 3/4 hero render of the 3-color Cobalt + Cyan + Hot Pink emblem. |
| `Preview_2_Side_Depth_and_Cap_Curve.png` | Side profile showing relief depth, cap curve & inner backer alignment. |
| `Preview_3_Back_Magnets_and_Backer.png` | Back view showing the 2 recessed magnet pockets & inner backer plate. |
| `generate_hart_heart_hat_logo.py` | Pure-Python parametric generator (zero external dependencies). |

---

## Magnetic Assembly (`4× 8×2 mm` Neodymium Disc Magnets)

1. **Test-fit first:** Clear any underside support wisps from the 4 circular pockets and dry-fit your `8×2 mm` magnets (pockets have an `8.24 mm` clear bore and `2.20 mm` depth to fit measured `1.75–2.00 mm` thick magnets flush/slightly recessed).
2. **Lock polarity cleanly (zero confusion):**
   - Glue **2 magnets** into the back of the **Heart Emblem** with a tiny dot of gel CA (superglue) — orient both **North facing OUT** (or alternate N/S if you want self-centering top/bottom lock!).
     - *Pro Tip (Keyed Orientation):* Put **North-OUT** in the **Upper** emblem pocket and **South-OUT** in the **Lower** emblem pocket. That way the inner hat backer plate can ONLY snap on right-side-up and automatically self-centers!
   - Hold the **Inner Hat Backer Plate** behind the emblem (with its **`▲` UP arrow** pointing up, facing away from the emblem) and let the other 2 magnets naturally snap into place across a thin sheet of paper to confirm exact attraction before gluing them into the backer pockets.
3. Let the CA glue cure **15–20 minutes** before snapping onto your hat.

---

## Easy Parametric Tweaks

Edit the top of `generate_hart_heart_hat_logo.py` and re-run `python generate_hart_heart_hat_logo.py`:
- `HEART_HEIGHT_MM = 60.0` — scale emblem taller or smaller (e.g. `50.0` or `70.0`).
- `R_CAP_X = 95.0` — tighter curve (`85.0`) for smaller/deeper-curved caps, flatter (`120.0` or `9999.0`) for flat-front caps/beanies.
- `MAGNET_BORE_DIAM = 8.32` — adjust slightly tighter (`8.22`) for press-fit or looser (`8.42`) if your filament runs wide.
