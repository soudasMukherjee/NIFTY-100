"""
Sprint 1 · Day 02 — Excel Loader & Normaliser
normalize_year()  : collapses messy period strings into a clean int fiscal year
normalize_ticker() : cleans/uppercases company ticker strings

Observed raw formats in the source workbooks (from actual data, not guessed):
    profitandloss / balancesheet : 'Dec 2012', 'Mar 2014', ..., 'TTM', 'Sep 2024'
    cashflow                     : 'Mar-13', 'Mar-14', ... AND 'Mar 2014' style rows
"""

from __future__ import annotations
import math
import re
from urllib.parse import urlparse

# Month-name and abbreviated formats we've actually seen in the data
_MONTH_YEAR_RE = re.compile(r"^([A-Za-z]{3,9})[\s\-]?(\d{2,4})$")

_MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


class NormalisationError(ValueError):
    """Raised when a value cannot be safely normalised."""


def normalize_year(raw_period, *, current_year: int = 2026) -> tuple[int, str]:
    """
    Convert a raw period string into (fiscal_year:int, period_type:str).

    Handles:
      'Mar 2024'  -> (2024, 'ANNUAL')
      'Dec 2012'  -> (2012, 'ANNUAL')
      'Mar-13'    -> (2013, 'ANNUAL')     # 2-digit year, pivot at 50
      'Mar-99'    -> (1999, 'ANNUAL')
      'TTM'       -> (current_year, 'TTM')   # trailing twelve months -> tag, don't fabricate a year
      'Sep 2024'  -> (2024, 'ANNUAL')     # off-cycle FY-end still resolves to that year
      None / ''   -> raises NormalisationError

    Design decisions (documented for the DQ/validator layer):
      - We normalise on CALENDAR year of the statement date, not "FY24"
        accounting-convention labels, to keep the join key unambiguous.
      - 2-digit years pivot at 50: 00-49 -> 2000-2049, 50-99 -> 1950-1999.
      - 'TTM' rows are kept (not dropped) but flagged via period_type so
        downstream annual trend analysis can filter them out with
        WHERE period_type = 'ANNUAL'.
    """
    if raw_period is None:
        raise NormalisationError("year value is null")

    s = str(raw_period).strip()
    if not s:
        raise NormalisationError("year value is empty string")

    if s.upper() == "TTM":
        return current_year, "TTM"

    m = _MONTH_YEAR_RE.match(s)
    if not m:
        raise NormalisationError(f"unrecognised year format: {raw_period!r}")

    month_str, year_str = m.groups()
    month_key = month_str[:3].lower()
    if month_key not in _MONTH_MAP:
        raise NormalisationError(f"unrecognised month token in: {raw_period!r}")

    year_int = int(year_str)
    if year_int < 100:
        year_int = 2000 + year_int if year_int <= 49 else 1900 + year_int

    if not (1990 <= year_int <= current_year + 1):
        raise NormalisationError(f"year out of plausible range: {year_int} (from {raw_period!r})")

    return year_int, "ANNUAL"


def normalize_ticker(raw_ticker) -> str:
    """
    Clean a company ticker/company_id string.

    Handles:
      ' abb '     -> 'ABB'
      'Abb'       -> 'ABB'
      'ADANI ENT' -> 'ADANIENT'   (internal whitespace stripped — NSE tickers
                                    never contain spaces)
      None / ''   -> raises NormalisationError
    """
    if raw_ticker is None:
        raise NormalisationError("ticker is null")

    s = str(raw_ticker).strip().upper()
    s = re.sub(r"\s+", "", s)

    if not s:
        raise NormalisationError("ticker is empty after cleaning")

    if not re.match(r"^[A-Z0-9\-&]+$", s):
        raise NormalisationError(f"ticker contains unexpected characters: {raw_ticker!r}")

    return s


def parse_horizon_metric(raw_text):
    """
    Used for analysis.xlsx columns that embed both a horizon and a
    percentage in one string, e.g. '10 Years: 21%' or '5 Years          14%'.
    Returns (horizon_years:int|None, pct_value:float|None).
    Returns (None, None) if the text can't be parsed (kept, not dropped,
    so the row isn't silently lost — validator flags it as a WARNING).
    """
    if raw_text is None:
        return None, None
    s = str(raw_text).strip()
    if not s:
        return None, None

    horizon_m = re.search(r"(\d+)\s*Years?", s, re.IGNORECASE)
    pct_m = re.search(r"(-?\d+(?:\.\d+)?)\s*%", s)

    horizon = int(horizon_m.group(1)) if horizon_m else None
    pct = float(pct_m.group(1)) if pct_m else None
    return horizon, pct


def _finite_float(v) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def is_balance_sheet_scale_valid(
    *,
    equity_capital: float | None,
    total_assets: float | None,
    sales: float | None,
    net_profit: float | None,
    eps: float | None,
    face_value: float | None,
) -> tuple[bool, str | None]:
    """Check whether a balance sheet row's scale matches the company's P&L and share capital.

    Catches wrong-entity scrapes or wrong-unit rows (e.g. BEL, HAL, LT, INDIGO, PNB)
    where total_assets is <15% of sales or equity_capital diverges >4x from implied
    (net_profit / eps) * face_value.
    """
    eq_cap_f = _finite_float(equity_capital)
    ta_f = _finite_float(total_assets)
    sales_f = _finite_float(sales)
    np_f = _finite_float(net_profit)
    eps_f = _finite_float(eps)
    fv_f = _finite_float(face_value)

    if sales_f is not None and ta_f is not None and sales_f > 0:
        if ta_f / sales_f < 0.15:
            return False, (
                f"total_assets={ta_f} is <15% of sales={sales_f} "
                "(likely wrong-entity or unit mismatch)"
            )

    if (
        eq_cap_f is not None
        and eq_cap_f > 0
        and np_f is not None
        and eps_f is not None
        and eps_f != 0
        and fv_f is not None
        and fv_f > 0
    ):
        shares_cr = np_f / eps_f
        if shares_cr > 0:
            expected_eq_cap = shares_cr * fv_f
            ratio = max(expected_eq_cap / eq_cap_f, eq_cap_f / expected_eq_cap)
            if ratio > 4.0:
                return False, (
                    f"equity_capital={eq_cap_f} vs implied={expected_eq_cap:.1f} "
                    f"({ratio:.1f}x mismatch — likely wrong-entity or unit mismatch)"
                )

    return True, None


def normalize_header_percentage(value, *, peer_pct=None) -> float | None:
    """Convert a decimal-fraction return metric (e.g. 0.52) to percentage (52.0).

    Only scales values strictly inside (0, 1.0) when the companion return metric
    (`peer_pct`, e.g. ROCE vs ROE) is on the 0-100 percentage scale (>= 10.0), so
    genuinely low percentage companies (e.g. 1.05% ROE with 3.28% ROCE) stay untouched.
    """
    val = _finite_float(value)
    if val is None:
        return None
    peer = _finite_float(peer_pct)
    if 0 < abs(val) < 1.0 and (peer is None or abs(peer) >= 10.0):
        return round(val * 100.0, 4)
    return val


def normalize_index_weights(weights: list) -> list[float | None]:
    """Scale positive index weights proportionally so non-null weights sum to 100.0."""
    cleaned = [_finite_float(w) for w in weights]
    total = sum(w for w in cleaned if w is not None and w > 0)
    if total <= 0:
        return cleaned
    return [
        round((w / total) * 100.0, 4) if (w is not None and w > 0) else w
        for w in cleaned
    ]


def normalize_report_url(raw_url) -> str | None:
    """Convert 'Null', placeholder text, NaN, or broken report URLs to None.

    Only retains well-formed http/https URLs with a valid hostname.
    """
    if raw_url is None:
        return None
    if isinstance(raw_url, float) and (math.isnan(raw_url) or math.isinf(raw_url)):
        return None
    s = str(raw_url).strip()
    if not s or s.lower() in {"null", "none", "nan", "n/a", "na", "-", "untitled"}:
        return None
    parsed = urlparse(s)
    if parsed.scheme.lower() not in {"http", "https"} or "." not in parsed.netloc:
        return None
    return s


def sanitize_ohlc_open(open_price, *, high_price, low_price) -> float | None:
    """Return open_price if within [low_price, high_price], else None (never fabricate prices)."""
    o = _finite_float(open_price)
    h = _finite_float(high_price)
    l = _finite_float(low_price)
    if o is None:
        return None
    if h is not None and l is not None and not (l <= o <= h):
        return None
    return o


def is_operating_profit_reconciled(
    *,
    sales,
    expenses,
    operating_profit,
    interest,
    is_financial: bool = False,
) -> bool:
    """Validate operating profit accounting identity for Financials and non-Financials."""
    s = _finite_float(sales)
    e = _finite_float(expenses)
    op = _finite_float(operating_profit)
    intr = _finite_float(interest) or 0.0
    if s is None or e is None or op is None:
        return True
    tol = max(5.0, 0.01 * abs(s))
    if abs((s - e) - op) <= tol:
        return True
    if is_financial and abs((s - e - intr) - op) <= tol:
        return True
    return False


def is_shifted_profitandloss_row(row) -> bool:
    """Detect whether [expenses, operating_profit, opm_percentage, other_income, interest]
    are rotated right by one slot in a Screener-scraped P&L row.
    """
    s = _finite_float(row.get("sales"))
    e = _finite_float(row.get("expenses"))
    op = _finite_float(row.get("operating_profit"))
    opm = _finite_float(row.get("opm_percentage"))
    oi = _finite_float(row.get("other_income"))
    intr = _finite_float(row.get("interest"))
    if s is None or e is None or op is None or opm is None:
        return False

    tol = max(5.0, 0.01 * abs(s))
    if abs((s - e) - op) <= tol or abs((s - e - (intr or 0.0)) - op) <= tol:
        return False

    # Candidate real values when rotated:
    # real_interest=e, real_expenses=op, real_operating_profit=opm, real_opm_pct=oi
    sh_std = abs((s - op) - opm) <= tol
    sh_fin = abs((s - op - e) - opm) <= tol
    if not (sh_std or sh_fin):
        return False

    if s > 0 and oi is not None and abs((opm / s) * 100.0 - oi) <= 3.0:
        return True
    return False


def unshift_profitandloss_values(row) -> dict:
    """Return un-rotated P&L column mapping for shifted P&L rows."""
    return {
        "expenses": row.get("operating_profit"),
        "operating_profit": row.get("opm_percentage"),
        "opm_percentage": row.get("other_income"),
        "other_income": row.get("interest"),
        "interest": row.get("expenses"),
    }
