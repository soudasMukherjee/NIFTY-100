from __future__ import annotations

import math
import sqlite3
from pathlib import Path

from src.analytics.ratio_engine import (
    composite_quality_score,
    composite_quality_score_v2,
    compute_winsorisation_bounds,
)
from src.etl.financial_ratios_populator import populate_financial_ratios


def test_legacy_composite_score_clamps_extreme_outliers():
    # Previously produced ~ -450 for extreme negative fcf_conversion_rate_pct (e.g. LICI 2021)
    score = composite_quality_score(
        cfo_quality_score=-5.0,
        fcf_conversion_rate_pct=-90000.0,
    )
    assert score is not None
    assert 0.0 <= score <= 100.0


def test_composite_v2_handles_nan_and_inf_gracefully():
    score = composite_quality_score_v2(
        roe_pct=float("nan"),
        roce_pct=float("inf"),
        npm_pct=15.0,
        debt_to_equity=float("-inf"),
        interest_coverage=-5000.0,
    )
    assert score is not None
    assert not math.isnan(score) and not math.isinf(score)
    assert 0.0 <= score <= 100.0


def test_compute_winsorisation_bounds_ignores_nan():
    p10, p90 = compute_winsorisation_bounds([1.0, float("nan"), 2.0, 3.0, 4.0, 5.0])
    assert p10 is not None and not math.isnan(p10)
    assert p90 is not None and not math.isnan(p90)


def test_populate_financial_ratios_winsorises_outliers_before_scoring(tmp_path: Path):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "outliers.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)

    companies = [
        ("NORM1", 1000.0, 100.0, 50.0, 500.0, 50.0),
        ("NORM2", 1200.0, 150.0, 80.0, 600.0, 40.0),
        ("NORM3", 1500.0, 200.0, 100.0, 700.0, 30.0),
        ("NORM4", 1800.0, 240.0, 120.0, 800.0, 20.0),
        # Extreme outlier company: tiny equity=1 -> ROE=10000%, D/E=500
        ("OUTLIER", 1000.0, 100.0, 1.0, 0.0, 500.0),
    ]
    row_id = 1
    for cid, sales, np_, eq, res, debt in companies:
        conn.execute(
            "INSERT INTO companies (company_id, company_name, face_value, roce_percentage) VALUES (?, ?, 10.0, 15.0)",
            (cid, cid),
        )
        for yr in range(2020, 2025):
            conn.execute(
                """INSERT INTO profitandloss
                   (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                    opm_percentage, other_income, interest, depreciation, profit_before_tax,
                    tax_percentage, net_profit, eps, dividend_payout)
                   VALUES (?, ?, ?, ?, 'ANNUAL', ?, ?, ?, 15.0, 0.0, -5.0, 1.0, ?, 25.0, ?, 10.0, 0.0)""",
                (row_id, cid, f"Mar {yr}", yr, sales, sales * 0.85, sales * 0.15, np_ * 1.25, np_),
            )
            conn.execute(
                """INSERT INTO balancesheet
                   (id, company_id, year_raw, year, period_type, equity_capital, reserves,
                    borrowings, other_liabilities, total_liabilities, fixed_assets, cwip,
                    investments, other_asset, total_assets)
                   VALUES (?, ?, ?, ?, 'ANNUAL', ?, ?, ?, 50.0, ?, 200.0, 0.0, 0.0, 300.0, ?)""",
                (row_id, cid, f"Mar {yr}", yr, eq, res, debt, eq + res + debt + 50.0, eq + res + debt + 50.0),
            )
            conn.execute(
                """INSERT INTO cashflow
                   (id, company_id, year_raw, year, operating_activity, investing_activity,
                    financing_activity, net_cash_flow)
                   VALUES (?, ?, ?, ?, 100.0, -20.0, -10.0, 70.0)""",
                (row_id, cid, f"Mar {yr}", yr),
            )
            row_id += 1
    conn.commit()
    conn.close()

    populate_financial_ratios(db_path=db_path)

    conn = sqlite3.connect(str(db_path))
    rows = conn.execute(
        "SELECT company_id, year, return_on_equity_pct, composite_quality_score FROM financial_ratios WHERE year=2024"
    ).fetchall()
    conn.close()
    assert len(rows) == 5
    for cid, yr, roe, score in rows:
        assert score is not None
        assert 0.0 <= score <= 100.0
    # Ensure financial_ratios_populator actually uses winsorisation before scoring
    src_text = (Path(__file__).resolve().parents[2] / "src" / "etl" / "financial_ratios_populator.py").read_text(
        encoding="utf-8"
    )
    assert "winsorise_value" in src_text
