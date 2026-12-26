from __future__ import annotations

from pathlib import Path

from src.api import platform_routes


def _call_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    finally:
        coro.close()


def test_overview_exposes_data_sources_and_last_updated():
    res = _call_coro(platform_routes.api_overview())
    assert "data_sources" in res and res["data_sources"]
    assert "last_updated" in res and res["last_updated"]
    assert "latest_db_update" in res


def test_dashboard_and_company_pages_display_data_source_and_last_updated():
    pages_dir = Path(__file__).resolve().parents[2] / "frontend" / "src" / "pages"
    dash = (pages_dir / "DashboardPage.tsx").read_text(encoding="utf-8")
    comp = (pages_dir / "CompanyPage.tsx").read_text(encoding="utf-8")
    assert "data_sources" in dash or "data source" in dash.lower()
    assert "last_updated" in dash or "last updated" in dash.lower()
    assert "data source" in comp.lower()
