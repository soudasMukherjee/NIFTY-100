from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.api.market_service import LiveMarketService
from src.etl import loader, validator
from src.etl.normaliser import sanitize_ohlc_open
from src.etl.validator import run_all_rules


def test_sanitize_ohlc_open_nulls_out_of_range_without_inventing_prices():
    assert sanitize_ohlc_open(105.0, high_price=102.0, low_price=95.0) is None
    assert sanitize_ohlc_open(90.0, high_price=102.0, low_price=95.0) is None
    assert sanitize_ohlc_open(98.0, high_price=102.0, low_price=95.0) == 98.0
    assert sanitize_ohlc_open(None, high_price=102.0, low_price=95.0) is None


def test_load_stock_prices_clears_invalid_open_prices_and_passes_dq14(tmp_path: Path, monkeypatch):
    supp_dir = tmp_path / "supporting"
    supp_dir.mkdir()
    pd.DataFrame(
        [
            {"id": 1, "company_id": "ABB", "date": "2024-01-01", "open_price": 110.0, "high_price": 105.0, "low_price": 95.0, "close_price": 100.0, "volume": 1000, "adjusted_close": 100.0},
            {"id": 2, "company_id": "ABB", "date": "2024-01-02", "open_price": 90.0, "high_price": 105.0, "low_price": 95.0, "close_price": 100.0, "volume": 1000, "adjusted_close": 100.0},
            {"id": 3, "company_id": "ABB", "date": "2024-01-03", "open_price": 98.0, "high_price": 105.0, "low_price": 95.0, "close_price": 101.0, "volume": 1000, "adjusted_close": 101.0},
        ]
    ).to_excel(supp_dir / "stock_prices.xlsx", index=False)

    monkeypatch.setattr(loader, "SUPP_DIR", supp_dir)

    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "ohlc.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES ('ABB', 'ABB', 10.0)")

    loader.load_simple_supplementary(
        conn,
        "stock_prices",
        "stock_prices.xlsx",
        ["date", "open_price", "high_price", "low_price", "close_price", "volume", "adjusted_close"],
        {"ABB"},
    )
    conn.commit()
    opens = conn.execute("SELECT date, open_price FROM stock_prices ORDER BY date").fetchall()
    conn.close()

    assert opens == [
        ("2024-01-01", None),
        ("2024-01-02", None),
        ("2024-01-03", 98.0),
    ]

    monkeypatch.setattr(validator, "DB_PATH", db_path)
    dq14 = [f for f in run_all_rules() if f.rule_id == "DQ-14"]
    assert dq14 == []

    bars = LiveMarketService(db_path=db_path)._load_db_ohlcv("ABB")
    assert bars[0]["open"] is None
    assert bars[2]["open"] == 98.0
