"""Tests for scrape parsing using saved HTML fixtures (no live web calls)."""

from pathlib import Path

from src.scrape import parse_listing_page

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_listing_page_extracts_rows_and_next_link() -> None:
    html = (FIXTURES / "catalogue_page_1.html").read_text(encoding="utf-8")
    rows, next_url = parse_listing_page(html, "https://books.toscrape.com/catalogue/page-1.html")

    assert len(rows) == 2
    assert next_url == "https://books.toscrape.com/catalogue/page-2.html"

    first = rows[0]
    assert first["book_url"] == "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
    assert first["title"] == "A Light in the Attic"
    assert first["price_gbp"] == 51.77
    assert first["rating"] == 3
    assert first["in_stock"] is True


def test_parse_listing_page_last_page_has_no_next() -> None:
    html = (FIXTURES / "catalogue_page_2.html").read_text(encoding="utf-8")
    rows, next_url = parse_listing_page(html, "https://books.toscrape.com/catalogue/page-2.html")

    assert len(rows) == 1
    assert next_url is None
    assert rows[0]["title"] == "Soumission"
    assert rows[0]["rating"] == 5
    assert rows[0]["price_gbp"] == 50.10
