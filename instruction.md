# Price Tracker: instructions for the AI agent

## 1. Goal
Build an end-to-end data pipeline that collects book prices from https://books.toscrape.com, validates them, stores them, models them and shows price trends on a dashboard.

This is a learning and portfolio project. The owner must be able to explain every part in an interview, so prefer simple, readable code over clever code.

## 2. Data flow
Website -> Scrape -> Validate -> PostgreSQL -> Snowflake raw -> dbt -> Dashboard

Rows that fail validation go to a rejected table with a reason. Prefect runs the steps daily.

## 3. Stack
- Python 3, Requests, Beautiful Soup, Pandas
- PostgreSQL with SQLAlchemy and psycopg
- Snowflake with snowflake-connector-python
- dbt with the dbt-snowflake adapter
- Streamlit
- Prefect
- pytest, Git

Do not add other tools without asking. Check current official docs before using Snowflake, dbt or Prefect features.

## 4. Folder structure
```
price-tracker/
  src/          scrape.py, validate.py, load_postgres.py, load_snowflake.py, simulate.py
  sql/          table definitions
  dbt/          dbt project
  dashboard/    app.py
  flows/        pipeline.py
  tests/        tests and sample HTML
  docs/         diagram and screenshots
  .env.example
  .gitignore
  requirements.txt
  README.md
```

## 5. Data rules

### Scraping
- Read all catalogue listing pages by following the "next" link. Expect about 1,000 books.
- Fields: book_url (unique key), title, price_gbp, rating (1 to 5), in_stock, scraped_at (UTC).
- snapshot_date is the date in Asia/Kolkata.
- Set a request timeout, retry up to 3 times, and pause briefly between requests.
- Read the page as UTF-8 so the pound sign parses correctly.

### Validation
Reject a row if:
- book_url or title is empty
- price is missing, not a number, or not between 0 (exclusive) and 1000
- rating is not 1 to 5
- in_stock is not true or false
- the same book_url and snapshot_date appears twice in one run

Save each rejected row with its raw values, reason, run_id and time.

### Price changes
The site's prices rarely change. `simulate.py` creates history for past dates so charts have something to show.
- Every simulated row has is_simulated = true. Real rows have false.
- Never overwrite or edit a real scraped price.
- Use a fixed random seed so results can be repeated.
- Include a few deliberately invalid simulated rows to demonstrate rejection.
- The dashboard must clearly say when it includes simulated data.

### No duplicates
Running the pipeline twice on the same day must not add rows. Use a unique key on (book_url, snapshot_date) and upsert. Apply the same rule to rejected rows.

## 6. Storage

### PostgreSQL (source database)
- book_prices: the valid rows
- rejected_rows: the rejected rows

### Snowflake
- Export from PostgreSQL to files, PUT them into an internal stage, COPY INTO load tables, then MERGE into raw tables.
- Load both valid and rejected rows.
- Use an X-Small warehouse with 60 second auto-suspend.
- Use key-pair authentication.

### dbt
- Staging: stg_book_prices, stg_rejected_rows
- Dimensions: dim_book, dim_date
- Fact: fct_book_price_daily (one row per book per day)
- Marts: mart_price_changes (old price, new price, change %), mart_daily_summary
- change % = (new - old) / old * 100, compared with the previous snapshot of the same book. Use a window function. The first snapshot has no change.
- Tests: not_null, unique, relationships, price above 0, and one row per book per day.

## 7. Final result: dashboard
Streamlit reads from the Snowflake marts and shows:
1. Cards: books tracked, price changes on the latest date, rejected rows on the latest date
2. Line chart: price history of a selected book
3. Bar chart: biggest price changes by size, with rises and drops in different colours
4. Table: Book, Old price, New price, Change %
5. Last successful run time and a simulated data notice

Prices are in GBP. The chart and table must use the same numbers. Cache queries so the warehouse is not woken on every click.

## 8. Code rules
- Keep secrets in .env. Never commit passwords or keys. Commit only .env.example.
- Use logging, not print, in pipeline code.
- Stop with a clear error if a step fails. Do not load partial or empty scrapes.
- Keep functions small, with type hints and short docstrings.
- Tests must not call the live website.

## 9. How the agent must work
- Do one phase at a time, then stop and wait for approval.
- Before coding, list the files you will create or change.
- After coding, run the tests and show the real output. If you could not run something, say so.
- Never invent results, numbers or test output.
- Explain the changes in plain language and give the commands to verify them.
- Ask when a requirement is unclear. Do not guess credentials.

## 10. Phases and pass checks
| Phase | Build | Pass check |
|---|---|---|
| 0 | Setup and folder structure | Dependencies install, pytest starts |
| 1 | Scrape and validate | About 1,000 rows; bad sample rows rejected with reasons |
| 2 | PostgreSQL and simulation | Second run adds no rows |
| 3 | Dashboard on PostgreSQL | All section 7 items display |
| 4 | Snowflake load | Row counts match PostgreSQL; rerun adds no rows |
| 5 | dbt models | `dbt build` passes |
| 6 | Dashboard on Snowflake | Numbers match SQL run on the marts |
| 7 | Prefect and README | One command runs everything; schedule works |

## 11. Definition of done
- A fresh clone can be set up using only the README.
- The full pipeline runs from one command.
- Reruns create no duplicates.
- All tests pass.
- The README has the data flow diagram, schema, screenshots, setup steps and known limits.

## 12. Confirmed decisions
- **Project root:** This folder (`C:\Users\Admin\Desktop\AI_PROJECT\PROJ_1`). No nested `price-tracker/` folder.
- **Credentials:** The owner will type credentials into `.env` at Phases 2 and 4. Never ask the owner to paste credentials in chat, and never print them.
- **Full run command:** `python -m flows.pipeline run`
- **Daily schedule command:** `python -m flows.pipeline serve`
- **Dashboard data source:** `DATA_SOURCE=postgres` or `DATA_SOURCE=snowflake` in `.env` (app must support switching by env/config).
- **Simulation:** Generate the 30 days before the first real scrape. Use fixed random seed `42`. Mark simulated rows with `is_simulated=true`.
- **Snowflake names:** Database `PRICE_TRACKER`; schemas `RAW`, `STAGING`, `MARTS`; warehouse `PRICE_TRACKER_WH`; role `PRICE_TRACKER_ROLE`.
- **dbt schema naming:** Override `generate_schema_name` so schemas are named exactly `STAGING` and `MARTS` (no default prefix/suffix behavior).
