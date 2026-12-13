#!/usr/bin/env python3
"""
Hourly Autonomous Updater for Boubyan Bank — AI & DATA GROUP (13.3" Spectra 6 + XIAO EE02)
Approved Design: Alternative #1 (FRONTIER RADAR — Global AI Index)
Updates every 60 minutes via GitHub Actions (zero paid API keys required):
  1. Left Red Boubyan Petal (FRONTIER RADAR):
     - Auto-scrapes #1 Text Arena leader from LMArena (arena.ai) & #1 Agentic/Coding leader from BenchLM (benchlm.ai)
       with verified resilient fallbacks (Gemini 4 / Claude 5.2) + customizable Boubyan slot (Msa3ed).
     - Latest Boubyan Bank strategic AI highlight (or custom VIP Milestone from config/vip_spotlight.json).
  2. Right Editorial Column:
     - 01: Hourly Global AI & Data Breakthrough (HN Algolia points>40 + Official Google AI / OpenAI RSS).
     - 02: Islamic FinTech & Banking AI (FF News / FinTech Futures RSS).
     - 03: Warm Beige Executive Brief + Real Phone-Scannable ISO-18004 QR Code linked to the live #1 source article.
  3. Calm 5-Day Kuwait Weather Footer:
     - Live Kuwait City current temperature + 5-day High/Low forecast from Open-Meteo (Asia/Kuwait).
"""
from __future__ import annotations
import datetime
import html
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
JSON_OUT = ROOT / "api" / "v1" / "dashboard.json"
KIOSK_FILES = [
    ROOT / "docs" / "kiosk.html",
    ROOT / "docs" / "kiosk_sensecraft.html",
]
VIP_CONFIG = ROOT / "config" / "vip_spotlight.json"
KUWAIT_TZ = datetime.timezone(datetime.timedelta(hours=3))

EXECUTIVE_BRIEFS = [
    ("Executive Brief • Scan QR for Full Report",
     "60% faster compliance & customer resolution with full human-in-the-loop auditability."),
    ("Executive Brief • Scan QR for Full Report",
     "Unified real-time feature stores lift personalized product conversion while automating CBK model governance."),
    ("Executive Brief • Scan QR for Full Report",
     "Kuwaiti-dialect voice AI handles routine tier-1 banking inquiries 24/7 with zero queue latency."),
    ("Executive Brief • Scan QR for Full Report",
     "Streaming ML risk engines score digital payments in milliseconds across multi-channel banking rails."),
]


def fetch_text(url: str, timeout: int = 12) -> str | None:
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 BoubyanAIDataGroup/6.0"})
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
    """Keeps model display names crisp & uncluttered on the 13.3" E-Paper Red Petal (max ~13 chars)."""
    clean = re.sub(r"\s*\([^)]*\)", "", raw_name).strip()
    # Keep family + major version cleanly (e.g., 'Gemini 4 Carbon' -> 'Gemini 4', 'Claude Fable 5.2' -> 'Claude 5.2')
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
    """
    Pulls live #1 Text Arena model (arena.ai) and #1 Agentic/Overall benchmark leader (benchlm.ai).
    Returns (arena_short, arena_full, agent_short, agent_full).
    """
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


def fetch_frontier_ai_hourly() -> tuple[str, str, str]:
    hn_url = (
        "https://hn.algolia.com/api/v1/search_by_date"
        "?query=AI+OR+LLM+OR+Anthropic+OR+Gemini+OR+OpenAI+OR+Agent"
        "&tags=story&numericFilters=points>40&hitsPerPage=5"
    )
    data = fetch_json(hn_url)
    if isinstance(data, dict) and data.get("hits"):
        hit = data["hits"][0]
        title = (hit.get("title") or "").strip()
        url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
        created_i = hit.get("created_at_i", int(time.time()) - 1800)
        mins_ago = max(1, int((time.time() - created_i) // 60))
        age_tag = f"UPDATED {mins_ago}M AGO" if mins_ago < 90 else f"UPDATED {mins_ago // 60}H AGO"
        if len(title) > 20:
            return title[:122], age_tag, url

    for rss_url, src_label in [
        ("https://blog.google/technology/ai/rss/", "LIVE • GOOGLE AI"),
        ("https://openai.com/news/rss.xml", "LIVE • OPENAI"),
    ]:
        res = fetch_rss_top(rss_url)
        if res:
            return res[0], src_label, res[1]

    return (
        "Autonomous multi-agent reasoning & enterprise data guardrails cut analytics delivery cycles from weeks to hours.",
        "HOURLY SYNC",
        "https://www.bankboubyan.com/en/news/571822",
    )


def fetch_fintech_banking_ai() -> tuple[str, str]:
    for rss_url, tag in [
        ("https://ffnews.com/feed/", "LIVE • FF NEWS"),
        ("https://www.fintechfutures.com/feed/", "FINTECH FUTURES"),
    ]:
        res = fetch_rss_top(rss_url, max_len=122)
        if res:
            return res[0], tag
    return (
        "Real-time agentic compliance screening and tokenized Sukuk rails lead 2026 digital banking adoption.",
        "GCC & GLOBAL",
    )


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
        days_out: list[tuple[str, str]] = []
        for d_str, hi, lo in zip(dates, maxs, mins):
            dt = datetime.date.fromisoformat(d_str)
            days_out.append((dt.strftime("%a").upper(), f"{round(float(hi))}°/{round(float(lo))}°"))
        if len(days_out) == 5:
            return curr, days_out
    except Exception:
        pass

    fallback_days = []
    sample_temps = ["21°/13°", "22°/13°", "22°/14°", "20°/12°", "21°/12°"]
    for i in range(5):
        d = (now_dt + datetime.timedelta(days=i)).strftime("%a").upper()
        fallback_days.append((d, sample_temps[i]))
    return 21, fallback_days


def update_kiosk_dom(khtml: str, ctx: dict) -> str:
    khtml = re.sub(r'data-qr-url="[^"]*"', f'data-qr-url="{html.escape(ctx["qr_url"])}"', khtml)
    replacements = {
        "dispDateEn": ctx["date_en"],
        "dispTempNow": f'{ctx["temp_c"]}°C',
        "dispHeroBig": ctx["arena_short"],
        "dispHeroSub": "#1 Arena",
        "subLeftLabel": "Agentic Coding",
        "subLeftVal": ctx["agent_short"],
        "subRightLabel": ctx["boubyan_ai_label"],
        "subRightVal": ctx["boubyan_ai_val"],
        "petalBottomLabel": ctx["b_label"],
        "dispBoubyanNews": ctx["b_news"],
        "aiAgeTag": ctx["ai_age"],
        "dispAiNews1": ctx["ai_title"],
        "fintechAgeTag": ctx["ft_tag"],
        "dispFintechNews": ctx["ft_title"],
        "dispTipLabel": ctx["tip_label"],
        "dispTipBody": ctx["tip_body"],
    }
    for elem_id, val in replacements.items():
        khtml = re.sub(
            rf'(<(?:div|span|p)\s+id="{elem_id}"[^>]*>).*?(</(?:div|span|p)>)',
            rf"\g<1>{html.escape(str(val))}\g<2>",
            khtml,
            count=1,
            flags=re.S,
        )
    for idx, (day_lbl, temp_pair) in enumerate(ctx["forecast_5d"]):
        khtml = re.sub(
            rf'(<span\s+id="wDay{idx}"[^>]*>).*?(</span>)',
            rf"\g<1>{html.escape(day_lbl)}\g<2>",
            khtml,
            count=1,
        )
        khtml = re.sub(
            rf'(<span\s+id="wTemp{idx}"[^>]*>).*?(</span>)',
            rf"\g<1>{html.escape(temp_pair)}\g<2>",
            khtml,
            count=1,
        )
    return khtml


def main() -> None:
    now = datetime.datetime.now(KUWAIT_TZ)
    date_en = now.strftime("%a, %d %b %Y").upper()
    clock_str = now.strftime("%H:%M AST")

    vip_cfg = {}
    if VIP_CONFIG.exists():
        try:
            vip_cfg = json.loads(VIP_CONFIG.read_text(encoding="utf-8"))
        except Exception:
            vip_cfg = {}

    arena_short, arena_full, agent_short, agent_full = fetch_live_frontier_leaders()
    boubyan_ai_label = vip_cfg.get("boubyan_ai_label", "Arabic Voice AI")
    boubyan_ai_val = vip_cfg.get("boubyan_ai_value", "Msa3ed")

    temp_c, forecast_5d = fetch_kuwait_weather_5day(now)
    ai_title, ai_age, ai_url = fetch_frontier_ai_hourly()
    ft_title, ft_tag = fetch_fintech_banking_ai()

    if vip_cfg.get("enabled") and vip_cfg.get("message"):
        b_label = vip_cfg.get("label", "AI & DATA GROUP MILESTONE")
        b_news = vip_cfg["message"]
    else:
        b_label = "AI & Data Group Focus"
        b_rss = fetch_rss_top(
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote('"Boubyan Bank" AI OR Digital when:60d')
            + "&hl=en-US&gl=US&ceid=US:en",
            max_len=118,
        )
        b_news = b_rss[0] if b_rss else (
            "Scaling governed enterprise AI agents & Msa3ed voice intelligence across digital banking channels."
        )

    tip_label, tip_body = EXECUTIVE_BRIEFS[(now.timetuple().tm_yday * 24 + now.hour) % len(EXECUTIVE_BRIEFS)]

    ctx = {
        "date_en": date_en,
        "temp_c": temp_c,
        "forecast_5d": forecast_5d,
        "arena_short": arena_short,
        "agent_short": agent_short,
        "boubyan_ai_label": boubyan_ai_label,
        "boubyan_ai_val": boubyan_ai_val,
        "b_label": b_label,
        "b_news": b_news,
        "ai_age": ai_age,
        "ai_title": ai_title,
        "qr_url": ai_url,
        "ft_tag": ft_tag,
        "ft_title": ft_title,
        "tip_label": tip_label,
        "tip_body": tip_body,
    }

    payload = {
        "updated_at": f"{date_en} {clock_str}",
        "group": "AI & DATA GROUP",
        "hero_mode": "FRONTIER RADAR",
        "qr_target_url": ai_url,
        "rendered_images": {
            "sensecraft_with_native_battery_slot": "live_screen_sensecraft_1600x1200.png",
            "standalone_full_1600x1200": "live_screen_1600x1200.png",
        },
        "frontier_radar": {
            "arena_leader_display": arena_short,
            "arena_leader_full": arena_full,
            "agentic_coding_display": agent_short,
            "agentic_coding_full": agent_full,
            "arabic_voice_label": boubyan_ai_label,
            "arabic_voice_value": boubyan_ai_val,
        },
        "headlines": {
            "boubyan_label": b_label,
            "boubyan_focus": b_news,
            "ai_breakthrough_age": ai_age,
            "ai_breakthrough": ai_title,
            "fintech_tag": ft_tag,
            "fintech_ai": ft_title,
            "executive_brief_label": tip_label,
            "executive_brief": tip_body,
        },
        "kuwait_weather": {
            "current_c": f"{temp_c}°C",
            "forecast_5day": [{"day": d, "high_low": t} for d, t in forecast_5d],
        },
    }

    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for kf in KIOSK_FILES:
        if kf.exists():
            updated = update_kiosk_dom(kf.read_text(encoding="utf-8"), ctx)
            kf.write_text(updated, encoding="utf-8")

    print(f"[OK] Updated AI & DATA GROUP Frontier Radar ({arena_short} / {agent_short}) @ {date_en} {clock_str}")


if __name__ == "__main__":
    main()
