"""Sync latest annual financials (FY 2025, FY 2026+) from yfinance into nifty100.db."""

from __future__ import annotations

import logging
import math
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Optional

import yfinance as yf

from src.api.market_service import DB_PATH, to_yf_symbol

logger = logging.getLogger(__name__)
CRORE = 1e7


def _val_cr(df: Any, col: Any, names: list[str]) -> Optional[float]:
    if df is None or df.empty or col not in df.columns:
        return None
    for n in names:
        if n in df.index:
            v = df.loc[n, col]
            try:
                f = float(v)
                if not math.isnan(f) and not math.isinf(f):
                    return round(f / CRORE, 2)
            except (TypeError, ValueError):
                continue
    return None


def _val_raw(df: Any, col: Any, names: list[str]) -> Optional[float]:
    if df is None or df.empty or col not in df.columns:
        return None
    for n in names:
        if n in df.index:
            v = df.loc[n, col]
            try:
                f = float(v)
                if not math.isnan(f) and not math.isinf(f):
                    return round(f, 2)
            except (TypeError, ValueError):
                continue
    return None


def sync_company_annuals(cid: str) -> list[tuple[Any, ...]]:
    """Fetch >= 2025 annual P&L rows for one company in ₹ Crores."""
    rows: list[tuple[Any, ...]] = []
    try:
        inc = yf.Ticker(to_yf_symbol(cid)).income_stmt
        if inc is None or inc.empty:
            return rows
        for col in inc.columns:
            yr = int(col.year) if hasattr(col, "year") else int(str(col)[:4])
            if yr < 2025:
                continue
            sales = _val_cr(inc, col, ["Total Revenue", "Operating Revenue"])
            op_prof = _val_cr(inc, col, ["Operating Income", "Total Operating Income As Reported"])
            expenses = _val_cr(inc, col, ["Total Expenses"])
            if expenses is None and sales is not None and op_prof is not None:
                expenses = round(sales - op_prof, 2)
            opm = round((op_prof / sales) * 100.0, 2) if (sales and op_prof is not None) else None
            interest = _val_cr(inc, col, ["Interest Expense", "Interest Expense Non Operating"])
            dep = _val_cr(inc, col, ["Reconciled Depreciation", "Depreciation And Amortization"])
            pbt = _val_cr(inc, col, ["Pretax Income"])
            tax_amt = _val_cr(inc, col, ["Tax Provision"])
            tax_pct = round((tax_amt / pbt) * 100.0, 2) if (pbt and tax_amt is not None and pbt != 0) else None
            net_profit = _val_cr(inc, col, ["Net Income", "Net Income Common Stockholders"])
            eps = _val_raw(inc, col, ["Basic EPS", "Diluted EPS"])
            year_raw = f"Mar {yr}"
            rows.append((
                cid, year_raw, yr, "ANNUAL",
                sales, expenses, op_prof, opm, None,
                interest, dep, pbt, tax_pct, net_profit, eps, None,
            ))
    except Exception as exc:
        logger.debug("sync_company_annuals failed for %s: %s", cid, exc)
    return rows


def sync_all_annual_fundamentals(db_path: Path = DB_PATH, max_workers: int = 12) -> int:
    with sqlite3.connect(str(db_path)) as conn:
        tickers = [r[0] for r in conn.execute("SELECT company_id FROM companies ORDER BY company_id").fetchall()]

    all_rows: list[tuple[Any, ...]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(sync_company_annuals, cid): cid for cid in tickers}
        for fut in as_completed(futures):
            all_rows.extend(fut.result())

    if not all_rows:
        return 0

    with sqlite3.connect(str(db_path)) as conn:
        conn.executemany(
            """
            INSERT INTO profitandloss (
                company_id, year_raw, year, period_type,
                sales, expenses, operating_profit, opm_percentage, other_income,
                interest, depreciation, profit_before_tax, tax_percentage,
                net_profit, eps, dividend_payout
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, year, period_type) DO UPDATE SET
                sales = COALESCE(excluded.sales, profitandloss.sales),
                expenses = COALESCE(excluded.expenses, profitandloss.expenses),
                operating_profit = COALESCE(excluded.operating_profit, profitandloss.operating_profit),
                opm_percentage = COALESCE(excluded.opm_percentage, profitandloss.opm_percentage),
                interest = COALESCE(excluded.interest, profitandloss.interest),
                depreciation = COALESCE(excluded.depreciation, profitandloss.depreciation),
                profit_before_tax = COALESCE(excluded.profit_before_tax, profitandloss.profit_before_tax),
                tax_percentage = COALESCE(excluded.tax_percentage, profitandloss.tax_percentage),
                net_profit = COALESCE(excluded.net_profit, profitandloss.net_profit),
                eps = COALESCE(excluded.eps, profitandloss.eps)
            """,
            all_rows,
        )
        conn.commit()
    return len(all_rows)


if __name__ == "__main__":
    count = sync_all_annual_fundamentals()
    print(f"Synced {count} FY 2025+ annual P&L rows into nifty100.db")
