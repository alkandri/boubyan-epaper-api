#!/usr/bin/env python3
"""
Boubyan Bank On-Premise Intranet Self-Service E-Paper Server (Zero External Dependencies)
Run inside Boubyan Bank's network so Managers can open http://<server-ip>:8080,
sign in with RBAC / Enterprise SSO permissions, drag & drop widgets, manage broadcasts,
slot locks, and audit logs, and save directly to their physical 13.3" Spectra 6 screens
over Bank Wi-Fi while keeping physical display GET endpoints public.
"""
from __future__ import annotations
import argparse
import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
SCREENS_DIR = DOCS_DIR / "config" / "screens"
DATA_DIR = ROOT / "server" / "data"
BROADCAST_JSON_DOCS = DOCS_DIR / "api" / "v1" / "broadcast.json"
BROADCAST_JSON_API = ROOT / "api" / "v1" / "broadcast.json"

MAX_BODY_BYTES = 131_072  # 128 KB strict Content-Length cap
PBKDF2_ITERATIONS = 120_000
TOKEN_TTL_SECONDS = 86_400 * 30  # 30 days
LOCKOUT_MAX_FAILURES = 6
LOCKOUT_WINDOW_SECONDS = 30
AUDIT_MAX_ENTRIES = 250

VALID_ROLES = ("admin", "user", "assistant")
SLOT_KEYS = ("hero", "slot1", "slot2", "card", "footer")
PERMISSION_KEYS = ("widgets", "customize", "ai", "resize", "langTheme")
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{2,32}$")
EMAIL_RE = re.compile(r"^[a-z0-9_.+-]{1,80}@[a-z0-9.-]{2,80}$")
ARABIC_CHARS_RE = re.compile(r"[\u0600-\u06FF]+")
DUMMY_SALT_HEX = "0123456789abcdef0123456789abcdef"

EASTERN_DIGIT_TRANS = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٪",
    "01234567890123456789%",
)


def hash_password(password: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        PBKDF2_ITERATIONS,
    ).hex()


def verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    try:
        computed = hash_password(password, salt_hex)
        return hmac.compare_digest(computed, expected_hash_hex)
    except Exception:
        return False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(txt: str) -> bytes:
    pad = "=" * ((4 - (len(txt) % 4)) % 4)
    return base64.urlsafe_b64decode((txt + pad).encode("ascii"))


def _clean_label(val: object, max_len: int = 160) -> str:
    s = "".join(ch for ch in str(val or "") if ord(ch) >= 32 and ch not in "<>`").strip()
    return " ".join(s.split())[:max_len]


def _english_safe_text(val: object, fallback: str = "", max_len: int = 180) -> str:
    s = _clean_label(val, max_len=max_len * 2).translate(EASTERN_DIGIT_TRANS)
    s = ARABIC_CHARS_RE.sub(" ", s)
    s = " ".join(s.split()).strip(" -—•|:")
    return (s[:max_len] if s else fallback[:max_len])


def _english_fallback_name(username: str, display_en: str, display_ar: str) -> str:
    clean_en = _english_safe_text(display_en, fallback="", max_len=120)
    if clean_en:
        return clean_en
    nums = re.findall(r"#?\d+", str(display_ar or "").translate(EASTERN_DIGIT_TRANS))
    if nums:
        tag = nums[0] if nums[0].startswith("#") else f"#{nums[0]}"
        return f"Manager ({tag})"
    return f"User ({username})"


def _normalize_locked_slots(raw: object) -> dict[str, bool]:
    src = raw if isinstance(raw, dict) else {}
    return {sk: bool(src.get(sk, False)) for sk in SLOT_KEYS}


def public_user(u: dict) -> dict:
    raw_role = str(u.get("role") or "user").strip().lower()
    role = raw_role if raw_role in VALID_ROLES else "user"
    raw_perms = u.get("permissions") if isinstance(u.get("permissions"), dict) else {}
    if role == "admin":
        perms = {k: True for k in PERMISSION_KEYS}
        screens = ["*"]
    else:
        perms = {k: bool(raw_perms.get(k, True)) for k in PERMISSION_KEYS}
        raw_screens = u.get("screens") if isinstance(u.get("screens"), list) else []
        screens = []
        for s in raw_screens:
            s_str = "*" if str(s).strip() == "*" else re.sub(r"[^a-zA-Z0-9_-]", "", str(s))[:48]
            if s_str and s_str not in screens:
                screens.append(s_str)
    return {
        "username": str(u["username"]),
        "displayNameAr": str(u.get("displayNameAr") or u["username"]),
        "displayNameEn": _english_fallback_name(
            str(u["username"]),
            str(u.get("displayNameEn") or ""),
            str(u.get("displayNameAr") or ""),
        ),
        "role": role,
        "screens": screens,
        "permissions": perms,
        "mustChangePassword": bool(u.get("mustChangePassword", False)),
    }


def sanitize_broadcast_payload(raw: object, author: str = "admin", now_ms: int | None = None) -> dict:
    src = raw if isinstance(raw, dict) else {}
    ts_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    active = bool(src.get("active", False))

    raw_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(src.get("id") or ""))[:48]
    bc_id = raw_id if raw_id.startswith("bc_") else f"bc_{ts_ms}"

    raw_mode = str(src.get("mode") or "hero").strip().lower()
    mode = raw_mode if raw_mode in ("hero", "card", "both") else "hero"

    raw_screens = src.get("screens")
    screens: list[str] = []
    if isinstance(raw_screens, list):
        for item in raw_screens:
            s_val = "*" if str(item).strip() == "*" else re.sub(r"[^a-zA-Z0-9_-]", "", str(item))[:48]
            if s_val == "*":
                screens = ["*"]
                break
            if s_val and s_val not in screens:
                screens.append(s_val)
    if not screens:
        screens = ["*"]

    try:
        dur_mins = int(src.get("durationMinutes", 60))
    except (TypeError, ValueError):
        dur_mins = 60
    dur_mins = max(0, min(43_200, dur_mins))

    kicker_en = _english_safe_text(src.get("kickerEn"), fallback="EXECUTIVE BROADCAST", max_len=80)
    kicker_ar = _clean_label(src.get("kickerAr"), max_len=80) or "تعميم الإدارة التنفيذية"

    title_en = _english_safe_text(
        src.get("titleEn") or src.get("titleAr"),
        fallback="Executive Announcement" if active else "",
        max_len=120,
    )
    title_ar = _clean_label(src.get("titleAr"), max_len=120) or title_en

    big_val = _english_safe_text(src.get("bigVal"), fallback="", max_len=20)
    pill_en = _english_safe_text(src.get("pillEn"), fallback="OFFICIAL", max_len=40)
    pill_ar = _clean_label(src.get("pillAr"), max_len=40) or "تعميم رسمي"

    body_en = _english_safe_text(
        src.get("bodyEn") or src.get("bodyAr"),
        fallback="Official Boubyan Executive Management Broadcast." if active else "",
        max_len=280,
    )
    body_ar = _clean_label(src.get("bodyAr"), max_len=280) or body_en
    safe_author = _english_safe_text(src.get("author") or author, fallback="admin", max_len=40)

    if active:
        try:
            in_started = int(src.get("startedAt") or 0)
        except (TypeError, ValueError):
            in_started = 0
        started_at = in_started if in_started > 0 else ts_ms
        if dur_mins > 0:
            try:
                in_exp = int(src.get("expiresAt") or 0)
            except (TypeError, ValueError):
                in_exp = 0
            expires_at = in_exp if in_exp > started_at else (started_at + dur_mins * 60_000)
        else:
            expires_at = 0
    else:
        started_at = 0
        expires_at = 0

    return {
        "active": active,
        "id": bc_id,
        "mode": mode,
        "screens": screens,
        "kickerAr": kicker_ar,
        "kickerEn": kicker_en,
        "titleAr": title_ar,
        "titleEn": title_en,
        "bigVal": big_val,
        "pillAr": pill_ar,
        "pillEn": pill_en,
        "bodyAr": body_ar,
        "bodyEn": body_en,
        "durationMinutes": dur_mins,
        "startedAt": started_at,
        "expiresAt": expires_at,
        "author": safe_author,
    }


def _atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.parent / f".{target.name}.{secrets.token_hex(6)}.tmp"
    try:
        tmp.write_text(content, encoding="utf-8")
        os.replace(str(tmp), str(target))
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


class AuthStore:
    """Thread-safe PBKDF2 user store, HMAC token signer, audit logger, broadcast store, and SSO manager."""

    def __init__(
        self,
        data_dir: Path = DATA_DIR,
        screens_dir: Path = SCREENS_DIR,
        broadcast_paths: tuple[Path, ...] = (BROADCAST_JSON_DOCS, BROADCAST_JSON_API),
    ) -> None:
        self.data_dir = Path(data_dir)
        self.screens_dir = Path(screens_dir)
        self.broadcast_paths = tuple(Path(p) for p in broadcast_paths)
        self.users_file = self.data_dir / "users.json"
        self.secret_file = self.data_dir / "auth_secret.key"
        self.audit_file = self.data_dir / "audit_log.json"
        self.sso_file = self.data_dir / "sso_config.json"
        self.lock = threading.RLock()
        self._failed_logins: dict[tuple[str, str], tuple[int, float]] = {}

    def _get_or_create_secret(self) -> bytes:
        with self.lock:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            if self.secret_file.is_file():
                raw = self.secret_file.read_text(encoding="utf-8").strip()
                if len(raw) >= 64:
                    try:
                        return bytes.fromhex(raw[:64])
                    except ValueError:
                        pass
            secret_hex = secrets.token_hex(32)
            _atomic_write_text(self.secret_file, secret_hex + "\n")
            try:
                os.chmod(self.secret_file, 0o600)
            except OSError:
                pass
            return bytes.fromhex(secret_hex)

    def _make_user_record(
        self,
        username: str,
        password: str,
        role: str,
        display_ar: str,
        display_en: str,
        screens: list[str],
        permissions: dict[str, bool] | None = None,
        token_version: int = 1,
        must_change_password: bool = False,
    ) -> dict:
        salt_hex = secrets.token_hex(16)
        norm_role = role if role in VALID_ROLES else "user"
        all_true = {k: True for k in PERMISSION_KEYS}
        perms = (
            all_true
            if norm_role == "admin"
            else {k: bool((permissions or all_true).get(k, True)) for k in PERMISSION_KEYS}
        )
        return {
            "username": username,
            "passwordHash": hash_password(password, salt_hex),
            "salt": salt_hex,
            "role": norm_role,
            "displayNameAr": display_ar,
            "displayNameEn": display_en,
            "screens": ["*"] if norm_role == "admin" else list(screens),
            "permissions": perms,
            "tokenVersion": int(token_version),
            "mustChangePassword": bool(must_change_password),
        }

    def ensure_seeded(self) -> list[dict]:
        with self.lock:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            if self.users_file.is_file():
                try:
                    loaded = json.loads(self.users_file.read_text(encoding="utf-8"))
                    if isinstance(loaded, list) and len(loaded) > 0:
                        for item in loaded:
                            if isinstance(item, dict) and "mustChangePassword" not in item:
                                item["mustChangePassword"] = False
                        return loaded
                except Exception:
                    pass

            seeded = [
                self._make_user_record(
                    username="admin",
                    password="admin",
                    role="admin",
                    display_ar="مدير النظام (Admin)",
                    display_en="System Administrator",
                    screens=["*"],
                    must_change_password=False,
                ),
                self._make_user_record(
                    username="user101",
                    password="1234",
                    role="user",
                    display_ar="بو سعود (#101)",
                    display_en="Bu Saud (#101)",
                    screens=["101"],
                    must_change_password=False,
                ),
                self._make_user_record(
                    username="user102",
                    password="1234",
                    role="user",
                    display_ar="مكتب الإدارة العليا (#102)",
                    display_en="Executive Office (#102)",
                    screens=["102"],
                    must_change_password=False,
                ),
                self._make_user_record(
                    username="user103",
                    password="1234",
                    role="user",
                    display_ar="المصرفية الرقمية (#103)",
                    display_en="Digital Banking (#103)",
                    screens=["103"],
                    must_change_password=False,
                ),
                self._make_user_record(
                    username="user104",
                    password="1234",
                    role="user",
                    display_ar="المالية والخزينة (#104)",
                    display_en="Treasury & Finance (#104)",
                    screens=["104"],
                    must_change_password=False,
                ),
            ]
            self.save_users(seeded)
            return seeded

    def save_users(self, users: list[dict]) -> None:
        with self.lock:
            txt = json.dumps(users, ensure_ascii=False, indent=2) + "\n"
            _atomic_write_text(self.users_file, txt)
            try:
                os.chmod(self.users_file, 0o600)
            except OSError:
                pass

    # ---------------- Audit Log (server/data/audit_log.json, max 250) ----------------
    def load_audit_log(self) -> list[dict]:
        with self.lock:
            if self.audit_file.is_file():
                try:
                    entries = json.loads(self.audit_file.read_text(encoding="utf-8"))
                    if isinstance(entries, list):
                        return [e for e in entries if isinstance(e, dict)][:AUDIT_MAX_ENTRIES]
                except Exception:
                    pass
            return []

    def append_audit(
        self,
        actor: str,
        action: str,
        target: str = "",
        detail_ar: str = "",
        detail_en: str = "",
    ) -> dict:
        now_ms = int(time.time() * 1000)
        iso_str = datetime.datetime.fromtimestamp(now_ms / 1000.0, tz=datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        safe_actor = _english_safe_text(actor, fallback="anonymous", max_len=64)
        safe_action = _english_safe_text(action, fallback="event", max_len=48)
        safe_target = _english_safe_text(target, fallback="", max_len=80)
        safe_en = _english_safe_text(detail_en or detail_ar, fallback=safe_action, max_len=240)
        safe_ar = _clean_label(detail_ar, max_len=240) or safe_en

        entry = {
            "id": f"aud_{now_ms}_{secrets.token_hex(3)}",
            "ts": now_ms,
            "timeIso": iso_str,
            "actor": safe_actor,
            "action": safe_action,
            "target": safe_target,
            "detailAr": safe_ar,
            "detailEn": safe_en,
        }
        with self.lock:
            entries = self.load_audit_log()
            entries.insert(0, entry)
            trimmed = entries[:AUDIT_MAX_ENTRIES]
            _atomic_write_text(self.audit_file, json.dumps(trimmed, ensure_ascii=False, indent=2) + "\n")
            try:
                os.chmod(self.audit_file, 0o600)
            except OSError:
                pass
        return entry

    def clear_audit_log(self, actor: str) -> list[dict]:
        with self.lock:
            _atomic_write_text(self.audit_file, "[]\n")
            self.append_audit(
                actor=actor,
                action="audit_cleared",
                target="audit_log",
                detail_ar="تم مسح سجل الحوكمة بواسطة مدير النظام",
                detail_en="Governance audit log cleared by administrator",
            )
            return self.load_audit_log()

    # ---------------- Broadcast Override (docs/api/v1/broadcast.json & api/v1/broadcast.json) ----------------
    def get_broadcast(self, now_ms: int | None = None) -> dict:
        ts_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
        with self.lock:
            loaded: dict = {"active": False}
            for bp in self.broadcast_paths:
                if bp.is_file():
                    try:
                        cand = json.loads(bp.read_text(encoding="utf-8"))
                        if isinstance(cand, dict):
                            loaded = cand
                            break
                    except Exception:
                        continue

            if not loaded.get("active"):
                return sanitize_broadcast_payload({"active": False}, now_ms=ts_ms)

            bc = sanitize_broadcast_payload(loaded, author=str(loaded.get("author") or "admin"), now_ms=ts_ms)
            exp = int(bc.get("expiresAt") or 0)
            if bc["active"] and exp > 0 and ts_ms >= exp:
                bc["active"] = False
                bc["expiresAt"] = 0
                self._write_broadcast_files(bc)
            return bc

    def save_broadcast(self, raw_payload: dict, author: str, now_ms: int | None = None) -> dict:
        ts_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
        with self.lock:
            payload = dict(raw_payload)
            if payload.get("active"):
                # Fresh activation starts at current server timestamp unless explicitly unexpired
                payload["startedAt"] = ts_ms
                payload.pop("expiresAt", None)
            bc = sanitize_broadcast_payload(payload, author=author, now_ms=ts_ms)
            self._write_broadcast_files(bc)
            return bc

    def _write_broadcast_files(self, bc: dict) -> None:
        txt = json.dumps(bc, ensure_ascii=False, indent=2) + "\n"
        for bp in self.broadcast_paths:
            _atomic_write_text(bp, txt)

    # ---------------- Enterprise SSO Config (server/data/sso_config.json) ----------------
    def ensure_sso_config(self) -> dict:
        with self.lock:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            if self.sso_file.is_file():
                try:
                    loaded = json.loads(self.sso_file.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        return self._sanitize_sso_config(loaded)
                except Exception:
                    pass
            default_cfg = {
                "enabled": True,
                "providerName": "Microsoft Entra ID (Boubyan SSO)",
                "tenantId": "",
                "clientId": "",
                "allowedDomain": "bankboubyan.com",
                "mappings": [
                    {"email": "admin@bankboubyan.com", "username": "admin"},
                    {"email": "busaud@bankboubyan.com", "username": "user101"},
                    {"email": "ceo.office@bankboubyan.com", "username": "user102"},
                    {"email": "digital@bankboubyan.com", "username": "user103"},
                    {"email": "treasury@bankboubyan.com", "username": "user104"},
                ],
            }
            self._write_sso_config(default_cfg)
            return default_cfg

    def _sanitize_sso_config(self, raw: dict, fallback: dict | None = None) -> dict:
        base = fallback or {}
        enabled = bool(raw["enabled"]) if "enabled" in raw else bool(base.get("enabled", True))
        provider = _english_safe_text(
            raw.get("providerName") if "providerName" in raw else base.get("providerName"),
            fallback="Microsoft Entra ID (Boubyan SSO)",
            max_len=100,
        )
        tenant_id = re.sub(r"[^a-zA-Z0-9_.:/-]", "", str(raw.get("tenantId", base.get("tenantId", ""))))[:120]
        client_id = re.sub(r"[^a-zA-Z0-9_.:/-]", "", str(raw.get("clientId", base.get("clientId", ""))))[:120]
        raw_dom = str(raw.get("allowedDomain", base.get("allowedDomain", "bankboubyan.com"))).strip().lower().lstrip("@")
        allowed_domain = re.sub(r"[^a-z0-9.-]", "", raw_dom)[:80] or "bankboubyan.com"

        raw_mappings = raw.get("mappings") if isinstance(raw.get("mappings"), list) else base.get("mappings", [])
        clean_mappings: list[dict[str, str]] = []
        seen_emails: set[str] = set()
        for item in raw_mappings:
            if not isinstance(item, dict):
                continue
            em = str(item.get("email") or "").strip().lower()
            un = str(item.get("username") or "").strip().lower()
            if EMAIL_RE.match(em) and USERNAME_RE.match(un) and em not in seen_emails:
                clean_mappings.append({"email": em, "username": un})
                seen_emails.add(em)

        return {
            "enabled": enabled,
            "providerName": provider,
            "tenantId": tenant_id,
            "clientId": client_id,
            "allowedDomain": allowed_domain,
            "mappings": clean_mappings,
        }

    def save_sso_config(self, raw: dict) -> dict:
        with self.lock:
            current = self.ensure_sso_config()
            updated = self._sanitize_sso_config(raw, fallback=current)
            self._write_sso_config(updated)
            return updated

    def _write_sso_config(self, cfg: dict) -> None:
        _atomic_write_text(self.sso_file, json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
        try:
            os.chmod(self.sso_file, 0o600)
        except OSError:
            pass

    # ---------------- Session Tokens & Brute-Force Guard ----------------
    def issue_token(self, user: dict, now_ts: int | None = None) -> str:
        secret = self._get_or_create_secret()
        now = int(time.time()) if now_ts is None else int(now_ts)
        payload = {
            "u": str(user["username"]),
            "tv": int(user.get("tokenVersion", 1)),
            "exp": now + TOKEN_TTL_SECONDS,
        }
        b64_payload = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        sig = hmac.new(secret, b64_payload.encode("ascii"), hashlib.sha256).digest()
        return f"{b64_payload}.{_b64url_encode(sig)}"

    def verify_token(self, token: str, now_ts: int | None = None) -> dict | None:
        if not token or not isinstance(token, str) or len(token) > 1024 or "." not in token:
            return None
        parts = token.split(".")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            return None
        b64_payload, b64_sig = parts
        secret = self._get_or_create_secret()
        expected_sig = _b64url_encode(hmac.new(secret, b64_payload.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(b64_sig, expected_sig):
            return None
        try:
            payload = json.loads(_b64url_decode(b64_payload).decode("utf-8"))
            if not isinstance(payload, dict):
                return None
            username = str(payload.get("u") or "").strip().lower()
            tv = int(payload.get("tv", -1))
            exp = int(payload.get("exp", 0))
        except Exception:
            return None

        now = int(time.time()) if now_ts is None else int(now_ts)
        if exp <= now:
            return None

        with self.lock:
            users = self.ensure_seeded()
            for u in users:
                if str(u.get("username", "")).lower() == username:
                    if int(u.get("tokenVersion", 1)) == tv:
                        return u
                    return None
        return None

    def check_lockout(self, client_ip: str, username: str) -> int:
        key = (client_ip, username)
        now = time.monotonic()
        with self.lock:
            entry = self._failed_logins.get(key)
            if not entry:
                return 0
            count, unlock_at = entry
            if unlock_at > now:
                return max(1, int(unlock_at - now + 0.999))
            if count >= LOCKOUT_MAX_FAILURES and unlock_at <= now:
                self._failed_logins.pop(key, None)
            return 0

    def record_login_failure(self, client_ip: str, username: str) -> int:
        key = (client_ip, username)
        now = time.monotonic()
        with self.lock:
            count, unlock_at = self._failed_logins.get(key, (0, 0.0))
            if unlock_at > now:
                return max(1, int(unlock_at - now + 0.999))
            if count >= LOCKOUT_MAX_FAILURES and unlock_at <= now:
                count = 0
            count += 1
            if count >= LOCKOUT_MAX_FAILURES:
                self._failed_logins[key] = (count, now + LOCKOUT_WINDOW_SECONDS)
                return LOCKOUT_WINDOW_SECONDS
            self._failed_logins[key] = (count, 0.0)
            return 0

    def clear_login_failures(self, client_ip: str, username: str) -> None:
        with self.lock:
            self._failed_logins.pop((client_ip, username), None)


DEFAULT_AUTH_STORE = AuthStore(DATA_DIR, SCREENS_DIR, (BROADCAST_JSON_DOCS, BROADCAST_JSON_API))


class BoubyanSelfServiceHandler(SimpleHTTPRequestHandler):
    auth_store: AuthStore = DEFAULT_AUTH_STORE

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DOCS_DIR), **kwargs)

    def _route_path(self) -> str:
        return urllib.parse.urlsplit(self.path).path.rstrip("/") or "/"

    def _client_ip(self) -> str:
        if isinstance(self.client_address, tuple) and len(self.client_address) >= 1:
            return str(self.client_address[0])
        return "0.0.0.0"

    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self, allow_empty: bool = False) -> tuple[dict | None, int, str]:
        try:
            raw_hdr = self.headers.get("Content-Length")
            length = 0 if raw_hdr is None else int(raw_hdr)
        except ValueError:
            return None, 400, "Invalid Content-Length header"

        if length < 0:
            return None, 400, "Negative Content-Length not allowed"
        if length > MAX_BODY_BYTES:
            return None, 413, f"Payload exceeds {MAX_BODY_BYTES} bytes limit"

        if length == 0:
            if allow_empty:
                return {}, 200, ""
            return None, 400, "Empty request body"

        try:
            raw_bytes = self.rfile.read(length)
            raw_str = raw_bytes.decode("utf-8")
        except Exception:
            return None, 400, "Malformed UTF-8 request body"

        if not raw_str.strip():
            if allow_empty:
                return {}, 200, ""
            return None, 400, "Empty JSON payload"

        try:
            parsed = json.loads(raw_str)
        except Exception:
            return None, 400, "Malformed JSON payload"

        if not isinstance(parsed, dict):
            return None, 400, "JSON object payload required"
        return parsed, 200, ""

    def _get_bearer_user(self) -> dict | None:
        hdr = (self.headers.get("Authorization") or "").strip()
        if len(hdr) <= 7 or hdr[:7].lower() != "bearer ":
            return None
        token = hdr[7:].strip()
        return self.auth_store.verify_token(token)

    def do_GET(self) -> None:
        route = self._route_path()
        if route == "/api/auth/me":
            user = self._get_bearer_user()
            if not user:
                self._send_json(401, {"status": "error", "error": "Unauthorized"})
                return
            self._send_json(200, {"status": "ok", "user": public_user(user)})
            return

        if route == "/api/users":
            user = self._get_bearer_user()
            if not user:
                self._send_json(401, {"status": "error", "error": "Unauthorized"})
                return
            if user.get("role") != "admin":
                self._send_json(403, {"status": "error", "error": "Admin privileges required"})
                return
            with self.auth_store.lock:
                users = self.auth_store.ensure_seeded()
                safe_list = [public_user(u) for u in users]
            self._send_json(200, {"status": "ok", "users": safe_list})
            return

        if route == "/api/audit_log":
            user = self._get_bearer_user()
            if not user:
                self._send_json(401, {"status": "error", "error": "Unauthorized"})
                return
            if user.get("role") != "admin":
                self._send_json(403, {"status": "error", "error": "Admin privileges required"})
                return
            entries = self.auth_store.load_audit_log()
            self._send_json(200, {"status": "ok", "entries": entries})
            return

        if route == "/api/broadcast":
            # Public read-only so physical E-Paper displays (screen.html) never require auth
            bc = self.auth_store.get_broadcast()
            self._send_json(200, {"status": "ok", "broadcast": bc})
            return

        if route == "/api/sso_config":
            cfg = self.auth_store.ensure_sso_config()
            caller = self._get_bearer_user()
            if caller and caller.get("role") == "admin":
                self._send_json(200, {"status": "ok", "config": cfg})
            else:
                public_cfg = {
                    "enabled": cfg["enabled"],
                    "providerName": cfg["providerName"],
                    "allowedDomain": cfg["allowedDomain"],
                }
                self._send_json(200, {"status": "ok", "config": public_cfg})
            return

        # Keep GET for screen.html, config/screens/*.json, api/v1/*.json, index.html, hub.html 100% public
        super().do_GET()

    def do_POST(self) -> None:
        route = self._route_path()

        if route == "/api/auth/login":
            self._handle_login()
            return
        if route == "/api/auth/sso_login":
            self._handle_sso_login()
            return
        if route == "/api/auth/logout":
            self._handle_logout()
            return
        if route == "/api/auth/change_password":
            self._handle_change_password()
            return
        if route == "/api/users/save":
            self._handle_users_save()
            return
        if route == "/api/users/delete":
            self._handle_users_delete()
            return
        if route == "/api/delete_screen":
            self._handle_delete_screen()
            return
        if route == "/api/save_screen":
            self._handle_save_screen()
            return
        if route == "/api/audit_log/clear":
            self._handle_audit_clear()
            return
        if route == "/api/broadcast":
            self._handle_broadcast_save()
            return
        if route == "/api/sso_config":
            self._handle_sso_config_save()
            return

        self._send_json(404, {"status": "error", "error": "Endpoint not found"})

    def _handle_login(self) -> None:
        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        username = str(data.get("username") or "").strip().lower()
        password = data.get("password")
        if not isinstance(password, str) or not USERNAME_RE.match(username):
            self.auth_store.append_audit(
                actor=username or "unknown",
                action="login_failed",
                target=username or "unknown",
                detail_ar="محاولة دخول غير صالحة",
                detail_en="Invalid login request format",
            )
            self._send_json(401, {"status": "error", "error": "Invalid username or password"})
            return

        client_ip = self._client_ip()
        wait_s = self.auth_store.check_lockout(client_ip, username)
        if wait_s > 0:
            self.auth_store.append_audit(
                actor=username,
                action="login_failed",
                target=username,
                detail_ar=f"حظر مؤقت بعد محاولات فاشلة ({wait_s} ثانية)",
                detail_en=f"Account temporarily locked ({wait_s}s remaining)",
            )
            self._send_json(
                429,
                {"status": "error", "error": f"Too many failed login attempts. Try again in {wait_s}s."},
            )
            return

        with self.auth_store.lock:
            users = self.auth_store.ensure_seeded()
            matched = next((u for u in users if str(u.get("username", "")).lower() == username), None)

        if matched is None:
            hash_password(password[:256], DUMMY_SALT_HEX)
            rem_lock = self.auth_store.record_login_failure(client_ip, username)
            self.auth_store.append_audit(
                actor=username,
                action="login_failed",
                target=username,
                detail_ar=f"فشل تسجيل الدخول لاسم مستخدم غير معروف ({username})",
                detail_en=f"Failed login attempt for unknown user ({username})",
            )
            if rem_lock > 0:
                self._send_json(
                    429,
                    {"status": "error", "error": f"Too many failed login attempts. Try again in {rem_lock}s."},
                )
                return
            self._send_json(401, {"status": "error", "error": "Invalid username or password"})
            return

        if not verify_password(password, str(matched.get("salt", "")), str(matched.get("passwordHash", ""))):
            rem_lock = self.auth_store.record_login_failure(client_ip, username)
            self.auth_store.append_audit(
                actor=username,
                action="login_failed",
                target=username,
                detail_ar=f"كلمة مرور غير صحيحة للمستخدم ({username})",
                detail_en=f"Incorrect password for user ({username})",
            )
            if rem_lock > 0:
                self._send_json(
                    429,
                    {"status": "error", "error": f"Too many failed login attempts. Try again in {rem_lock}s."},
                )
                return
            self._send_json(401, {"status": "error", "error": "Invalid username or password"})
            return

        self.auth_store.clear_login_failures(client_ip, username)
        token = self.auth_store.issue_token(matched)
        self.auth_store.append_audit(
            actor=username,
            action="login",
            target=username,
            detail_ar=f"تسجيل دخول ناجح ({username})",
            detail_en=f"User signed in ({username}, role={matched.get('role', 'user')})",
        )
        self._send_json(200, {"status": "ok", "token": token, "user": public_user(matched)})

    def _handle_sso_login(self) -> None:
        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        cfg = self.auth_store.ensure_sso_config()
        if not cfg.get("enabled", False):
            self._send_json(403, {"status": "error", "error": "Enterprise SSO is currently disabled"})
            return

        email = str(data.get("email") or "").strip().lower()
        if not EMAIL_RE.match(email):
            self.auth_store.append_audit(
                actor="sso",
                action="login_failed",
                target=email or "invalid_email",
                detail_ar="بريد إلكتروني غير صالح للدخول الموحد",
                detail_en="Invalid corporate email format for SSO login",
            )
            self._send_json(401, {"status": "error", "error": "Invalid corporate email address"})
            return

        _, _, domain = email.rpartition("@")
        allowed_domain = str(cfg.get("allowedDomain") or "bankboubyan.com").strip().lower().lstrip("@")
        if allowed_domain and domain != allowed_domain:
            self.auth_store.append_audit(
                actor=email,
                action="login_failed",
                target=email,
                detail_ar=f"نطاق البريد مرفوض في الدخول الموحد ({domain})",
                detail_en=f"Rejected SSO email domain ({domain}); allowed: {allowed_domain}",
            )
            self._send_json(
                403,
                {"status": "error", "error": f"Corporate email must belong to @{allowed_domain}"},
            )
            return

        mappings = cfg.get("mappings") if isinstance(cfg.get("mappings"), list) else []
        mapped_username = next(
            (str(m.get("username") or "").strip().lower() for m in mappings if str(m.get("email") or "").lower() == email),
            "",
        )
        password = data.get("password")
        pw_str = password if isinstance(password, str) else ""
        client_ip = self._client_ip()

        if not mapped_username:
            wait_s = self.auth_store.check_lockout(client_ip, email)
            if wait_s > 0:
                self.auth_store.append_audit(
                    actor=email,
                    action="login_failed",
                    target=email,
                    detail_ar=f"حظر مؤقت للدخول الموحد ({wait_s} ثانية)",
                    detail_en=f"SSO login temporarily locked ({wait_s}s remaining)",
                )
                self._send_json(
                    429,
                    {"status": "error", "error": f"Too many failed login attempts. Try again in {wait_s}s."},
                )
                return
            hash_password(pw_str[:256], DUMMY_SALT_HEX)
            rem_lock = self.auth_store.record_login_failure(client_ip, email)
            self.auth_store.append_audit(
                actor=email,
                action="login_failed",
                target=email,
                detail_ar=f"البريد غير مربوط بحساب مستخدم ({email})",
                detail_en=f"Corporate email is not mapped to a portal account ({email})",
            )
            if rem_lock > 0:
                self._send_json(
                    429,
                    {"status": "error", "error": f"Too many failed login attempts. Try again in {rem_lock}s."},
                )
                return
            self._send_json(401, {"status": "error", "error": "Invalid corporate credentials"})
            return

        wait_s = self.auth_store.check_lockout(client_ip, mapped_username)
        if wait_s > 0:
            self.auth_store.append_audit(
                actor=mapped_username,
                action="login_failed",
                target=email,
                detail_ar=f"حظر مؤقت بعد محاولات فاشلة ({wait_s} ثانية)",
                detail_en=f"Account temporarily locked ({wait_s}s remaining)",
            )
            self._send_json(
                429,
                {"status": "error", "error": f"Too many failed login attempts. Try again in {wait_s}s."},
            )
            return

        with self.auth_store.lock:
            users = self.auth_store.ensure_seeded()
            matched = next((u for u in users if str(u.get("username", "")).lower() == mapped_username), None)

        if matched is None:
            hash_password(pw_str[:256], DUMMY_SALT_HEX)
            rem_lock = self.auth_store.record_login_failure(client_ip, mapped_username)
            self.auth_store.append_audit(
                actor=email,
                action="login_failed",
                target=mapped_username,
                detail_ar=f"الحساب المربوط غير موجود ({mapped_username})",
                detail_en=f"Mapped SSO user account not found ({mapped_username})",
            )
            if rem_lock > 0:
                self._send_json(
                    429,
                    {"status": "error", "error": f"Too many failed login attempts. Try again in {rem_lock}s."},
                )
                return
            self._send_json(401, {"status": "error", "error": "Invalid corporate credentials"})
            return

        if not pw_str or not verify_password(pw_str, str(matched.get("salt", "")), str(matched.get("passwordHash", ""))):
            rem_lock = self.auth_store.record_login_failure(client_ip, mapped_username)
            self.auth_store.append_audit(
                actor=mapped_username,
                action="login_failed",
                target=email,
                detail_ar=f"كلمة مرور غير صحيحة للدخول الموحد ({email})",
                detail_en=f"Invalid SSO password for {email} ({mapped_username})",
            )
            if rem_lock > 0:
                self._send_json(
                    429,
                    {"status": "error", "error": f"Too many failed login attempts. Try again in {rem_lock}s."},
                )
                return
            self._send_json(401, {"status": "error", "error": "Invalid corporate credentials"})
            return

        self.auth_store.clear_login_failures(client_ip, mapped_username)
        token = self.auth_store.issue_token(matched)
        self.auth_store.append_audit(
            actor=str(matched["username"]),
            action="sso_login",
            target=email,
            detail_ar=f"دخول موحد SSO ناجح عبر {email}",
            detail_en=f"Boubyan SSO sign-in via {email} -> {matched['username']}",
        )
        self._send_json(200, {"status": "ok", "token": token, "user": public_user(matched)})

    def _handle_logout(self) -> None:
        _, code, err = self._read_json_body(allow_empty=True)
        if code not in (200,):
            self._send_json(code, {"status": "error", "error": err})
            return
        user = self._get_bearer_user()
        if user is not None:
            with self.auth_store.lock:
                users = self.auth_store.ensure_seeded()
                for u in users:
                    if str(u.get("username", "")).lower() == str(user.get("username", "")).lower():
                        u["tokenVersion"] = int(u.get("tokenVersion", 1)) + 1
                        break
                self.auth_store.save_users(users)
        self._send_json(200, {"status": "ok"})

    def _handle_change_password(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        cur_pw = data.get("currentPassword")
        new_pw = data.get("newPassword")
        if not isinstance(cur_pw, str) or not isinstance(new_pw, str):
            self._send_json(400, {"status": "error", "error": "currentPassword and newPassword are required"})
            return
        if len(new_pw) < 3 or len(new_pw) > 256:
            self._send_json(400, {"status": "error", "error": "New password must be between 3 and 256 characters"})
            return

        with self.auth_store.lock:
            users = self.auth_store.ensure_seeded()
            target = next(
                (u for u in users if str(u.get("username", "")).lower() == str(caller.get("username", "")).lower()),
                None,
            )
            if target is None:
                self._send_json(401, {"status": "error", "error": "Unauthorized"})
                return
            if not verify_password(cur_pw, str(target.get("salt", "")), str(target.get("passwordHash", ""))):
                self._send_json(401, {"status": "error", "error": "Current password is incorrect"})
                return
            if bool(target.get("mustChangePassword", False)) and new_pw == cur_pw:
                self._send_json(
                    400,
                    {"status": "error", "error": "New password must differ from temporary password"},
                )
                return

            new_salt = secrets.token_hex(16)
            target["salt"] = new_salt
            target["passwordHash"] = hash_password(new_pw, new_salt)
            target["tokenVersion"] = int(target.get("tokenVersion", 1)) + 1
            target["mustChangePassword"] = False
            self.auth_store.save_users(users)
            fresh_token = self.auth_store.issue_token(target)
            safe_u = public_user(target)

        self.auth_store.append_audit(
            actor=str(safe_u["username"]),
            action="password_change",
            target=str(safe_u["username"]),
            detail_ar=f"تم تحديث كلمة المرور للمستخدم ({safe_u['username']})",
            detail_en=f"Password updated by user ({safe_u['username']})",
        )
        self._send_json(200, {"status": "ok", "token": fresh_token, "user": safe_u})

    def _handle_users_save(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return
        if caller.get("role") != "admin":
            self._send_json(403, {"status": "error", "error": "Admin privileges required"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        username = str(data.get("username") or "").strip().lower()
        if not USERNAME_RE.match(username):
            self._send_json(
                400,
                {"status": "error", "error": "Invalid username (2-32 chars: a-z, 0-9, _, ., -)"},
            )
            return

        raw_pw = data.get("password")
        pw_str = str(raw_pw) if isinstance(raw_pw, str) else ""

        with self.auth_store.lock:
            users = self.auth_store.ensure_seeded()
            existing = next((u for u in users if str(u.get("username", "")).lower() == username), None)

            default_role = str(existing.get("role") or "user") if existing else "user"
            role = str(data.get("role") or default_role).strip().lower()
            if role not in VALID_ROLES:
                self._send_json(
                    400,
                    {"status": "error", "error": "Role must be 'admin', 'user', or 'assistant'"},
                )
                return

            if existing is not None and existing.get("role") == "admin" and role != "admin":
                admin_count = sum(1 for u in users if u.get("role") == "admin")
                if admin_count <= 1:
                    self._send_json(
                        400,
                        {"status": "error", "error": "Cannot remove admin role from the last remaining admin"},
                    )
                    return

            raw_screens = data.get("screens")
            if role == "admin":
                clean_screens = ["*"]
            elif isinstance(raw_screens, list):
                clean_screens = []
                for item in raw_screens:
                    s_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(item))[:48]
                    if s_id and s_id not in clean_screens:
                        clean_screens.append(s_id)
            elif existing is not None and isinstance(existing.get("screens"), list):
                clean_screens = [s for s in existing["screens"] if s != "*"]
            else:
                clean_screens = []

            raw_perms = data.get("permissions")
            if role == "admin":
                clean_perms = {k: True for k in PERMISSION_KEYS}
            elif isinstance(raw_perms, dict):
                base_p = existing.get("permissions", {}) if existing else {}
                clean_perms = {k: bool(raw_perms.get(k, base_p.get(k, True))) for k in PERMISSION_KEYS}
            elif existing is not None and isinstance(existing.get("permissions"), dict):
                clean_perms = {k: bool(existing["permissions"].get(k, True)) for k in PERMISSION_KEYS}
            else:
                clean_perms = {k: True for k in PERMISSION_KEYS}

            in_ar = _clean_label(data.get("displayNameAr"), max_len=120)
            in_en = _clean_label(data.get("displayNameEn"), max_len=120)
            is_new_user = existing is None

            if is_new_user:
                if len(pw_str) < 3 or len(pw_str) > 256:
                    self._send_json(
                        400,
                        {"status": "error", "error": "Password (min 3 characters) is required for new users"},
                    )
                    return
                disp_en = _english_fallback_name(username, in_en, in_ar)
                disp_ar = in_ar or disp_en
                must_change = bool(data.get("mustChangePassword", True))
                saved_user = self.auth_store._make_user_record(
                    username=username,
                    password=pw_str,
                    role=role,
                    display_ar=disp_ar,
                    display_en=disp_en,
                    screens=clean_screens,
                    permissions=clean_perms,
                    token_version=1,
                    must_change_password=must_change,
                )
                users.append(saved_user)
            else:
                if pw_str != "":
                    if len(pw_str) < 3 or len(pw_str) > 256:
                        self._send_json(
                            400,
                            {"status": "error", "error": "Password must be between 3 and 256 characters"},
                        )
                        return
                    new_salt = secrets.token_hex(16)
                    existing["salt"] = new_salt
                    existing["passwordHash"] = hash_password(pw_str, new_salt)
                    existing["tokenVersion"] = int(existing.get("tokenVersion", 1)) + 1

                existing["role"] = role
                existing["screens"] = clean_screens
                existing["permissions"] = clean_perms
                if isinstance(data.get("mustChangePassword"), bool):
                    existing["mustChangePassword"] = data["mustChangePassword"]
                elif "mustChangePassword" not in existing:
                    existing["mustChangePassword"] = False

                if in_en:
                    existing["displayNameEn"] = _english_fallback_name(username, in_en, in_ar)
                elif not existing.get("displayNameEn"):
                    existing["displayNameEn"] = _english_fallback_name(username, "", in_ar)
                if in_ar:
                    existing["displayNameAr"] = in_ar
                elif not existing.get("displayNameAr"):
                    existing["displayNameAr"] = existing["displayNameEn"]
                saved_user = existing

            self.auth_store.save_users(users)
            safe_saved = public_user(saved_user)
            safe_all = [public_user(u) for u in users]

        verb_en = "Created" if is_new_user else "Updated"
        verb_ar = "إنشاء" if is_new_user else "تحديث"
        self.auth_store.append_audit(
            actor=str(caller["username"]),
            action="user_save",
            target=username,
            detail_ar=f"{verb_ar} حساب {username} (الدور: {role}، الشاشات: {','.join(safe_saved['screens']) or '-'})",
            detail_en=f"{verb_en} user {username} (role={role}, screens={','.join(safe_saved['screens']) or '-'}, forcePw={safe_saved['mustChangePassword']})",
        )
        self._send_json(200, {"status": "ok", "user": safe_saved, "users": safe_all})

    def _handle_users_delete(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return
        if caller.get("role") != "admin":
            self._send_json(403, {"status": "error", "error": "Admin privileges required"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        target_username = str(data.get("username") or "").strip().lower()
        if not target_username:
            self._send_json(400, {"status": "error", "error": "Missing username"})
            return
        if target_username == str(caller.get("username", "")).lower():
            self._send_json(400, {"status": "error", "error": "Cannot delete your own active account"})
            return

        with self.auth_store.lock:
            users = self.auth_store.ensure_seeded()
            target = next((u for u in users if str(u.get("username", "")).lower() == target_username), None)
            if target is None:
                self._send_json(404, {"status": "error", "error": "User not found"})
                return
            if target.get("role") == "admin":
                admin_count = sum(1 for u in users if u.get("role") == "admin")
                if admin_count <= 1:
                    self._send_json(
                        400,
                        {"status": "error", "error": "Cannot delete the last remaining admin account"},
                    )
                    return

            remaining = [u for u in users if str(u.get("username", "")).lower() != target_username]
            self.auth_store.save_users(remaining)
            safe_all = [public_user(u) for u in remaining]

        self.auth_store.append_audit(
            actor=str(caller["username"]),
            action="user_delete",
            target=target_username,
            detail_ar=f"تم حذف المستخدم ({target_username})",
            detail_en=f"Deleted user account ({target_username})",
        )
        self._send_json(200, {"status": "ok", "users": safe_all})

    def _handle_delete_screen(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return
        if caller.get("role") != "admin":
            self._send_json(403, {"status": "error", "error": "Admin privileges required"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        scr_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("id") or ""))[:48]
        if not scr_id:
            self._send_json(400, {"status": "error", "error": "Missing screen id"})
            return

        screens_dir = self.auth_store.screens_dir
        with self.auth_store.lock:
            existing_stems = {p.stem for p in screens_dir.glob("*.json") if p.is_file()} if screens_dir.is_dir() else set()
            numbered_stems = {s for s in existing_stems if s.isdigit()}
            if scr_id in existing_stems:
                rem_all = existing_stems - {scr_id}
                rem_num = numbered_stems - {scr_id}
                if len(rem_all) < 1 or (scr_id.isdigit() and len(rem_num) < 1):
                    self._send_json(
                        400,
                        {"status": "error", "error": "Cannot delete the last remaining active screen"},
                    )
                    return

            target_file = screens_dir / f"{scr_id}.json"
            if target_file.is_file():
                target_file.unlink()

            users = self.auth_store.ensure_seeded()
            changed = False
            for u in users:
                u_screens = u.get("screens")
                if isinstance(u_screens, list) and "*" not in u_screens and scr_id in u_screens:
                    u["screens"] = [s for s in u_screens if s != scr_id]
                    changed = True
            if changed:
                self.auth_store.save_users(users)

        self.auth_store.append_audit(
            actor=str(caller["username"]),
            action="screen_delete",
            target=scr_id,
            detail_ar=f"تم حذف ملف الشاشة #{scr_id}",
            detail_en=f"Deleted screen configuration #{scr_id}",
        )
        self._send_json(200, {"status": "ok", "id": scr_id})

    def _handle_save_screen(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return

        if bool(caller.get("mustChangePassword", False)):
            self._send_json(403, {"status": "error", "error": "Password change required first"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        scr_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(data.get("id", "")))[:48]
        if not scr_id:
            self._send_json(400, {"status": "error", "error": "Missing screen id"})
            return

        is_admin = caller.get("role") == "admin"
        allowed_screens = caller.get("screens") if isinstance(caller.get("screens"), list) else []
        if not is_admin and "*" not in allowed_screens and scr_id not in allowed_screens:
            self._send_json(403, {"status": "error", "error": "Forbidden screen"})
            return

        data["id"] = scr_id
        target_file = self.auth_store.screens_dir / f"{scr_id}.json"
        lock_note_en = ""
        lock_note_ar = ""

        with self.auth_store.lock:
            existing_disk: dict = {}
            if target_file.is_file():
                try:
                    loaded_scr = json.loads(target_file.read_text(encoding="utf-8"))
                    if isinstance(loaded_scr, dict):
                        existing_disk = loaded_scr
                except Exception:
                    existing_disk = {}

            prev_locked = _normalize_locked_slots(existing_disk.get("lockedSlots"))

            if not is_admin:
                # Non-admins can NEVER modify lockedSlots or overwrite any locked slot's widget/size
                if isinstance(existing_disk.get("lockedSlots"), dict):
                    data["lockedSlots"] = dict(prev_locked)
                else:
                    data.pop("lockedSlots", None)

                existing_slots = existing_disk.get("slots") if isinstance(existing_disk.get("slots"), dict) else {}
                existing_sizes = existing_disk.get("sizes") if isinstance(existing_disk.get("sizes"), dict) else {}
                existing_aiw = existing_disk.get("aiWidgets") if isinstance(existing_disk.get("aiWidgets"), dict) else {}
                if not isinstance(data.get("slots"), dict):
                    data["slots"] = dict(existing_slots)

                for sk in SLOT_KEYS:
                    if prev_locked.get(sk):
                        if sk in existing_slots:
                            locked_wid = existing_slots[sk]
                            data["slots"][sk] = locked_wid
                            if isinstance(locked_wid, str) and locked_wid.startswith("ai_") and locked_wid in existing_aiw:
                                if not isinstance(data.get("aiWidgets"), dict):
                                    data["aiWidgets"] = {}
                                data["aiWidgets"][locked_wid] = existing_aiw[locked_wid]
                        if isinstance(data.get("sizes"), dict):
                            data["sizes"][sk] = existing_sizes.get(sk, 100)
                        elif sk in existing_sizes:
                            data["sizes"] = dict(existing_sizes)
            else:
                if isinstance(data.get("lockedSlots"), dict):
                    new_locked = _normalize_locked_slots(data["lockedSlots"])
                    data["lockedSlots"] = new_locked
                    if new_locked != prev_locked:
                        active_locks = [k for k in SLOT_KEYS if new_locked.get(k)]
                        locks_csv = ",".join(active_locks) if active_locks else "none"
                        lock_note_en = f" (locks={locks_csv})"
                        lock_note_ar = f" (أقفال الخانات: {locks_csv})"

            _atomic_write_text(target_file, json.dumps(data, ensure_ascii=False, indent=2) + "\n")

        self.auth_store.append_audit(
            actor=str(caller["username"]),
            action="screen_save",
            target=scr_id,
            detail_ar=f"تحديث وحفظ الشاشة #{scr_id}{lock_note_ar}",
            detail_en=f"Saved screen #{scr_id}{lock_note_en}",
        )
        self._send_json(200, {"status": "ok", "id": scr_id})

    def _handle_audit_clear(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return
        if caller.get("role") != "admin":
            self._send_json(403, {"status": "error", "error": "Admin privileges required"})
            return
        _, code, err = self._read_json_body(allow_empty=True)
        if code != 200:
            self._send_json(code, {"status": "error", "error": err})
            return
        entries = self.auth_store.clear_audit_log(actor=str(caller["username"]))
        self._send_json(200, {"status": "ok", "entries": entries})

    def _handle_broadcast_save(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return
        if caller.get("role") != "admin":
            self._send_json(403, {"status": "error", "error": "Admin privileges required"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        bc = self.auth_store.save_broadcast(data, author=str(caller["username"]))
        if bc["active"]:
            targets = ",".join(bc["screens"])
            self.auth_store.append_audit(
                actor=str(caller["username"]),
                action="broadcast_start",
                target=targets,
                detail_ar=f"بث تعميم موحّد ({bc['titleAr'] or bc['titleEn']}) على الشاشات [{targets}]",
                detail_en=f"Started broadcast '{bc['titleEn']}' (mode={bc['mode']}, screens={targets}, dur={bc['durationMinutes']}m)",
            )
        else:
            self.auth_store.append_audit(
                actor=str(caller["username"]),
                action="broadcast_stop",
                target="*",
                detail_ar="إيقاف التعميم الموحّد واستعادة الشاشات",
                detail_en="Stopped executive broadcast and restored manager screens",
            )
        self._send_json(200, {"status": "ok", "broadcast": bc})

    def _handle_sso_config_save(self) -> None:
        caller = self._get_bearer_user()
        if not caller:
            self._send_json(401, {"status": "error", "error": "Unauthorized"})
            return
        if caller.get("role") != "admin":
            self._send_json(403, {"status": "error", "error": "Admin privileges required"})
            return

        data, code, err = self._read_json_body()
        if data is None:
            self._send_json(code, {"status": "error", "error": err})
            return

        cfg = self.auth_store.save_sso_config(data)
        self.auth_store.append_audit(
            actor=str(caller["username"]),
            action="sso_config_save",
            target=cfg["allowedDomain"],
            detail_ar=f"تحديث إعدادات الدخول الموحد SSO (الحالة: {'مفعل' if cfg['enabled'] else 'معطل'}، النطاق: {cfg['allowedDomain']})",
            detail_en=f"Updated SSO config (enabled={cfg['enabled']}, domain={cfg['allowedDomain']}, mappings={len(cfg['mappings'])})",
        )
        self._send_json(200, {"status": "ok", "config": cfg})


def main() -> None:
    ap = argparse.ArgumentParser(description="Boubyan Self-Service E-Paper Bank Wi-Fi Server")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    DEFAULT_AUTH_STORE.ensure_seeded()
    DEFAULT_AUTH_STORE.ensure_sso_config()
    srv = ThreadingHTTPServer((args.host, args.port), BoubyanSelfServiceHandler)
    print(f"🚀 Boubyan Self-Service E-Paper Portal running on http://{args.host}:{args.port}")
    print(f"   - Manager Drag & Drop Studio: http://<bank-server-ip>:{args.port}/")
    print(f"   - Manager Screen Display URL: http://<bank-server-ip>:{args.port}/screen.html?id=101&sensecraft=1")
    srv.serve_forever()


if __name__ == "__main__":
    main()


