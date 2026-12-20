---
name: preview-studios
description: Start the local preview server on port 4173 to inspect the Bilingual Self-Service Screen Builder, the 3D Box CAD Studio, and the 1600x1200 E-Paper Kiosk in Antigravity's built-in browser.
---
# Preview All Boubyan Studios

1. Run `python preview_all_studios.py 4173` in the background terminal.
2. Open `http://localhost:4173/hub.html` in Antigravity's built-in browser (`/browser`) to switch seamlessly between:
   - `http://localhost:4173/` (Self-Service Drag & Drop Screen Portal)
   - `http://localhost:4173/studio_3d.html` (Interactive 3D Box CAD & Pin-Markup Studio)
   - `http://localhost:4173/screen.html?id=101` (`1600×1200` Live E-Paper Renderer)
