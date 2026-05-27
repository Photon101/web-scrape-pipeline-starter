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
