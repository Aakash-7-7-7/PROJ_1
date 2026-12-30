"""Scrape book data from books.toscrape.com catalogue pages."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

LOGGER = logging.getLogger(__name__)

RATING_MAP = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
}


def get_snapshot_date(now_utc: datetime | None = None, timezone_name: str = "Asia/Kolkata") -> str:
    """Return the snapshot date (YYYY-MM-DD) in the configured timezone."""
    current = now_utc or datetime.now(timezone.utc)
    return current.astimezone(ZoneInfo(timezone_name)).date().isoformat()


def fetch_page(
    url: str,
    session: requests.Session,
    *,
    timeout_seconds: float = 20,
    max_retries: int = 3,
    delay_seconds: float = 1.0,
) -> str:
    """Fetch a URL with retries and a polite delay. Returns UTF-8 HTML text."""
    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            LOGGER.info("Fetching page (attempt %s/%s): %s", attempt, max_retries, url)
            response = session.get(url, timeout=timeout_seconds)
            response.raise_for_status()
            response.encoding = "utf-8"
            if delay_seconds > 0:
                time.sleep(delay_seconds)
            return response.text
        except requests.RequestException as exc:
            last_error = exc
            LOGGER.warning("Request failed for %s (attempt %s/%s): %s", url, attempt, max_retries, exc)
            if attempt < max_retries:
                time.sleep(delay_seconds)
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts") from last_error


def _parse_price_gbp(raw_price: str | None) -> float | None:
    """Parse a GBP price string like '£51.77' into a float. Returns None if invalid."""
    if raw_price is None:
        return None
    cleaned = raw_price.strip().replace("£", "").replace(",", "")
    if not cleaned:
        return None
    try:
        value = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None
    return float(value)


def _parse_rating(article: BeautifulSoup) -> int | None:
    """Parse rating from a book article's star-rating class."""
    rating_tag = article.select_one("p.star-rating")
    if rating_tag is None:
        return None
    classes = [cls for cls in rating_tag.get("class", []) if cls.lower() != "star-rating"]
    if len(classes) != 1:
        return None
    return RATING_MAP.get(classes[0].strip().lower())


def _parse_in_stock(article: BeautifulSoup) -> bool | None:
    """Parse availability text into a boolean."""
    availability_tag = article.select_one("p.instock.availability")
    if availability_tag is None:
        return None
    text = " ".join(availability_tag.stripped_strings).lower()
    if "in stock" in text:
        return True
    if "out of stock" in text or "unavailable" in text:
        return False
    return None


def parse_listing_page(html: str, page_url: str) -> tuple[list[dict[str, Any]], str | None]:
    """Parse a catalogue listing page into raw book rows and the next-page URL."""
    soup = BeautifulSoup(html, "html.parser")
    articles = soup.select("article.product_pod")
    rows: list[dict[str, Any]] = []

    for article in articles:
        anchor = article.select_one("h3 > a")
        raw_href = anchor.get("href") if anchor else None
        title = anchor.get("title", "").strip() if anchor else ""
        if raw_href is None or not str(raw_href).strip():
            book_url = ""
        else:
            book_url = urljoin(page_url, str(raw_href).strip())

        price_tag = article.select_one("p.price_color")
        raw_price = price_tag.get_text(strip=True) if price_tag else None

        rows.append(
            {
                "book_url": book_url,
                "title": title,
                "price_gbp": _parse_price_gbp(raw_price),
                "price_gbp_raw": raw_price,
                "rating": _parse_rating(article),
                "rating_raw": " ".join(article.select_one("p.star-rating").get("class", []))
                if article.select_one("p.star-rating")
                else None,
                "in_stock": _parse_in_stock(article),
                "availability_raw": " ".join(article.select_one("p.instock.availability").stripped_strings)
                if article.select_one("p.instock.availability")
                else None,
            }
        )

    next_link = soup.select_one("li.next > a")
    next_url = urljoin(page_url, next_link["href"]) if next_link and next_link.get("href") else None
    return rows, next_url


def scrape_books(
    start_url: str = "https://books.toscrape.com/catalogue/page-1.html",
    *,
    timeout_seconds: float = 20,
    max_retries: int = 3,
    delay_seconds: float = 1.0,
    session: requests.Session | None = None,
    timezone_name: str = "Asia/Kolkata",
    now_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Scrape all catalogue pages and return raw rows with metadata."""
    owns_session = session is None
    active_session = session or requests.Session()
    scraped_at = (now_utc or datetime.now(timezone.utc)).isoformat()
    snapshot_date = get_snapshot_date(now_utc, timezone_name)
    all_rows: list[dict[str, Any]] = []
    next_url: str | None = start_url
    seen_pages: set[str] = set()

    try:
        while next_url:
            current_url = next_url
            if current_url in seen_pages:
                raise RuntimeError(f"Detected repeated catalogue page URL: {current_url}")
            seen_pages.add(current_url)

            html = fetch_page(
                current_url,
                active_session,
                timeout_seconds=timeout_seconds,
                max_retries=max_retries,
                delay_seconds=delay_seconds,
            )
            page_rows, next_url = parse_listing_page(html, current_url)
            if not page_rows:
                raise RuntimeError(f"No books found on page: {current_url}")

            for row in page_rows:
                row["scraped_at"] = scraped_at
                row["snapshot_date"] = snapshot_date
                row["source_page_url"] = current_url
                all_rows.append(row)

            LOGGER.info("Parsed %s rows from %s (total so far: %s)", len(page_rows), current_url, len(all_rows))
    finally:
        if owns_session:
            active_session.close()

    if not all_rows:
        raise RuntimeError("Scrape produced no rows; refusing to continue with empty result.")

    LOGGER.info("Scrape complete. Total rows: %s across %s pages.", len(all_rows), len(seen_pages))
    return all_rows


def run_scrape() -> list[dict[str, Any]]:
    """Run scraper with defaults and return rows. Raises on failure."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    rows = scrape_books()
    if not rows:
        raise RuntimeError("Scrape returned zero rows.")
    return rows


if __name__ == "__main__":
    rows = run_scrape()
    LOGGER.info("Scraped %s rows", len(rows))
