# Boubyan Bank Executive E-Paper System & V5.4 3D Enclosure (`AI & DATA GROUP`)

## 1. Project Owner & Vision
- **Owner**: **Bu Saud** (`AI & DATA GROUP`, Boubyan Bank, Kuwait — GitHub: `alkandri`, live repo: `https://github.com/alkandri/boubyan-epaper-api`, live portal: `https://alkandri.github.io/boubyan-epaper-api/`).
- **Communication Preference**: Communicate with Bu Saud in **warm, direct, transparent Kuwaiti-friendly Arabic**. Never invent unverified statistics or placeholder claims; distinguish live-fetched metrics from customizable fields.
- **System Goal**: A complete executive desk display product for Boubyan Bank managers combining:
  1. **Part A — Custom 3D-Printable iPad-Style Enclosure (`V5.4`, User-Tested & Approved)** for **Snapmaker 2.0 A350** (`320 × 350 × 330 mm`) + **Interactive 3D WebGL CAD & Pin-Markup Studio** (`@cad-3d/boubyan_3d_box_studio.html`).
  2. **Part B — Multi-Manager Bilingual (`AR` / `EN`) Self-Service Drag & Drop E-Paper Platform** (`@docs/index.html` + `@docs/screen.html`) driving the **13.3" Spectra™ 6 (`1600×1200` 6-color E-Ink)** display via **Seeed Studio XIAO EE02** over Bank `2.4GHz` Wi-Fi (`SenseCraft Seeedash` `HTML Widget 1600×1200` + `GitHub Actions` hourly updater).

## 2. Verified Hardware Specifications (Measured from Real Physical Build Photos)
- **Driver Board**: `Seeed Studio XIAO ePaper Display Board (C) / EE02` (`SKU 100067144`), `81.0 × 42.0 × 8.5 mm`, powered by `XIAO ESP32-S3 Plus` (`8MB Flash`, `OPI PSRAM`, Wi-Fi `2.4GHz` + BLE 5.0).
  - Pre-flashed from factory with **SenseCraft Seeedash (`SenseCraft HMI`)** firmware (`http://192.168.4.1` captive AP -> 6-digit pairing code on `sensecraft-hmi.seeed.cc`).
  - **Battery Sensing**: `BQ24070` linear USB-C charger; `2:1` battery voltage divider on **`GPIO 1` (`A0`)** gated by a `TPS22916` load switch on **`GPIO 6` (`A5`)** (pull `GPIO 6` `HIGH` for `12 ms` to read `analogReadMilliVolts(1) * 2.0`, then latch `LOW` via `gpio_hold_en` before deep sleep for `~14 µA` sleep current).
  - **Physical Edge Layout (`81 mm` right-facing edge in enclosure)**:
    - `USB-C` port + **4 tactile push-buttons (`KEY1` = Refresh Page, `KEY2` = Prev Page, `KEY3` = Next Page, `RESET`)** + **`ON/OFF` battery slide switch**.
    - Opposite `81 mm` inner edge has the white `60-Pin FPC` ZIF connector (`0.5 mm` pitch).
    - Short `42 mm` bottom edge has the white `JST 2.0mm` 2-pin LiPo connector.
- **Display Panel**: `13.3" E Ink Spectra™ 6` (`EL133UF1` / `T133A01`, `SKU 100088646`), **non-touch**, `1600 × 1200` pixels (landscape `4:3`), 6-color pigment palette, outer glass `284.7 × 208.8 × 0.85 mm`, active area `270.4 × 202.8 mm`, golden `60-Pin FPC` tail + `2.5 mm` 60-pin adapter + `10 cm` (`100 mm`) white/blue `60-Pin FFC` extension ribbon.
- **Battery**: `3.7V LiPo` pouch (`76.0 × 55.0 × 9.5 mm`, `5 cm` wire to `JST 2.0mm`).

## 3. Part A — Approved V5.4 3D Enclosure Architecture (`cad-3d/`)
- **Overall Dimensions**: `298.0 × 220.0 × 16.5 mm` (`R8.5 mm` smooth 256-segment corners), 100% screwless snap-fit, prints with **`Supports: Off`** (`overhang_tris = 0` on Tray & Backplate).
- **Critical Real-Print Fixes Implemented in V5.4 (`@cad-3d/build_v5_4_enclosure.py`)**:
  1. **6 Beveled Side-Wall Openings on `boubyan_ipad_outer_shell_A350.stl`** (`X = 295.3 .. 298.0 mm`):
     - `USB-C` (`Y = 112.60, Z = 10.85 mm`, `10.4 × 4.4 mm` bore)
     - `KEY1` (`Y = 131.45, Z = 9.45 mm`), `KEY2` (`Y = 141.00`), `KEY3` (`Y = 150.55`), `RESET` (`Y = 160.10`) (`5.0 × 3.5 mm` bores)
     - `ON/OFF` slide switch (`Y = 170.65, Z = 9.45 mm`, `8.6 × 3.5 mm` bore).
  2. **Under-Tray White Ribbon Pass-Through Slot (Zero-Flip Right-Side-Up Contact Polarity)**:
     - Screen's golden tail folds `180°` behind the glass into the `2.5 mm` adapter underneath the tray (`3.10 mm` vertical runway clearance).
     - The `10 cm` white FFC runs underneath (`-X`) and emerges UP through the open pass-through window (`X_shell = 202.0 .. 251.4 mm, Y_shell = 131.0 .. 179.0 mm`) to fold `+X` into `EE02`'s top ZIF socket with **100% right-side-up polarity**, while `ee02_flat_floor_cover_only.stl` (`1.10 mm` snap-in bridge) gives the `EE02` PCB a solid flat floor.
  3. **Subtle Rear Branding**: Left-to-right `MADE IN BOUBYAN` (`44.0 × 3.2 mm`) cleanly debossed once in the bottom-right corner of `boubyan_ipad_flush_backplate_A350.stl` + flush fold-out ratchet kickstand.
- **How to View & Edit 3D Box in Antigravity 2**:
  - Run `python preview_all_studios.py` and open `http://localhost:4173/studio_3d.html` (or `http://localhost:4173/hub.html`) in Antigravity's built-in browser (`/browser`).
  - Bu Saud drops numbered 3D pins (`دبوس #1`...) on the 3D model and copies the structured Arabic markup note into chat. Edit `@cad-3d/build_v5_4_enclosure.py` and run `python cad-3d/build_v5_4_enclosure.py` to regenerate both `cad-3d/stl_output/*.stl` and the embedded meshes in `boubyan_3d_box_studio.html` / `docs/studio_3d.html`.

## 4. Part B — Bilingual Self-Service Drag & Drop Platform (`docs/`, `scripts/`, `server/`)
- **Core UX & Design Rules**:
  - **Zero Visual Clutter (`ما يكون زحمة`)**: Clean generous whitespace, large readable fonts (`Montserrat` for English LTR, `IBM Plex Sans Arabic` for Arabic RTL), zero fake touch scrollbars/buttons on the E-Paper screen, no `KUWAIT SESSION` subtitle under the date, and Boursa tickers excluded by default (only available as an optional Finance/Treasury widget).
  - **Boubyan Rebrand 2025 Palette**: Boubyan Red `#D50A27`, Burgundy `#7F212C`, Warm Beige `#EAE2DA`, Dark Charcoal `#2B2E30`, Mid Grey `#5A5E62`, Light Grey `#D9D9D9`, White `#FFFFFF`.
  - **Bilingual Support**:
    - `#btnToggleUiLang` switches the Self-Service Website UI between **Arabic (`RTL`)** and **English (`LTR`)**.
    - `#btnToggleScreenLang` switches each Manager's actual `1600×1200` E-Paper Screen (`screenLang: "en" | "ar"`) between **English (`LTR`)** and **Arabic (`RTL`)** (flipping Boubyan petal border-radius geometry automatically!).
  - **5 Brand-Locked Drop Zones & 14 Official Widgets**:
    - `hero` (Left 5-col Red/Burgundy Petal): `hero_frontier_ai` (Default approved for Screen `#101`: `Gemini 4 #1 Arena`, `Claude 5.2`, `Msa3ed`), `hero_prayer_hijri` (Kuwait City next prayer + Hijri), `hero_group_kpis` (customizable KPIs), `hero_boursa_sukuk` (`109` & AT1 Sukuk).
    - `slot1` & `slot2` (Right 7-col Top & Middle Feeds): `feed_ai_breakthrough`, `feed_islamic_fintech`, `feed_boubyan_news`, `feed_manager_note`.
    - `card` (Warm Beige Petal Card): `card_exec_qr`, `card_custom_qr`, `card_upcoming_milestone` (ISO-18004 scannable SVG QR generator built in).
    - `footer` (Bottom Strip): `foot_kuwait_weather` (5-day Kuwait forecast), `foot_global_clocks` (Kuwait HQ, London Nomo, NY, Singapore), `foot_minimal_sync`.
  - **Per-Manager Numbered Screen IDs & Direct Publish**:
    - Each physical screen is configured **once** in SenseCraft (`Data Widgets -> HTML`, `1600 × 1200` + `Device Sensors` Battery Widget in the top-right slot) with its permanent URL:
      `https://alkandri.github.io/boubyan-epaper-api/screen.html?id=101&sensecraft=1`
    - Clicking **Publish (`🚀 اعتماد ونشر لشاشة المدير`)** writes `docs/config/screens/<id>.json` (locally on `localhost:4173` / `server/boubyan_self_service_server.py`, or directly to GitHub via Fine-Grained Token `PUT /repos/alkandri/boubyan-epaper-api/contents/docs/config/screens/<id>.json`). Pressing `KEY1` on the 3D box refreshes the physical screen immediately.
  - **Hourly GitHub Actions Pipeline (`@.github/workflows/main.yml` + `@scripts/update_feed.py`)**:
    - Uses `actions/checkout@v5` (Node 24 native, zero Node 20 deprecation warnings) and `mkdir -p docs/screens docs/api/v1 api/v1` before Playwright `1600×1200` screenshots.
    - Scrapes live LMArena/BenchLM leaders, Kuwait Awqaf Method-9 prayer times & Hijri date (AlAdhan API), Open-Meteo 5-day Kuwait City weather, and AI/FinTech/Boubyan news every 60 minutes (`0 * * * *`).
