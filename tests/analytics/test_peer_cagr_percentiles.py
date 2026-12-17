from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.analytics.peer import export_peer_percentile_rankings, load_financial_ratios
from src.etl.financial_ratios_populator import populate_financial_ratios


def test_peer_percentiles_populates_all_three_cagr_metrics_even_with_partial_latest_year(tmp_path: Path):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "peer_cagr.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)

    peers = [
        ("P1", 100.0, 1.10),
        ("P2", 100.0, 1.20),
        ("P3", 100.0, 1.30),
    ]
    rid = 1
    for cid, base, growth in peers:
        conn.execute(
            "INSERT INTO companies (company_id, company_name, face_value, roce_percentage) VALUES (?, ?, 10.0, 20.0)",
            (cid, cid),
        )
        conn.execute(
            "INSERT INTO peer_groups (id, peer_group_name, company_id, is_benchmark) VALUES (?, 'TestGroup', ?, ?)",
            (rid, cid, 1 if cid == "P1" else 0),
        )
        for yr_idx, yr in enumerate(range(2019, 2025)):
            sales = base * (growth ** yr_idx)
            pat = sales * 0.15
            eps = pat / 10.0
            conn.execute(
                """INSERT INTO profitandloss
                   (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                    opm_percentage, other_income, interest, depreciation, profit_before_tax,
                    tax_percentage, net_profit, eps, dividend_payout)
                   VALUES (?, ?, ?, ?, 'ANNUAL', ?, ?, ?, 20.0, 0.0, 1.0, 1.0, ?, 25.0, ?, ?, 10.0)""",
                (rid, cid, f"Mar {yr}", yr, sales, sales * 0.8, sales * 0.2, pat * 1.25, pat, eps),
            )
            conn.execute(
                """INSERT INTO balancesheet
                   (id, company_id, year_raw, year, period_type, equity_capital, reserves,
                    borrowings, other_liabilities, total_liabilities, fixed_assets, cwip,
                    investments, other_asset, total_assets)
                   VALUES (?, ?, ?, ?, 'ANNUAL', 100.0, 300.0, 50.0, 50.0, 500.0, 200.0, 0.0, 0.0, 300.0, 500.0)""",
                (rid, cid, f"Mar {yr}", yr),
            )
            conn.execute(
                """INSERT INTO cashflow
                   (id, company_id, year_raw, year, operating_activity, investing_activity,
                    financing_activity, net_cash_flow)
                   VALUES (?, ?, ?, ?, 100.0, -20.0, -10.0, 70.0)""",
                (rid, cid, f"Mar {yr}", yr),
            )
            rid += 1
        # Add partial 2025 P&L-only row with NULL EPS (like yfinance sync)
        conn.execute(
            """INSERT INTO profitandloss
               (id, company_id, year_raw, year, period_type, sales, expenses, operating_profit,
                opm_percentage, other_income, interest, depreciation, profit_before_tax,
                tax_percentage, net_profit, eps, dividend_payout)
               VALUES (?, ?, 'Mar 2025', 2025, 'ANNUAL', 250.0, 200.0, 50.0, 20.0, 0.0, 1.0, 1.0, 48.0, 25.0, 36.0, NULL, NULL)""",
            (rid, cid),
        )
        rid += 1
    conn.commit()
    conn.close()

    populate_financial_ratios(db_path=db_path)

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    pd.DataFrame(
        [
            {"id": 1, "peer_group_name": "TestGroup", "company_id": "P1", "is_benchmark": 1},
            {"id": 2, "peer_group_name": "TestGroup", "company_id": "P2", "is_benchmark": 0},
            {"id": 3, "peer_group_name": "TestGroup", "company_id": "P3", "is_benchmark": 0},
        ]
    ).to_excel(data_dir / "peer_groups.xlsx", index=False)

    out_dir = tmp_path / "output"
    export_peer_percentile_rankings(db_path=db_path, data_dir=data_dir, out_dir=out_dir)

    conn = sqlite3.connect(str(db_path))
    for metric in ("PAT CAGR 5yr", "Revenue CAGR 5yr", "EPS CAGR 5yr", "ROE"):
        rows = conn.execute(
            "SELECT company_id, value, percentile_rank FROM peer_percentiles WHERE metric = ?",
            (metric,),
        ).fetchall()
        assert len(rows) == 3, f"{metric} expected 3 rows, got {len(rows)}"
        assert all(r[1] is not None and r[2] is not None for r in rows), f"{metric} has NULLs: {rows}"
    conn.close()
