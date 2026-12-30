"""Manual/CLI entry for Phase 1: scrape + validate and print summary.

This script calls the live site only when executed directly by the user.
Tests do NOT import or run this module's network path.
"""

from __future__ import annotations

import json
import logging
import uuid

from src.scrape import scrape_books
from src.validate import validate_rows


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    run_id = str(uuid.uuid4())
    rows = scrape_books()
    valid, rejected = validate_rows(rows, run_id=run_id)

    print(f"RUN_ID={run_id}")
    print(f"TOTAL_SCRAPED={len(rows)}")
    print(f"TOTAL_VALID={len(valid)}")
    print(f"TOTAL_REJECTED={len(rejected)}")
    print("SAMPLE_VALID_ROWS=")
    print(json.dumps(valid[:5], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
