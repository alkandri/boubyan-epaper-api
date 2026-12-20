#!/usr/bin/env python3
"""
One-click Local Preview Server for Google Antigravity 2 Built-in Browser (/browser).
Serves:
  - Unified Hub (Screen Builder + 3D Box Studio + 1600x1200 Kiosk): http://localhost:4173/hub.html
  - Self-Service Drag & Drop Screen Portal:                         http://localhost:4173/
  - Interactive 3D Box CAD & Pin-Markup Studio:                     http://localhost:4173/studio_3d.html
Also handles POST /api/save_screen to persist Manager screen JSONs directly in docs/config/screens/!
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "server"))
import boubyan_self_service_server as srv
from http.server import ThreadingHTTPServer

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    httpd = ThreadingHTTPServer(("127.0.0.1", port), srv.BoubyanSelfServiceHandler)
    print(f"✅ Antigravity 2 Preview Server running!")
    print(f"   👉 Unified Hub (3D Studio + Screen Portal): http://localhost:{port}/hub.html")
    print(f"   👉 3D Box Studio directly:                  http://localhost:{port}/studio_3d.html")
    print(f"   👉 Self-Service Screen Portal directly:     http://localhost:{port}/")
    httpd.serve_forever()
