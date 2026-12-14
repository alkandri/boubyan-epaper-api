#!/usr/bin/env python3
"""
Boubyan Bank On-Premise Intranet Self-Service E-Paper Server (Zero External Dependencies)
Run inside Boubyan Bank's network so Managers can open http://<server-ip>:8080,
drag & drop widgets, and save directly to their physical 13.3" Spectra 6 screens over Bank Wi-Fi!
"""
from __future__ import annotations
import argparse
import json
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
SCREENS_DIR = DOCS_DIR / "config" / "screens"


class BoubyanSelfServiceHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DOCS_DIR), **kwargs)

    def do_POST(self):
        if self.path.rstrip("/") == "/api/save_screen":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            try:
                data = json.loads(raw)
                scr_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("id", "")))
                if not scr_id:
                    raise ValueError("Missing screen id")
                SCREENS_DIR.mkdir(parents=True, exist_ok=True)
                (SCREENS_DIR / f"{scr_id}.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                resp = json.dumps({"status": "ok", "id": scr_id}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)
            except Exception as exc:
                err = json.dumps({"status": "error", "error": str(exc)}).encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(err)
            return
        self.send_error(404, "Endpoint not found")


def main() -> None:
    ap = argparse.ArgumentParser(description="Boubyan Self-Service E-Paper Bank Wi-Fi Server")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), BoubyanSelfServiceHandler)
    print(f"🚀 Boubyan Self-Service E-Paper Portal running on http://{args.host}:{args.port}")
    print(f"   - Manager Drag & Drop Studio: http://<bank-server-ip>:{args.port}/")
    print(f"   - Manager Screen Display URL: http://<bank-server-ip>:{args.port}/screen.html?id=bu-saud&sensecraft=1")
    srv.serve_forever()


if __name__ == "__main__":
    main()
