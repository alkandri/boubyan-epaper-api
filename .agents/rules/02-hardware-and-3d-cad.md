---
description: Seeed XIAO EE02 + 13.3-inch Spectra 6 hardware tolerances and Snapmaker 2.0 A350 V5.4 3D enclosure invariants.
trigger: always_on
---
# V5.4 3D Enclosure & Hardware Invariants

1. **Printer & Envelope**: Target printer is **Snapmaker 2.0 A350** (`320 × 350 × 330 mm` bed). Current enclosure envelope is `298.0 × 220.0 × 16.5 mm`, 100% screwless snap-fit, designed strictly for **`Supports: Off`** (`0` unsupported horizontal overhangs).
2. **Side-Wall Ports & Under-Tray Ribbon**: Preserve the 6 beveled right-wall ports (`USB-C` at `Y=112.60, Z=10.85`; `KEY1..RESET` at `Y=131.45..160.10, Z=9.45`; `ON/OFF` at `Y=170.65, Z=9.45`) and the open under-tray white `60-Pin FFC` pass-through slot (`X=202..251.4, Y=131..179`) so contact polarity enters `EE02` right-side up without flipping.
3. **Syncing 3D Studio**: Whenever `cad-3d/build_v5_4_enclosure.py` is modified, run `python cad-3d/build_v5_4_enclosure.py` so both `cad-3d/stl_output/*.stl` and the base64 meshes embedded inside `cad-3d/boubyan_3d_box_studio.html` and `docs/studio_3d.html` stay 100% synchronized.
