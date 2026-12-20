# Antigravity 2 Agent Map — Boubyan E-Paper & 3D Enclosure Workspace

Always read `@GEMINI.md` for full background context and hardware/brand specifications.

## Key Workspace Files
- **Unified Preview Server (`port 4173`)**: `@preview_all_studios.py` (serves `@docs/hub.html`, `@docs/index.html`, `@docs/studio_3d.html`, and `@docs/screen.html`).
- **Self-Service Drag & Drop Web Portal**: `@docs/index.html`
- **Dynamic `1600×1200` Bilingual Screen Renderer**: `@docs/screen.html`
- **Manager Screen Profiles (`#101..#104`)**: `@docs/config/screens/101.json`
- **Hourly Live Data Scraper**: `@scripts/update_feed.py`
- **On-Premise Bank Wi-Fi Server**: `@server/boubyan_self_service_server.py`
- **GitHub Actions Workflow (`Node 24` clean)**: `@.github/workflows/main.yml`
- **Interactive 3D CAD & Pin-Markup Studio**: `@cad-3d/boubyan_3d_box_studio.html`
- **Parametric 3D STL Generator (`V5.4`, Snapmaker A350)**: `@cad-3d/build_v5_4_enclosure.py` and `@cad-3d/build_boubyan_v2_smooth_stl.py`
- **XIAO EE02 Firmware (`GPIO 1/6` Battery ADC + Dual Wi-Fi)**: `@firmware/boubyan_ee02_usb_wifi/boubyan_ee02_usb_wifi.ino`
