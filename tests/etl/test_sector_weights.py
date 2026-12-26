from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.etl import loader, validator
from src.etl.normaliser import normalize_index_weights
from src.etl.validator import run_all_rules


def test_normalize_index_weights_scales_to_100():
    scaled = normalize_index_weights([60.0, 140.0])
    assert abs(sum(scaled) - 100.0) < 1e-6
    assert abs(scaled[0] - 30.0) < 1e-6
    assert abs(scaled[1] - 70.0) < 1e-6


def test_load_sectors_normalises_weights_to_100_pct(tmp_path: Path, monkeypatch):
    supp_dir = tmp_path / "supporting"
    supp_dir.mkdir()
    pd.DataFrame(
        [
            {"id": 1, "company_id": "C1", "broad_sector": "IT", "sub_sector": "IT Services", "index_weight_pct": 80.0, "market_cap_category": "Large"},
            {"id": 2, "company_id": "C2", "broad_sector": "IT", "sub_sector": "IT Services", "index_weight_pct": 120.0, "market_cap_category": "Large"},
        ]
    ).to_excel(supp_dir / "sectors.xlsx", index=False)

    monkeypatch.setattr(loader, "SUPP_DIR", supp_dir)

    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "sectors.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    for cid in ("C1", "C2"):
        conn.execute("INSERT INTO companies (company_id, company_name) VALUES (?, ?)", (cid, cid))

    loader.load_simple_supplementary(
        conn,
        "sectors",
        "sectors.xlsx",
        ["broad_sector", "sub_sector", "index_weight_pct", "market_cap_category"],
        {"C1", "C2"},
    )
    total = conn.execute("SELECT SUM(index_weight_pct) FROM sectors").fetchone()[0]
    conn.close()

    assert total is not None
    assert abs(total - 100.0) < 0.05


def test_validator_flags_sector_weights_not_summing_to_100(tmp_path: Path, monkeypatch):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "dq20.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute("INSERT INTO companies (company_id, company_name, face_value) VALUES ('C1', 'C1', 10.0)")
    conn.execute("INSERT INTO sectors (id, company_id, broad_sector, index_weight_pct) VALUES (1, 'C1', 'IT', 202.0)")
    conn.commit()
    conn.close()

    monkeypatch.setattr(validator, "DB_PATH", db_path)
    rules = {f.rule_id for f in run_all_rules()}
    assert "DQ-20" in rules
