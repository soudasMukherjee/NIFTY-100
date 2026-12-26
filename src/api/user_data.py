"""Persistent user data: Recently Viewed, Saved Stocks, Stock Basket, and Saved Screens."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path("/tmp/nifty100.db") if os.environ.get("VERCEL") else _ROOT / "nifty100.db"


def init_user_data_tables(db_path: Path = DB_PATH) -> None:
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS recently_viewed (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_key TEXT NOT NULL,
                company_id TEXT NOT NULL,
                last_section TEXT DEFAULT 'overview',
                viewed_at TEXT NOT NULL,
                UNIQUE (user_key, company_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_stocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_key TEXT NOT NULL,
                company_id TEXT NOT NULL,
                notes TEXT DEFAULT '',
                saved_at TEXT NOT NULL,
                UNIQUE (user_key, company_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stock_basket (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_key TEXT NOT NULL,
                company_id TEXT NOT NULL,
                added_at TEXT NOT NULL,
                UNIQUE (user_key, company_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_screens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_key TEXT NOT NULL,
                name TEXT NOT NULL,
                filters_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (user_key, name)
            )
            """
        )
        conn.commit()


# --- Recently Viewed ---
def record_stock_view(
    user_key: str,
    company_id: str,
    last_section: str = "overview",
    db_path: Path = DB_PATH,
) -> None:
    init_user_data_tables(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    cid = company_id.strip().upper()
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO recently_viewed (user_key, company_id, last_section, viewed_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_key, company_id) DO UPDATE SET
                last_section = excluded.last_section,
                viewed_at = excluded.viewed_at
            """,
            (user_key, cid, last_section, now_iso),
        )
        conn.commit()


def get_recent_views(
    user_key: str,
    quotes: dict[str, dict[str, Any]],
    limit: int = 20,
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT rv.company_id, rv.last_section, rv.viewed_at,
                   c.company_name, c.company_logo, s.broad_sector
            FROM recently_viewed rv
            JOIN companies c ON c.company_id = rv.company_id
            LEFT JOIN sectors s ON s.company_id = rv.company_id
            WHERE rv.user_key = ?
            ORDER BY rv.viewed_at DESC
            LIMIT ?
            """,
            (user_key, limit),
        ).fetchall()

    items = []
    for r in rows:
        cid = r["company_id"]
        q = quotes.get(cid, {})
        items.append({
            "company_id": cid,
            "company_name": r["company_name"],
            "company_logo": r["company_logo"],
            "sector": r["broad_sector"],
            "last_section": r["last_section"],
            "viewed_at": r["viewed_at"],
            "price": q.get("price"),
            "change_pct": q.get("change_pct"),
        })
    return items


def delete_recent_view(user_key: str, company_id: str, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "DELETE FROM recently_viewed WHERE user_key = ? AND company_id = ?",
            (user_key, company_id.strip().upper()),
        )
        conn.commit()


def clear_recent_views(user_key: str, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("DELETE FROM recently_viewed WHERE user_key = ?", (user_key,))
        conn.commit()


# --- Saved Stocks / Saved Analysis ---
def get_saved_stocks(
    user_key: str,
    quotes: dict[str, dict[str, Any]],
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT sv.company_id, sv.notes, sv.saved_at,
                   c.company_name, c.company_logo, s.broad_sector,
                   fr.return_on_equity_pct, fr.net_profit_margin_pct, fr.composite_quality_score,
                   m.pe_ratio, m.market_cap_crore
            FROM saved_stocks sv
            JOIN companies c ON c.company_id = sv.company_id
            LEFT JOIN sectors s ON s.company_id = sv.company_id
            LEFT JOIN financial_ratios fr ON fr.company_id = sv.company_id
                AND fr.year = (SELECT MAX(year) FROM financial_ratios f2 WHERE f2.company_id = sv.company_id)
            LEFT JOIN market_cap m ON m.company_id = sv.company_id
                AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = sv.company_id)
            WHERE sv.user_key = ?
            ORDER BY sv.saved_at DESC
            """,
            (user_key,),
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        q = quotes.get(d["company_id"], {})
        d["price"] = q.get("price")
        d["change_pct"] = q.get("change_pct")
        result.append(d)
    return result


def save_stock(user_key: str, company_id: str, notes: str = "", db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO saved_stocks (user_key, company_id, notes, saved_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_key, company_id) DO UPDATE SET
                notes = excluded.notes,
                saved_at = excluded.saved_at
            """,
            (user_key, company_id.strip().upper(), notes, now_iso),
        )
        conn.commit()


def remove_saved_stock(user_key: str, company_id: str, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "DELETE FROM saved_stocks WHERE user_key = ? AND company_id = ?",
            (user_key, company_id.strip().upper()),
        )
        conn.commit()


# --- My Stock Basket (Cart-style Research Basket) ---
def get_basket(
    user_key: str,
    quotes: dict[str, dict[str, Any]],
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT sb.company_id, sb.added_at,
                   c.company_name, c.company_logo, c.roce_percentage,
                   s.broad_sector,
                   fr.return_on_equity_pct, fr.net_profit_margin_pct, fr.debt_to_equity, fr.composite_quality_score,
                   m.pe_ratio, m.pb_ratio, m.market_cap_crore
            FROM stock_basket sb
            JOIN companies c ON c.company_id = sb.company_id
            LEFT JOIN sectors s ON s.company_id = sb.company_id
            LEFT JOIN financial_ratios fr ON fr.company_id = sb.company_id
                AND fr.year = (SELECT MAX(year) FROM financial_ratios f2 WHERE f2.company_id = sb.company_id)
            LEFT JOIN market_cap m ON m.company_id = sb.company_id
                AND m.year = (SELECT MAX(year) FROM market_cap m2 WHERE m2.company_id = sb.company_id)
            WHERE sb.user_key = ?
            ORDER BY sb.added_at DESC
            """,
            (user_key,),
        ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        q = quotes.get(d["company_id"], {})
        d["price"] = q.get("price")
        d["change_pct"] = q.get("change_pct")
        items.append(d)
    return items


def add_to_basket(user_key: str, company_id: str, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO stock_basket (user_key, company_id, added_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_key, company_id) DO NOTHING
            """,
            (user_key, company_id.strip().upper(), now_iso),
        )
        conn.commit()


def remove_from_basket(user_key: str, company_id: str, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "DELETE FROM stock_basket WHERE user_key = ? AND company_id = ?",
            (user_key, company_id.strip().upper()),
        )
        conn.commit()


def clear_basket(user_key: str, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("DELETE FROM stock_basket WHERE user_key = ?", (user_key,))
        conn.commit()


# --- Saved Screener Filters ---
def get_saved_screens(user_key: str, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, name, filters_json, created_at FROM saved_screens WHERE user_key = ? ORDER BY created_at DESC",
            (user_key,),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "filters": json.loads(r["filters_json"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def save_screen(user_key: str, name: str, filters: dict[str, Any], db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO saved_screens (user_key, name, filters_json, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_key, name) DO UPDATE SET
                filters_json = excluded.filters_json,
                created_at = excluded.created_at
            """,
            (user_key, name.strip(), json.dumps(filters), now_iso),
        )
        conn.commit()


def delete_saved_screen(user_key: str, screen_id: int, db_path: Path = DB_PATH) -> None:
    init_user_data_tables(db_path)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "DELETE FROM saved_screens WHERE user_key = ? AND id = ?",
            (user_key, screen_id),
        )
        conn.commit()
