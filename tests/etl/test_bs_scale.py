from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.etl import validator
from src.etl.validator import run_all_rules
from tests.etl.test_validator import _build_clean_db


def test_dq17_detects_bel_style_scale_mismatch(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "scale_dq.db"
    _build_clean_db(db_file)

    def _fake_conn():
        conn = sqlite3.connect(str(db_file))
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    monkeypatch.setattr(validator, "_conn", _fake_conn)

    conn = sqlite3.connect(str(db_file))
    # Mutate C1 balance sheet to BEL-like wrong-entity scale:
    # sales=20268, net_profit=3985, eps=5, face_value=1 -> expected eq_cap=797 vs equity_capital=11, total_assets=225
    conn.execute(
        "UPDATE companies SET face_value = 1 WHERE company_id = 'C1'"
    )
    conn.execute(
        "UPDATE profitandloss SET sales = 20268, net_profit = 3985, eps = 5 "
        "WHERE company_id = 'C1' AND year = 2024"
    )
    conn.execute(
        "UPDATE balancesheet SET equity_capital = 11, reserves = 80, borrowings = 78, "
        "other_liabilities = 55, total_liabilities = 225, fixed_assets = 34, cwip = 1, "
        "investments = 1, other_asset = 189, total_assets = 225 "
        "WHERE company_id = 'C1' AND year = 2024"
    )
    conn.commit()
    conn.close()

    failures = run_all_rules()
    assert "DQ-17" in {f.rule_id for f in failures}


def test_normaliser_has_bs_scale_validator():
    from src.etl.normaliser import is_balance_sheet_scale_valid

    # BEL-like mismatch: assets 225 vs sales 20268, eq_cap 11 vs expected 797
    ok, reason = is_balance_sheet_scale_valid(
        equity_capital=11.0,
        total_assets=225.0,
        sales=20268.0,
        net_profit=3985.0,
        eps=5.0,
        face_value=1.0,
    )
    assert ok is False
    assert reason

    # Normal company
    ok_tcs, _ = is_balance_sheet_scale_valid(
        equity_capital=362.0,
        total_assets=145472.0,
        sales=240893.0,
        net_profit=46099.0,
        eps=127.0,
        face_value=1.0,
    )
    assert ok_tcs is True
