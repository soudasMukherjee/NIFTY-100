# NIFTY 100 Financial Intelligence Platform

An end-to-end equity research, quantitative screening, and fundamental intelligence platform for the **NIFTY 100** universe. Combines an audited Excel-to-SQLite ETL pipeline, 21 automated Data Quality (`DQ-01`–`DQ-21`) rules, institutional ratio & peer-ranking engines, a YAML-driven multi-factor screener, rule-based financial commentary, and a **FastAPI + React/TypeScript** web terminal.

---

## Core Capabilities

- **Validated SQLite Data Warehouse (`nifty100.db`)**: Ingests **12 source workbooks** (`7` core + `5` supporting) with strict `PRAGMA foreign_keys = ON` integrity, ticker/fiscal-period normalisation, and full load/validation audit trails (`output/load_audit.csv`, `output/validation_failures.csv`).
- **21 Automated Data Quality Checks (`DQ-01`–`DQ-21`)**: Enforces primary-key & entity-year uniqueness, balance sheet balancing & asset identities, Financials vs. non-Financials operating profit reconciliation, OPM% cross-checks, OHLC sanity, header fraction-vs-percent consistency, index-weight sums, valuation cross-checks, and URL hygiene.
- **Quantitative Analytics & Scoring Engine**:
  - Computes 21 per-company annual KPIs and rolling **3-Year / 5-Year CAGRs** (`Revenue`, `PAT`, `EPS`, `FCF`) using strictly causal `<= year` history (`NULL` when history is insufficient or endpoints are `<= 0`).
  - Computes **Book Value Per Share (BVPS)** from `(equity_capital + reserves) / (equity_capital / face_value)` and computes **Composite Quality Score v2** (`0–100`) with per-year P10/P90 winsorisation.
  - Ranks **56 companies across 11 peer groups** and **10 metrics** in `peer_percentiles` (`560` rows), resolving latest non-null values cleanly across partial fiscal years.
- **Multi-Factor Screener & NLP Analysis**:
  - YAML-configured screener (`src/screener/screener_config.yaml`) supporting 6 investment presets (`quality_compounder`, `value_pick`, `growth_accelerator`, `dividend_champion`, `debt_free_blue_chip`, `turnaround_watch`) and custom threshold filtering.
  - Rule-based financial strength/risk synthesis (`src/nlp/pros_cons_generator.py`).
- **Interactive Web Terminal (`FastAPI` + `React` + `TypeScript`)**:
  - Dashboard, Live Market ticker & breadth, Stocks explorer, Deep Company Statements (`P&L`, `Balance Sheet` incl. `CWIP`, `Cash Flow`, `Ratios`, `Historical Performance`, `Health Analysis`, valid Annual Reports & company links), Screener, Side-by-Side Compare, Sectors, Watchlist/Basket, and Saved Analyses.
  - Explicit **Data Source**, **Last Updated**, **Not Available** (e.g., `SBIN` BS / `ATGL` CF), and **`sample data`** transparency indicators wherever source prices or valuation tables are unverified/synthetic.

---

## Quickstart

### 1. Environment Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Build & Validate the Database

```bash
make load                        # Create schema & load 12 Excel sources -> nifty100.db
python -m src.etl.financial_ratios_populator   # Compute KPIs, BVPS, CAGRs, Quality Score
python -m src.analytics.peer                   # Compute peer group percentile rankings
make validate                    # Run DQ-01..DQ-21 -> output/validation_failures.csv
python _verify_exit_criteria.py  # Verify 100% ANNUAL P&L coverage & zero null-only KPIs
```

### 3. Run the Application

```bash
# Backend API + built frontend
make dashboard                   # uvicorn src.api.main:app --reload --port 8000

# Frontend development build (optional)
cd frontend && npm install && npm run build
```

### 4. Run Tests

```bash
python -m pytest tests/etl tests/analytics tests/nlp tests/screener_engine_test.py tests/screener_presets_test.py tests/screener_partial_latest_year_test.py -v
```

*(Note: `tests/api/test_api.py` uses `FastAPI TestClient` / live market endpoints and requires local socket & network access.)*

---

## Architecture

```text
NIFTY-100/
├── db/
│   └── schema.sql                      # 13 analytical/core tables (FKs enforced) + auth/user tables
├── data/
│   ├── core/                           # 7 core workbooks (companies, P&L, BS, CF, analysis, docs, prosandcons)
│   └── supporting/                     # 5 supporting workbooks (ratios, market_cap, peer_groups, sectors, prices)
├── src/
│   ├── etl/
│   │   ├── normaliser.py               # Year/ticker parsing, P&L unshifting, URL/OHLC/%/weight/BS hygiene
│   │   ├── loader.py                   # Schema builder, audited Excel ingestion & FK enforcement
│   │   ├── financial_ratios_populator.py  # Annual KPIs, causal CAGRs, BVPS, winsorised scoring & coverage audit
│   │   └── validator.py                # 21 DQ rules (DQ-01..DQ-21) -> output/validation_failures.csv
│   ├── analytics/                      # Ratios, CAGRs, Quality Score v2, peer percentiles, valuation & radar charts
│   ├── screener/                       # YAML presets, ScreenerEngine & Excel export
│   ├── nlp/                            # Horizon parser & rule-based pros/cons evaluator
│   └── api/                            # FastAPI endpoints, WebSocket stream, auth, daily EOD analyzer, Vercel bootstrap
├── frontend/                           # React + TypeScript + Tailwind CSS + Recharts SPA
├── tests/                              # Unit, ETL, DQ, analytics, screener, NLP & API test suites
├── vercel.json / render.yaml / Dockerfile  # Cloud deployment configurations
├── Makefile                            # ETL, validation, API, test & cleanup shortcuts
└── requirements.txt                    # Python runtime & test dependencies
```

---

## Data Governance & Observed Dataset Safeguards

The pipeline treats data integrity as a first-class invariant—surfacing upstream anomalies transparently rather than hiding or fabricating records:

| Safeguard | Behavior in Pipeline & Dashboard |
|---|---|
| **Orphan Tickers (`92/100` in `companies.xlsx`)** | 8 NIFTY-100 tickers (`ULTRACEMCO`, `UNIONBANK`, `UNITDSPR`, `VBL`, `VEDL`, `WIPRO`, `ZYDUSLIFE`, `ZOMATO`) are absent from `companies.xlsx`; child rows referencing them are rejected via FK integrity and logged in `output/load_audit.csv`. |
| **Missing Financial Statements** | `SBIN` has no balance sheet and `ATGL` has no cash flow workbook rows; P&L-supported ratios still populate cleanly while missing statements display explicit **Not available** states in the UI. |
| **Wrong-Entity Balance Sheets (`DQ-17`)** | Invalid/mis-scaled balance sheet scrapes (`BEL`, `HAL`, `INDIGO`, `LT`, `PNB`) are detected by `is_balance_sheet_scale_valid()` and excluded at load time rather than distorting ratios. |
| **Rotated P&L Columns & Banking Format (`DQ-21`)** | 18 companies with rotated `[expenses, operating_profit, opm_percentage, other_income, interest]` columns are auto-aligned on load; `Financials` banks/NBFCs are validated under the financing-profit identity (`sales - expenses - interest ≈ operating_profit`). |
| **Synthetic Prices & Valuation Disagreements (`DQ-18`)** | Historical `stock_prices.xlsx` quotes and `market_cap.xlsx` valuation multiples (`P/E`, `P/B`, `EV/EBITDA`) exhibit synthetic/inconsistent source artifacts and are prominently labeled **`sample data`** until replaced with an approved live/historical feed. |
| **Sanity Cleanup Without Data Fabrication** | `'Null'` / broken report URLs are stored as `NULL` and hidden (`DQ-10`); out-of-range `open_price` values are cleared to `NULL` (`DQ-14`); TCS's fractional header ROE (`0.52` → `52.0%`) is normalised (`DQ-19`); sector weights summing to `202.43%` are normalised to `100.0%` (`DQ-20`). |

---

## Key Design Decisions

- **Unambiguous Fiscal Join Keys**: `normalize_year()` resolves statements to the calendar year of the period end, pivots 2-digit years at `50` (`Mar-13` → `2013`, `Mar-95` → `1995`), and tags trailing periods as `period_type = 'TTM'` so annual analytics filter cleanly on `period_type = 'ANNUAL'`.
- **Resilient Latest-Year Resolution**: Both `peer.py` and `ScreenerEngine` resolve the latest **non-null** metric per company across years (`CAST(year AS INTEGER) DESC`) so partial live P&L syncs (`2025`–`2026`) never blank out balance-sheet, cash-flow, or 5Y CAGR ratios.
- **Serverless / Ephemeral Filesystem Compatibility**: Under `VERCEL` environments, API, screener, ETL, and EOD modules redirect runtime SQLite and output artifacts to writable `/tmp` storage and bootstrap both `financial_ratios` and `peer_percentiles` on cold start.
