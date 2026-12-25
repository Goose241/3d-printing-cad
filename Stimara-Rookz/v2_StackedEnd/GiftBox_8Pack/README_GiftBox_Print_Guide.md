# Simple 8-Pack Gift Box / Travel Case for Stimara Rookz v2

A clean, minimalist, zero-hardware 2-piece slip-fit gift box (Base + Lid) tailored for **8× Stimara Rookz v2** (`44.0 × 11.2 × 11.2 mm` each), presented as **two neat 4-pack bays** separated by a low center divider.

---

## Included Files

| File | Description |
| :--- | :--- |
| `Rookz_v2_GiftBox_8Pack_Plate.3mf` | Ready-to-slice combined plate containing both Base and Lid flat on `Z = 0`. |
| `Rookz_v2_GiftBox_Base_8Pack.stl` | Base tray with 2× 4-pack bays, low center divider, and tapered slip-fit lip. |
| `Rookz_v2_GiftBox_Lid_8Pack.stl` | Matching slip-on lid (pre-oriented upside-down on `Z = 0` for a flawless top finish). |
| `generate_giftbox.py` | Pure-Python parametric CAD script. Edit `FIT_CLEARANCE_BOT` (`0.18 mm` default) if you ever want a tighter or looser lid friction fit, and re-run `python generate_giftbox.py`. |

---

## Dimensions & Design Highlights

- **Closed Size:** `103.0 × 53.8 × 15.8 mm` (`4.05" × 2.12" × 0.62"`) — pocket-slim, clean presentation silhouette.
- **Interior Layout:** Two `46.0 × 45.2 mm` bays separated by a `2.4 mm` low center divider (`6.6 mm` tall) — fits two `44.8 × 44.0 mm` 4-packs comfortably with `0.60 mm` closed vertical headspace.
- **Effortless Finger Lift:** The Rookz tops sit `1.4 mm` proud of the open tray lip, so picking up a piece or an entire 4-pack is effortless.
- **Self-Centering Tapered Slip-Fit:** The `5.0 mm` telescoping lip tapers from `0.34 mm` clearance at the top lead-in down to `0.18 mm` at the seated base, giving an effortless start and a snug, rattle-free closure in both PLA and PETG.
- **Flush Shadow Seam:** Matching `0.35 mm` bevels at the split line create a crisp recessed reveal groove when closed.

---

## Recommended Print Settings (PLA or PETG)

- **Orientation:** Both Base and Lid print flat on `Z = 0` as exported (Lid upside-down so the build plate texture becomes the top face of the box — looks great on a textured PEI or smooth plate!).
- **Supports:** **OFF (None required).**
- **Brim:** **None needed** (large flat footprints with anti-elephant-foot `0.8 mm` bottom chamfers).
- **Layer Height:** `0.20 mm` (or `0.16 mm` for extra-smooth bevels).
- **Walls / Perimeters:** `3–4 walls` (makes the lip and lid skirt 100% solid).
- **Infill:** `15–20% Gyroid` (for the `2.0 mm` base floor and lid roof).
- **Seam Position:** `Aligned` (tuck onto a back corner).
- **Estimated Filament:** ~`44 g` total (`25 g` Base + `19 g` Lid).

*Tip: Printing the Base and Lid in two complementary matte colors (e.g., matte charcoal base + warm gray or sage lid) gives an instant high-end gift-box look!*
