"""Pre-market & EOD Daily Analyzer: collects data as of yesterday and generates structured analysis."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

import yfinance as yf

from src.api.market_service import DB_PATH, to_yf_symbol

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = Path("/tmp/output") if os.environ.get("VERCEL") else ROOT / "output"


def default_yesterday_ist() -> str:
    return (datetime.now(IST) - timedelta(days=1)).strftime("%Y-%m-%d")


def collect_missing_prices_as_of(as_of: str, db_path: Path = DB_PATH) -> int:
    """Fetch recent daily OHLCV up to `as_of` via yfinance and upsert into stock_prices."""
    with sqlite3.connect(str(db_path)) as conn:
        tickers = [r[0] for r in conn.execute("SELECT company_id FROM companies ORDER BY company_id").fetchall()]

    yf_map = {to_yf_symbol(t): t for t in tickers}
    try:
        df = yf.download(
            tickers=list(yf_map.keys()),
            period="10d",
            interval="1d",
            group_by="ticker",
            threads=True,
            progress=False,
            auto_adjust=False,
        )
    except Exception as exc:
        logger.warning("yfinance backfill failed: %s", exc)
        return 0

    if df is None or df.empty:
        return 0

    rows: list[tuple[Any, ...]] = []
    import pandas as pd

    is_multi = isinstance(df.columns, pd.MultiIndex)
    for yf_sym, cid in yf_map.items():
        try:
            sub = df[yf_sym] if is_multi else df
            sub = sub.dropna(subset=["Close"])
            for idx, r in sub.iterrows():
                dt_str = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
                if dt_str > as_of:
                    continue
                rows.append((
                    cid,
                    dt_str,
                    round(float(r["Open"]), 2),
                    round(float(r["High"]), 2),
                    round(float(r["Low"]), 2),
                    round(float(r["Close"]), 2),
                    int(r["Volume"] or 0),
                    round(float(r["Close"]), 2),
                ))
        except Exception:
            continue

    if not rows:
        return 0

    with sqlite3.connect(str(db_path)) as conn:
        conn.executemany(
            """
            INSERT INTO stock_prices (
                company_id, date, open_price, high_price, low_price, close_price, volume, adjusted_close
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, date) DO UPDATE SET
                open_price = excluded.open_price,
                high_price = excluded.high_price,
                low_price = excluded.low_price,
                close_price = excluded.close_price,
                volume = excluded.volume,
                adjusted_close = excluded.adjusted_close
            """,
            rows,
        )
        conn.commit()
    return len(rows)


def analyze_as_of(as_of: Optional[str] = None, db_path: Path = DB_PATH) -> dict[str, Any]:
    """Analyze the NIFTY 100 universe strictly using data on or before `as_of`."""
    target_date = as_of or default_yesterday_ist()

    query = """
        WITH ranked AS (
            SELECT
                sp.company_id, sp.date, sp.open_price, sp.high_price, sp.low_price, sp.close_price, sp.volume,
                ROW_NUMBER() OVER (PARTITION BY sp.company_id ORDER BY sp.date DESC) AS rn
            FROM stock_prices sp
            WHERE sp.date <= ?
        )
        SELECT
            c.company_id,
            c.company_name,
            COALESCE(s.broad_sector, 'Other') AS sector,
            r1.date AS trade_date,
            r1.close_price AS close_price,
            r2.close_price AS prev_close,
            r1.high_price AS high_price,
            r1.low_price AS low_price,
            r1.volume AS volume,
            fr.composite_quality_score,
            fr.return_on_equity_pct,
            m.pe_ratio,
            m.market_cap_crore
        FROM companies c
        LEFT JOIN ranked r1 ON r1.company_id = c.company_id AND r1.rn = 1
        LEFT JOIN ranked r2 ON r2.company_id = c.company_id AND r2.rn = 2
        LEFT JOIN sectors s ON s.company_id = c.company_id
        LEFT JOIN financial_ratios fr ON fr.company_id = c.company_id
            AND fr.year = (SELECT MAX(year) FROM financial_ratios f2 WHERE f2.company_id = c.company_id)
        LEFT JOIN market_cap m ON m.company_id = c.company_id
            AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = c.company_id)
    """

    stocks: list[dict[str, Any]] = []
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        for r in conn.execute(query, (target_date,)).fetchall():
            close = float(r["close_price"]) if r["close_price"] is not None else None
            prev = float(r["prev_close"]) if r["prev_close"] is not None else close
            chg_pct = round(((close - prev) / prev) * 100.0, 2) if (close is not None and prev) else None
            stocks.append({
                "company_id": r["company_id"],
                "company_name": r["company_name"],
                "sector": r["sector"],
                "trade_date": r["trade_date"],
                "close": round(close, 2) if close is not None else None,
                "prev_close": round(prev, 2) if prev is not None else None,
                "change_pct": chg_pct,
                "volume": int(r["volume"] or 0),
                "quality_score": round(float(r["composite_quality_score"]), 1)
                if r["composite_quality_score"] is not None
                else None,
                "roe_pct": round(float(r["return_on_equity_pct"]), 2)
                if r["return_on_equity_pct"] is not None
                else None,
                "pe_ratio": round(float(r["pe_ratio"]), 2) if r["pe_ratio"] is not None else None,
            })

    with_chg = [s for s in stocks if s["change_pct"] is not None]
    adv = sum(1 for s in with_chg if s["change_pct"] > 0)
    dec = sum(1 for s in with_chg if s["change_pct"] < 0)
    unch = len(with_chg) - adv - dec
    avg_chg = round(sum(s["change_pct"] for s in with_chg) / len(with_chg), 2) if with_chg else 0.0

    top_gainers = sorted(with_chg, key=lambda x: x["change_pct"], reverse=True)[:5]
    top_losers = sorted(with_chg, key=lambda x: x["change_pct"])[:5]
    volume_leaders = sorted(stocks, key=lambda x: x["volume"], reverse=True)[:5]
    quality_leaders = sorted(
        [s for s in stocks if s["quality_score"] is not None],
        key=lambda x: x["quality_score"],
        reverse=True,
    )[:5]

    sector_buckets: dict[str, list[float]] = {}
    for s in with_chg:
        sector_buckets.setdefault(s["sector"], []).append(s["change_pct"])
    sector_summary = sorted(
        [
            {
                "sector": sec,
                "count": len(vals),
                "avg_change_pct": round(sum(vals) / len(vals), 2),
            }
            for sec, vals in sector_buckets.items()
        ],
        key=lambda x: x["avg_change_pct"],
        reverse=True,
    )

    report = {
        "as_of_date": target_date,
        "generated_at_ist": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
        "companies_covered": len(stocks),
        "companies_with_price": len(with_chg),
        "breadth": {
            "advancers": adv,
            "decliners": dec,
            "unchanged": unch,
            "avg_change_pct": avg_chg,
        },
        "top_gainers": top_gainers,
        "top_losers": top_losers,
        "volume_leaders": volume_leaders,
        "quality_leaders": quality_leaders,
        "sector_performance": sector_summary,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / f"daily_analysis_{target_date}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    (OUTPUT_DIR / "daily_analysis_latest.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


def run_daily_analysis(as_of: Optional[str] = None, db_path: Path = DB_PATH) -> dict[str, Any]:
    target = as_of or default_yesterday_ist()
    collect_missing_prices_as_of(target, db_path)
    return analyze_as_of(target, db_path)


def run_full_eod_reanalysis(as_of: Optional[str] = None, db_path: Path = DB_PATH) -> dict[str, Any]:
    """Full end-of-day reanalysis: prices, FY fundamentals, ratios, composite scores, pros/cons, and daily brief."""
    from src.analytics.peer import export_peer_percentile_rankings
    from src.api.sync_fundamentals import sync_all_annual_fundamentals
    from src.etl.composite_score_export import export_composite_scores_csv
    from src.etl.financial_ratios_populator import populate_financial_ratios
    from src.nlp.pros_cons_generator import run_generator

    target = as_of or datetime.now(IST).strftime("%Y-%m-%d")
    prices_synced = collect_missing_prices_as_of(target, db_path)
    fundamentals_synced = sync_all_annual_fundamentals(db_path)
    populate_financial_ratios(db_path)
    export_peer_percentile_rankings(db_path=db_path, out_dir=OUTPUT_DIR)
    export_composite_scores_csv(db_path, OUTPUT_DIR)
    run_generator(db_path, OUTPUT_DIR)
    report = analyze_as_of(target, db_path)
    report["reanalysis_summary"] = {
        "prices_upserted": prices_synced,
        "annual_pl_upserted": fundamentals_synced,
        "ratios_recomputed": True,
        "pros_cons_regenerated": True,
    }
    (OUTPUT_DIR / f"daily_analysis_{target}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (OUTPUT_DIR / "daily_analysis_latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    res = run_full_eod_reanalysis()
    print(json.dumps(res, indent=2))
