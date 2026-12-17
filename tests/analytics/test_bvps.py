from __future__ import annotations

import sqlite3
from pathlib import Path

from src.etl.financial_ratios_populator import populate_financial_ratios


def test_populate_financial_ratios_computes_book_value_per_share(tmp_path: Path):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "bvps.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)

    conn.execute(
        "INSERT INTO companies (company_id, company_name, face_value, roce_percentage) VALUES ('TCS', 'TCS', 1.0, 64.0)"
    )
    conn.execute(
        "INSERT INTO companies (company_id, company_name, face_value, roce_percentage) VALUES ('NO_FV', 'No FV', 0.0, 10.0)"
    )

    for rid, cid, yr, eq, res in [
        (1, "TCS", 2024, 362.0, 90127.0),
        (2, "NO_FV", 2024, 100.0, 200.0),
    ]:
        conn.execute(
            """INSERT INTO profitandloss
               (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                opm_percentage, other_income, interest, depreciation, profit_before_tax,
                tax_percentage, net_profit, eps, dividend_payout)
               VALUES (?, ?, 'Mar 2024', ?, 'ANNUAL', 1000.0, 700.0, 300.0, 30.0, 10.0, 5.0, 20.0, 285.0, 25.0, 213.75, 5.9, 50.0)""",
            (rid, cid, yr),
        )
        conn.execute(
            """INSERT INTO balancesheet
               (id, company_id, year_raw, year, period_type, equity_capital, reserves,
                borrowings, other_liabilities, total_liabilities, fixed_assets, cwip,
                investments, other_asset, total_assets)
               VALUES (?, ?, 'Mar 2024', ?, 'ANNUAL', ?, ?, 0.0, 100.0, 100000.0, 20000.0, 0.0, 0.0, 80000.0, 100000.0)""",
            (rid, cid, yr, eq, res),
        )
        conn.execute(
            """INSERT INTO cashflow
               (id, company_id, year_raw, year, operating_activity, investing_activity,
                financing_activity, net_cash_flow)
               VALUES (?, ?, 'Mar 2024', ?, 200.0, -20.0, -50.0, 130.0)""",
            (rid, cid, yr),
        )
    conn.commit()
    conn.close()

    populate_financial_ratios(db_path=db_path)

    conn = sqlite3.connect(str(db_path))
    tcs_bvps = conn.execute(
        "SELECT book_value_per_share FROM financial_ratios WHERE company_id='TCS' AND year=2024"
    ).fetchone()[0]
    no_fv_bvps = conn.execute(
        "SELECT book_value_per_share FROM financial_ratios WHERE company_id='NO_FV' AND year=2024"
    ).fetchone()[0]
    conn.close()

    assert tcs_bvps is not None
    # (362 + 90127) / (362 / 1.0) = 90489 / 362 = 249.97
    assert abs(tcs_bvps - 249.97) < 0.01
    assert no_fv_bvps is None
