from __future__ import annotations

import sqlite3
from pathlib import Path

from src.etl.financial_ratios_populator import populate_financial_ratios
from src.screener.engine import ScreenerEngine, ScreenerRequest


def test_screener_engine_handles_partial_latest_year_without_blanking_presets(tmp_path: Path):
    schema = (Path(__file__).resolve().parents[1] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "screener_partial.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)

    for idx in range(1, 7):
        cid = f"C{idx}"
        conn.execute(
            "INSERT INTO companies (company_id, company_name, face_value, roce_percentage) VALUES (?, ?, 10.0, 22.0)",
            (cid, cid),
        )
        conn.execute(
            "INSERT INTO sectors (id, company_id, broad_sector, index_weight_pct) VALUES (?, ?, 'Industrials', 10.0)",
            (idx, cid),
        )
        conn.execute(
            "INSERT INTO market_cap (id, company_id, year, market_cap_crore, pe_ratio, pb_ratio, dividend_yield_pct) "
            "VALUES (?, ?, 2024, 20000.0, 20.0, 2.0, 1.8)",
            (idx, cid),
        )
        for yr_idx, yr in enumerate(range(2019, 2025)):
            sales = 1000.0 * (1.15 ** yr_idx)
            pat = sales * 0.18
            row_id = idx * 100 + yr_idx
            conn.execute(
                """INSERT INTO profitandloss
                   (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                    opm_percentage, other_income, interest, depreciation, profit_before_tax,
                    tax_percentage, net_profit, eps, dividend_payout)
                   VALUES (?, ?, ?, ?, 'ANNUAL', ?, ?, ?, 25.0, 10.0, 5.0, 20.0, ?, 25.0, ?, ?, 20.0)""",
                (row_id, cid, f"Mar {yr}", yr, sales, sales * 0.75, sales * 0.25, pat * 1.33, pat, pat / 10.0),
            )
            conn.execute(
                """INSERT INTO balancesheet
                   (id, company_id, year_raw, year, period_type, equity_capital, reserves,
                    borrowings, other_liabilities, total_liabilities, fixed_assets, cwip,
                    investments, other_asset, total_assets)
                   VALUES (?, ?, ?, ?, 'ANNUAL', 100.0, 600.0, 100.0, 100.0, 900.0, 400.0, 0.0, 0.0, 500.0, 900.0)""",
                (row_id, cid, f"Mar {yr}", yr),
            )
            conn.execute(
                """INSERT INTO cashflow
                   (id, company_id, year_raw, year, operating_activity, investing_activity,
                    financing_activity, net_cash_flow)
                   VALUES (?, ?, ?, ?, 250.0, -50.0, -20.0, 180.0)""",
                (row_id, cid, f"Mar {yr}", yr),
            )
        # Add partial 2026 P&L-only row (no BS/CF -> NULL ROE/DE/FCF in latest year)
        conn.execute(
            """INSERT INTO profitandloss
               (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                opm_percentage, other_income, interest, depreciation, profit_before_tax,
                tax_percentage, net_profit, eps, dividend_payout)
               VALUES (?, ?, 'Mar 2026', 2026, 'ANNUAL', 2500.0, 1800.0, 700.0, 28.0, 10.0, 5.0, 20.0, 685.0, 25.0, 513.0, NULL, NULL)""",
            (idx * 100 + 99, cid),
        )
    conn.commit()
    conn.close()

    populate_financial_ratios(db_path=db_path)

    engine = ScreenerEngine(db_path=db_path)
    try:
        res = engine.run_preset("quality_compounder")
        assert len(res) == 6
    finally:
        engine.close()
