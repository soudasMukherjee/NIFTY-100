from __future__ import annotations

from pathlib import Path

from src.api.market_service import LiveMarketService


def test_db_fallback_quotes_labeled_as_sample_data():
    db_path = Path(__file__).resolve().parents[2] / "nifty100.db"
    svc = LiveMarketService(db_path=db_path)
    quotes = svc._load_db_fallback_quotes()
    assert len(quotes) > 0
    sample_quote = next(iter(quotes.values()))
    assert sample_quote.get("source") == "db"
    assert sample_quote.get("is_sample_data") is True
    assert sample_quote.get("data_label") == "sample data"


def test_frontend_labels_sample_price_data():
    pages_dir = Path(__file__).resolve().parents[2] / "frontend" / "src" / "pages"
    company_tsx = (pages_dir / "CompanyPage.tsx").read_text(encoding="utf-8")
    live_tsx = (pages_dir / "LiveMarketPage.tsx").read_text(encoding="utf-8")
    assert "sample data" in company_tsx.lower()
    assert "sample data" in live_tsx.lower()
