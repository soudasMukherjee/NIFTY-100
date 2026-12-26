from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

from src.api import platform_routes
from src.api.user_data import init_user_data_tables


def _call_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    finally:
        coro.close()


def test_company_full_exposes_profile_links_and_stored_prosandcons(tmp_path: Path, monkeypatch):
    schema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
    db_path = tmp_path / "full_cols.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema)
    conn.execute(
        """INSERT INTO companies
           (company_id, company_name, company_logo, chart_link, about_company, website, nse_profile, bse_profile, face_value, book_value, roce_percentage, roe_percentage)
           VALUES ('TCS', 'Tata Consultancy Services Ltd', 'https://img/tcs.png', 'https://tradingview.com/tcs', 'IT major', 'https://www.tcs.com', 'https://nseindia.com/tcs', 'https://bseindia.com/tcs', 1.0, 281.0, 64.3, 52.0)"""
    )
    conn.execute(
        "INSERT INTO sectors (id, company_id, broad_sector, sub_sector, index_weight_pct, market_cap_category) VALUES (1, 'TCS', 'IT', 'IT Services', 4.5, 'Large Cap')"
    )
    conn.execute(
        "INSERT INTO prosandcons (id, company_id, pros, cons) VALUES (1, 'TCS', 'Almost debt free; Healthy ROE', 'Rich valuation')"
    )
    conn.commit()
    conn.close()
    init_user_data_tables(db_path)

    monkeypatch.setattr(platform_routes, "DB_PATH", db_path)
    req = SimpleNamespace(cookies={}, headers={})
    res = _call_coro(platform_routes.api_company_full("TCS", req))

    comp = res["company"]
    assert comp["chart_link"] == "https://tradingview.com/tcs"
    assert comp["nse_profile"] == "https://nseindia.com/tcs"
    assert comp["bse_profile"] == "https://bseindia.com/tcs"
    assert comp["market_cap_category"] == "Large Cap"
    assert comp["index_weight_pct"] == 4.5
    assert res["stored_prosandcons"] == {"pros": "Almost debt free; Healthy ROE", "cons": "Rich valuation"}


def test_company_page_renders_approved_columns():
    tsx = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "pages" / "CompanyPage.tsx").read_text(encoding="utf-8")
    for field in (
        "cwip",
        "book_value_per_share",
        "free_cash_flow_cr",
        "cash_from_operations_cr",
        "capex_cr",
        "fcf_cagr_5yr",
        "ev_ebitda",
        "enterprise_value_crore",
        "revenue_cagr_3yr",
        "revenue_cagr_5yr",
        "pat_cagr_5yr",
        "eps_cagr_5yr",
        "market_cap_category",
        "nse_profile",
        "bse_profile",
        "chart_link",
        "stored_prosandcons",
    ):
        assert field in tsx, f"{field} not found in CompanyPage.tsx"
