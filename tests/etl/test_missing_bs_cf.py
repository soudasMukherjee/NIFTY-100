from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

from src.api import platform_routes
from src.api.user_data import init_user_data_tables
from src.etl.financial_ratios_populator import populate_financial_ratios


def _call_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    finally:
        coro.close()


def test_financial_ratios_computed_when_bs_or_cf_missing(tmp_path: Path, monkeypatch):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "missing_stmt.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)

    conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES ('SBIN', 'SBI', 1.0)")
    conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES ('ATGL', 'Adani Total Gas', 1.0)")

    rid = 1
    for cid in ("SBIN", "ATGL"):
        for yr in range(2019, 2025):
            conn.execute(
                """INSERT INTO profitandloss
                   (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                    opm_percentage, other_income, interest, depreciation, profit_before_tax,
                    tax_percentage, net_profit, eps, dividend_payout)
                   VALUES (?, ?, ?, ?, 'ANNUAL', ?, 600.0, 400.0, 40.0, 10.0, 20.0, 30.0, 360.0, 25.0, 270.0, 27.0, 20.0)""",
                (rid, cid, f"Mar {yr}", yr, 1000.0 * (1.1 ** (yr - 2019))),
            )
            if cid == "SBIN":
                # Only CF exists, no BS
                conn.execute(
                    "INSERT INTO cashflow (id, company_id, year_raw, year, operating_activity, investing_activity, financing_activity, net_cash_flow) "
                    "VALUES (?, 'SBIN', ?, ?, 300.0, -50.0, -100.0, 150.0)",
                    (rid, f"Mar {yr}", yr),
                )
            else:
                # Only BS exists, no CF
                conn.execute(
                    "INSERT INTO balancesheet (id, company_id, year_raw, year, period_type, equity_capital, reserves, borrowings, other_liabilities, total_liabilities, fixed_assets, cwip, investments, other_asset, total_assets) "
                    "VALUES (?, 'ATGL', ?, ?, 'ANNUAL', 110.0, 990.0, 200.0, 100.0, 1400.0, 800.0, 0.0, 0.0, 600.0, 1400.0)",
                    (rid, f"Mar {yr}", yr),
                )
            rid += 1
    conn.commit()
    conn.close()

    populate_financial_ratios(db_path=db_path)

    conn = sqlite3.connect(str(db_path))
    sbin_rows = conn.execute(
        "SELECT net_profit_margin_pct, free_cash_flow_cr, revenue_cagr_5yr, return_on_equity_pct, book_value_per_share "
        "FROM financial_ratios WHERE company_id='SBIN' AND year=2024"
    ).fetchall()
    atgl_rows = conn.execute(
        "SELECT net_profit_margin_pct, return_on_equity_pct, book_value_per_share, free_cash_flow_cr "
        "FROM financial_ratios WHERE company_id='ATGL' AND year=2024"
    ).fetchall()
    conn.close()

    assert len(sbin_rows) == 1
    assert sbin_rows[0][0] is not None and sbin_rows[0][1] == 250.0 and sbin_rows[0][2] is not None
    assert sbin_rows[0][3] is None and sbin_rows[0][4] is None

    assert len(atgl_rows) == 1
    assert atgl_rows[0][0] is not None and atgl_rows[0][1] is not None and abs(atgl_rows[0][2] - 10.0) < 0.01
    assert atgl_rows[0][3] is None

    init_user_data_tables(db_path)
    monkeypatch.setattr(platform_routes, "DB_PATH", db_path)
    req = SimpleNamespace(cookies={}, headers={})
    sbin_full = _call_coro(platform_routes.api_company_full("SBIN", req))
    atgl_full = _call_coro(platform_routes.api_company_full("ATGL", req))
    assert sbin_full["balance_sheet"] == []
    assert sbin_full["statements_available"]["balance_sheet"] is False
    assert atgl_full["cash_flow"] == []
    assert atgl_full["statements_available"]["cash_flow"] is False

    company_tsx = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "pages" / "CompanyPage.tsx").read_text(encoding="utf-8")
    assert "not available" in company_tsx.lower()
