from __future__ import annotations

import sqlite3
from pathlib import Path

from src.etl.financial_ratios_populator import audit_financial_ratios_coverage

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "nifty100.db"


def main() -> None:
    print("=" * 60)
    print("EXIT CRITERIA VERIFICATION")
    print("=" * 60)

    report = audit_financial_ratios_coverage(DB_PATH)
    cnt = report["financial_ratios_rows"]
    pl_cnt = report["pl_annual_pairs"]

    print(f"\n[1] financial_ratios coverage: {cnt}/{pl_cnt} ANNUAL (company_id, year) pairs ({report['coverage_pct']}%)")
    print(f"    companies table count: {report['companies_count']} (source companies.xlsx has 92 tickers; 8 P&L tickers missing)")
    assert report["missing_pairs"] == [], f"Missing ANNUAL pairs: {report['missing_pairs'][:10]}"
    assert report["stale_text_year_rows"] == 0, f"Stale text-year rows found: {report['stale_text_year_rows']}"
    assert cnt == pl_cnt, f"Row count {cnt} != expected distinct ANNUAL P&L pairs {pl_cnt}"
    print("    PASS - 100% coverage of all valid ANNUAL P&L rows (no synthetic rows)")

    conn = sqlite3.connect(str(DB_PATH))
    cols = [r[1] for r in conn.execute("PRAGMA table_info(financial_ratios)").fetchall()]
    kpi_cols = [c for c in cols if c not in ("id", "company_id", "year")]
    print(f"\n[2] KPI Columns ({len(kpi_cols)}): {kpi_cols}")
    null_only = []
    for col in kpi_cols:
        non_null = conn.execute(f'SELECT COUNT(*) FROM financial_ratios WHERE "{col}" IS NOT NULL').fetchone()[0]
        if non_null == 0:
            null_only.append(col)
            print(f"    {col}: 0/{cnt} NULL-ONLY COLUMN! FAIL")
        else:
            print(f"    {col}: {non_null}/{cnt} non-null OK")
    conn.close()
    assert not null_only, f"Null-only columns found: {null_only}"
    print("    PASS - No null-only columns")

    log_path = ROOT / "output" / "ratio_edge_cases.log"
    if log_path.exists():
        print(f"\n[3] ratio_edge_cases.log exists ({len(log_path.read_text().splitlines())} lines)")

    print("\nALL EXIT CRITERIA VERIFIED SUCCESSFULLY")


if __name__ == "__main__":
    main()
