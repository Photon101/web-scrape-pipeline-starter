# Web Scrape Pipeline Starter

Small, auditable starter for turning repeatable web pages into normalized records and Postgres-ready load files.

It is designed as proof-of-work for scraping, monitoring, and data-pipeline jobs where the useful part is not a one-off scraper, but a repeatable flow with:

- source tracking for every record
- deterministic parsing from HTML files or URLs
- deduplication by stable record key
- validation and normalization before export
- JSONL and Postgres `INSERT ... ON CONFLICT` output
- tests that run without network access

## Quick Start

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest
python -m web_scrape_pipeline_starter examples/pages --out examples/output
```

Generated files:

- `examples/output/records.jsonl`
- `examples/output/load.sql`

## Example

```bash
python -m web_scrape_pipeline_starter examples/pages --out /tmp/scrape-output
```

Sample JSONL record:

```json
{"record_id":"sku-001","title":"Compact API Monitor","price_gbp":49.0,"availability":"in_stock","source_url":"examples/pages/catalog-a.html","source_hash":"..."}
```

## Postgres Shape

`schema.sql` defines the destination table:

```sql
CREATE TABLE IF NOT EXISTS scraped_products (
  record_id text PRIMARY KEY,
  title text NOT NULL,
  price_gbp numeric(12,2),
  availability text NOT NULL,
  source_url text NOT NULL,
  source_hash text NOT NULL,
  scraped_at timestamptz NOT NULL
);
```

The generated `load.sql` uses idempotent upserts so the same scrape can be rerun without duplicating records.

## Notes

This starter is intentionally conservative. For paid work, the next production steps are usually scheduling, proxy/crawl-delay policy, richer selectors, retries, rate limiting, and direct Postgres writes behind environment-configured credentials.

