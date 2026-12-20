---
name: rebuild-3d-enclosure
description: Modify or rebuild the V5.4 Snapmaker A350 3D enclosure STLs and auto-sync the embedded 3D WebGL meshes in boubyan_3d_box_studio.html.
---
# Rebuild V5.4 3D Enclosure & Sync 3D Studio

1. Apply requested geometry edits to `cad-3d/build_v5_4_enclosure.py` (or `cad-3d/build_boubyan_v2_smooth_stl.py`).
2. Execute `python cad-3d/build_v5_4_enclosure.py` (requires `numpy`, `shapely`, `matplotlib`).
3. Verify console output confirms `watertight: True` and `connected_components = 1` across all generated STLs in `cad-3d/stl_output/` and that `cad-3d/boubyan_3d_box_studio.html` and `docs/studio_3d.html` were updated.
4. Preview `http://localhost:4173/studio_3d.html` in `/browser` to visually confirm the 3D change.
