"""FastAPI Production Web Server for Nifty 100 QuantPulse Terminal."""

from __future__ import annotations

import asyncio
import math
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.analytics.ratio_engine import (
    _score_cfo_pat_ratio,
    _score_debt_to_equity,
    _score_fcf_cagr,
    _score_fcf_positive,
    _score_interest_coverage,
    _score_npm,
    _score_pat_cagr,
    _score_revenue_cagr,
    _score_roce,
    _score_roe,
    _weighted_category,
    composite_quality_score_v2,
)
from src.api.auth import (
    authenticate_google_token,
    authenticate_local_user,
    clear_session_cookie,
    get_current_user,
    get_google_client_id,
    init_auth_db,
    register_local_user,
    set_session_cookie,
)
from src.api.market_service import DB_PATH, LiveMarketService, ensure_db_ready, get_market_status
from src.api.platform_routes import bind_market_service, router as platform_router
from src.api.user_data import init_user_data_tables
from src.etl.normaliser import normalize_report_url
from src.nlp.pros_cons_generator import evaluate_company, load_company_data
from src.screener.engine import ScreenerEngine, ScreenerRequest

ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "src" / "web"
FRONTEND_DIST = ROOT / "frontend" / "dist"

market_service = LiveMarketService(db_path=DB_PATH)
bind_market_service(market_service)


def _clean_num(val: Any, digits: int = 2) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, digits)
    except (TypeError, ValueError):
        return None


def _derive_signal(score: Optional[float], chg_pct: float = 0.0) -> dict[str, Any]:
    """Map composite quality score + momentum to an actionable signal badge."""
    s = score if score is not None else 50.0
    if s >= 75:
        return {"verdict": "STRONG BUY", "type": "BUY", "direction": "Bullish"}
    if s >= 60:
        return {"verdict": "BUY", "type": "BUY", "direction": "Bullish"}
    if s >= 45:
        return {"verdict": "HOLD / NEUTRAL", "type": "HOLD", "direction": "Neutral"}
    return {"verdict": "SELL", "type": "SELL", "direction": "Bearish"}


def _compute_pillar_scores(row: dict[str, Any], company_row: dict[str, Any]) -> dict[str, Any]:
    """Compute composite quality score and 0-100 pillar scores via ratio_engine."""
    roe = _clean_num(row.get("return_on_equity_pct"))
    roce = _clean_num(company_row.get("roce_percentage"))
    npm = _clean_num(row.get("net_profit_margin_pct"))
    fcf_cagr = _clean_num(row.get("fcf_cagr_5yr"))
    cfo_cr = _clean_num(row.get("cash_from_operations_cr"))
    pat_cr = _clean_num(company_row.get("latest_net_profit"))
    fcf_cr = _clean_num(row.get("free_cash_flow_cr"))
    rev_cagr = _clean_num(row.get("revenue_cagr_5yr"))
    pat_cagr = _clean_num(row.get("pat_cagr_5yr"))
    de = _clean_num(row.get("debt_to_equity"))
    icr = _clean_num(row.get("interest_coverage"))

    cfo_pat = (cfo_cr / pat_cr) if (cfo_cr is not None and pat_cr and pat_cr > 0) else None
    total = composite_quality_score_v2(
        roe_pct=roe,
        roce_pct=roce,
        npm_pct=npm,
        fcf_cagr_5yr=fcf_cagr,
        cfo_pat_ratio=cfo_pat,
        fcf_value=fcf_cr,
        revenue_cagr_5yr=rev_cagr,
        pat_cagr_5yr=pat_cagr,
        debt_to_equity=de,
        interest_coverage=icr,
    )
    prof = _weighted_category([(_score_roe(roe), 15.0), (_score_roce(roce), 10.0), (_score_npm(npm), 10.0)], 100.0)
    cash = _weighted_category([(_score_fcf_cagr(fcf_cagr), 15.0), (_score_cfo_pat_ratio(cfo_pat), 10.0), (_score_fcf_positive(fcf_cr), 5.0)], 100.0)
    growth = _weighted_category([(_score_revenue_cagr(rev_cagr), 10.0), (_score_pat_cagr(pat_cagr), 10.0)], 100.0)
    lev = _weighted_category([(_score_debt_to_equity(de), 10.0), (_score_interest_coverage(icr), 5.0)], 100.0)
    return {
        "composite_score": total,
        "profitability_score": round(prof, 1),
        "cash_quality_score": round(cash, 1),
        "growth_score": round(growth, 1),
        "leverage_score": round(lev, 1),
    }


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_db_ready(DB_PATH)
    init_auth_db(DB_PATH)
    init_user_data_tables(DB_PATH)
    task = asyncio.create_task(market_service.scheduler_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="QuantPulse Nifty 100 Terminal",
    version="2.0.0",
    lifespan=lifespan,
)


@app.exception_handler(sqlite3.IntegrityError)
async def sqlite_integrity_handler(_: Request, exc: sqlite3.IntegrityError):
    return JSONResponse(
        status_code=409,
        content={"detail": f"Duplicate or conflicting entry rejected: {exc}"},
    )


class RegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class GoogleAuthRequest(BaseModel):
    credential: str

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(platform_router)


@app.get("/", include_in_schema=False)
async def serve_home(request: Request):
    if not get_current_user(request, DB_PATH):
        return RedirectResponse(url="/login", status_code=302)
    dist_index = FRONTEND_DIST / "index.html"
    if dist_index.exists():
        return FileResponse(dist_index)
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found")
    return FileResponse(index_path)


@app.get("/login", include_in_schema=False)
async def serve_login(request: Request):
    if get_current_user(request, DB_PATH):
        return RedirectResponse(url="/", status_code=302)
    dist_index = FRONTEND_DIST / "index.html"
    if dist_index.exists():
        return FileResponse(dist_index)
    login_path = WEB_DIR / "login.html"
    if not login_path.exists():
        raise HTTPException(status_code=404, detail="Frontend login.html not found")
    return FileResponse(login_path)


@app.get("/api/auth/config")
async def api_auth_config() -> dict[str, Any]:
    cid = get_google_client_id()
    return {"google_enabled": bool(cid), "google_client_id": cid}


@app.get("/api/auth/me")
async def api_auth_me(request: Request) -> dict[str, Any]:
    user = get_current_user(request, DB_PATH)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"user": user}


@app.post("/api/auth/register")
async def api_auth_register(body: RegisterRequest) -> JSONResponse:
    user = register_local_user(body.email, body.full_name, body.password, DB_PATH)
    resp = JSONResponse(status_code=201, content={"user": user})
    set_session_cookie(resp, user)
    return resp


@app.post("/api/auth/login")
async def api_auth_login(body: LoginRequest) -> JSONResponse:
    user = authenticate_local_user(body.email, body.password, DB_PATH)
    resp = JSONResponse(status_code=200, content={"user": user})
    set_session_cookie(resp, user)
    return resp


@app.post("/api/auth/google")
async def api_auth_google(body: GoogleAuthRequest) -> JSONResponse:
    user = await authenticate_google_token(body.credential, DB_PATH)
    resp = JSONResponse(status_code=200, content={"user": user})
    set_session_cookie(resp, user)
    return resp


@app.post("/api/auth/logout")
async def api_auth_logout() -> JSONResponse:
    resp = JSONResponse(status_code=200, content={"status": "logged_out"})
    clear_session_cookie(resp)
    return resp


@app.get("/api/market/status")
async def api_market_status() -> dict[str, Any]:
    status = get_market_status()
    return {
        "market": status,
        "last_sync_at": market_service.last_sync_at.strftime("%H:%M:%S IST")
        if market_service.last_sync_at
        else None,
        "sync_count": market_service.sync_count,
        "tracked_companies": len(market_service.quotes),
        "ws_clients": len(market_service.ws_clients),
    }


@app.post("/api/market/refresh")
async def api_market_refresh() -> dict[str, Any]:
    payload = await market_service.refresh_all_quotes(reason="manual_refresh")
    return {
        "status": "ok",
        "live_count": payload["live_count"],
        "total_count": payload["total_count"],
        "synced_at": payload["synced_at"],
        "market": payload["market"],
    }


@app.get("/api/companies")
async def api_list_companies() -> dict[str, Any]:
    if not market_service.quotes:
        market_service.quotes = market_service._load_db_fallback_quotes()

    query = """
        SELECT
            c.company_id,
            c.company_name,
            c.roce_percentage,
            c.roe_percentage,
            s.broad_sector,
            s.sub_sector,
            s.index_weight_pct,
            fr.year AS ratio_year,
            fr.return_on_equity_pct,
            fr.net_profit_margin_pct,
            fr.operating_profit_margin_pct,
            fr.debt_to_equity,
            fr.interest_coverage,
            fr.free_cash_flow_cr,
            fr.cash_from_operations_cr,
            fr.revenue_cagr_5yr,
            fr.pat_cagr_5yr,
            fr.fcf_cagr_5yr,
            fr.composite_quality_score,
            m.market_cap_crore,
            m.pe_ratio,
            m.pb_ratio,
            m.ev_ebitda,
            m.dividend_yield_pct,
            (
                SELECT pl.net_profit FROM profitandloss pl
                WHERE pl.company_id = c.company_id AND pl.period_type = 'ANNUAL'
                ORDER BY pl.year DESC LIMIT 1
            ) AS latest_net_profit,
            (
                SELECT MAX(sp.high_price) FROM stock_prices sp
                WHERE sp.company_id = c.company_id
                  AND sp.date >= date('now', '-365 day')
            ) AS high_52w,
            (
                SELECT MIN(sp.low_price) FROM stock_prices sp
                WHERE sp.company_id = c.company_id
                  AND sp.date >= date('now', '-365 day')
            ) AS low_52w
        FROM companies c
        LEFT JOIN sectors s ON s.company_id = c.company_id
        LEFT JOIN financial_ratios fr ON fr.company_id = c.company_id
            AND fr.year = (SELECT MAX(year) FROM financial_ratios fr2 WHERE fr2.company_id = c.company_id)
        LEFT JOIN market_cap m ON m.company_id = c.company_id
            AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = c.company_id)
        ORDER BY COALESCE(m.market_cap_crore, 0) DESC, c.company_id ASC
    """
    companies = []
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(query).fetchall()

    for r in rows:
        d = dict(r)
        cid = d["company_id"]
        quote = market_service.quotes.get(cid, {})
        score_info = _compute_pillar_scores(d, d)
        cqs = _clean_num(score_info.get("composite_score") or d.get("composite_quality_score"), 1)
        sig = _derive_signal(cqs, float(quote.get("change_pct") or 0.0))

        companies.append({
            "company_id": cid,
            "company_name": d["company_name"],
            "sector": d["broad_sector"] or "Nifty 100",
            "sub_sector": d["sub_sector"],
            "index_weight_pct": _clean_num(d["index_weight_pct"]),
            "price": quote.get("price"),
            "prev_close": quote.get("prev_close"),
            "change": quote.get("change"),
            "change_pct": quote.get("change_pct"),
            "day_high": quote.get("day_high"),
            "day_low": quote.get("day_low"),
            "high_52w": _clean_num(d["high_52w"]) or quote.get("day_high"),
            "low_52w": _clean_num(d["low_52w"]) or quote.get("day_low"),
            "volume": quote.get("volume"),
            "as_of": quote.get("as_of"),
            "price_source": quote.get("source", "db"),
            "price_is_sample": bool(quote.get("is_sample_data", quote.get("source", "db") == "db")),
            "price_label": quote.get("data_label", "sample data" if quote.get("source", "db") == "db" else "live"),
            "market_cap_crore": _clean_num(d["market_cap_crore"]),
            "pe_ratio": _clean_num(d["pe_ratio"]),
            "pb_ratio": _clean_num(d["pb_ratio"]),
            "valuation_is_sample": True,
            "valuation_label": "sample data (market_cap.xlsx)",
            "roe_pct": _clean_num(d["return_on_equity_pct"] or d["roe_percentage"]),
            "roce_pct": _clean_num(d["roce_percentage"]),
            "opm_pct": _clean_num(d["operating_profit_margin_pct"]),
            "de_ratio": _clean_num(d["debt_to_equity"]),
            "revenue_cagr_5yr": _clean_num(d["revenue_cagr_5yr"]),
            "pat_cagr_5yr": _clean_num(d["pat_cagr_5yr"]),
            "composite_score": cqs,
            "signal": sig,
        })

    return {
        "count": len(companies),
        "market": get_market_status(),
        "companies": companies,
    }


@app.get("/api/companies/{ticker}")
async def api_company_detail(ticker: str) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    if not market_service.quotes:
        market_service.quotes = market_service._load_db_fallback_quotes()

    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        comp = conn.execute(
            """
            SELECT c.*, s.broad_sector, s.sub_sector, s.index_weight_pct, s.market_cap_category
            FROM companies c
            LEFT JOIN sectors s ON s.company_id = c.company_id
            WHERE c.company_id = ?
            """,
            (cid,),
        ).fetchone()
        if not comp:
            raise HTTPException(status_code=404, detail=f"Company '{cid}' not found")
        comp_dict = dict(comp)

        ratios_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year DESC LIMIT 5",
                (cid,),
            ).fetchall()
        ]
        mcap_row = conn.execute(
            "SELECT * FROM market_cap WHERE company_id = ? ORDER BY year DESC LIMIT 1",
            (cid,),
        ).fetchone()
        pl_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT year, period_type, sales, operating_profit, opm_percentage, net_profit, eps
                FROM profitandloss
                WHERE company_id = ? AND period_type = 'ANNUAL'
                ORDER BY year DESC LIMIT 5
                """,
                (cid,),
            ).fetchall()
        ]
        peers = [
            r[0]
            for r in conn.execute(
                """
                SELECT pg2.company_id
                FROM peer_groups pg1
                JOIN peer_groups pg2 ON pg1.peer_group_name = pg2.peer_group_name
                WHERE pg1.company_id = ? AND pg2.company_id != ?
                """,
                (cid, cid),
            ).fetchall()
        ]

    latest_ratio = ratios_rows[0] if ratios_rows else {}
    latest_pl = pl_rows[0] if pl_rows else {}
    comp_dict["latest_net_profit"] = latest_pl.get("net_profit")
    score_info = _compute_pillar_scores(latest_ratio, comp_dict)
    cqs = _clean_num(score_info.get("composite_score"), 1)

    quote = market_service.quotes.get(cid, {})
    sig = _derive_signal(cqs, float(quote.get("change_pct") or 0.0))

    # Quantitative Pros & Cons from NLP engine
    pros: list[str] = []
    cons: list[str] = []
    try:
        with sqlite3.connect(str(DB_PATH)) as conn:
            conn.row_factory = sqlite3.Row
            cdata = load_company_data(conn, cid)
            pc_rows = evaluate_company(cdata)
            pros = [r["text"] for r in pc_rows if r["type"] == "pro"]
            cons = [r["text"] for r in pc_rows if r["type"] == "con"]
    except Exception:
        pass

    return {
        "company_id": cid,
        "company_name": comp_dict["company_name"],
        "about": comp_dict.get("about_company"),
        "website": comp_dict.get("website"),
        "sector": comp_dict.get("broad_sector") or "Nifty 100",
        "sub_sector": comp_dict.get("sub_sector"),
        "index_weight_pct": _clean_num(comp_dict.get("index_weight_pct")),
        "quote": quote,
        "market_cap": dict(mcap_row) if mcap_row else {},
        "latest_ratios": latest_ratio,
        "quality_score": {
            "composite": cqs,
            "signal": sig,
            "pillars": {
                "profitability": _clean_num(score_info.get("profitability_score"), 1),
                "cash_quality": _clean_num(score_info.get("cash_quality_score"), 1),
                "growth": _clean_num(score_info.get("growth_score"), 1),
                "leverage": _clean_num(score_info.get("leverage_score"), 1),
            },
        },
        "pros": pros,
        "cons": cons,
        "financials_recent": pl_rows,
        "peers": peers,
    }


@app.get("/api/companies/{ticker}/ohlcv")
async def api_company_ohlcv(
    ticker: str,
    tf: str = Query("1M", pattern="^(1D|1W|1M|6M|1Y|ALL)$"),
) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    bars = await market_service.get_ohlcv(cid, timeframe=tf)
    if not bars:
        raise HTTPException(status_code=404, detail=f"No price data for '{cid}'")
    return {
        "company_id": cid,
        "timeframe": tf,
        "count": len(bars),
        "bars": bars,
    }


@app.get("/api/screener")
async def api_screener(preset: Optional[str] = None) -> dict[str, Any]:
    engine = ScreenerEngine(db_path=DB_PATH)
    try:
        if preset and preset in engine.presets:
            df = engine.run_preset(preset)
        else:
            df = engine.screen(ScreenerRequest(filters={}))
        records = []
        for row in df.to_dict(orient="records"):
            cleaned = {k: (_clean_num(v, 2) if isinstance(v, float) else v) for k, v in row.items()}
            records.append(cleaned)
        return {
            "preset": preset,
            "presets": list(engine.presets.keys()),
            "count": len(records),
            "results": records,
        }
    finally:
        engine.close()


@app.get("/api/peers/{ticker}")
async def api_peers(ticker: str) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    if not market_service.quotes:
        market_service.quotes = market_service._load_db_fallback_quotes()

    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        pg = conn.execute(
            "SELECT peer_group_name FROM peer_groups WHERE company_id = ? LIMIT 1",
            (cid,),
        ).fetchone()

        if pg:
            group_name = pg["peer_group_name"]
            rows = conn.execute(
                """
                SELECT
                    c.company_id, c.company_name, c.roce_percentage,
                    s.broad_sector,
                    m.market_cap_crore, m.pe_ratio, m.pb_ratio, m.ev_ebitda,
                    fr.return_on_equity_pct, fr.operating_profit_margin_pct,
                    fr.debt_to_equity, fr.revenue_cagr_5yr, fr.composite_quality_score
                FROM peer_groups p
                JOIN companies c ON c.company_id = p.company_id
                LEFT JOIN sectors s ON s.company_id = c.company_id
                LEFT JOIN market_cap m ON m.company_id = c.company_id
                    AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = c.company_id)
                LEFT JOIN financial_ratios fr ON fr.company_id = c.company_id
                    AND fr.year = (SELECT MAX(year) FROM financial_ratios fr2 WHERE fr2.company_id = c.company_id)
                WHERE p.peer_group_name = ?
                ORDER BY COALESCE(m.market_cap_crore, 0) DESC
                """,
                (group_name,),
            ).fetchall()
        else:
            # Fallback to same broad_sector peers
            sec = conn.execute(
                "SELECT broad_sector FROM sectors WHERE company_id = ? LIMIT 1",
                (cid,),
            ).fetchone()
            group_name = (sec["broad_sector"] if sec else None) or "Nifty 100"
            rows = conn.execute(
                """
                SELECT
                    c.company_id, c.company_name, c.roce_percentage,
                    s.broad_sector,
                    m.market_cap_crore, m.pe_ratio, m.pb_ratio, m.ev_ebitda,
                    fr.return_on_equity_pct, fr.operating_profit_margin_pct,
                    fr.debt_to_equity, fr.revenue_cagr_5yr, fr.composite_quality_score
                FROM companies c
                JOIN sectors s ON s.company_id = c.company_id
                LEFT JOIN market_cap m ON m.company_id = c.company_id
                    AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = c.company_id)
                LEFT JOIN financial_ratios fr ON fr.company_id = c.company_id
                    AND fr.year = (SELECT MAX(year) FROM financial_ratios fr2 WHERE fr2.company_id = c.company_id)
                WHERE s.broad_sector = ?
                ORDER BY COALESCE(m.market_cap_crore, 0) DESC
                LIMIT 12
                """,
                (group_name,),
            ).fetchall()

    peers = []
    for r in rows:
        d = dict(r)
        q = market_service.quotes.get(d["company_id"], {})
        peers.append({
            "company_id": d["company_id"],
            "company_name": d["company_name"],
            "sector": d["broad_sector"],
            "price": q.get("price"),
            "change_pct": q.get("change_pct"),
            "market_cap_crore": _clean_num(d["market_cap_crore"]),
            "pe_ratio": _clean_num(d["pe_ratio"]),
            "pb_ratio": _clean_num(d["pb_ratio"]),
            "valuation_is_sample": True,
            "valuation_label": "sample data (market_cap.xlsx)",
            "ev_ebitda": _clean_num(d["ev_ebitda"]),
            "roe_pct": _clean_num(d["return_on_equity_pct"]),
            "roce_pct": _clean_num(d["roce_percentage"]),
            "opm_pct": _clean_num(d["operating_profit_margin_pct"]),
            "de_ratio": _clean_num(d["debt_to_equity"]),
            "revenue_cagr_5yr": _clean_num(d["revenue_cagr_5yr"]),
            "composite_score": _clean_num(d["composite_quality_score"], 1),
        })

    return {"company_id": cid, "peer_group": group_name, "count": len(peers), "peers": peers}


@app.get("/api/sectors")
async def api_sectors() -> dict[str, Any]:
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                COALESCE(s.broad_sector, 'Other') AS broad_sector,
                COUNT(DISTINCT c.company_id) AS company_count,
                ROUND(SUM(COALESCE(s.index_weight_pct, 0)), 2) AS total_weight_pct,
                ROUND(SUM(COALESCE(m.market_cap_crore, 0)), 2) AS total_mcap_crore,
                ROUND(AVG(fr.return_on_equity_pct), 2) AS avg_roe_pct,
                ROUND(AVG(m.pe_ratio), 2) AS avg_pe_ratio,
                ROUND(AVG(fr.composite_quality_score), 1) AS avg_quality_score
            FROM companies c
            LEFT JOIN sectors s ON s.company_id = c.company_id
            LEFT JOIN market_cap m ON m.company_id = c.company_id
                AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = c.company_id)
            LEFT JOIN financial_ratios fr ON fr.company_id = c.company_id
                AND fr.year = (SELECT MAX(year) FROM financial_ratios fr2 WHERE fr2.company_id = c.company_id)
            GROUP BY COALESCE(s.broad_sector, 'Other')
            ORDER BY total_weight_pct DESC, company_count DESC
            """
        ).fetchall()
    sectors = [dict(r) for r in rows]
    return {"count": len(sectors), "sectors": sectors}


@app.get("/api/trends/{ticker}")
async def api_trends(ticker: str) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        pl = [
            dict(r)
            for r in conn.execute(
                """
                SELECT year, sales, expenses, operating_profit, opm_percentage,
                       other_income, interest, depreciation, profit_before_tax,
                       net_profit, eps, dividend_payout
                FROM profitandloss
                WHERE company_id = ? AND period_type = 'ANNUAL'
                ORDER BY year ASC
                """,
                (cid,),
            ).fetchall()
        ]
        bs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT year, equity_capital, reserves, borrowings, other_liabilities,
                       total_liabilities, fixed_assets, cwip, investments, total_assets
                FROM balancesheet
                WHERE company_id = ? AND period_type = 'ANNUAL'
                ORDER BY year ASC
                """,
                (cid,),
            ).fetchall()
        ]
        cf = [
            dict(r)
            for r in conn.execute(
                """
                SELECT year, operating_activity, investing_activity, financing_activity, net_cash_flow
                FROM cashflow
                WHERE company_id = ?
                ORDER BY year ASC
                """,
                (cid,),
            ).fetchall()
        ]
    return {"company_id": cid, "profitandloss": pl, "balancesheet": bs, "cashflow": cf}


@app.get("/api/capital/{ticker}")
async def api_capital(ticker: str) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    year, return_on_equity_pct, debt_to_equity, interest_coverage,
                    asset_turnover, free_cash_flow_cr, fcf_conversion_rate_pct,
                    cash_from_operations_cr, capex_cr, dividend_payout_ratio_pct,
                    total_debt_cr, composite_quality_score
                FROM financial_ratios
                WHERE company_id = ?
                ORDER BY year ASC
                """,
                (cid,),
            ).fetchall()
        ]
    return {"company_id": cid, "history": rows}


@app.get("/api/reports/{ticker}")
async def api_reports(ticker: str) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        docs = [
            {"year": r["year"], "annual_report_url": url}
            for r in conn.execute(
                "SELECT year, annual_report_url FROM documents WHERE company_id = ? ORDER BY year DESC",
                (cid,),
            ).fetchall()
            if (url := normalize_report_url(r["annual_report_url"])) is not None
        ]
    output_dir = Path("/tmp/output") if os.environ.get("VERCEL") else ROOT / "output"
    artifacts = []
    if output_dir.exists():
        for f in sorted(output_dir.iterdir()):
            if f.is_file():
                artifacts.append({"name": f.name, "size_kb": round(f.stat().st_size / 1024, 1)})
    return {"company_id": cid, "annual_reports": docs, "generated_outputs": artifacts}


@app.websocket("/ws/market")
async def ws_market(websocket: WebSocket) -> None:
    await websocket.accept()
    market_service.ws_clients.add(websocket)
    try:
        await websocket.send_json({
            "type": "init",
            "market": get_market_status(),
            "last_sync_at": market_service.last_sync_at.strftime("%H:%M:%S IST")
            if market_service.last_sync_at
            else None,
            "quotes": market_service.quotes,
        })
        while True:
            # Keep connection alive; ignore client pings or respond to refresh requests
            msg = await websocket.receive_text()
            if msg == "refresh":
                await market_service.refresh_all_quotes(reason="ws_client")
    except WebSocketDisconnect:
        market_service.ws_clients.discard(websocket)
    except Exception:
        market_service.ws_clients.discard(websocket)


if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str, request: Request):
    if full_path.startswith(("api/", "ws/")):
        raise HTTPException(status_code=404, detail="Not Found")
    if not get_current_user(request, DB_PATH):
        return RedirectResponse(url="/login", status_code=302)
    dist_index = FRONTEND_DIST / "index.html"
    if dist_index.exists():
        return FileResponse(dist_index)
    raise HTTPException(status_code=404, detail="Frontend build not found")
