CREATE TABLE IF NOT EXISTS scraped_products (
  record_id text PRIMARY KEY,
  title text NOT NULL,
  price_gbp numeric(12,2),
  availability text NOT NULL,
  source_url text NOT NULL,
  source_hash text NOT NULL,
  scraped_at timestamptz NOT NULL
);

