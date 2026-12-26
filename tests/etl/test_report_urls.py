from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from src.api import main as api_main
from src.api import platform_routes
from src.api.user_data import init_user_data_tables
from src.etl import loader
from src.etl.normaliser import normalize_report_url


def test_normalize_report_url_cleans_null_and_broken_links():
    assert normalize_report_url(None) is None
    assert normalize_report_url(float("nan")) is None
    assert normalize_report_url("Null") is None
    assert normalize_report_url(" null ") is None
    assert normalize_report_url("untitled") is None
    assert normalize_report_url("5002470316.pdf") is None
    assert normalize_report_url("bseindia.com/foo.pdf") is None
    assert normalize_report_url(" https://example.com/ar.pdf ") == "https://example.com/ar.pdf"
    assert normalize_report_url("http://example.com/ar.pdf") == "http://example.com/ar.pdf"


def test_load_documents_stores_sql_null_for_broken_urls(tmp_path: Path, monkeypatch):
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    df = pd.DataFrame(
        [
            {"id": 1, "company_id": "TCS", "Year": 2024, "Annual_Report": "Null"},
            {"id": 2, "company_id": "TCS", "Year": 2023, "Annual_Report": "untitled"},
            {"id": 3, "company_id": "TCS", "Year": 2022, "Annual_Report": "https://tcs.com/ar2022.pdf"},
        ]
    )
    with pd.ExcelWriter(core_dir / "documents.xlsx") as writer:
        df.to_excel(writer, index=False, startrow=1)

    monkeypatch.setattr(loader, "CORE_DIR", core_dir)

    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "docs.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute("INSERT INTO companies (company_id, company_name) VALUES ('TCS', 'TCS')")
    loader.load_documents(conn, {"TCS"})
    rows = conn.execute("SELECT year, annual_report_url FROM documents ORDER BY year DESC").fetchall()
    conn.close()

    assert rows == [
        (2024, None),
        (2023, None),
        (2022, "https://tcs.com/ar2022.pdf"),
    ]


def _call_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    finally:
        coro.close()


def test_api_hides_null_and_broken_report_urls(tmp_path: Path, monkeypatch):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "api_docs.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute("INSERT INTO companies (company_id, company_name) VALUES ('TCS', 'TCS')")
    conn.execute("INSERT INTO documents (id, company_id, year, annual_report_url) VALUES (1, 'TCS', 2024, 'Null')")
    conn.execute("INSERT INTO documents (id, company_id, year, annual_report_url) VALUES (2, 'TCS', 2023, NULL)")
    conn.execute("INSERT INTO documents (id, company_id, year, annual_report_url) VALUES (3, 'TCS', 2022, 'untitled')")
    conn.execute("INSERT INTO documents (id, company_id, year, annual_report_url) VALUES (4, 'TCS', 2021, 'https://tcs.com/ar2021.pdf')")
    conn.commit()
    conn.close()
    init_user_data_tables(db_path)

    monkeypatch.setattr(api_main, "DB_PATH", db_path)
    monkeypatch.setattr(platform_routes, "DB_PATH", db_path)

    dummy_req = SimpleNamespace(cookies={}, headers={})
    resp_reports = _call_coro(api_main.api_reports("TCS"))
    assert resp_reports["annual_reports"] == [{"year": 2021, "annual_report_url": "https://tcs.com/ar2021.pdf"}]

    resp_full = _call_coro(platform_routes.api_company_full("TCS", dummy_req))
    assert resp_full["documents"] == [{"year": 2021, "annual_report_url": "https://tcs.com/ar2021.pdf"}]

    company_tsx = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "pages" / "CompanyPage.tsx").read_text(encoding="utf-8")
    assert "validReports" in company_tsx
    assert "Annual Reports" in company_tsx
