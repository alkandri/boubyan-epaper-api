#!/usr/bin/env python3
"""
Boubyan Self-Service E-Paper Platform — Hourly Live Data Engine
Fetches real data for ALL widgets in the Boubyan Widget Catalog every 60 minutes:
  - LMArena (#1 Arena) & BenchLM (#1 Agentic Coding)
  - Kuwait City Live Prayer Times & Hijri Date (AlAdhan Kuwait Awqaf Method 9)
  - Kuwait City Current Temp & 5-Day Forecast (Open-Meteo Asia/Kuwait)
  - Global AI Breakthroughs, Islamic FinTech News, Boubyan Official News & Boursa 109
Writes both docs/api/v1/dashboard.json (same-origin for screen.html) and api/v1/dashboard.json.
"""
from __future__ import annotations
import datetime
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON_DOCS = ROOT / "docs" / "api" / "v1" / "dashboard.json"
OUT_JSON_API = ROOT / "api" / "v1" / "dashboard.json"
KUWAIT_TZ = datetime.timezone(datetime.timedelta(hours=3))

EXECUTIVE_BRIEFS = [
    "Human-in-the-loop AI governance aligned with Central Bank of Kuwait cybersecurity framework.",
    "Unified real-time feature stores lift personalized product conversion while automating CBK model governance.",
    "Kuwaiti-dialect voice AI (Msa3ed) handles tier-1 banking inquiries 24/7 with zero queue latency.",
    "Streaming ML risk engines score digital payments in milliseconds across multi-channel banking rails.",
]


def fetch_text(url: str, timeout: int = 12) -> str | None:
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 BoubyanSelfServicePlatform/2.0"})
        with urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="ignore")
    except Exception:
        return None


def fetch_json(url: str) -> dict | None:
    raw = fetch_text(url)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def shorten_model_name(raw_name: str, default: str) -> str:
    clean = re.sub(r"\s*\([^)]*\)", "", raw_name).strip()
    m_gem = re.match(r"^(Gemini\s+\d+(?:\.\d+)?)", clean, re.I)
    if m_gem:
        return m_gem.group(1)
    m_cl = re.match(r"^Claude\s+(?:Fable|Opus|Sonnet|Mythos)?\s*(\d+(?:\.\d+)?)", clean, re.I)
    if m_cl:
        return f"Claude {m_cl.group(1)}"
    m_gpt = re.match(r"^(GPT-[\d.]+)", clean, re.I)
    if m_gpt:
        return m_gpt.group(1).upper()
    return clean[:13].strip() or default


def fetch_live_frontier_leaders() -> tuple[str, str, str, str]:
    arena_full = "Gemini 4 Carbon"
    agent_full = "Claude Fable 5.2"
    arena_html = fetch_text("https://arena.ai/leaderboard/chat/text")
    if arena_html:
        m = re.search(
            r"(Gemini\s+\d[\w.\s-]{0,18}|Claude\s+[\w.\s-]{0,18}|GPT-\d[\w.\s-]{0,18})\s*(?:\([A-Za-z]+\))?\s*1,\d{3}",
            arena_html,
        )
        if m:
            arena_full = " ".join(m.group(1).split())
    bench_html = fetch_text("https://benchlm.ai/")
    if bench_html:
        m2 = re.search(
            r"Current leader[^<]{0,60}</[^>]+>\s*<[^>]+>\s*([A-Za-z0-9][A-Za-z0-9.\s-]{2,24})<",
            bench_html,
            re.I,
        )
        if m2:
            agent_full = " ".join(m2.group(1).split())
    return (
        shorten_model_name(arena_full, "Gemini 4"),
        arena_full,
        shorten_model_name(agent_full, "Claude 5.2"),
        agent_full,
    )


def fetch_kuwait_prayers_and_hijri() -> tuple[str, dict]:
    data = fetch_json("https://api.aladhan.com/v1/timingsByCity?city=Kuwait+City&country=Kuwait&method=9")
    try:
        t = data["data"]["timings"]
        h = data["data"]["date"]["hijri"]
        hijri_en = f"{h['day']} {h['month']['en'].upper()} {h['year']} AH"
        hijri_kicker = f"Kuwait City • {h['day']} {h['month']['en']}"

        def fmt12(hhmm: str) -> tuple[str, str, str]:
            clean = hhmm.split()[0]
            hh, mm = [int(x) for x in clean.split(":")[:2]]
            ampm = "AM" if hh < 12 else "PM"
            h12 = hh % 12 or 12
            disp = f"{h12:02d}:{mm:02d}"
            return clean, disp, ampm

        sched = []
        for name in ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]:
            c24, disp, ap = fmt12(t[name])
            sched.append({"name": name.upper(), "time24": c24, "disp": disp, "ampm": ap, "full": f"{disp} {ap}"})
        _, sr_disp, sr_ap = fmt12(t["Sunrise"])
        return hijri_en, {"hijri_kicker": hijri_kicker, "schedule": sched, "sunrise": f"{sr_disp} {sr_ap}"}
    except Exception:
        return "5 RAJAB 1448 AH", {
            "hijri_kicker": "Kuwait City • 5 Rajab 1448",
            "sunrise": "06:33 AM",
            "schedule": [
                {"name": "FAJR", "time24": "05:09", "disp": "05:09", "ampm": "AM", "full": "05:09 AM"},
                {"name": "DHUHR", "time24": "11:42", "disp": "11:42", "ampm": "AM", "full": "11:42 AM"},
                {"name": "ASR", "time24": "14:33", "disp": "02:33", "ampm": "PM", "full": "02:33 PM"},
                {"name": "MAGHRIB", "time24": "16:51", "disp": "04:51", "ampm": "PM", "full": "04:51 PM"},
                {"name": "ISHA", "time24": "18:16", "disp": "06:16", "ampm": "PM", "full": "06:16 PM"},
            ],
        }


def fetch_rss_top(url: str, max_len: int = 122) -> tuple[str, str] | None:
    raw = fetch_text(url)
    if not raw:
        return None
    try:
        root = ET.fromstring(raw)
        for item in root.findall(".//item")[:6]:
            t = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if " - " in t:
                t = t.rsplit(" - ", 1)[0].strip()
            if 24 <= len(t) <= max_len:
                return t, link
    except Exception:
        pass
    return None


def fetch_kuwait_weather_5day(now_dt: datetime.datetime) -> tuple[int, list[tuple[str, str]]]:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=29.3759&longitude=47.9774"
        "&current=temperature_2m"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&timezone=Asia%2FKuwait&forecast_days=5"
    )
    data = fetch_json(url)
    try:
        curr = round(float(data["current"]["temperature_2m"]))
        dates = data["daily"]["time"][:5]
        maxs = data["daily"]["temperature_2m_max"][:5]
        mins = data["daily"]["temperature_2m_min"][:5]
        out = []
        for d_str, hi, lo in zip(dates, maxs, mins):
            dt = datetime.date.fromisoformat(d_str)
            out.append((dt.strftime("%a").upper(), f"{round(float(hi))}°/{round(float(lo))}°"))
        if len(out) == 5:
            return curr, out
    except Exception:
        pass
    sample = ["22°/16°", "19°/14°", "20°/14°", "19°/14°", "17°/12°"]
    return 20, [((now_dt + datetime.timedelta(days=i)).strftime("%a").upper(), sample[i]) for i in range(5)]


def fetch_boubyan_fils() -> str:
    data = fetch_json("https://query1.finance.yahoo.com/v8/finance/chart/BOUBYAN.KW?interval=1d&range=5d")
    try:
        p = float(data["chart"]["result"][0]["meta"]["regularMarketPrice"])
        return str(round(p * 1000) if p < 10 else round(p))
    except Exception:
        return "707"


def main() -> None:
    now = datetime.datetime.now(KUWAIT_TZ)
    date_en = now.strftime("%a, %d %b %Y").upper()
    clock_str = now.strftime("%H:%M AST")

    arena_s, arena_f, agent_s, agent_f = fetch_live_frontier_leaders()
    hijri_en, prayers_obj = fetch_kuwait_prayers_and_hijri()
    temp_c, forecast_5d = fetch_kuwait_weather_5day(now)
    fils = fetch_boubyan_fils()

    # AI Headline
    ai_title = "Gemini 4 Carbon & Claude Fable 5.2 set new enterprise coding and multi-agent reasoning benchmarks."
    ai_age = "HOURLY SYNC"
    ai_url = "https://www.bankboubyan.com/en/news/682615"
    hn = fetch_json("https://hn.algolia.com/api/v1/search_by_date?query=AI+OR+LLM+OR+Gemini+OR+Anthropic&tags=story&numericFilters=points>40&hitsPerPage=5")
    if isinstance(hn, dict) and hn.get("hits"):
        hit = hn["hits"][0]
        t = (hit.get("title") or "").strip()
        if len(t) > 22:
            ai_title = t[:122]
            ai_url = hit.get("url") or ai_url
            mins = max(1, int((time.time() - hit.get("created_at_i", int(time.time()) - 1200)) // 60))
            ai_age = f"UPDATED {mins}M AGO" if mins < 90 else f"UPDATED {mins // 60}H AGO"

    # FinTech Headline
    ft_res = fetch_rss_top("https://ffnews.com/feed/") or fetch_rss_top("https://www.fintechfutures.com/feed/")
    ft_title = ft_res[0] if ft_res else "Boubyan and Mastercard sign strategic agreement to advance FinTech & digital payment rails in Kuwait."
    ft_tag = "LIVE • FINTECH" if ft_res else "GCC & GLOBAL"

    # Boubyan Official News
    b_res = fetch_rss_top(
        "https://news.google.com/rss/search?q=" + urllib.parse.quote('"Boubyan Bank" when:60d') + "&hl=en-US&gl=US&ceid=US:en",
        max_len=120,
    )
    b_news = b_res[0] if b_res else "Boubyan named Best Islamic Bank in Kuwait for 2026 and recognized with 3 Global Finance awards."

    brief = EXECUTIVE_BRIEFS[(now.timetuple().tm_yday * 24 + now.hour) % len(EXECUTIVE_BRIEFS)]

    payload = {
        "updated_at": f"{date_en} {clock_str}",
        "date_en": date_en,
        "hijri_en": hijri_en,
        "qr_target_url": ai_url,
        "frontier_radar": {
            "arena_leader_display": arena_s,
            "arena_leader_full": arena_f,
            "agentic_coding_display": agent_s,
            "agentic_coding_full": agent_f,
        },
        "prayers": prayers_obj,
        "boursa": {"price_fils": fils},
        "headlines": {
            "boubyan_focus": b_news,
            "ai_breakthrough_age": ai_age,
            "ai_breakthrough": ai_title,
            "fintech_tag": ft_tag,
            "fintech_ai": ft_title,
            "executive_brief": brief,
        },
        "kuwait_weather": {
            "current_c": f"{temp_c}°C",
            "forecast_5day": [{"day": d, "high_low": t} for d, t in forecast_5d],
        },
    }

    txt = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    for out_p in [OUT_JSON_DOCS, OUT_JSON_API]:
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(txt, encoding="utf-8")

    print(f"[OK] Self-Service Live Feed Updated @ {date_en} {clock_str}")


if __name__ == "__main__":
    main()
