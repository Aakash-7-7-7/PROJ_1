"""Validate scraped book rows and separate valid/rejected records."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

LOGGER = logging.getLogger(__name__)

REQUIRED_FIELDS = ("book_url", "title", "price_gbp", "rating", "in_stock", "scraped_at", "snapshot_date")


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_rows(
    rows: list[dict[str, Any]],
    *,
    run_id: str,
    rejected_at: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate rows.

    Returns (valid_rows, rejected_rows).
    Rejected rows include raw values, reason, run_id and rejected_at.
    """
    rejected_timestamp = rejected_at or datetime.now(timezone.utc).isoformat()
    valid_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    for index, row in enumerate(rows):
        reasons: list[str] = []
        book_url = row.get("book_url")
        title = row.get("title")
        price_gbp = row.get("price_gbp")
        rating = row.get("rating")
        in_stock = row.get("in_stock")
        snapshot_date = row.get("snapshot_date")

        if _is_blank(book_url):
            reasons.append("book_url is empty")
        if _is_blank(title):
            reasons.append("title is empty")

        if price_gbp is None or not _is_number(price_gbp):
            reasons.append("price_gbp is missing or not a number")
        elif not (0 < float(price_gbp) < 1000):
            reasons.append("price_gbp must be > 0 and < 1000")

        if not isinstance(rating, int) or isinstance(rating, bool) or rating not in {1, 2, 3, 4, 5}:
            reasons.append("rating must be an integer from 1 to 5")

        if not isinstance(in_stock, bool):
            reasons.append("in_stock must be true or false")

        if _is_blank(snapshot_date):
            reasons.append("snapshot_date is empty")

        duplicate_key: tuple[str, str] | None = None
        if not _is_blank(book_url) and not _is_blank(snapshot_date):
            duplicate_key = (str(book_url).strip(), str(snapshot_date).strip())
            if duplicate_key in seen_keys:
                reasons.append("duplicate book_url and snapshot_date in same run")

        if reasons:
            rejected_rows.append(
                {
                    "run_id": run_id,
                    "rejected_at": rejected_timestamp,
                    "row_number": index + 1,
                    "reason": "; ".join(reasons),
                    "book_url": book_url,
                    "title": title,
                    "price_gbp": row.get("price_gbp_raw", price_gbp),
                    "rating": row.get("rating_raw", rating),
                    "in_stock": row.get("availability_raw", in_stock),
                    "scraped_at": row.get("scraped_at"),
                    "snapshot_date": snapshot_date,
                    "source_page_url": row.get("source_page_url"),
                }
            )
            continue

        assert duplicate_key is not None
        seen_keys.add(duplicate_key)
        valid_rows.append(
            {
                "book_url": str(book_url).strip(),
                "title": str(title).strip(),
                "price_gbp": round(float(price_gbp), 2),
                "rating": int(rating),
                "in_stock": bool(in_stock),
                "scraped_at": row.get("scraped_at"),
                "snapshot_date": str(snapshot_date).strip(),
                "source_page_url": row.get("source_page_url"),
                "is_simulated": False,
                "run_id": run_id,
            }
        )

    LOGGER.info(
        "Validation complete. input=%s valid=%s rejected=%s run_id=%s",
        len(rows),
        len(valid_rows),
        len(rejected_rows),
        run_id,
    )
    return valid_rows, rejected_rows
