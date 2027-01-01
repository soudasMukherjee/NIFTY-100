from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pandas as pd

from src.analytics.cagr import (
    cagr,
    eps_cagr,
)
from src.analytics.ratio_engine import (
    composite_quality_score_v2,
    compute_winsorisation_bounds,
    winsorise_value,
)
from src.analytics.ratios import (
    asset_turnover,
    book_value_per_share,
    capex_intensity,
    cfo_quality_score,
    debt_to_equity,
    free_cash_flow,
    fcf_conversion_rate,
    interest_coverage_ratio,
    net_profit_margin,
    operating_profit_margin,
    return_on_capital_employed,
    return_on_equity,
)



ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path("/tmp/nifty100.db") if os.environ.get("VERCEL") else ROOT / "nifty100.db"
OUTPUT_DIR = Path("/tmp/output") if os.environ.get("VERCEL") else ROOT / "output"
EDGE_CASE_LOG_PATH = OUTPUT_DIR / "ratio_edge_cases.log"



def _safe_float(x):
    if x is None:
        return None
    try:
        v = float(x)
        if pd.isna(v):
            return None
        return v
    except Exception:
        return None


def _year_window_cagr(series_by_year: dict[int, float | None], end_year: int, window_years: int) -> float | None:
    """Compute CAGR for `window_years` ending at `end_year` using only `end_year` and earlier."""
    start_year = end_year - (window_years - 1)
    start_val = series_by_year.get(start_year)
    end_val = series_by_year.get(end_year)
    if start_val is None or end_val is None:
        return None
    return cagr(start=start_val, end=end_val, periods=window_years - 1)


def _year_window_eps_cagr(eps_by_year: dict[int, float | None], end_year: int, window_years: int) -> float | None:
    """Compute EPS CAGR for `window_years` ending at `end_year` using only `end_year` and earlier."""
    start_year = end_year - (window_years - 1)
    start_val = eps_by_year.get(start_year)
    end_val = eps_by_year.get(end_year)
    if start_val is None or end_val is None:
        return None
    val, _flag = eps_cagr(eps_start=start_val, eps_end=end_val, periods=window_years - 1)
    return val


def populate_financial_ratios(db_path: Path = DB_PATH) -> Path:
    """Populate financial_ratios with the KPIs supported by db/schema.sql.

    Note: This is designed to be tolerant to schema drift (it inserts only
    columns that currently exist in the target DB).
    """

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")

    companies = pd.read_sql_query("SELECT company_id, roce_percentage, face_value FROM companies", conn)
    roce_stated_map = {
        r["company_id"]: _safe_float(r["roce_percentage"])
        for _, r in companies.iterrows()
    }
    face_value_map = {
        r["company_id"]: _safe_float(r["face_value"])
        for _, r in companies.iterrows()
    }
    pl = pd.read_sql_query(
        """
        SELECT company_id, year, period_type, sales, operating_profit, net_profit,
               other_income, interest, eps, dividend_payout
        FROM profitandloss
        WHERE period_type='ANNUAL'
        """,
        conn,
    )
    bs = pd.read_sql_query(
        """
        SELECT company_id, year, period_type, equity_capital, reserves, borrowings,
               total_assets, investments
        FROM balancesheet
        WHERE period_type='ANNUAL'
        """,
        conn,
    )
    cf = pd.read_sql_query(
        """
        SELECT company_id, year, operating_activity, investing_activity, financing_activity
        FROM cashflow
        """,
        conn,
    )

    # Preload for CAGR sequences (ordered oldest -> newest)
    pl_all = pd.read_sql_query(
        """
        SELECT company_id, year, period_type, sales, net_profit, eps
        FROM profitandloss
        """,
        conn,
    )
    conn.close()

    ratios_rows: list[dict] = []


    companies_list = companies["company_id"].tolist()

    for cid in companies_list:
        pl_c = pl[(pl["company_id"] == cid)].copy()


        bs_c = bs[(bs["company_id"] == cid)].copy()
        cf_c = cf[(cf["company_id"] == cid)].copy()

        if pl_c.empty:
            continue

        df = pl_c.merge(bs_c, on=["company_id", "year"], how="left").merge(
            cf_c, on=["company_id", "year"], how="left"
        )
        df = df.sort_values("year")

        sales_by_year = {
            int(r["year"]): _safe_float(r["sales"])
            for _, r in pl_c.iterrows()
        }
        pat_by_year = {
            int(r["year"]): _safe_float(r["net_profit"])
            for _, r in pl_c.iterrows()
        }
        eps_by_year = {
            int(r["year"]): _safe_float(r["eps"])
            for _, r in pl_c.iterrows()
        }
        fcf_by_year: dict[int, float | None] = {}
        for _, r in cf_c.iterrows():
            yr = int(r["year"])
            cfo_v = _safe_float(r["operating_activity"])
            inv_v = _safe_float(r["investing_activity"])
            fcf_by_year[yr] = (cfo_v + inv_v) if (cfo_v is not None and inv_v is not None) else None

        cfo_by_year = {
            int(r["year"]): _safe_float(r["operating_activity"])
            for _, r in cf_c.iterrows()
        }

        roce_stated = roce_stated_map.get(cid)

        # Compute per-row strictly using `year` and earlier.
        for _, row in df.iterrows():
            year = int(row["year"])

            cagr_revenue_3yr = _year_window_cagr(sales_by_year, year, 3)
            cagr_revenue_5yr = _year_window_cagr(sales_by_year, year, 5)
            cagr_pat_5yr = _year_window_cagr(pat_by_year, year, 5)
            cagr_eps_5yr = _year_window_eps_cagr(eps_by_year, year, 5)
            cagr_fcf_5yr = _year_window_cagr(fcf_by_year, year, 5)

            cfo_hist = [cfo_by_year[y] for y in sorted(cfo_by_year) if y <= year and cfo_by_year[y] is not None]
            pat_hist = [pat_by_year[y] for y in sorted(pat_by_year) if y <= year and pat_by_year[y] is not None]
            cfo_quality = (
                cfo_quality_score(cfo_by_year=cfo_hist, pat_by_year=pat_hist, years=5)
                if len(cfo_hist) >= 5 and len(pat_hist) >= 5
                else None
            )

            sales = _safe_float(row.get("sales"))
            operating_profit = _safe_float(row.get("operating_profit"))
            net_profit = _safe_float(row.get("net_profit"))

            equity_capital = _safe_float(row.get("equity_capital"))
            reserves = _safe_float(row.get("reserves"))
            borrowings = _safe_float(row.get("borrowings"))
            total_assets = _safe_float(row.get("total_assets"))

            interest = _safe_float(row.get("interest"))
            other_income = _safe_float(row.get("other_income"))

            eps = _safe_float(row.get("eps"))
            dividend_payout = _safe_float(row.get("dividend_payout"))

            investing_activity = _safe_float(row.get("investing_activity"))
            operating_activity = _safe_float(row.get("operating_activity"))
            financing_activity = _safe_float(row.get("financing_activity"))

            dividend_payout_ratio_pct = None
            if net_profit is not None and net_profit != 0 and dividend_payout is not None:
                dividend_payout_ratio_pct = (dividend_payout / net_profit) * 100.0

            # FCF and conversion rate
            free_cash_flow_cr = None
            fcf_conversion_rate_pct = None
            if operating_activity is not None and investing_activity is not None:
                free_cash_flow_cr = free_cash_flow(
                    operating_activity=operating_activity,
                    investing_activity=investing_activity,
                )
                if operating_profit is not None and operating_profit != 0:
                    fcf_conversion_rate_pct = (free_cash_flow_cr / operating_profit) * 100.0

            # Other straightforward KPIs
            free_cash_flow_cr = free_cash_flow_cr
            capex_cr = investing_activity

            # ---- ROCE edge-case logging (computed vs precomputed) ----
            # Computed ROCE uses EBIT as operating_profit.
            # Precomputed/stated ROCE comes from companies.roce_percentage.
            roce_computed = None
            if roce_stated is not None and operating_profit is not None and (
                equity_capital is not None or reserves is not None or borrowings is not None
            ):
                roce_computed = return_on_capital_employed(
                    ebit=float(operating_profit),
                    equity_capital=float(equity_capital or 0),
                    reserves=float(reserves or 0),
                    borrowings=float(borrowings or 0),
                )

            if roce_stated is not None and roce_computed is not None:
                diff_abs = abs(float(roce_computed) - float(roce_stated))
                if diff_abs > 5.0:
                    EDGE_CASE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
                    with EDGE_CASE_LOG_PATH.open("a", encoding="utf-8") as f:
                        f.write(
                            f"{cid},{year},{roce_stated:.6f},{roce_computed:.6f},{diff_abs:.6f}\n"
                        )

            # D/E YoY change: positive means D/E improved (declined)
            de_yoy_change_pct = None
            if borrowings is not None:
                # Find previous year's D/E for this company
                prev_row = df[df["year"] < year].sort_values("year")
                if not prev_row.empty:
                    prev_de = debt_to_equity(
                        borrowings=float(prev_row.iloc[-1].get("borrowings") or 0),
                        equity_capital=float(prev_row.iloc[-1].get("equity_capital") or 0),
                        reserves=float(prev_row.iloc[-1].get("reserves") or 0),
                    )
                    curr_de = debt_to_equity(
                        borrowings=float(borrowings or 0),
                        equity_capital=float(equity_capital or 0),
                        reserves=float(reserves or 0),
                    )
                    if prev_de is not None and curr_de is not None and prev_de != 0:
                        de_yoy_change_pct = ((prev_de - curr_de) / prev_de) * 100.0

            roe_val = (
                return_on_equity(
                    net_profit=float(net_profit),
                    equity_capital=float(equity_capital or 0),
                    reserves=float(reserves or 0),
                )
                if net_profit is not None and (equity_capital is not None or reserves is not None)
                else None
            )
            npm_val = (
                net_profit_margin(net_profit=float(net_profit), sales=float(sales))
                if sales not in (None, 0) and net_profit is not None
                else None
            )
            opm_val = (
                operating_profit_margin(
                    operating_profit=float(operating_profit), sales=float(sales)
                )
                if sales not in (None, 0) and operating_profit is not None
                else None
            )
            de_val = (
                debt_to_equity(
                    borrowings=float(borrowings or 0),
                    equity_capital=float(equity_capital or 0),
                    reserves=float(reserves or 0),
                )
                if borrowings is not None and (equity_capital is not None or reserves is not None)
                else None
            )
            icr_val = (
                interest_coverage_ratio(
                    operating_profit=float(operating_profit or 0),
                    other_income=float(other_income or 0),
                    interest=float(interest or 0),
                )
                if interest is not None
                else None
            )

            bvps_val = book_value_per_share(
                equity_capital=equity_capital,
                reserves=reserves,
                face_value=face_value_map.get(cid),
            )

            row_out = {
                "company_id": cid,
                "year": year,
                "net_profit_margin_pct": npm_val,
                "operating_profit_margin_pct": opm_val,
                "return_on_equity_pct": roe_val,
                "debt_to_equity": de_val,
                "interest_coverage": icr_val,
                "asset_turnover": asset_turnover(
                    sales=float(sales or 0),
                    total_assets=float(total_assets or 0),
                )
                if sales is not None and total_assets is not None
                else None,
                "free_cash_flow_cr": free_cash_flow_cr,
                "fcf_conversion_rate_pct": fcf_conversion_rate_pct,
                "cash_from_operations_cr": operating_activity,
                "capex_cr": capex_cr,
                "earnings_per_share": eps,
                "book_value_per_share": bvps_val,
                "dividend_payout_ratio_pct": dividend_payout_ratio_pct,
                "total_debt_cr": borrowings,
                "revenue_cagr_3yr": cagr_revenue_3yr,
                "de_yoy_change_pct": de_yoy_change_pct,
                "revenue_cagr_5yr": cagr_revenue_5yr,
                "pat_cagr_5yr": cagr_pat_5yr,
                "eps_cagr_5yr": cagr_eps_5yr,
                "fcf_cagr_5yr": cagr_fcf_5yr,
                # Auxiliary inputs for winsorised composite scoring (dropped before DB insert)
                "_roce_computed": roce_computed,
                "_cfo_quality": cfo_quality,
            }

            ratios_rows.append(row_out)

    out_df = pd.DataFrame(ratios_rows)

    if not out_df.empty:
        # Winsorise metrics per year (P10/P90) before composite scoring to handle outliers.
        score_input_cols = [
            "return_on_equity_pct",
            "_roce_computed",
            "net_profit_margin_pct",
            "fcf_cagr_5yr",
            "_cfo_quality",
            "free_cash_flow_cr",
            "revenue_cagr_5yr",
            "pat_cagr_5yr",
            "debt_to_equity",
            "interest_coverage",
        ]
        bounds_by_year: dict[int, dict[str, tuple[float | None, float | None]]] = {}
        for yr, grp in out_df.groupby("year"):
            bounds_by_year[int(yr)] = {
                col: compute_winsorisation_bounds(grp[col].tolist())
                for col in score_input_cols
            }

        composites: list[float | None] = []
        for _, r in out_df.iterrows():
            yr_bounds = bounds_by_year[int(r["year"])]
            w = {
                col: winsorise_value(_safe_float(r.get(col)), *yr_bounds[col])
                for col in score_input_cols
            }
            composites.append(
                composite_quality_score_v2(
                    roe_pct=w["return_on_equity_pct"],
                    roce_pct=w["_roce_computed"],
                    npm_pct=w["net_profit_margin_pct"],
                    fcf_cagr_5yr=w["fcf_cagr_5yr"],
                    cfo_pat_ratio=w["_cfo_quality"],
                    fcf_value=w["free_cash_flow_cr"],
                    revenue_cagr_5yr=w["revenue_cagr_5yr"],
                    pat_cagr_5yr=w["pat_cagr_5yr"],
                    debt_to_equity=w["debt_to_equity"],
                    interest_coverage=w["interest_coverage"],
                )
            )
        out_df["composite_quality_score"] = composites
        out_df = out_df.drop(columns=["_roce_computed", "_cfo_quality"])

    conn2 = sqlite3.connect(db_path)
    if not out_df.empty:
        conn2.execute("PRAGMA foreign_keys = ON")
        conn2.execute("DELETE FROM financial_ratios")
        cols_existing = {r[1] for r in conn2.execute("PRAGMA table_info(financial_ratios)")}
        cols = [c for c in out_df.columns if c in cols_existing and c not in ("company_id", "year")]

        for _, r in out_df.iterrows():
            values = [None if pd.isna(r.get(c)) else r.get(c) for c in cols]
            placeholders = ",".join(["?"] * (len(cols) + 2))
            sql = f"""
                INSERT INTO financial_ratios (company_id, year, {','.join(cols)})
                VALUES ({placeholders})
            """
            conn2.execute(sql, [r["company_id"], int(r["year"]), *values])
        conn2.commit()

    conn2.close()
    return db_path


def audit_financial_ratios_coverage(db_path: Path = DB_PATH) -> dict:
    """Reconcile financial_ratios rows against distinct ANNUAL profitandloss (company_id, year) pairs."""
    conn = sqlite3.connect(str(db_path))
    companies_count = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    fr_rows = conn.execute("SELECT COUNT(*) FROM financial_ratios").fetchone()[0]
    stale_text_rows = conn.execute(
        "SELECT COUNT(*) FROM financial_ratios WHERE typeof(year) = 'text'"
    ).fetchone()[0]

    pl_pairs = set(
        conn.execute(
            "SELECT DISTINCT company_id, year FROM profitandloss WHERE period_type = 'ANNUAL'"
        ).fetchall()
    )
    fr_pairs = set(
        conn.execute(
            "SELECT DISTINCT company_id, year FROM financial_ratios WHERE typeof(year) = 'integer'"
        ).fetchall()
    )
    conn.close()

    missing_pairs = sorted(pl_pairs - fr_pairs)
    total_pl = len(pl_pairs)
    return {
        "companies_count": companies_count,
        "pl_annual_pairs": total_pl,
        "financial_ratios_rows": fr_rows,
        "missing_pairs": missing_pairs,
        "stale_text_year_rows": stale_text_rows,
        "coverage_pct": round((len(pl_pairs & fr_pairs) / total_pl) * 100.0, 2) if total_pl else 0.0,
    }

