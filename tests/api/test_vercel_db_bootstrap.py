from __future__ import annotations

import sqlite3
from pathlib import Path

from src.api import market_service
from src.etl import financial_ratios_populator


def test_ensure_db_ready_builds_full_db_including_peer_percentiles_in_writable_tmp(
    tmp_path: Path, monkeypatch
):
    tmp_db = tmp_path / "tmp_runtime" / "nifty100.db"
    tmp_out = tmp_path / "tmp_runtime" / "output"

    # Simulate Vercel where bundled ROOT/nifty100.db does not exist and ROOT/output is not writable
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(market_service, "ROOT", tmp_path / "no_bundled_db")
    monkeypatch.setattr(financial_ratios_populator, "OUTPUT_DIR", tmp_out)
    monkeypatch.setattr(
        financial_ratios_populator,
        "EDGE_CASE_LOG_PATH",
        tmp_out / "ratio_edge_cases.log",
    )

    # Restore real project ROOT for data/core, data/supporting, db/schema.sql via loader & peer modules
    real_root = Path(__file__).resolve().parents[2]
    from src.analytics import peer
    from src.etl import loader

    monkeypatch.setattr(loader, "ROOT", real_root)
    monkeypatch.setattr(loader, "CORE_DIR", real_root / "data" / "core")
    monkeypatch.setattr(loader, "SUPP_DIR", real_root / "data" / "supporting")
    monkeypatch.setattr(loader, "SCHEMA_PATH", real_root / "db" / "schema.sql")
    monkeypatch.setattr(peer, "DATA_DIR", real_root / "data" / "supporting")
    monkeypatch.setattr(peer, "OUTPUT_DIR", tmp_out)

    built_path = market_service.ensure_db_ready(db_path=tmp_db)
    assert built_path == tmp_db
    assert tmp_db.exists()

    conn = sqlite3.connect(str(tmp_db))
    fr_count = conn.execute("SELECT COUNT(*) FROM financial_ratios").fetchone()[0]
    pp_count = conn.execute("SELECT COUNT(*) FROM peer_percentiles").fetchone()[0]
    conn.close()

    assert fr_count == 1070
    assert pp_count == 560
