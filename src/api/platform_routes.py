"""Platform API routes: overview, indices, full company analysis, compare, history, saved, basket, screens."""

from __future__ import annotations

import asyncio
import math
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

import yfinance as yf
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from src.api.auth import get_current_user
from src.api.market_service import DB_PATH, get_market_status
from src.api.user_data import (
    add_to_basket,
    clear_basket,
    clear_recent_views,
    delete_recent_view,
    delete_saved_screen,
    get_basket,
    get_recent_views,
    get_saved_screens,
    get_saved_stocks,
    record_stock_view,
    remove_from_basket,
    remove_saved_stock,
    save_screen,
    save_stock,
)
from src.etl.normaliser import normalize_report_url
from src.nlp.pros_cons_generator import evaluate_company, load_company_data

router = APIRouter(prefix="/api", tags=["platform"])

# Reference to market_service injected from main.py
_market_service: Any = None


def bind_market_service(svc: Any) -> None:
    global _market_service
    _market_service = svc


def _user_key(request: Request) -> str:
    user = get_current_user(request, DB_PATH)
    if user:
        return f"user:{user['id']}"
    return "guest"


def _num(v: Any, digits: int = 2) -> Optional[float]:
    if v is None:
        return None
    try:
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, digits)
    except (TypeError, ValueError):
        return None


def _yoy(curr: Optional[float], prev: Optional[float]) -> Optional[float]:
    if curr is None or prev is None or prev == 0:
        return None
    return round(((curr - prev) / abs(prev)) * 100.0, 2)


@router.get("/overview")
async def api_overview() -> dict[str, Any]:
    with sqlite3.connect(str(DB_PATH)) as conn:
        total_companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        companies_with_pl = conn.execute(
            "SELECT COUNT(DISTINCT company_id) FROM profitandloss WHERE period_type = 'ANNUAL'"
        ).fetchone()[0]
        min_yr, max_yr = conn.execute(
            "SELECT MIN(year), MAX(year) FROM profitandloss WHERE period_type = 'ANNUAL'"
        ).fetchone()
        total_sectors = conn.execute(
            "SELECT COUNT(DISTINCT broad_sector) FROM sectors WHERE broad_sector IS NOT NULL"
        ).fetchone()[0]
        latest_price_date = conn.execute("SELECT MAX(date) FROM stock_prices").fetchone()[0]
        total_pl_rows = conn.execute("SELECT COUNT(*) FROM profitandloss").fetchone()[0]

    db_last_updated = (
        datetime.fromtimestamp(DB_PATH.stat().st_mtime, tz=ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d %H:%M IST")
        if DB_PATH.exists()
        else latest_price_date
    )

    return {
        "total_companies": total_companies,
        "companies_analysed": companies_with_pl,
        "reporting_year_min": min_yr,
        "reporting_year_max": max_yr,
        "total_sectors": total_sectors,
        "latest_db_update": latest_price_date,
        "last_updated": db_last_updated,
        "data_sources": {
            "fundamentals": "NIFTY-100 Core Excel workbooks (data/core/*.xlsx) via SQLite ETL",
            "prices_historical": "stock_prices.xlsx (sample data; live quotes via Yahoo Finance NSE)",
            "valuation": "market_cap.xlsx (sample data)",
        },
        "total_financial_rows": total_pl_rows,
        "quarterly_supported": False,
        "market": get_market_status(),
    }


_indices_cache: dict[str, Any] = {"ts": 0.0, "data": None}


@router.get("/indices")
async def api_indices() -> dict[str, Any]:
    """Fetch NIFTY 50, NIFTY 100, and SENSEX via batch yf.download; cached 30s."""
    import time as _time
    import pandas as pd

    now_ts = _time.time()
    if _indices_cache["data"] is not None and (now_ts - _indices_cache["ts"]) < 30:
        return {"market": get_market_status(), "indices": _indices_cache["data"]}

    targets = [
        {"id": "NIFTY50", "name": "NIFTY 50", "symbol": "^NSEI"},
        {"id": "NIFTY100", "name": "NIFTY 100", "symbol": "^CNX100"},
        {"id": "SENSEX", "name": "BSE SENSEX", "symbol": "^BSESN"},
    ]

    def _fetch_batch() -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        try:
            df = yf.download(
                tickers=[t["symbol"] for t in targets],
                period="5d",
                interval="1d",
                group_by="ticker",
                progress=False,
                auto_adjust=False,
            )
        except Exception:
            df = None

        is_multi = df is not None and not df.empty and isinstance(df.columns, pd.MultiIndex)
        is_live = get_market_status()["is_open"]

        for t in targets:
            sym = t["symbol"]
            item = {
                "id": t["id"],
                "name": t["name"],
                "symbol": sym,
                "price": None,
                "change": None,
                "change_pct": None,
                "as_of": None,
                "status": "unavailable",
            }
            try:
                if df is not None and not df.empty:
                    sub = df[sym] if is_multi else df
                    sub = sub.dropna(subset=["Close"])
                    if not sub.empty:
                        last = float(sub.iloc[-1]["Close"])
                        prev = float(sub.iloc[-2]["Close"]) if len(sub) >= 2 else float(sub.iloc[-1]["Open"])
                        chg = last - prev
                        pct = (chg / prev * 100.0) if prev else 0.0
                        as_of = sub.index[-1].strftime("%Y-%m-%d") if hasattr(sub.index[-1], "strftime") else str(sub.index[-1])[:10]
                        item.update({
                            "price": round(last, 2),
                            "change": round(chg, 2),
                            "change_pct": round(pct, 2),
                            "as_of": as_of,
                            "status": "live" if is_live else "delayed",
                        })
            except Exception:
                pass
            results.append(item)
        return results

    results = await asyncio.to_thread(_fetch_batch)
    if any(r["price"] is not None for r in results):
        _indices_cache["ts"] = now_ts
        _indices_cache["data"] = results
    return {"market": get_market_status(), "indices": results}


@router.get("/companies/{ticker}/full")
async def api_company_full(ticker: str, request: Request) -> dict[str, Any]:
    cid = ticker.strip().upper().replace(".NS", "")
    quotes = _market_service.quotes if _market_service else {}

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
        comp_d = dict(comp)

        pl = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM profitandloss WHERE company_id = ? ORDER BY year ASC, period_type ASC",
                (cid,),
            ).fetchall()
        ]
        bs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM balancesheet WHERE company_id = ? ORDER BY year ASC",
                (cid,),
            ).fetchall()
        ]
        cf = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM cashflow WHERE company_id = ? ORDER BY year ASC",
                (cid,),
            ).fetchall()
        ]
        ratios = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year ASC",
                (cid,),
            ).fetchall()
        ]
        mcap = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM market_cap WHERE company_id = ? ORDER BY year ASC",
                (cid,),
            ).fetchall()
        ]
        docs = [
            {"year": r["year"], "annual_report_url": url}
            for r in conn.execute(
                "SELECT year, annual_report_url FROM documents WHERE company_id = ? ORDER BY year DESC",
                (cid,),
            ).fetchall()
            if (url := normalize_report_url(r["annual_report_url"])) is not None
        ]
        pc_row = conn.execute(
            "SELECT pros, cons FROM prosandcons WHERE company_id = ?",
            (cid,),
        ).fetchone()
        stored_prosandcons = (
            {"pros": pc_row["pros"], "cons": pc_row["cons"]} if pc_row else None
        )

    # Auto-compute EBITDA (operating_profit + depreciation) & ROA (net_profit / total_assets * 100)
    bs_by_year = {r["year"]: r for r in bs}
    cf_by_year = {r["year"]: r for r in cf}
    ratios_by_year = {r["year"]: r for r in ratios}

    annual_pl = [r for r in pl if r.get("period_type") == "ANNUAL"]
    for row in pl:
        op = _num(row.get("operating_profit"))
        dep = _num(row.get("depreciation"))
        row["ebitda_computed"] = round(op + dep, 2) if (op is not None and dep is not None) else None
        sales = _num(row.get("sales"))
        oi = _num(row.get("other_income")) or 0.0
        row["total_income_computed"] = round(sales + oi, 2) if sales is not None else None

    for i, row in enumerate(annual_pl):
        prev = annual_pl[i - 1] if i > 0 else None
        row["revenue_yoy_pct"] = _yoy(_num(row.get("sales")), _num(prev.get("sales")) if prev else None)
        row["net_profit_yoy_pct"] = _yoy(_num(row.get("net_profit")), _num(prev.get("net_profit")) if prev else None)
        row["op_profit_yoy_pct"] = _yoy(_num(row.get("operating_profit")), _num(prev.get("operating_profit")) if prev else None)
        bs_row = bs_by_year.get(row["year"], {})
        ta = _num(bs_row.get("total_assets"))
        np_val = _num(row.get("net_profit"))
        row["roa_computed_pct"] = round((np_val / ta) * 100.0, 2) if (np_val is not None and ta and ta > 0) else None

    latest_pl = annual_pl[-1] if annual_pl else {}
    latest_bs = bs[-1] if bs else {}
    latest_cf = cf[-1] if cf else {}
    latest_ratio = ratios[-1] if ratios else {}
    latest_mcap = mcap[-1] if mcap else {}

    total_equity = None
    if latest_bs:
        eq = _num(latest_bs.get("equity_capital")) or 0.0
        res = _num(latest_bs.get("reserves")) or 0.0
        if latest_bs.get("equity_capital") is not None or latest_bs.get("reserves") is not None:
            total_equity = round(eq + res, 2)

    # Quantitative Pros & Cons
    pros: list[str] = []
    cons: list[str] = []
    try:
        with sqlite3.connect(str(DB_PATH)) as conn:
            conn.row_factory = sqlite3.Row
            cdata = load_company_data(conn, cid)
            pc = evaluate_company(cdata)
            pros = [r["text"] for r in pc if r["type"] == "pro"]
            cons = [r["text"] for r in pc if r["type"] == "con"]
    except Exception:
        pass

    ukey = _user_key(request)
    in_basket = cid in [b["company_id"] for b in get_basket(ukey, quotes, DB_PATH)]
    is_saved = cid in [s["company_id"] for s in get_saved_stocks(ukey, quotes, DB_PATH)]

    roe = _num(latest_ratio.get("return_on_equity_pct") or comp_d.get("roe_percentage"))
    roce = _num(comp_d.get("roce_percentage"))
    npm = _num(latest_ratio.get("net_profit_margin_pct"))
    de = _num(latest_ratio.get("debt_to_equity"))
    icr = _num(latest_ratio.get("interest_coverage"))
    rev_cagr = _num(latest_ratio.get("revenue_cagr_5yr"))
    pat_cagr = _num(latest_ratio.get("pat_cagr_5yr"))

    health_analysis = {
        "profitability": (
            f"Latest annual ROE is {roe}% and ROCE is {roce}%, with a Net Profit Margin of {npm}%."
            if roe is not None or npm is not None
            else "Insufficient profitability data for latest period."
        ),
        "liquidity": "Current Ratio and Quick Ratio are unavailable because the source balance sheet does not separate current assets and current liabilities.",
        "leverage": (
            f"Debt-to-Equity stands at {de} with Interest Coverage of {icr}x."
            if de is not None
            else "Leverage metrics unavailable for latest period."
        ),
        "efficiency": (
            f"Asset Turnover is {_num(latest_ratio.get('asset_turnover'))}x and FCF Conversion is {_num(latest_ratio.get('fcf_conversion_rate_pct'))}%."
            if latest_ratio.get("asset_turnover") is not None
            else "Asset turnover unavailable."
        ),
        "growth": (
            f"5-Year Revenue CAGR is {rev_cagr}% and 5-Year PAT CAGR is {pat_cagr}%."
            if rev_cagr is not None or pat_cagr is not None
            else "5-Year CAGR metrics unavailable."
        ),
        "strengths": pros,
        "concerns": cons,
        "formulas_assumptions": [
            "EBITDA (computed) = Operating Profit + Depreciation (when both fields exist in profitandloss).",
            "ROA (computed) = (Net Profit / Total Assets) * 100 for matching fiscal year.",
            "Total Equity = Share Capital (equity_capital) + Reserves & Surplus (reserves).",
            "Free Cash Flow = Cash from Operations - CapEx (or investing proxy in cashflow).",
            "Quarterly financial statements are not included in the source dataset; all statements shown are Annual (plus TTM where available).",
            "Note: This analysis is strictly historical/quantitative and is not personalised investment advice.",
        ],
    }

    return {
        "company": {
            "company_id": cid,
            "company_name": comp_d["company_name"],
            "company_logo": comp_d.get("company_logo"),
            "about": comp_d.get("about_company"),
            "website": normalize_report_url(comp_d.get("website")),
            "chart_link": normalize_report_url(comp_d.get("chart_link")),
            "nse_profile": normalize_report_url(comp_d.get("nse_profile")),
            "bse_profile": normalize_report_url(comp_d.get("bse_profile")),
            "sector": comp_d.get("broad_sector"),
            "sub_sector": comp_d.get("sub_sector"),
            "index_weight_pct": _num(comp_d.get("index_weight_pct")),
            "market_cap_category": comp_d.get("market_cap_category"),
            "face_value": _num(comp_d.get("face_value")),
            "book_value": _num(comp_d.get("book_value")),
            "roce_percentage": roce,
            "roe_percentage": roe,
            "latest_year": latest_pl.get("year"),
        },
        "quote": quotes.get(cid, {}),
        "summary": {
            "revenue": _num(latest_pl.get("sales")),
            "operating_profit": _num(latest_pl.get("operating_profit")),
            "ebitda": _num(latest_pl.get("ebitda_computed")),
            "net_profit": _num(latest_pl.get("net_profit")),
            "eps": _num(latest_pl.get("eps")),
            "total_assets": _num(latest_bs.get("total_assets")),
            "total_liabilities": _num(latest_bs.get("total_liabilities")),
            "total_equity": total_equity,
            "roe_pct": roe,
            "roa_pct": _num(latest_pl.get("roa_computed_pct")),
            "debt_to_equity": de,
            "market_cap_crore": _num(latest_mcap.get("market_cap_crore")),
        },
        "profit_and_loss": pl,
        "balance_sheet": bs,
        "cash_flow": cf,
        "statements_available": {
            "profit_and_loss": bool(pl),
            "balance_sheet": bool(bs),
            "cash_flow": bool(cf),
        },
        "financial_ratios": ratios,
        "market_cap_history": mcap,
        "valuation_is_sample": True,
        "valuation_label": "sample data (market_cap.xlsx)",
        "data_source": "NIFTY-100 Core Excel ETL (nifty100.db) • Prices/Valuation flagged sample data",
        "last_updated": (
            datetime.fromtimestamp(DB_PATH.stat().st_mtime, tz=ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d %H:%M IST")
            if DB_PATH.exists()
            else None
        ),
        "documents": docs,
        "stored_prosandcons": stored_prosandcons,
        "health_analysis": health_analysis,
        "quarterly_supported": False,
        "user_state": {"in_basket": in_basket, "is_saved": is_saved},
    }


@router.get("/compare")
async def api_compare(tickers: str = Query(..., description="Comma-separated tickers")) -> dict[str, Any]:
    raw_list = [t.strip().upper().replace(".NS", "") for t in tickers.split(",") if t.strip()]
    unique_tickers = list(dict.fromkeys(raw_list))[:6]
    if not unique_tickers:
        raise HTTPException(status_code=400, detail="Provide at least one ticker")

    quotes = _market_service.quotes if _market_service else {}
    items = []
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        for cid in unique_tickers:
            comp = conn.execute(
                """
                SELECT c.company_id, c.company_name, c.roce_percentage, s.broad_sector
                FROM companies c LEFT JOIN sectors s ON s.company_id = c.company_id
                WHERE c.company_id = ?
                """,
                (cid,),
            ).fetchone()
            if not comp:
                continue
            pl = conn.execute(
                """
                SELECT year, sales, operating_profit, depreciation, net_profit, eps
                FROM profitandloss WHERE company_id = ? AND period_type = 'ANNUAL'
                ORDER BY year DESC LIMIT 1
                """,
                (cid,),
            ).fetchone()
            bs = conn.execute(
                "SELECT year, total_assets, total_liabilities FROM balancesheet WHERE company_id = ? ORDER BY year DESC LIMIT 1",
                (cid,),
            ).fetchone()
            fr = conn.execute(
                "SELECT * FROM financial_ratios WHERE company_id = ? ORDER BY year DESC LIMIT 1",
                (cid,),
            ).fetchone()
            mc = conn.execute(
                "SELECT * FROM market_cap WHERE company_id = ? ORDER BY year DESC LIMIT 1",
                (cid,),
            ).fetchone()
            pl_hist = [
                dict(r)
                for r in conn.execute(
                    "SELECT year, sales, net_profit FROM profitandloss WHERE company_id = ? AND period_type = 'ANNUAL' ORDER BY year ASC",
                    (cid,),
                ).fetchall()
            ]
            pl_d = dict(pl) if pl else {}
            bs_d = dict(bs) if bs else {}
            fr_d = dict(fr) if fr else {}
            mc_d = dict(mc) if mc else {}
            ebitda = None
            if pl_d.get("operating_profit") is not None and pl_d.get("depreciation") is not None:
                ebitda = round(float(pl_d["operating_profit"]) + float(pl_d["depreciation"]), 2)

            items.append({
                "company_id": cid,
                "company_name": comp["company_name"],
                "sector": comp["broad_sector"],
                "price": quotes.get(cid, {}).get("price"),
                "change_pct": quotes.get(cid, {}).get("change_pct"),
                "price_source": quotes.get(cid, {}).get("source", "db"),
                "price_is_sample": bool(quotes.get(cid, {}).get("is_sample_data", quotes.get(cid, {}).get("source", "db") == "db")),
                "year": pl_d.get("year"),
                "revenue": _num(pl_d.get("sales")),
                "net_profit": _num(pl_d.get("net_profit")),
                "ebitda": ebitda,
                "eps": _num(pl_d.get("eps")),
                "roe_pct": _num(fr_d.get("return_on_equity_pct")),
                "roce_pct": _num(comp["roce_percentage"]),
                "pe_ratio": _num(mc_d.get("pe_ratio")),
                "pb_ratio": _num(mc_d.get("pb_ratio")),
                "debt_to_equity": _num(fr_d.get("debt_to_equity")),
                "opm_pct": _num(fr_d.get("operating_profit_margin_pct")),
                "npm_pct": _num(fr_d.get("net_profit_margin_pct")),
                "revenue_cagr_5yr": _num(fr_d.get("revenue_cagr_5yr")),
                "pat_cagr_5yr": _num(fr_d.get("pat_cagr_5yr")),
                "total_assets": _num(bs_d.get("total_assets")),
                "total_liabilities": _num(bs_d.get("total_liabilities")),
                "composite_score": _num(fr_d.get("composite_quality_score"), 1),
                "history": pl_hist,
            })

    return {"count": len(items), "companies": items}


class HistoryRequest(BaseModel):
    company_id: str
    last_section: str = "overview"


@router.get("/history")
async def api_get_history(request: Request, limit: int = 20) -> dict[str, Any]:
    quotes = _market_service.quotes if _market_service else {}
    items = get_recent_views(_user_key(request), quotes, limit=limit, db_path=DB_PATH)
    return {"count": len(items), "items": items}


@router.post("/history")
async def api_post_history(body: HistoryRequest, request: Request) -> dict[str, Any]:
    record_stock_view(_user_key(request), body.company_id, body.last_section, DB_PATH)
    return {"status": "recorded", "company_id": body.company_id.upper()}


@router.delete("/history/{ticker}")
async def api_delete_history_item(ticker: str, request: Request) -> dict[str, Any]:
    delete_recent_view(_user_key(request), ticker, DB_PATH)
    return {"status": "removed", "company_id": ticker.upper()}


@router.delete("/history")
async def api_clear_history(request: Request) -> dict[str, Any]:
    clear_recent_views(_user_key(request), DB_PATH)
    return {"status": "cleared"}


class SaveStockRequest(BaseModel):
    notes: str = ""


@router.get("/saved")
async def api_get_saved(request: Request) -> dict[str, Any]:
    quotes = _market_service.quotes if _market_service else {}
    items = get_saved_stocks(_user_key(request), quotes, DB_PATH)
    return {"count": len(items), "items": items}


@router.post("/saved/{ticker}")
async def api_save_stock(ticker: str, body: SaveStockRequest, request: Request) -> dict[str, Any]:
    save_stock(_user_key(request), ticker, body.notes, DB_PATH)
    return {"status": "saved", "company_id": ticker.upper()}


@router.delete("/saved/{ticker}")
async def api_remove_saved(ticker: str, request: Request) -> dict[str, Any]:
    remove_saved_stock(_user_key(request), ticker, DB_PATH)
    return {"status": "removed", "company_id": ticker.upper()}


@router.get("/basket")
async def api_get_basket(request: Request) -> dict[str, Any]:
    quotes = _market_service.quotes if _market_service else {}
    items = get_basket(_user_key(request), quotes, DB_PATH)
    return {"count": len(items), "items": items}


@router.post("/basket/{ticker}")
async def api_add_basket(ticker: str, request: Request) -> dict[str, Any]:
    add_to_basket(_user_key(request), ticker, DB_PATH)
    quotes = _market_service.quotes if _market_service else {}
    items = get_basket(_user_key(request), quotes, DB_PATH)
    return {"status": "added", "company_id": ticker.upper(), "count": len(items)}


@router.delete("/basket/{ticker}")
async def api_remove_basket(ticker: str, request: Request) -> dict[str, Any]:
    remove_from_basket(_user_key(request), ticker, DB_PATH)
    quotes = _market_service.quotes if _market_service else {}
    items = get_basket(_user_key(request), quotes, DB_PATH)
    return {"status": "removed", "company_id": ticker.upper(), "count": len(items)}


@router.delete("/basket")
async def api_clear_basket(request: Request) -> dict[str, Any]:
    clear_basket(_user_key(request), DB_PATH)
    return {"status": "cleared", "count": 0}


class SaveScreenRequest(BaseModel):
    name: str
    filters: dict[str, Any]


@router.get("/screens")
async def api_get_screens(request: Request) -> dict[str, Any]:
    items = get_saved_screens(_user_key(request), DB_PATH)
    return {"count": len(items), "items": items}


@router.post("/screens")
async def api_save_screen(body: SaveScreenRequest, request: Request) -> dict[str, Any]:
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="Screen name is required")
    save_screen(_user_key(request), body.name, body.filters, DB_PATH)
    return {"status": "saved", "name": body.name}


@router.delete("/screens/{screen_id}")
async def api_delete_screen(screen_id: int, request: Request) -> dict[str, Any]:
    delete_saved_screen(_user_key(request), screen_id, DB_PATH)
    return {"status": "deleted", "id": screen_id}


@router.get("/analysis/daily")
async def api_daily_analysis(as_of: Optional[str] = Query(None, description="YYYY-MM-DD")) -> dict[str, Any]:
    from src.api.daily_analyzer import analyze_as_of

    return await asyncio.to_thread(analyze_as_of, as_of, DB_PATH)


@router.post("/analysis/daily/run")
async def api_run_daily_analysis(as_of: Optional[str] = Query(None, description="YYYY-MM-DD")) -> dict[str, Any]:
    from src.api.daily_analyzer import run_daily_analysis

    return await asyncio.to_thread(run_daily_analysis, as_of, DB_PATH)
