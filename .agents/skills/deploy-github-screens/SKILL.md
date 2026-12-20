---
name: deploy-github-screens
description: Refresh live widget data and deploy updated Self-Service Portal and screen profiles to alkandri/boubyan-epaper-api on GitHub Pages.
---
# Deploy Boubyan Self-Service Platform to GitHub

1. Run `python scripts/update_feed.py` to verify live feed generation into `docs/api/v1/dashboard.json` and `api/v1/dashboard.json`.
2. Ensure any new widgets exist in both `docs/index.html` and `docs/screen.html`.
3. Stage and push `docs/`, `api/`, `scripts/`, `server/`, `.github/workflows/main.yml`, and `GEMINI.md` to `https://github.com/alkandri/boubyan-epaper-api.git` (`main` branch).
