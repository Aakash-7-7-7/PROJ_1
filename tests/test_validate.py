"""Tests for validation rules (no live web calls)."""

from src.scrape import parse_listing_page
from src.validate import validate_rows
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def _base_row(**overrides):
    row = {
        "book_url": "https://books.toscrape.com/catalogue/a_1/index.html",
        "title": "A Book",
        "price_gbp": 10.0,
        "price_gbp_raw": "£10.00",
        "rating": 4,
        "rating_raw": "star-rating Four",
        "in_stock": True,
        "availability_raw": "In stock",
        "scraped_at": "2026-01-01T00:00:00+00:00",
        "snapshot_date": "2026-01-01",
        "source_page_url": "https://books.toscrape.com/catalogue/page-1.html",
    }
    row.update(overrides)
    return row


def test_validate_rows_accepts_valid_row() -> None:
    valid, rejected = validate_rows([_base_row()], run_id="run-1", rejected_at="2026-01-01T00:00:00+00:00")

    assert len(valid) == 1
    assert rejected == []
    assert valid[0]["is_simulated"] is False
    assert valid[0]["run_id"] == "run-1"
    assert valid[0]["price_gbp"] == 10.0


def test_validate_rows_rejects_empty_book_url() -> None:
    valid, rejected = validate_rows([_base_row(book_url="  ")], run_id="run-1")
    assert valid == []
    assert "book_url is empty" in rejected[0]["reason"]


def test_validate_rows_rejects_empty_title() -> None:
    valid, rejected = validate_rows([_base_row(title="")], run_id="run-1")
    assert valid == []
    assert "title is empty" in rejected[0]["reason"]


def test_validate_rows_rejects_missing_or_non_numeric_price() -> None:
    _, rejected_missing = validate_rows([_base_row(price_gbp=None, price_gbp_raw="free")], run_id="run-1")
    _, rejected_text = validate_rows([_base_row(price_gbp="abc")], run_id="run-1")
    assert "price_gbp is missing or not a number" in rejected_missing[0]["reason"]
    assert "price_gbp is missing or not a number" in rejected_text[0]["reason"]


def test_validate_rows_rejects_price_out_of_range() -> None:
    _, rejected_zero = validate_rows([_base_row(price_gbp=0)], run_id="run-1")
    _, rejected_high = validate_rows([_base_row(price_gbp=1000)], run_id="run-1")
    _, rejected_negative = validate_rows([_base_row(price_gbp=-1)], run_id="run-1")
    assert "price_gbp must be > 0 and < 1000" in rejected_zero[0]["reason"]
    assert "price_gbp must be > 0 and < 1000" in rejected_high[0]["reason"]
    assert "price_gbp must be > 0 and < 1000" in rejected_negative[0]["reason"]


def test_validate_rows_rejects_invalid_rating() -> None:
    _, rejected = validate_rows([_base_row(rating=6)], run_id="run-1")
    _, rejected_none = validate_rows([_base_row(rating=None)], run_id="run-1")
    assert "rating must be an integer from 1 to 5" in rejected[0]["reason"]
    assert "rating must be an integer from 1 to 5" in rejected_none[0]["reason"]


def test_validate_rows_rejects_invalid_in_stock() -> None:
    _, rejected = validate_rows([_base_row(in_stock="yes")], run_id="run-1")
    assert "in_stock must be true or false" in rejected[0]["reason"]


def test_validate_rows_rejects_duplicate_book_url_and_snapshot_date_in_same_run() -> None:
    rows = [
        _base_row(book_url="https://books.toscrape.com/catalogue/dup_1/index.html", snapshot_date="2026-01-01"),
        _base_row(book_url="https://books.toscrape.com/catalogue/dup_1/index.html", snapshot_date="2026-01-01", title="Duplicate"),
    ]
    valid, rejected = validate_rows(rows, run_id="run-1")

    assert len(valid) == 1
    assert len(rejected) == 1
    assert "duplicate book_url and snapshot_date in same run" in rejected[0]["reason"]


def test_validate_rows_keeps_raw_values_and_reason_for_rejects() -> None:
    row = _base_row(price_gbp=None, price_gbp_raw="free", rating_raw="star-rating Six", rating=6, in_stock=None, availability_raw="Maybe")
    _, rejected = validate_rows([row], run_id="run-123", rejected_at="2026-01-01T00:00:00+00:00")

    assert len(rejected) == 1
    reject = rejected[0]
    assert reject["run_id"] == "run-123"
    assert reject["rejected_at"] == "2026-01-01T00:00:00+00:00"
    assert reject["price_gbp"] == "free"
    assert reject["rating"] == "star-rating Six"
    assert reject["in_stock"] == "Maybe"
    assert reject["reason"]


def test_bad_cases_fixture_covers_all_validation_rules() -> None:
    html = (FIXTURES / "catalogue_bad_cases.html").read_text(encoding="utf-8")
    rows, _ = parse_listing_page(html, "https://books.toscrape.com/catalogue/page-1.html")
    # Add metadata required by validator
    for row in rows:
        row["scraped_at"] = "2026-01-01T00:00:00+00:00"
        row["snapshot_date"] = "2026-01-01"

    valid, rejected = validate_rows(rows, run_id="fixture-run", rejected_at="2026-01-01T00:00:00+00:00")

    assert len(valid) == 1
    assert valid[0]["title"] == "Good Book"
    reasons = [r["reason"] for r in rejected]
    assert any("book_url is empty" in r for r in reasons)
    assert any("title is empty" in r for r in reasons)
    assert any("price_gbp is missing or not a number" in r for r in reasons)
    assert any("price_gbp must be > 0 and < 1000" in r for r in reasons)
    assert any("rating must be an integer from 1 to 5" in r for r in reasons)
    assert any("in_stock must be true or false" in r for r in reasons)
    assert any("duplicate book_url and snapshot_date in same run" in r for r in reasons)
