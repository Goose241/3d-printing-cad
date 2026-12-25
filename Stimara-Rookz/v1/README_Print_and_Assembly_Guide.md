# 3D-Printable Stimara Rookz (8×2 mm Exposed Magnets)

Parametric, support-free 3D-printable version of the **Stimara Rookz** 4-piece magnetic fidget set, engineered specifically for **8×2 mm neodymium disc magnets** in exposed press-fit / glue-in pockets for **PLA or PETG**.

---

## Included Files

| File | Description |
| :--- | :--- |
| `Magnet_Fit_Test_Strip_8x2mm.stl` | **Print this first (~5 min)!** 6 test pockets from `8.05 mm` to `8.30 mm` in `0.05 mm` steps. The pocket with the **center floor dimple** is the smallest (`8.05 mm`), increasing left-to-right: `8.05, 8.10, 8.15, 8.20, 8.25, 8.30 mm`. |
| `Stimara_Rookz_Single_8.20mm_PressFit.stl` | Single Rookz piece with `8.20 mm` pockets (recommended default for snug press-fit + a drop of CA glue). |
| `Stimara_Rookz_Single_8.30mm_EasyGlue.stl` | Single Rookz piece with `8.30 mm` pockets (use if your printer/filament runs tight on horizontal holes). |
| `Stimara_Rookz_4Pack_Plate_8.20mm.3mf` | Ready-to-slice 4-piece build plate (2×2 layout, `8.20 mm` pockets). |
| `generate_rookz.py` | Pure-Python parametric CAD script (zero dependencies). Edit `pocket_diameter`, `POCKET_DEPTH_SIDE`, or dimensions at the top and re-run `python generate_rookz.py` to regenerate any custom tolerance. |

---

## Engineering & Dimensions

- **Overall Size (per piece):** `54.0 mm` tall × `15.6 × 15.6 mm` rounded-square heads (`10.2 mm` hourglass waist) — matching the Stimara Rookz ~3.46:1 silhouette while maintaining **≥ 1.25–1.50 mm solid internal walls** between every magnet pocket.
- **Magnets Required:** **10 × (8×2 mm)** axially magnetized neodymium disc magnets per piece (**40 magnets** for a full 4-piece set).
  - 4 side magnets on the Top head + 1 top-end magnet
  - 4 side magnets on the Bottom head + 1 bottom-end magnet
- **Protective Micro-Recess (`0.15 mm`):** Pockets are `2.15 mm` deep (`2.30 mm` on the bottom bridged end) for `2.0 mm` magnets. When pieces snap together, the **plastic rims absorb the impact** instead of brittle nickel-plated magnets slamming directly into each other — giving a warmer, quieter *thock*, smooth sliding, and zero magnet chipping.
- **Built-In Printability Features:**
  - `0.30 mm × 45°` lead-in chamfer on every pocket mouth for easy seating.
  - Subtle `0.25 mm` teardrop crown at the top of side pockets so horizontal holes print cleanly **with zero supports**.
  - All shoulder flares stay under `42°` overhang even on diagonal corners.

---

## Recommended Print Settings (PLA or PETG)

- **Orientation:** Standing **vertically upright** on the flat bottom end (`Z = 0` as exported).
- **Supports:** **OFF (None required).**
- **Layer Height:** `0.16 mm` or `0.20 mm` (`0.16 mm` gives an even silkier hourglass grip and cleaner side-pocket circles).
- **Walls / Perimeters:** `3–4 walls` (ensures completely solid plastic between adjacent magnet pockets).
- **Infill:** `20–30% Gyroid` (or up to `50–80%` if you want a heavier, more grounding feel closer to Stimara Dubz/Rookz).
- **Bed Adhesion:** `4–5 mm outer brim` recommended when printing all 4 pieces tall on the plate (no inner brim inside the bottom magnet pocket).
- **Seam Position:** `Aligned` (keeps the seam tucked cleanly along one vertical corner).
- **Estimated Filament:** ~`10.5 g` per piece (~`42 g` per 4-pack).

---

## Magnet Polarity & Assembly Guide

Every piece has a built-in **polarity cue inside the pockets**:
- **Top Head (5 pockets with a small center dimple on the floor):** Install magnets with **NORTH facing OUT**.
- **Bottom Head (5 pockets with a smooth floor):** Install magnets with **SOUTH facing OUT**.

*(It doesn't matter which pole you call "North" as long as you are 100% consistent across all 4 pieces!)*

### Foolproof Assembly Trick (Zero Polarity Mistakes)
1. Take a stack of 8×2 mm magnets and mark the **top face** of the stack with a **Sharpie dot** — call the dotted side **OUT-NORTH**.
2. **Test-fit first:** Press a magnet into the `Magnet_Fit_Test_Strip_8x2mm` to confirm whether `8.20 mm` or `8.30 mm` gives your preferred snugness.
3. **Top (Dimpled) Head of all 4 pieces:** Put a tiny drop of **medium/gel CA superglue** into the center dimple, and seat all 5 magnets (4 sides + top end) with the **Sharpie dot facing OUT** (visible).
   - *Tip:* Because the 5 magnets inside the same head have matching poles facing inward, they will gently repel each other during assembly. Press each magnet flat against a hard surface (or use a brass/wood dowel) for 10 seconds until the CA glue grabs — or assemble all 4 sides using a scrap steel bar/screw or press-fit snugly.
4. **Bottom (Smooth) Head of all 4 pieces:** Seat all 5 magnets (4 sides + bottom end) with the **Sharpie dot facing IN** (hidden inside the pocket, unmarked face outward).
5. Wipe any stray Sharpie ink off the exposed magnet faces with a dab of isopropyl alcohol, and let the CA glue cure fully (15–30 minutes) before vigorous fidgeting!

### Why This Polarity Layout Works Like Real Rookz
Because **every piece has all-North on one head and all-South on the other**, all 4 pieces are 100% identical and interchangeable:
- **Side-to-side snapping:** Alternating pieces snap firmly at **all 4 rotational angles** (0°, 90°, 180°, 270°) for crisp 90° click-rolling.
- **4-in-a-row & 2×2 bundle:** All adjacent contacts attract simultaneously with zero dead spots.
- **End-to-end & T-snaps:** Ends connect cleanly to other ends or to any of the 4 sides of an opposing head.
- **Continuous 180° flip-over flow:** Hinging a piece over the end from one side to the opposite side attracts smoothly through the entire arc.
