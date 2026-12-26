from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.etl import loader, validator
from src.etl.normaliser import is_shifted_profitandloss_row, unshift_profitandloss_values
from src.etl.validator import run_all_rules


def test_load_profitandloss_unshifts_rotated_columns_for_standard_and_financials(tmp_path: Path, monkeypatch):
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    df = pd.DataFrame(
        [
            # Shifted non-financial (CIPLA Mar 2024 pattern):
            # stored expenses=90(int), op=19483(exp), opm=6291(op), oi=24(opm%), int=552(oi)
            {
                "id": 1, "company_id": "CIPLA", "year": "Mar 2024",
                "sales": 25774.0, "expenses": 90.0, "operating_profit": 19483.0,
                "opm_percentage": 6291.0, "other_income": 24.0, "interest": 552.0,
                "depreciation": 1051.0, "profit_before_tax": 5702.0, "tax_percentage": 27.0,
                "net_profit": 4154.0, "eps": 51.0, "dividend_payout": 25.0,
            },
            # Shifted bank (HDFCBANK Mar 2024 pattern):
            # stored expenses=154139(int), op=174196(exp), opm=-44685(op), oi=-16(opm%), int=124346(oi)
            {
                "id": 2, "company_id": "HDFCBANK", "year": "Mar 2024",
                "sales": 283649.0, "expenses": 154139.0, "operating_profit": 174196.0,
                "opm_percentage": -44685.0, "other_income": -16.0, "interest": 124346.0,
                "depreciation": 3092.0, "profit_before_tax": 76569.0, "tax_percentage": 15.0,
                "net_profit": 65446.0, "eps": 86.0, "dividend_payout": 20.0,
            },
            # Normal unshifted non-financial:
            {
                "id": 3, "company_id": "TCS", "year": "Mar 2024",
                "sales": 1000.0, "expenses": 700.0, "operating_profit": 300.0,
                "opm_percentage": 30.0, "other_income": 20.0, "interest": 5.0,
                "depreciation": 15.0, "profit_before_tax": 300.0, "tax_percentage": 25.0,
                "net_profit": 225.0, "eps": 10.0, "dividend_payout": 40.0,
            },
        ]
    )
    with pd.ExcelWriter(core_dir / "profitandloss.xlsx") as writer:
        df.to_excel(writer, index=False, startrow=1)

    monkeypatch.setattr(loader, "CORE_DIR", core_dir)

    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "pl_shift.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    for cid in ("CIPLA", "HDFCBANK", "TCS"):
        conn.execute("INSERT INTO companies (company_id, company_name) VALUES (?, ?)", (cid, cid))

    loader.load_statement_table(conn, "profitandloss", {"CIPLA", "HDFCBANK", "TCS"})
    cipla = conn.execute(
        "SELECT expenses, operating_profit, opm_percentage, other_income, interest FROM profitandloss WHERE company_id='CIPLA'"
    ).fetchone()
    hdfc = conn.execute(
        "SELECT expenses, operating_profit, opm_percentage, other_income, interest FROM profitandloss WHERE company_id='HDFCBANK'"
    ).fetchone()
    tcs = conn.execute(
        "SELECT expenses, operating_profit, opm_percentage, other_income, interest FROM profitandloss WHERE company_id='TCS'"
    ).fetchone()
    conn.close()

    assert cipla == (19483.0, 6291.0, 24.0, 552.0, 90.0)
    assert hdfc == (174196.0, -44685.0, -16.0, 124346.0, 154139.0)
    assert tcs == (700.0, 300.0, 30.0, 20.0, 5.0)


def test_validator_dq21_handles_financials_and_flags_non_financial_op_mismatch(tmp_path: Path, monkeypatch):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "dq21.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    for cid in ("SBIN", "BADMFG"):
        conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES (?, ?, 10.0)", (cid, cid))
    conn.execute("INSERT INTO sectors (id, company_id, broad_sector) VALUES (1, 'SBIN', 'Financials')")
    conn.execute("INSERT INTO sectors (id, company_id, broad_sector) VALUES (2, 'BADMFG', 'Industrials')")
    # Bank with Financing Profit identity: sales - expenses - interest == operating_profit
    conn.execute(
        """INSERT INTO profitandloss
           (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
            opm_percentage, other_income, interest, depreciation, profit_before_tax, tax_percentage, net_profit, eps, dividend_payout)
           VALUES (1, 'SBIN', 'Mar 2024', 2024, 'ANNUAL', 400000, 200000, -50000, -12.5, 100000, 250000, 3000, 47000, 25, 35250, 40, 20)"""
    )
    # Non-financial where sales - expenses != operating_profit
    conn.execute(
        """INSERT INTO profitandloss
           (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
            opm_percentage, other_income, interest, depreciation, profit_before_tax, tax_percentage, net_profit, eps, dividend_payout)
           VALUES (2, 'BADMFG', 'Mar 2024', 2024, 'ANNUAL', 1000, 700, 100, 10.0, 10, 200, 20, 90, 25, 67.5, 5, 20)"""
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(validator, "DB_PATH", db_path)
    dq21 = [f for f in run_all_rules() if f.rule_id == "DQ-21"]
    assert len(dq21) == 1
    assert dq21[0].company_id == "BADMFG"
