# Stimara Rookz v2 — Stacked-End Edition (5× 8×2 mm Magnets per End)

A sleeker, slimmer, faster-to-assemble version of the 3D-printable **Stimara Rookz** 4-piece magnetic fidget set. Instead of separate side magnets, each end holds a **stack of 5× (8×2 mm) disc magnets** (`8×10 mm` magnetic cylinder) behind thin **`1.50 mm`** smooth plastic side walls.

---

## Why This Configuration Works So Well

- **Slimmer, Authentic Rookz Silhouette:** Head width drops from `15.6 mm` (v1) down to **`11.2 mm`** (`44.0 mm` tall, `7.8 mm` hourglass waist) with **completely smooth, uninterrupted sides**, tailored to your measured **`8.75 mm`** 5-magnet stack (`8.95 mm` exact bore seating depth = `0.20 mm` protective micro-recess).
- **Strong Side-to-Side & End-to-End Snap:** Each `8×10 mm` stack acts as a strong axial bar magnet inside the head. Keeping the flat side walls to `1.50 mm` puts neighboring magnet stacks just `3.2 mm` apart—giving a crisp side-to-side click, 90° click-roll detents, 2×2 bundling, and strong end-to-end snaps.
- **Zero-Repulsion, 2-Minute Assembly:** Stack 5 magnets together (they naturally hold themselves in a rigid cylinder) and slide one stack into each end—no fighting side-to-side repulsion during gluing.
- **Zero Bridges / Zero Supports:** The bottom bore (`Z = 0`) ends in a **self-supporting 45° conical roof** that prints cleanly with zero drooping strings AND automatically stops the 8.0 mm magnet stack at an exact `0.20 mm` protective recess.

---

## Included Files

| File | Description |
| :--- | :--- |
| `Stimara_Rookz_v2_4Pack_Plate_8.20mm.3mf` | Ready-to-slice 4-pack build plate (`8.20 mm` bores, upright 2×2 layout). |
| `Stimara_Rookz_v2_StackedEnd_8.20mm.stl` | Single piece — snug press-fit / glue-in (`8.20 mm` bores, `1.50 mm` side walls). |
| `Stimara_Rookz_v2_StackedEnd_8.30mm.stl` | Single piece — slightly looser easy glue-in (`8.30 mm` bores, `1.45 mm` side walls). |
| `generate_rookz_v2.py` | Pure-Python parametric CAD script (zero dependencies). Edit `STACK_HEIGHT` (e.g., `9.5` if your 8×2 mm magnets measure `1.90 mm` thick) or `HEAD_WIDTH` and re-run to customize. |

*(Tip: You can reuse `../StimaraRookz/Magnet_Fit_Test_Strip_8x2mm.stl` to test your printer's bore fit in 5 minutes before printing the 4-pack.)*

---

## Recommended Print Settings (PLA or PETG)

- **Orientation:** Standing **vertically upright** on `Z = 0` (bottom conical-roof end on the build plate).
- **Supports:** **OFF (None required — every angle inside and outside is ≤ 45°).**
- **Layer Height:** `0.16 mm` or `0.20 mm`.
- **Walls / Perimeters:** `4 walls` (makes the `1.50 mm` head side walls 100% solid plastic with zero infill gaps).
- **Infill:** `25–40% Gyroid` (for the solid middle waist core).
- **Bed Adhesion:** `5 mm outer brim` recommended (tall narrow footprint `10.2 × 10.2 × 46 mm`; make sure inner brim is disabled so it doesn't fill the bottom bore).
- **Estimated Filament:** Only ~`4.1 g` per piece (~`16.5 g` for all 4 pieces!).

---

## Magnet Polarity & Assembly (Series Alignment)

Each piece uses **10 magnets total** (two stacks of **5× 8×2 mm** = **40 magnets** for a 4-pack), aligned **in series** so **North faces out one end and South faces out the other**:

- **Top Bore (Flat floor with center dimple):** **NORTH facing OUT** (visible at the end).
- **Bottom Bore (45° conical roof):** **SOUTH facing OUT** (visible at the end).

### Step-by-Step Assembly
1. **Measure your 5-magnet stack first:** Many commercial "8×2 mm" magnets actually measure `1.85–1.95 mm` thick (so a 5-stack is `9.25–9.75 mm` instead of `10.0 mm`).
   - If your stack measures `9.8–10.0 mm`, the default `10.20 mm` bore recess is spot-on (`0.20–0.40 mm` protective micro-recess).
   - If your stack is shorter (e.g. `9.3 mm`), you can either drop a tiny dot of thick gel CA / small plastic shim at the bottom of the bore, OR change `STACK_HEIGHT = 9.3` in `generate_rookz_v2.py` and re-run `python generate_rookz_v2.py`.
2. **Mark polarity once:** Make one tall stack of 40 magnets and put a **Sharpie dot** on the top face — call the dotted face **NORTH**.
3. **Top (Flat/Dimpled) Bore of all 4 pieces:** Put a drop of gel CA glue into the bottom dimple (plus a thin smear just inside the rim), peel off a 5-magnet stack, and slide it in with the **Sharpie dot facing OUT**.
4. **Bottom (Conical-Roof) Bore of all 4 pieces:** Peel off a 5-magnet stack and slide it in with the **Sharpie dot facing IN** (so the unmarked **SOUTH** face is visible on the outside).
   - *Bonus:* Because the two internal stacks attract each other across the waist (`S` facing `N`), they naturally pull inward toward their seats instead of pushing out!
5. Wipe off the Sharpie marks with isopropyl alcohol and let the glue cure 15–30 minutes before fidgeting.
