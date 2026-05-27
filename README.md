# Web Scrape Pipeline Starter

Small, auditable starter for turning repeatable ecommerce/product pages into normalized JSONL records and Postgres-ready load files.

It is designed as proof-of-work for scraping, monitoring, and data-pipeline jobs where the useful part is not a one-off scraper, but a repeatable flow with:

- source tracking for every record
- deterministic parsing from HTML files or URLs
- deduplication by stable record key
- validation and normalization before export
- product URL, SKU, price/currency, availability, and image URL extraction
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
{"availability":"in_stock","image_urls":["https://cdn.example/images/compact-api-monitor-new.webp"],"price_amount":47.5,"price_currency":"GBP","product_url":"https://shop.example/products/compact-api-monitor","record_id":"sku-001","scraped_at":"...","sku":"SKU-001","source_hash":"...","source_url":"examples/pages/catalog-b.html","title":"Compact API Monitor"}
```

## Postgres Shape

`schema.sql` defines the destination table:

```sql
CREATE TABLE IF NOT EXISTS scraped_products (
  record_id text PRIMARY KEY,
  sku text NOT NULL,
  title text NOT NULL,
  price_amount numeric(12,2),
  price_currency text,
  availability text NOT NULL,
  product_url text,
  image_urls text[] NOT NULL DEFAULT '{}',
  source_url text NOT NULL,
  source_hash text NOT NULL,
  scraped_at timestamptz NOT NULL
);
```

The generated `load.sql` uses idempotent upserts so the same scrape can be rerun without duplicating records.

## Notes

This starter is intentionally conservative. For paid work, the next production steps are usually client-specific selectors, pagination, variant handling, robots/crawl-delay policy, retries, rate limiting, and direct Postgres writes behind environment-configured credentials.
