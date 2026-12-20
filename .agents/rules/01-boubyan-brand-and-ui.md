---
description: Boubyan Bank Rebrand 2025 visual identity, anti-clutter layout constraints, and bilingual AR/EN Self-Service E-Paper rules.
trigger: always_on
---
# Boubyan E-Paper UI & Self-Service Rules

1. **Zero Visual Clutter**: Keep generous whitespace, large legible typography (`Montserrat` for English `LTR`, `IBM Plex Sans Arabic` for Arabic `RTL`), and concise headlines on the `1600×1200` `13.3" Spectra 6` canvas. Never add fake touch buttons, scrollbars, or dense multi-ticker rows to the E-Paper surface.
2. **Official Boubyan Rebrand 2025 Palette**: Use `#D50A27` (Boubyan Red), `#7F212C` (Burgundy), `#EAE2DA` (Beige), `#2B2E30` (Dark Charcoal), `#5A5E62` (Mid Grey), `#D9D9D9` (Light Grey), and `#FFFFFF` (White). Preserve asymmetric Boubyan Petal corners (`50px 0 50px 0` in LTR; `0 50px 0 50px` in RTL).
3. **Bilingual Parity**: Every new widget added to `WIDGET_CATALOG` in `docs/index.html` MUST also be implemented with identical bilingual (`en` + `ar`) rendering in `docs/screen.html` and backed by real data in `scripts/update_feed.py` (never synthetic or invented numbers).
4. **GitHub Actions Invariants**: Keep `actions/checkout@v5` (Node 24) and always run `mkdir -p docs/screens docs/api/v1 api/v1` before Playwright screenshots so empty git directories never cause `ENOENT` failures.
