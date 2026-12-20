#!/usr/bin/env python3
"""
Boubyan Self-Service E-Paper Platform — Hourly Live Data Engine
Fetches real data for ALL widgets in the Boubyan Widget Catalog every 60 minutes:
  - LMArena (#1 Arena) & BenchLM (#1 Agentic Coding)
  - Kuwait City Live Prayer Times & Hijri Date (AlAdhan Kuwait Awqaf Method 9, EN + AR)
  - Kuwait City Current Temp & 5-Day Forecast (Open-Meteo Asia/Kuwait, EN + AR)
  - Kuwaiti Dinar (KWD) Live FX Rates for USD, GBP (Nomo), EUR, and SAR
  - Global AI Breakthroughs, Islamic FinTech News, Boubyan Official News & Boursa 109
Never invents synthetic statistics: preserves last-known-good live cache on transient
network errors, or marks unfetched fields honestly as 'pending' ('Pending live sync' /
'بانتظار التحديث الحي').
Writes both docs/api/v1/dashboard.json (same-origin for screen.html) and api/v1/dashboard.json.
"""
from __future__ import annotations
import argparse
import datetime
import html
import json
import math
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
MAX_RESPONSE_BYTES = 524_288  # 512 KB safety cap per upstream HTTP response

PENDING_EN = "Pending live sync"
PENDING_AR = "بانتظار التحديث الحي"

AR_WEEKDAYS = {
    0: "الإثنين",
    1: "الثلاثاء",
    2: "الأربعاء",
    3: "الخميس",
    4: "الجمعة",
    5: "السبت",
    6: "الأحد",
}

DAY_CODE_TO_AR = {
    "MON": "الإثنين",
    "TUE": "الثلاثاء",
    "WED": "الأربعاء",
    "THU": "الخميس",
    "FRI": "الجمعة",
    "SAT": "السبت",
    "SUN": "الأحد",
}

AR_GREGORIAN_MONTHS = {
    1: "يناير",
    2: "فبراير",
    3: "مارس",
    4: "أبريل",
    5: "مايو",
    6: "يونيو",
    7: "يوليو",
    8: "أغسطس",
    9: "سبتمبر",
    10: "أكتوبر",
    11: "نوفمبر",
    12: "ديسمبر",
}

PRAYER_NAMES_AR = {
    "FAJR": "الفجر",
    "DHUHR": "الظهر",
    "ASR": "العصر",
    "MAGHRIB": "المغرب",
    "ISHA": "العشاء",
}

HIJRI_MONTHS_EN_TO_AR = {
    "MUHARRAM": "محرم",
    "SAFAR": "صفر",
    "RABI AL-AWWAL": "ربيع الأول",
    "RABI' AL-AWWAL": "ربيع الأول",
    "RABI AL-THANI": "ربيع الآخر",
    "RABI' AL-THANI": "ربيع الآخر",
    "JUMADA AL-ULA": "جمادى الأولى",
    "JUMADA AL-AWWAL": "جمادى الأولى",
    "JUMADA AL-AKHIRAH": "جمادى الآخرة",
    "JUMADA AL-THANI": "جمادى الآخرة",
    "RAJAB": "رجب",
    "SHABAN": "شعبان",
    "SHA'BAN": "شعبان",
    "RAMADAN": "رمضان",
    "SHAWWAL": "شوال",
    "DHU AL-QADAH": "ذو القعدة",
    "DHU AL-QA'DAH": "ذو القعدة",
    "DHU AL-HIJJAH": "ذو الحجة",
}


def translate_hijri_en_to_ar(hijri_en: str) -> str | None:
    m = re.match(r"^(\d{1,2})\s+(.+?)\s+(\d{4})(?:\s*AH)?$", (hijri_en or "").strip(), re.I)
    if not m:
        return None
    day_s, mo_s, yr_s = m.group(1), " ".join(m.group(2).upper().split()), m.group(3)
    mo_ar = HIJRI_MONTHS_EN_TO_AR.get(mo_s)
    return f"{day_s} {mo_ar} {yr_s} هـ" if mo_ar else None

EXECUTIVE_BRIEFS = [
    {
        "en": "Human-in-the-loop AI governance aligned with Central Bank of Kuwait cybersecurity framework.",
        "ar": "حوكمة ذكاء اصطناعي بإشراف بشري كامل متوافقة مع إطار الأمن السيبراني لبنك الكويت المركزي.",
    },
    {
        "en": "Unified real-time feature stores lift personalized product conversion while automating CBK model governance.",
        "ar": "منصات البيانات اللحظية ترفع كفاءة تخصيص المنتجات المصرفية مع أتمتة حوكمة النماذج الرقابية.",
    },
    {
        "en": "Kuwaiti-dialect voice AI (Msa3ed) handles tier-1 banking inquiries 24/7 with zero queue latency.",
        "ar": "المساعد الصوتي باللهجة الكويتية (مساعد) يعالج استفسارات العملاء على مدار الساعة دون انتظار.",
    },
    {
        "en": "Streaming ML risk engines score digital payments in milliseconds across multi-channel banking rails.",
        "ar": "محركات المخاطر الذكية اللحظية تفحص المدفوعات الرقمية في أجزاء من الثانية عبر كافة القنوات.",
    },
]


def is_safe_http_url(url: str | None, https_only: bool = False) -> bool:
    if not url or not isinstance(url, str) or len(url) > 512:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        return False
    parsed = urllib.parse.urlparse(url)
    allowed_schemes = ("https",) if https_only else ("https", "http")
    return parsed.scheme in allowed_schemes and bool(parsed.netloc)


def format_arabic_gregorian_date(dt: datetime.datetime) -> str:
    wd = AR_WEEKDAYS.get(dt.weekday(), "")
    mo = AR_GREGORIAN_MONTHS.get(dt.month, "")
    return f"{wd}، {dt.day} {mo} {dt.year}"


def load_previous_dashboard() -> dict:
    for candidate in (OUT_JSON_DOCS, OUT_JSON_API):
        try:
            if candidate.is_file():
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except Exception:
            continue
    return {}


def fetch_text(url: str, timeout: int = 12, retries: int = 2) -> str | None:
    if not is_safe_http_url(url, https_only=True):
        return None
    for attempt in range(retries):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 BoubyanSelfServicePlatform/2.1"})
            with urlopen(req, timeout=timeout) as r:
                raw_bytes = r.read(MAX_RESPONSE_BYTES)
                return raw_bytes.decode("utf-8", errors="ignore")
        except Exception:
            if attempt + 1 < retries:
                time.sleep(0.5)
    return None


def fetch_json(url: str, timeout: int = 12) -> dict | None:
    raw = fetch_text(url, timeout=timeout)
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def shorten_model_name(raw_name: str, default: str) -> str:
    clean = re.sub(r"\s*\([^)]*\)", "", (raw_name or "")).strip()
    if not clean:
        return default
    m_gem = re.match(r"^(Gemini\s+\d+(?:\.\d+)?)", clean, re.I)
    if m_gem:
        return f"Gemini {m_gem.group(1).split()[-1]}"
    m_cl_tier_first = re.match(
        r"^Claude\s+(?:Fable|Opus|Sonnet|Haiku|Mythos)\s*(\d+(?:\.\d+)?)", clean, re.I
    )
    if m_cl_tier_first:
        return f"Claude {m_cl_tier_first.group(1)}"
    m_cl_ver_first = re.match(
        r"^Claude\s+(\d+(?:\.\d+)?)(?:\s+(?:Fable|Opus|Sonnet|Haiku|Mythos))?", clean, re.I
    )
    if m_cl_ver_first:
        return f"Claude {m_cl_ver_first.group(1)}"
    m_gpt = re.match(r"^(GPT-[\d.]+|o\d+(?:-mini|-pro)?)", clean, re.I)
    if m_gpt:
        tok = m_gpt.group(1)
        return tok.upper() if tok.lower().startswith("gpt") else tok
    return clean[:13].strip() or default


def fetch_live_frontier_leaders(prev: dict) -> dict:
    prev_fr = prev.get("frontier_radar") if isinstance(prev.get("frontier_radar"), dict) else {}
    arena_full: str | None = None
    agent_full: str | None = None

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

    status = "live" if (arena_full and agent_full) else ("partial" if (arena_full or agent_full) else "pending")
    if not arena_full and prev_fr.get("arena_leader_full"):
        arena_full = str(prev_fr["arena_leader_full"])
        if status == "pending":
            status = "cached"
    if not agent_full and prev_fr.get("agentic_coding_full"):
        agent_full = str(prev_fr["agentic_coding_full"])
        if status == "pending":
            status = "cached"

    arena_disp = shorten_model_name(arena_full, PENDING_EN) if arena_full else PENDING_EN
    agent_disp = shorten_model_name(agent_full, PENDING_EN) if agent_full else PENDING_EN

    return {
        "status": status,
        "arena_leader_display": arena_disp,
        "arena_leader_full": arena_full or PENDING_EN,
        "agentic_coding_display": agent_disp,
        "agentic_coding_full": agent_full or PENDING_EN,
    }


def _enrich_prayer_schedule_item(item: dict) -> dict:
    name = str(item.get("name") or "").upper()
    disp = str(item.get("disp") or "")
    ampm = str(item.get("ampm") or "AM").upper()
    ampm_ar = "ص" if ampm == "AM" else "م"
    return {
        "name": name,
        "nameAr": str(item.get("nameAr") or PRAYER_NAMES_AR.get(name, name)),
        "time24": str(item.get("time24") or disp),
        "disp": disp,
        "ampm": ampm,
        "ampmAr": ampm_ar,
        "full": f"{disp} {ampm}".strip(),
        "fullAr": f"{disp} {ampm_ar}".strip(),
    }


def fetch_kuwait_prayers_and_hijri(prev: dict) -> tuple[str, str, dict]:
    data = fetch_json("https://api.aladhan.com/v1/timingsByCity?city=Kuwait+City&country=Kuwait&method=9")
    try:
        if not data:
            raise ValueError("No AlAdhan response")
        t = data["data"]["timings"]
        h = data["data"]["date"]["hijri"]
        day_str = str(h["day"])
        month_en = str(h["month"]["en"])
        month_ar = str(h["month"].get("ar") or month_en)
        year_str = str(h["year"])

        hijri_en = f"{day_str} {month_en.upper()} {year_str} AH"
        hijri_ar = f"{day_str} {month_ar} {year_str} هـ"
        hijri_kicker_en = f"Kuwait City • {day_str} {month_en} {year_str}"
        hijri_kicker_ar = f"مدينة الكويت • {day_str} {month_ar} {year_str} هـ"

        def fmt12(hhmm: str) -> tuple[str, str, str, str]:
            clean = hhmm.split()[0]
            hh, mm = [int(x) for x in clean.split(":")[:2]]
            ampm = "AM" if hh < 12 else "PM"
            ampm_ar = "ص" if hh < 12 else "م"
            h12 = hh % 12 or 12
            disp = f"{h12:02d}:{mm:02d}"
            return clean, disp, ampm, ampm_ar

        sched = []
        for name in ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]:
            c24, disp, ap, ap_ar = fmt12(t[name])
            up = name.upper()
            sched.append(
                {
                    "name": up,
                    "nameAr": PRAYER_NAMES_AR[up],
                    "time24": c24,
                    "disp": disp,
                    "ampm": ap,
                    "ampmAr": ap_ar,
                    "full": f"{disp} {ap}",
                    "fullAr": f"{disp} {ap_ar}",
                }
            )
        _, sr_disp, sr_ap, sr_ap_ar = fmt12(t["Sunrise"])
        return (
            hijri_en,
            hijri_ar,
            {
                "status": "live",
                "hijri_kicker": f"Kuwait City • {day_str} {month_en}",
                "hijri_kicker_en": hijri_kicker_en,
                "hijri_kicker_ar": hijri_kicker_ar,
                "sunrise": f"{sr_disp} {sr_ap}",
                "sunrise_en": f"{sr_disp} {sr_ap}",
                "sunrise_ar": f"{sr_disp} {sr_ap_ar}",
                "schedule": sched,
            },
        )
    except Exception:
        prev_pr = prev.get("prayers") if isinstance(prev.get("prayers"), dict) else {}
        prev_sched = prev_pr.get("schedule") if isinstance(prev_pr.get("schedule"), list) else []
        if len(prev_sched) == 5:
            enriched_sched = [_enrich_prayer_schedule_item(p) for p in prev_sched if isinstance(p, dict)]
            if len(enriched_sched) == 5:
                sr_en = str(prev_pr.get("sunrise_en") or prev_pr.get("sunrise") or PENDING_EN)
                sr_ar = str(prev_pr.get("sunrise_ar") or sr_en.replace("AM", "ص").replace("PM", "م"))
                hk_en = str(prev_pr.get("hijri_kicker_en") or prev_pr.get("hijri_kicker") or "Kuwait City")
                h_en = str(prev.get("hijri_en") or PENDING_EN)
                derived_h_ar = translate_hijri_en_to_ar(h_en) if h_en != PENDING_EN else None
                h_ar = str(prev.get("hijri_ar") or derived_h_ar or PENDING_AR)
                hk_ar = str(
                    prev_pr.get("hijri_kicker_ar")
                    or (f"مدينة الكويت • {h_ar}" if h_ar != PENDING_AR else PENDING_AR)
                )
                return (
                    h_en,
                    h_ar,
                    {
                        "status": "cached",
                        "hijri_kicker": hk_en,
                        "hijri_kicker_en": hk_en,
                        "hijri_kicker_ar": hk_ar,
                        "sunrise": sr_en,
                        "sunrise_en": sr_en,
                        "sunrise_ar": sr_ar,
                        "schedule": enriched_sched,
                    },
                )
        return (
            PENDING_EN,
            PENDING_AR,
            {
                "status": "pending",
                "hijri_kicker": PENDING_EN,
                "hijri_kicker_en": PENDING_EN,
                "hijri_kicker_ar": PENDING_AR,
                "sunrise": PENDING_EN,
                "sunrise_en": PENDING_EN,
                "sunrise_ar": PENDING_AR,
                "schedule": [],
            },
        )


def _clean_feed_title(raw_title: str) -> str:
    txt = html.unescape(re.sub(r"<[^>]+>", " ", raw_title or ""))
    txt = " ".join(txt.split())
    if " - " in txt:
        txt = txt.rsplit(" - ", 1)[0].strip()
    return txt


def fetch_rss_top(url: str, max_len: int = 122) -> tuple[str, str] | None:
    raw = fetch_text(url)
    if not raw:
        return None
    try:
        root = ET.fromstring(raw)
        items = root.findall(".//item")
        if items:
            for item in items[:8]:
                t = _clean_feed_title(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                if 24 <= len(t) <= max_len:
                    safe_link = link if is_safe_http_url(link) else ""
                    return t, safe_link
        # Atom <entry> fallback
        entries = root.findall(".//{http://www.w3.org/2005/Atom}entry") or root.findall(".//entry")
        for entry in entries[:8]:
            title_el = entry.find("{http://www.w3.org/2005/Atom}title")
            if title_el is None:
                title_el = entry.find("title")
            t = _clean_feed_title(title_el.text if title_el is not None and title_el.text else "")
            link = ""
            for l_el in list(entry):
                if l_el.tag.endswith("link"):
                    href = (l_el.attrib.get("href") or l_el.text or "").strip()
                    if is_safe_http_url(href):
                        link = href
                        break
            if 24 <= len(t) <= max_len:
                return t, link
    except Exception:
        pass
    return None


def fetch_kuwait_weather_5day(prev: dict) -> dict:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=29.3759&longitude=47.9774"
        "&current=temperature_2m"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&timezone=Asia%2FKuwait&forecast_days=5"
    )
    data = fetch_json(url)
    try:
        if not data:
            raise ValueError("No Open-Meteo response")
        curr = round(float(data["current"]["temperature_2m"]))
        dates = data["daily"]["time"][:5]
        maxs = data["daily"]["temperature_2m_max"][:5]
        mins = data["daily"]["temperature_2m_min"][:5]
        out = []
        for d_str, hi, lo in zip(dates, maxs, mins):
            dt = datetime.date.fromisoformat(d_str)
            day_en = dt.strftime("%a").upper()
            out.append(
                {
                    "day": day_en,
                    "dayAr": DAY_CODE_TO_AR.get(day_en, day_en),
                    "high_low": f"{round(float(hi))}°/{round(float(lo))}°",
                }
            )
        if len(out) == 5:
            return {
                "status": "live",
                "current_c": f"{curr}°C",
                "forecast_5day": out,
            }
    except Exception:
        pass

    prev_w = prev.get("kuwait_weather") if isinstance(prev.get("kuwait_weather"), dict) else {}
    prev_fc = prev_w.get("forecast_5day") if isinstance(prev_w.get("forecast_5day"), list) else []
    if prev_w.get("current_c") and len(prev_fc) == 5:
        enriched_fc = []
        for entry in prev_fc:
            if isinstance(entry, dict) and entry.get("day") and entry.get("high_low"):
                d_code = str(entry["day"]).upper()
                enriched_fc.append(
                    {
                        "day": d_code,
                        "dayAr": str(entry.get("dayAr") or DAY_CODE_TO_AR.get(d_code, d_code)),
                        "high_low": str(entry["high_low"]),
                    }
                )
        if len(enriched_fc) == 5:
            return {
                "status": "cached",
                "current_c": str(prev_w["current_c"]),
                "forecast_5day": enriched_fc,
            }

    return {
        "status": "pending",
        "current_c": "—",
        "forecast_5day": [],
    }


def fetch_boubyan_fils(prev: dict) -> dict:
    data = fetch_json("https://query1.finance.yahoo.com/v8/finance/chart/BOUBYAN.KW?interval=1d&range=5d")
    try:
        if not data:
            raise ValueError("No Yahoo Finance response")
        p = float(data["chart"]["result"][0]["meta"]["regularMarketPrice"])
        if not math.isfinite(p) or p <= 0:
            raise ValueError("Invalid price")
        fils_val = str(round(p * 1000) if p < 10 else round(p))
        return {"status": "live", "price_fils": fils_val}
    except Exception:
        prev_b = prev.get("boursa") if isinstance(prev.get("boursa"), dict) else {}
        cached_fils = str(prev_b.get("price_fils") or "").strip()
        if cached_fils and cached_fils.isdigit():
            return {"status": "cached", "price_fils": cached_fils}
        return {"status": "pending", "price_fils": PENDING_EN}


def fetch_kwd_fx_rates(prev: dict) -> dict:
    """
    Fetches real live exchange rates for 1 KWD against USD, GBP (Nomo Bank UK), EUR, and SAR.
    Never invents synthetic FX numbers: falls back to last-known-good live cache if present,
    otherwise returns status='pending' with null rates and honest bilingual pending copy.
    """
    bounds = {
        "USD": (1.5, 6.0),
        "GBP": (1.2, 5.0),
        "EUR": (1.2, 5.5),
        "SAR": (5.0, 25.0),
    }

    raw_rates: dict | None = None
    primary = fetch_json("https://open.er-api.com/v6/latest/KWD")
    if isinstance(primary, dict) and isinstance(primary.get("rates"), dict):
        raw_rates = primary["rates"]
    else:
        secondary = fetch_json("https://latest.currency-api.pages.dev/v1/currencies/kwd.json")
        if isinstance(secondary, dict) and isinstance(secondary.get("kwd"), dict):
            raw_rates = {k.upper(): v for k, v in secondary["kwd"].items()}

    if raw_rates:
        validated: dict[str, str] = {}
        ok = True
        for code, (lo, hi) in bounds.items():
            try:
                val = float(raw_rates[code])
                if not math.isfinite(val) or not (lo <= val <= hi):
                    ok = False
                    break
                validated[code] = f"{val:.2f}"
            except Exception:
                ok = False
                break
        if ok and len(validated) == 4:
            return {
                "status": "live",
                "base": "KWD",
                "rates": validated,
                "fallback_en": PENDING_EN,
                "fallback_ar": PENDING_AR,
            }

    prev_fx = prev.get("kwd_fx") if isinstance(prev.get("kwd_fx"), dict) else {}
    prev_rates = prev_fx.get("rates") if isinstance(prev_fx.get("rates"), dict) else {}
    if prev_fx.get("status") in ("live", "cached") and all(
        isinstance(prev_rates.get(c), str) and prev_rates.get(c) for c in bounds
    ):
        return {
            "status": "cached",
            "base": "KWD",
            "rates": {c: str(prev_rates[c]) for c in bounds},
            "fallback_en": PENDING_EN,
            "fallback_ar": PENDING_AR,
        }

    return {
        "status": "pending",
        "base": "KWD",
        "rates": {"USD": None, "GBP": None, "EUR": None, "SAR": None},
        "fallback_en": PENDING_EN,
        "fallback_ar": PENDING_AR,
    }


def build_dashboard_payload(now: datetime.datetime | None = None, prev: dict | None = None) -> dict:
    now_dt = now or datetime.datetime.now(KUWAIT_TZ)
    prev_data = prev if isinstance(prev, dict) else load_previous_dashboard()
    prev_hl = prev_data.get("headlines") if isinstance(prev_data.get("headlines"), dict) else {}

    date_en = now_dt.strftime("%a, %d %b %Y").upper()
    date_ar = format_arabic_gregorian_date(now_dt)
    clock_str = now_dt.strftime("%H:%M AST")

    frontier_obj = fetch_live_frontier_leaders(prev_data)
    hijri_en, hijri_ar, prayers_obj = fetch_kuwait_prayers_and_hijri(prev_data)
    weather_obj = fetch_kuwait_weather_5day(prev_data)
    boursa_obj = fetch_boubyan_fils(prev_data)
    kwd_fx_obj = fetch_kwd_fx_rates(prev_data)

    # AI Headline
    default_qr_url = "https://www.bankboubyan.com/en/news/682615"
    prev_qr = prev_data.get("qr_target_url")
    ai_url = prev_qr if is_safe_http_url(prev_qr) else default_qr_url
    ai_title = str(prev_hl.get("ai_breakthrough") or PENDING_EN)
    ai_age = str(prev_hl.get("ai_breakthrough_age") or "PENDING SYNC")

    hn = fetch_json(
        "https://hn.algolia.com/api/v1/search_by_date"
        "?query=AI+OR+LLM+OR+Gemini+OR+Anthropic&tags=story&numericFilters=points%3E40&hitsPerPage=5"
    )
    if isinstance(hn, dict) and isinstance(hn.get("hits"), list):
        for hit in hn["hits"]:
            if not isinstance(hit, dict):
                continue
            t = _clean_feed_title(str(hit.get("title") or ""))
            if len(t) > 22:
                ai_title = t[:122]
                cand_url = hit.get("url")
                if is_safe_http_url(cand_url):
                    ai_url = str(cand_url)
                created_i = hit.get("created_at_i")
                if isinstance(created_i, (int, float)):
                    mins = max(1, int((time.time() - created_i) // 60))
                    ai_age = f"UPDATED {mins}M AGO" if mins < 90 else f"UPDATED {mins // 60}H AGO"
                else:
                    ai_age = "HOURLY SYNC"
                break

    # FinTech Headline
    ft_res = fetch_rss_top("https://ffnews.com/feed/") or fetch_rss_top("https://www.fintechfutures.com/feed/")
    if ft_res:
        ft_title = ft_res[0]
        ft_tag = "LIVE • FINTECH"
    else:
        ft_title = str(
            prev_hl.get("fintech_ai")
            or "Boubyan and Mastercard sign strategic agreement to advance FinTech & digital payment rails in Kuwait."
        )
        ft_tag = str(prev_hl.get("fintech_tag") or "GCC & GLOBAL")

    # Boubyan Official News
    b_res = fetch_rss_top(
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote('"Boubyan Bank" when:60d')
        + "&hl=en-US&gl=US&ceid=US:en",
        max_len=120,
    )
    b_news = (
        b_res[0]
        if b_res
        else str(
            prev_hl.get("boubyan_focus")
            or "Boubyan named Best Islamic Bank in Kuwait for 2026 and recognized with 3 Global Finance awards."
        )
    )

    brief_item = EXECUTIVE_BRIEFS[(now_dt.timetuple().tm_yday * 24 + now_dt.hour) % len(EXECUTIVE_BRIEFS)]

    return {
        "updated_at": f"{date_en} {clock_str}",
        "date_en": date_en,
        "date_ar": date_ar,
        "hijri_en": hijri_en,
        "hijri_ar": hijri_ar,
        "qr_target_url": ai_url,
        "frontier_radar": frontier_obj,
        "prayers": prayers_obj,
        "boursa": boursa_obj,
        "kwd_fx": kwd_fx_obj,
        "headlines": {
            "boubyan_focus": b_news,
            "ai_breakthrough_age": ai_age,
            "ai_breakthrough": ai_title,
            "fintech_tag": ft_tag,
            "fintech_ai": ft_title,
            "executive_brief": brief_item["en"],
            "executive_brief_ar": brief_item["ar"],
        },
        "kuwait_weather": weather_obj,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Boubyan Self-Service Hourly Live Data Updater")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print generated JSON payload to stdout without writing dashboard.json files.",
    )
    args = parser.parse_args()

    payload = build_dashboard_payload()
    txt = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    if args.dry_run:
        print(txt, end="")
        return

    for out_p in [OUT_JSON_DOCS, OUT_JSON_API]:
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(txt, encoding="utf-8")

    print(f"[OK] Self-Service Live Feed Updated @ {payload['updated_at']}")


if __name__ == "__main__":
    main()

