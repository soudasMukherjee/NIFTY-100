from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import pytest

from src.analytics.cagr import cagr, pat_cagr_windows, revenue_cagr_windows
from src.etl.financial_ratios_populator import populate_financial_ratios


def test_cagr_returns_none_when_start_or_end_non_positive():
    assert cagr(start=-100.0, end=-121.0, periods=2) is None
    assert cagr(start=100.0, end=0.0, periods=2) is None
    assert cagr(start=100.0, end=-50.0, periods=2) is None
    assert cagr(start=-50.0, end=100.0, periods=2) is None
    assert cagr(start=0.0, end=100.0, periods=2) is None
    assert cagr(start=float("nan"), end=100.0, periods=2) is None
    assert cagr(start=100.0, end=float("nan"), periods=2) is None


def _create_min_db(db_path: Path, years_data: list[tuple[int, float, float, float]]) -> None:
    """Create minimal DB matching schema.sql for testing per-year CAGR population."""
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute(
        "INSERT INTO companies (company_id, company_name, face_value, roce_percentage) VALUES ('TESTCO', 'Test Co', 10.0, 20.0)"
    )
    for idx, (yr, sales, pat, eps) in enumerate(years_data, start=1):
        conn.execute(
            """INSERT INTO profitandloss
               (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                opm_percentage, other_income, interest, depreciation, profit_before_tax,
                tax_percentage, net_profit, eps, dividend_payout)
               VALUES (?, 'TESTCO', ?, ?, 'ANNUAL', ?, ?, ?, 20.0, 0.0, 1.0, 1.0, ?, 25.0, ?, ?, 10.0)""",
            (idx, f"Mar {yr}", yr, sales, sales * 0.8, sales * 0.2, pat * 1.25, pat, eps),
        )
        conn.execute(
            """INSERT INTO balancesheet
               (id, company_id, year_raw, year, period_type, equity_capital, reserves,
                borrowings, other_liabilities, total_liabilities, fixed_assets, cwip,
                investments, other_asset, total_assets)
               VALUES (?, 'TESTCO', ?, ?, 'ANNUAL', 100.0, 400.0, 50.0, 50.0, 600.0, 300.0, 0.0, 0.0, 300.0, 600.0)""",
            (idx, f"Mar {yr}", yr),
        )
        conn.execute(
            """INSERT INTO cashflow
               (id, company_id, year_raw, year, operating_activity, investing_activity,
                financing_activity, net_cash_flow)
               VALUES (?, 'TESTCO', ?, ?, 100.0, -20.0, -10.0, 70.0)""",
            (idx, f"Mar {yr}", yr),
        )
    conn.commit()
    conn.close()


def test_populate_financial_ratios_computes_per_year_cagr_without_future_leakage(tmp_path: Path):
    db_path = tmp_path / "test_cagr.db"
    # Non-constant growth so each year's 3yr and 5yr CAGR must differ
    years_data = [
        (2018, 100.0, 10.0, 1.0),
        (2019, 110.0, 12.0, 1.2),
        (2020, 144.0, 15.0, 1.5),   # 3yr rev vs 2018: (144/100)^(1/2)-1 = 20%
        (2021, 176.0, 20.0, 2.0),   # 3yr rev vs 2019: (176/110)^(1/2)-1 = 26.49%
        (2022, 200.0, 25.0, 2.5),   # 5yr rev vs 2018: (200/100)^(1/4)-1 = 18.92%
        (2023, 300.0, -5.0, -0.5),  # end <= 0 for PAT/EPS => PAT/EPS 5yr CAGR must be None
        (2024, 400.0, 40.0, 4.0),   # 5yr rev vs 2020: (400/144)^(1/4)-1
    ]
    _create_min_db(db_path, years_data)
    populate_financial_ratios(db_path=db_path)

    conn = sqlite3.connect(str(db_path))
    rows = {
        r[0]: r[1:]
        for r in conn.execute(
            """SELECT year, revenue_cagr_3yr, revenue_cagr_5yr, pat_cagr_5yr, eps_cagr_5yr
               FROM financial_ratios WHERE company_id='TESTCO' ORDER BY year"""
        ).fetchall()
    }
    conn.close()

    # Too short history
    assert rows[2018][0] is None and rows[2018][1] is None
    assert rows[2019][0] is None and rows[2019][1] is None
    # 2020 has 3yr (2018->2020 = 20%), no 5yr
    assert rows[2020][0] == pytest.approx(20.0, rel=1e-4)
    assert rows[2020][1] is None
    assert rows[2020][2] is None
    assert rows[2020][3] is None
    # 2021 has distinct 3yr (2019->2021 = 26.4911%)
    assert rows[2021][0] == pytest.approx((math.sqrt(176.0 / 110.0) - 1.0) * 100.0, rel=1e-4)
    assert rows[2021][0] != pytest.approx(rows[2020][0])
    # 2022 has 5yr (2018->2022)
    assert rows[2022][1] == pytest.approx(((200.0 / 100.0) ** 0.25 - 1.0) * 100.0, rel=1e-4)
    assert rows[2022][2] == pytest.approx(((25.0 / 10.0) ** 0.25 - 1.0) * 100.0, rel=1e-4)
    assert rows[2022][3] == pytest.approx(((2.5 / 1.0) ** 0.25 - 1.0) * 100.0, rel=1e-4)
    # 2023 has negative PAT/EPS at end -> NULL for PAT & EPS 5yr CAGR
    assert rows[2023][2] is None
    assert rows[2023][3] is None
    # 2024 has distinct 5yr vs 2022
    assert rows[2024][1] == pytest.approx(((400.0 / 144.0) ** 0.25 - 1.0) * 100.0, rel=1e-4)
    assert rows[2024][1] != pytest.approx(rows[2022][1])
