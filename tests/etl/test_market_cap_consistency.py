from __future__ import annotations

import sqlite3
from pathlib import Path

from src.etl import validator
from src.etl.validator import run_all_rules
from tests.etl.test_validator import _build_clean_db


def test_dq18_flags_pe_pb_market_cap_disagreement(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "mcap_dq.db"
    _build_clean_db(db_file)

    def _fake_conn():
        conn = sqlite3.connect(str(db_file))
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    monkeypatch.setattr(validator, "_conn", _fake_conn)

    conn = sqlite3.connect(str(db_file))
    # Clean C1 has net_profit=200, equity=100+200=300, mcap=50000 -> implied PE=250, PB=166.7, vs stored PE=22
    conn.execute(
        "UPDATE market_cap SET market_cap_crore = 50000, pe_ratio = 22.0, pb_ratio = 3.0 WHERE company_id = 'C1'"
    )
    conn.commit()
    conn.close()

    failures = run_all_rules()
    assert "DQ-18" in {f.rule_id for f in failures}


def test_frontend_labels_valuation_as_sample_data():
    pages_dir = Path(__file__).resolve().parents[2] / "frontend" / "src" / "pages"
    for fname in ("CompanyPage.tsx", "StocksPage.tsx", "ScreenerPage.tsx", "ComparePage.tsx", "SectorsPage.tsx"):
        text = (pages_dir / fname).read_text(encoding="utf-8").lower()
        assert "sample data" in text, f"{fname} missing sample data label"
