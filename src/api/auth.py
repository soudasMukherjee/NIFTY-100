"""Authentication, Google Sign-In verification, and duplicate-safe user store."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from fastapi import HTTPException, Request, Response

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path("/tmp/nifty100.db") if os.environ.get("VERCEL") else ROOT / "nifty100.db"
SESSION_COOKIE = "qp_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _load_env_file() -> None:
    """Load key=value pairs from .env into os.environ if not already set."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_env_file()
_FALLBACK_SECRET = secrets.token_hex(32)


def get_auth_secret() -> str:
    return os.environ.get("AUTH_SECRET") or _FALLBACK_SECRET


def get_google_client_id() -> Optional[str]:
    val = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
    return val if val else None


def init_auth_db(db_path: Path = DB_PATH) -> None:
    """Create users table with strict UNIQUE constraints to prevent duplicate accounts."""
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                full_name TEXT NOT NULL,
                password_hash TEXT,
                auth_provider TEXT NOT NULL DEFAULT 'local',
                google_sub TEXT UNIQUE,
                avatar_url TEXT,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            )
            """
        )
        conn.commit()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_b64, dk_b64 = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_session_token(user_id: int, email: str) -> str:
    payload = {
        "uid": user_id,
        "email": email,
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
    sig = hmac.new(get_auth_secret().encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_session_token(token: str) -> Optional[dict[str, Any]]:
    try:
        raw, sig = token.rsplit(".", 1)
        expected_sig = hmac.new(get_auth_secret().encode(), raw.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw.encode()).decode())
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def set_session_cookie(response: Response, user: dict[str, Any]) -> None:
    token = create_session_token(int(user["id"]), user["email"])
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/")


def get_current_user(request: Request, db_path: Path = DB_PATH) -> Optional[dict[str, Any]]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    payload = verify_session_token(token)
    if not payload:
        return None
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, email, full_name, auth_provider, avatar_url, created_at, last_login_at FROM users WHERE id = ?",
            (payload["uid"],),
        ).fetchone()
    return dict(row) if row else None


def normalize_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not EMAIL_RE.match(cleaned):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    return cleaned


def register_local_user(email: str, full_name: str, password: str, db_path: Path = DB_PATH) -> dict[str, Any]:
    init_auth_db(db_path)
    norm_email = normalize_email(email)
    name = (full_name or "").strip()
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
    if not password or len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")

    now_iso = datetime.now(timezone.utc).isoformat()
    pw_hash = hash_password(password)

    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        existing = conn.execute(
            "SELECT id, auth_provider FROM users WHERE email = ? COLLATE NOCASE",
            (norm_email,),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in instead.",
            )
        try:
            cur = conn.execute(
                """
                INSERT INTO users (email, full_name, password_hash, auth_provider, created_at, last_login_at)
                VALUES (?, ?, ?, 'local', ?, ?)
                """,
                (norm_email, name, pw_hash, now_iso, now_iso),
            )
            conn.commit()
            user_id = cur.lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in instead.",
            )
        row = conn.execute(
            "SELECT id, email, full_name, auth_provider, avatar_url, created_at, last_login_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row)


def authenticate_local_user(email: str, password: str, db_path: Path = DB_PATH) -> dict[str, Any]:
    init_auth_db(db_path)
    norm_email = normalize_email(email)
    now_iso = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
            (norm_email,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        if not row["password_hash"]:
            raise HTTPException(
                status_code=400,
                detail="This email is registered with Google Sign-In. Please click 'Continue with Google'.",
            )
        if not verify_password(password or "", row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now_iso, row["id"]))
        conn.commit()
        user = conn.execute(
            "SELECT id, email, full_name, auth_provider, avatar_url, created_at, last_login_at FROM users WHERE id = ?",
            (row["id"],),
        ).fetchone()
    return dict(user)


async def authenticate_google_token(credential: str, db_path: Path = DB_PATH) -> dict[str, Any]:
    """Verify Google ID token and upsert user without ever creating duplicates."""
    init_auth_db(db_path)
    client_id = get_google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=503,
            detail="Google Sign-In is not configured yet. Set GOOGLE_CLIENT_ID in .env.",
        )
    if not credential:
        raise HTTPException(status_code=400, detail="Missing Google credential token.")

    info: Optional[dict[str, Any]] = None
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": credential},
            )
        if resp.status_code == 200:
            info = resp.json()
        elif resp.status_code in (400, 401):
            raise HTTPException(status_code=401, detail="Invalid or expired Google Sign-In token.")
    except httpx.RequestError:
        # Fallback: decode Google GIS JWT payload when tokeninfo endpoint is unreachable
        try:
            parts = credential.split(".")
            if len(parts) != 3:
                raise ValueError("Invalid JWT format")
            padded = parts[1] + "=" * (-len(parts[1]) % 4)
            info = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
            if info.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
                raise ValueError("Invalid issuer")
            if int(info.get("exp", 0)) < int(time.time()):
                raise HTTPException(status_code=401, detail="Google Sign-In token has expired.")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=503, detail="Unable to verify Google token right now. Please try again.")

    if not info:
        raise HTTPException(status_code=401, detail="Invalid or expired Google Sign-In token.")

    if info.get("aud") != client_id:
        raise HTTPException(status_code=401, detail="Google token audience mismatch.")
    if str(info.get("email_verified", "")).lower() != "true":
        raise HTTPException(status_code=401, detail="Google email address is not verified.")

    google_sub = info.get("sub")
    norm_email = normalize_email(info.get("email", ""))
    full_name = (info.get("name") or norm_email.split("@")[0]).strip()
    avatar_url = info.get("picture")
    now_iso = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        existing = conn.execute(
            "SELECT * FROM users WHERE google_sub = ? OR email = ? COLLATE NOCASE",
            (google_sub, norm_email),
        ).fetchone()

        if existing:
            provider = "both" if existing["password_hash"] else "google"
            conn.execute(
                """
                UPDATE users
                SET google_sub = COALESCE(google_sub, ?),
                    avatar_url = COALESCE(?, avatar_url),
                    auth_provider = ?,
                    last_login_at = ?
                WHERE id = ?
                """,
                (google_sub, avatar_url, provider, now_iso, existing["id"]),
            )
            conn.commit()
            user_id = existing["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO users (email, full_name, auth_provider, google_sub, avatar_url, created_at, last_login_at)
                VALUES (?, ?, 'google', ?, ?, ?, ?)
                """,
                (norm_email, full_name, google_sub, avatar_url, now_iso, now_iso),
            )
            conn.commit()
            user_id = cur.lastrowid

        row = conn.execute(
            "SELECT id, email, full_name, auth_provider, avatar_url, created_at, last_login_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row)
