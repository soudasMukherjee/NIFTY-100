from __future__ import annotations

import sqlite3
from pathlib import Path

from src.etl.financial_ratios_populator import (
    audit_financial_ratios_coverage,
    populate_financial_ratios,
)


def test_financial_ratios_matches_all_annual_pl_pairs_without_stale_rows(tmp_path: Path):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "coverage.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)

    conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES ('SBIN', 'SBI', 1.0)")
    conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES ('TCS', 'TCS', 1.0)")
    # Stale text-year row leftover from financial_ratios.xlsx
    conn.execute(
        "INSERT INTO financial_ratios (id, company_id, year, net_profit_margin_pct) VALUES (999, 'TCS', 'Mar 2024', 20.0)"
    )

    rid = 1
    for cid in ("TCS", "SBIN"):
        for yr in (2023, 2024):
            conn.execute(
                """INSERT INTO profitandloss
                   (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                    opm_percentage, other_income, interest, depreciation, profit_before_tax,
                    tax_percentage, net_profit, eps, dividend_payout)
                   VALUES (?, ?, ?, ?, 'ANNUAL', 1000, 700, 300, 30, 10, 5, 10, 295, 25, 220, 22, 40)""",
                (rid, cid, f"Mar {yr}", yr),
            )
            rid += 1
        conn.execute(
            """INSERT INTO profitandloss
               (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                opm_percentage, other_income, interest, depreciation, profit_before_tax,
                tax_percentage, net_profit, eps, dividend_payout)
               VALUES (?, ?, 'TTM', 2026, 'TTM', 1100, 750, 350, 31.8, 10, 5, 10, 345, 25, 258, 25, 40)""",
            (rid, cid),
        )
        rid += 1
    conn.commit()
    conn.close()

    populate_financial_ratios(db_path=db_path)
    report = audit_financial_ratios_coverage(db_path=db_path)

    assert report["pl_annual_pairs"] == 4
    assert report["financial_ratios_rows"] == 4
    assert report["missing_pairs"] == []
    assert report["stale_text_year_rows"] == 0
    assert (Path(__file__).resolve().parents[2] / "_verify_exit_criteria.py").exists()
