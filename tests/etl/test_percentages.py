from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.etl import loader, validator
from src.etl.normaliser import normalize_header_percentage
from src.etl.validator import run_all_rules


def test_normalize_header_percentage_converts_fraction_against_peer():
    assert normalize_header_percentage(0.52, peer_pct=64.30) == 52.0
    assert normalize_header_percentage(1.05, peer_pct=3.28) == 1.05
    assert normalize_header_percentage(1.82, peer_pct=2.16) == 1.82
    assert normalize_header_percentage(None, peer_pct=64.30) is None


def test_load_companies_normalises_header_roe_fraction(tmp_path: Path, monkeypatch):
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    # Two-row header matching companies.xlsx structure (header=1)
    df = pd.DataFrame(
        [
            {
                "id": "TCS",
                "company_name": "Tata Consultancy Services Ltd",
                "company_logo": None,
                "chart_link": None,
                "about_company": "IT services",
                "website": "https://tcs.com",
                "nse_profile": None,
                "bse_profile": None,
                "face_value": 1.0,
                "book_value": 281.0,
                "roce_percentage": 64.30,
                "roe_percentage": 0.52,
            },
            {
                "id": "BHEL",
                "company_name": "Bharat Heavy Electricals Ltd",
                "company_logo": None,
                "chart_link": None,
                "about_company": "Power equipment",
                "website": "https://bhel.com",
                "nse_profile": None,
                "bse_profile": None,
                "face_value": 2.0,
                "book_value": 70.0,
                "roce_percentage": 3.28,
                "roe_percentage": 1.05,
            },
        ]
    )
    with pd.ExcelWriter(core_dir / "companies.xlsx") as writer:
        df.to_excel(writer, index=False, startrow=1)

    monkeypatch.setattr(loader, "CORE_DIR", core_dir)

    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "companies.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    loader.load_companies(conn)
    rows = dict(conn.execute("SELECT company_id, roe_percentage FROM companies").fetchall())
    conn.close()

    assert abs(rows["TCS"] - 52.0) < 1e-6
    assert abs(rows["BHEL"] - 1.05) < 1e-6


def test_validator_flags_fraction_vs_percent_roe_mixup(tmp_path: Path, monkeypatch):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "dq19.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute(
        "INSERT INTO companies (company_id, company_name, face_value, book_value, roce_percentage, roe_percentage) "
        "VALUES ('TCS', 'TCS', 1.0, 281.0, 64.30, 0.52)"
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(validator, "DB_PATH", db_path)
    rules = {f.rule_id for f in run_all_rules()}
    assert "DQ-19" in rules
