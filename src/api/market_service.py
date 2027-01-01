"""Real-time NSE market status, live quote fetcher, and market-open auto-updater."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import sqlite3
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path("/tmp/nifty100.db") if os.environ.get("VERCEL") else ROOT / "nifty100.db"


def ensure_db_ready(db_path: Path = DB_PATH) -> Path:
    """Ensure SQLite database exists at a writable path (copies/builds into /tmp on Vercel)."""
    if db_path.exists():
        return db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    bundled = ROOT / "nifty100.db"
    if bundled.exists() and bundled != db_path:
        shutil.copy2(bundled, db_path)
        return db_path
    from src.analytics.peer import export_peer_percentile_rankings
    from src.etl import financial_ratios_populator, loader

    writable_out = db_path.parent / "output"
    writable_out.mkdir(parents=True, exist_ok=True)

    loader.DB_PATH = db_path
    loader.OUTPUT_DIR = writable_out
    financial_ratios_populator.OUTPUT_DIR = writable_out
    financial_ratios_populator.EDGE_CASE_LOG_PATH = writable_out / "ratio_edge_cases.log"

    loader.run_full_load()
    financial_ratios_populator.populate_financial_ratios(db_path)
    export_peer_percentile_rankings(db_path=db_path, out_dir=writable_out)
    return db_path

# NSE Trading Hours (IST)
PRE_OPEN_START = time(9, 0)
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)

# Some NSE tickers differ slightly on Yahoo Finance
YF_TICKER_OVERRIDES: dict[str, str] = {
    "M&M": "M&M.NS",
    "BAJAJ-AUTO": "BAJAJ-AUTO.NS",
    "MCDOWELL-N": "UNITDSPR.NS",
}


def to_yf_symbol(company_id: str) -> str:
    cid = company_id.strip().upper()
    if cid in YF_TICKER_OVERRIDES:
        return YF_TICKER_OVERRIDES[cid]
    return f"{cid}.NS"


def get_market_status(now: Optional[datetime] = None) -> dict[str, Any]:
    """Return current NSE market session status in IST."""
    dt = now.astimezone(IST) if now else datetime.now(IST)
    weekday = dt.weekday()  # 0=Mon .. 6=Sun
    t = dt.time()

    is_weekday = weekday < 5
    if is_weekday and MARKET_OPEN <= t <= MARKET_CLOSE:
        status = "LIVE"
        label = "NSE LIVE"
    elif is_weekday and PRE_OPEN_START <= t < MARKET_OPEN:
        status = "PRE_OPEN"
        label = "PRE-OPEN"
    else:
        status = "CLOSED"
        label = "MARKET CLOSED"

    # Compute next market open timestamp
    next_open_dt = dt.replace(hour=9, minute=15, second=0, microsecond=0)
    if status == "LIVE":
        next_open_dt = dt
    elif is_weekday and t < MARKET_OPEN:
        pass
    else:
        days_ahead = 1
        while (dt + timedelta(days=days_ahead)).weekday() >= 5:
            days_ahead += 1
        next_open_dt = (dt + timedelta(days=days_ahead)).replace(
            hour=9, minute=15, second=0, microsecond=0
        )

    return {
        "status": status,
        "label": label,
        "ist_time": dt.strftime("%H:%M:%S IST"),
        "ist_iso": dt.isoformat(),
        "is_open": status == "LIVE",
        "next_open": next_open_dt.strftime("%d %b %Y %H:%M IST"),
    }


def compute_ema(values: list[float], period: int) -> list[float]:
    if not values:
        return []
    k = 2.0 / (period + 1)
    ema = [float(values[0])]
    for val in values[1:]:
        ema.append(float(val) * k + ema[-1] * (1.0 - k))
    return ema


def compute_rsi(values: list[float], period: int = 14) -> list[float]:
    if not values:
        return []
    rsi = [50.0]
    avg_gain = 0.0
    avg_loss = 0.0
    for i in range(1, len(values)):
        diff = values[i] - values[i - 1]
        gain = diff if diff > 0 else 0.0
        loss = -diff if diff < 0 else 0.0
        if i <= period:
            avg_gain = (avg_gain * (i - 1) + gain) / i
            avg_loss = (avg_loss * (i - 1) + loss) / i
        else:
            avg_gain = (avg_gain * (period - 1) + gain) / period
            avg_loss = (avg_loss * (period - 1) + loss) / period
        rs = 100.0 if avg_loss == 0 else avg_gain / avg_loss
        rsi.append(100.0 - (100.0 / (1.0 + rs)))
    return rsi


def attach_indicators(bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach EMA20, EMA50, Bollinger Bands (20,2), RSI(14), and MACD(12,26,9)."""
    if not bars:
        return []
    closes = [float(b["close"]) for b in bars]
    ema20 = compute_ema(closes, 20)
    ema50 = compute_ema(closes, 50)
    ema12 = compute_ema(closes, 12)
    ema26 = compute_ema(closes, 26)
    macd_line = [a - b for a, b in zip(ema12, ema26)]
    signal_line = compute_ema(macd_line, 9)
    rsi14 = compute_rsi(closes, 14)

    for i, bar in enumerate(bars):
        window = closes[max(0, i - 19) : i + 1]
        mean = sum(window) / len(window)
        var = sum((x - mean) ** 2 for x in window) / len(window)
        std = var ** 0.5
        bar["ema20"] = round(ema20[i], 2)
        bar["ema50"] = round(ema50[i], 2)
        bar["bbUpper"] = round(mean + 2.0 * std, 2)
        bar["bbLower"] = round(mean - 2.0 * std, 2)
        bar["rsi"] = round(rsi14[i], 2)
        bar["macd"] = round(macd_line[i], 2)
        bar["macdSignal"] = round(signal_line[i], 2)
        bar["macdHist"] = round(macd_line[i] - signal_line[i], 2)
    return bars


class LiveMarketService:
    """Manages live NSE quotes, OHLCV history, DB persistence, and market-open auto-updates."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.quotes: dict[str, dict[str, Any]] = {}
        self.ohlcv_cache: dict[tuple[str, str], tuple[datetime, list[dict[str, Any]]]] = {}
        self.last_sync_at: Optional[datetime] = None
        self.last_market_state: Optional[str] = None
        self.sync_count: int = 0
        self.ws_clients: set[Any] = set()
        self._lock = asyncio.Lock()

    def _get_tickers(self) -> list[str]:
        with sqlite3.connect(str(self.db_path)) as conn:
            rows = conn.execute("SELECT company_id FROM companies ORDER BY company_id").fetchall()
        return [r[0] for r in rows]

    def _load_db_fallback_quotes(self) -> dict[str, dict[str, Any]]:
        """Build baseline quotes from the latest 2 rows per company in stock_prices."""
        query = """
            WITH ranked AS (
                SELECT
                    company_id, date, open_price, high_price, low_price, close_price, volume,
                    ROW_NUMBER() OVER (PARTITION BY company_id ORDER BY date DESC) AS rn
                FROM stock_prices
            )
            SELECT
                r1.company_id,
                r1.date,
                r1.open_price,
                r1.high_price,
                r1.low_price,
                r1.close_price,
                r1.volume,
                r2.close_price AS prev_close
            FROM ranked r1
            LEFT JOIN ranked r2 ON r1.company_id = r2.company_id AND r2.rn = 2
            WHERE r1.rn = 1
        """
        result: dict[str, dict[str, Any]] = {}
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            for row in conn.execute(query).fetchall():
                close = float(row["close_price"] or 0.0)
                prev = float(row["prev_close"] or close)
                chg = close - prev
                pct = (chg / prev * 100.0) if prev else 0.0
                result[row["company_id"]] = {
                    "company_id": row["company_id"],
                    "price": round(close, 2),
                    "prev_close": round(prev, 2),
                    "change": round(chg, 2),
                    "change_pct": round(pct, 2),
                    "day_high": round(float(row["high_price"] or close), 2),
                    "day_low": round(float(row["low_price"] or close), 2),
                    "volume": int(row["volume"] or 0),
                    "as_of": row["date"],
                    "source": "db",
                    "is_sample_data": True,
                    "data_label": "sample data",
                }
        return result

    def _fetch_yf_batch_sync(self, tickers: list[str]) -> dict[str, dict[str, Any]]:
        """Download recent daily bars for all tickers via yfinance in a single batch."""
        yf_map = {to_yf_symbol(t): t for t in tickers}
        yf_symbols = list(yf_map.keys())
        df = yf.download(
            tickers=yf_symbols,
            period="5d",
            interval="1d",
            group_by="ticker",
            threads=True,
            progress=False,
            auto_adjust=False,
        )
        updates: dict[str, dict[str, Any]] = {}
        if df is None or df.empty:
            return updates

        is_multi = isinstance(df.columns, pd.MultiIndex)
        for yf_sym, cid in yf_map.items():
            try:
                sub = df[yf_sym] if is_multi else df
                sub = sub.dropna(subset=["Close"])
                if sub.empty:
                    continue
                latest = sub.iloc[-1]
                prev_close = float(sub.iloc[-2]["Close"]) if len(sub) >= 2 else float(latest["Open"])
                close = float(latest["Close"])
                chg = close - prev_close
                pct = (chg / prev_close * 100.0) if prev_close else 0.0
                dt_idx = sub.index[-1]
                as_of = dt_idx.strftime("%Y-%m-%d") if hasattr(dt_idx, "strftime") else str(dt_idx)[:10]
                updates[cid] = {
                    "company_id": cid,
                    "price": round(close, 2),
                    "prev_close": round(prev_close, 2),
                    "change": round(chg, 2),
                    "change_pct": round(pct, 2),
                    "day_high": round(float(latest["High"]), 2),
                    "day_low": round(float(latest["Low"]), 2),
                    "volume": int(latest["Volume"] or 0),
                    "open": round(float(latest["Open"]), 2),
                    "as_of": as_of,
                    "source": "live",
                    "is_sample_data": False,
                    "data_label": "live",
                }
            except Exception:
                continue
        return updates

    def _persist_quotes_to_db(self, updates: dict[str, dict[str, Any]]) -> int:
        """Upsert latest live daily bar into stock_prices table."""
        if not updates:
            return 0
        rows = [
            (
                cid,
                q["as_of"],
                q.get("open", q["price"]),
                q["day_high"],
                q["day_low"],
                q["price"],
                q["volume"],
                q["price"],
            )
            for cid, q in updates.items()
            if q.get("source") == "live" and q.get("as_of")
        ]
        if not rows:
            return 0
        with sqlite3.connect(str(self.db_path)) as conn:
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

    async def refresh_all_quotes(self, reason: str = "manual") -> dict[str, Any]:
        """Refresh quotes for all Nifty 100 companies (live via yfinance with DB fallback)."""
        async with self._lock:
            if not self.quotes:
                self.quotes = await asyncio.to_thread(self._load_db_fallback_quotes)

            tickers = await asyncio.to_thread(self._get_tickers)
            live_updates: dict[str, dict[str, Any]] = {}
            try:
                live_updates = await asyncio.to_thread(self._fetch_yf_batch_sync, tickers)
            except Exception as exc:
                logger.warning("Live yfinance batch refresh failed (%s): %s", reason, exc)

            if live_updates:
                self.quotes.update(live_updates)
                await asyncio.to_thread(self._persist_quotes_to_db, live_updates)

            self.last_sync_at = datetime.now(IST)
            self.sync_count += 1
            payload = {
                "type": "market_sync",
                "reason": reason,
                "live_count": len(live_updates),
                "total_count": len(self.quotes),
                "synced_at": self.last_sync_at.strftime("%H:%M:%S IST"),
                "market": get_market_status(self.last_sync_at),
                "quotes": self.quotes,
            }
            await self.broadcast(payload)
            return payload

    async def get_ohlcv(self, company_id: str, timeframe: str = "1M") -> list[dict[str, Any]]:
        """Fetch OHLCV + indicators for a ticker & timeframe (cached 30s, DB fallback)."""
        cid = company_id.strip().upper()
        tf = timeframe.upper()
        cache_key = (cid, tf)
        now = datetime.now(IST)

        cached = self.ohlcv_cache.get(cache_key)
        if cached and (now - cached[0]).total_seconds() < 30:
            return cached[1]

        tf_params = {
            "1D": ("5d", "15m"),
            "1W": ("1mo", "1h"),
            "1M": ("3mo", "1d"),
            "6M": ("6mo", "1d"),
            "1Y": ("1y", "1d"),
            "ALL": ("5y", "1wk"),
        }
        period, interval = tf_params.get(tf, ("3mo", "1d"))
        bars: list[dict[str, Any]] = []

        try:
            df = await asyncio.to_thread(
                lambda: yf.Ticker(to_yf_symbol(cid)).history(period=period, interval=interval)
            )
            if df is not None and not df.empty:
                df = df.dropna(subset=["Close"])
                if tf == "1D" and len(df) > 40:
                    df = df.tail(40)
                for idx, row in df.iterrows():
                    bars.append({
                        "date": idx.isoformat(),
                        "open": round(float(row["Open"]), 2),
                        "high": round(float(row["High"]), 2),
                        "low": round(float(row["Low"]), 2),
                        "close": round(float(row["Close"]), 2),
                        "volume": int(row["Volume"] or 0),
                    })
        except Exception as exc:
            logger.warning("OHLCV live fetch failed for %s (%s): %s", cid, tf, exc)

        if not bars:
            bars = await asyncio.to_thread(self._load_db_ohlcv, cid)

        enriched = attach_indicators(bars)
        self.ohlcv_cache[cache_key] = (now, enriched)
        return enriched

    def _load_db_ohlcv(self, company_id: str) -> list[dict[str, Any]]:
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT date, open_price, high_price, low_price, close_price, volume
                FROM stock_prices
                WHERE company_id = ?
                ORDER BY date ASC
                """,
                (company_id,),
            ).fetchall()
        return [
            {
                "date": r["date"],
                "open": round(float(r["open_price"]), 2) if r["open_price"] is not None else None,
                "high": round(float(r["high_price"] or 0), 2),
                "low": round(float(r["low_price"] or 0), 2),
                "close": round(float(r["close_price"] or 0), 2),
                "volume": int(r["volume"] or 0),
            }
            for r in rows
        ]

    async def broadcast(self, message: dict[str, Any]) -> None:
        dead = []
        for ws in list(self.ws_clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.ws_clients.discard(ws)

    async def scheduler_loop(self) -> None:
        """Background loop: pre-market (08:45-09:15 IST), live ticks (09:15-15:30 IST), and post-close EOD reanalysis (15:35-16:30 IST)."""
        from src.api.daily_analyzer import run_daily_analysis, run_full_eod_reanalysis

        last_premarket_date: Optional[str] = None
        last_eod_date: Optional[str] = None
        await self.refresh_all_quotes(reason="startup")

        while True:
            try:
                now_ist = datetime.now(IST)
                status_info = get_market_status(now_ist)
                cur_state = status_info["status"]
                today_str = now_ist.strftime("%Y-%m-%d")

                # Pre-market daily collection & analysis (08:45 - 09:15 IST on weekdays)
                if (
                    now_ist.weekday() < 5
                    and time(8, 45) <= now_ist.time() < MARKET_OPEN
                    and last_premarket_date != today_str
                ):
                    logger.info("Running scheduled pre-market daily analysis for %s", today_str)
                    report = await asyncio.to_thread(run_daily_analysis, None, self.db_path)
                    last_premarket_date = today_str
                    await self.broadcast({"type": "daily_analysis", "report": report})

                # Post-close full EOD reanalysis (15:35 - 16:30 IST on weekdays)
                if (
                    now_ist.weekday() < 5
                    and time(15, 35) <= now_ist.time() <= time(16, 30)
                    and last_eod_date != today_str
                ):
                    logger.info("Running scheduled post-close full EOD reanalysis for %s", today_str)
                    report = await asyncio.to_thread(run_full_eod_reanalysis, today_str, self.db_path)
                    last_eod_date = today_str
                    await self.broadcast({"type": "eod_reanalysis", "report": report})

                # Trigger immediate refresh whenever market transitions into LIVE or PRE_OPEN
                if self.last_market_state != cur_state and cur_state in ("LIVE", "PRE_OPEN"):
                    logger.info("Market transition %s -> %s: triggering auto-sync", self.last_market_state, cur_state)
                    await self.refresh_all_quotes(reason=f"market_{cur_state.lower()}")
                elif cur_state == "LIVE":
                    # Continuous 30s real-time refresh while NSE is open
                    await self.refresh_all_quotes(reason="live_tick")
                else:
                    # Still broadcast clock/status heartbeat to connected UIs
                    await self.broadcast({"type": "heartbeat", "market": status_info})

                self.last_market_state = cur_state
            except Exception as exc:
                logger.exception("Market scheduler error: %s", exc)

            await asyncio.sleep(30)
