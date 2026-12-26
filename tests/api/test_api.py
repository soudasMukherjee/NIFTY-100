"""Tests for FastAPI QuantPulse backend and NSE market-hours logic."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import sqlite3
import uuid

from fastapi.testclient import TestClient

from src.api.auth import DB_PATH
from src.api.main import app
from src.api.market_service import get_market_status

IST = ZoneInfo("Asia/Kolkata")


def test_market_status_live_preopen_closed():
    # Wednesday 10:30 IST -> LIVE
    live_dt = datetime(2026, 12, 16, 10, 30, tzinfo=IST)
    assert get_market_status(live_dt)["status"] == "LIVE"
    assert get_market_status(live_dt)["is_open"] is True

    # Wednesday 09:05 IST -> PRE_OPEN
    pre_dt = datetime(2026, 12, 16, 9, 5, tzinfo=IST)
    assert get_market_status(pre_dt)["status"] == "PRE_OPEN"
    assert get_market_status(pre_dt)["is_open"] is False

    # Wednesday 16:00 IST -> CLOSED
    closed_dt = datetime(2026, 12, 16, 16, 0, tzinfo=IST)
    assert get_market_status(closed_dt)["status"] == "CLOSED"

    # Saturday 11:00 IST -> CLOSED
    weekend_dt = datetime(2026, 12, 19, 11, 0, tzinfo=IST)
    assert get_market_status(weekend_dt)["status"] == "CLOSED"


def test_auth_and_no_duplicates():
    client = TestClient(app)
    unique_email = f"qa_{uuid.uuid4().hex[:8]}@example.com"

    # Unauthenticated / redirects to /login
    anon_home = client.get("/", follow_redirects=False)
    assert anon_home.status_code == 302
    assert anon_home.headers["location"] == "/login"

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "NIFTY 100" in login_page.text

    # Register succeeds
    reg = client.post(
        "/api/auth/register",
        json={"email": unique_email, "full_name": "QA Tester", "password": "Password123!"},
    )
    assert reg.status_code == 201

    # Duplicate email (even mixed case) is rejected with 409
    dup = client.post(
        "/api/auth/register",
        json={"email": unique_email.upper(), "full_name": "Duplicate", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Authenticated / serves dashboard
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == unique_email

    # Cleanup test user
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.execute("DELETE FROM users WHERE email = ?", (unique_email,))
        conn.commit()


def test_api_endpoints():
    client = TestClient(app)
    unique_email = f"api_{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/auth/register",
        json={"email": unique_email, "full_name": "API Tester", "password": "Password123!"},
    )

    home = client.get("/")
    assert home.status_code == 200
    assert "NIFTY 100" in home.text

    status_res = client.get("/api/market/status")
    assert status_res.status_code == 200
    assert "market" in status_res.json()

    companies_res = client.get("/api/companies")
    assert companies_res.status_code == 200
    body = companies_res.json()
    assert body["count"] == 92
    assert len(body["companies"]) == 92

    detail_res = client.get("/api/companies/RELIANCE")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["company_id"] == "RELIANCE"
    assert "quality_score" in detail

    ohlcv_res = client.get("/api/companies/RELIANCE/ohlcv?tf=1M")
    assert ohlcv_res.status_code == 200
    ohlcv = ohlcv_res.json()
    assert ohlcv["count"] > 0
    assert "ema20" in ohlcv["bars"][0]

    screener_res = client.get("/api/screener")
    assert screener_res.status_code == 200
    assert screener_res.json()["count"] > 0

    for ep in [
        "/api/peers/RELIANCE",
        "/api/sectors",
        "/api/trends/RELIANCE",
        "/api/capital/RELIANCE",
        "/api/reports/RELIANCE",
        "/api/overview",
        "/api/indices",
        "/api/companies/RELIANCE/full",
        "/api/compare?tickers=RELIANCE,TCS",
        "/api/history",
        "/api/saved",
        "/api/basket",
        "/api/screens",
    ]:
        r = client.get(ep)
        assert r.status_code == 200, f"{ep} failed: {r.text}"

    # Verify history deduplication & basket persistence
    assert client.post("/api/history", json={"company_id": "RELIANCE"}).status_code == 200
    assert client.post("/api/history", json={"company_id": "RELIANCE"}).status_code == 200
    hist = client.get("/api/history").json()
    assert sum(1 for item in hist["items"] if item["company_id"] == "RELIANCE") == 1

    assert client.post("/api/basket/RELIANCE").status_code == 200
    assert client.get("/api/basket").json()["count"] >= 1
    assert client.delete("/api/basket/RELIANCE").status_code == 200
    assert client.delete("/api/history/RELIANCE").status_code == 200

    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.execute("DELETE FROM users WHERE email = ?", (unique_email,))
        conn.commit()
