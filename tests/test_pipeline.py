from __future__ import annotations

import json

from web_scrape_pipeline_starter.html_extract import extract_products
from web_scrape_pipeline_starter.pipeline import normalize_availability, parse_currency, parse_price, run_pipeline


def test_extract_products_from_semantic_cards() -> None:
    html = """
    <article class="product-card" data-sku="SKU 001" data-availability="in-stock" data-url="/p/sku-001">
      <a class="product-link" href="/p/sku-001"><h2 class="title"> Compact API Monitor </h2></a>
      <img class="product-image" src="/img/sku-001.webp" alt="">
      <span class="price">£49.00</span>
    </article>
    """
    assert extract_products(html) == [
        {
            "record_id": "SKU 001",
            "product_url": "/p/sku-001",
            "availability": "in-stock",
            "image_urls": "/img/sku-001.webp",
            "title": "Compact API Monitor",
            "price": "£49.00",
        }
    ]


def test_normalization_helpers() -> None:
    assert parse_price("from £1,249.99") == 1249.99
    assert parse_price("contact us") is None
    assert parse_currency("from £1,249.99") == "GBP"
    assert parse_currency("99 USD") == "USD"
    assert parse_currency("contact us") is None
    assert normalize_availability("Sold Out") == "out_of_stock"
    assert normalize_availability("ships soon") == "unknown"


def test_pipeline_dedupes_and_writes_load_files(tmp_path) -> None:
    source = tmp_path / "pages"
    source.mkdir()
    (source / "a.html").write_text(
        """
        <article class="product-card" data-sku="SKU-001" data-availability="available" data-url="/p/sku-001">
          <h2 class="title">First title</h2>
          <img class="product-image" src="/img/a.webp" alt="">
          <span class="price">£10</span>
        </article>
        """,
        encoding="utf-8",
    )
    (source / "b.html").write_text(
        """
        <article class="product-card" data-sku="SKU-001" data-availability="sold-out" data-url="/p/sku-001-updated">
          <h2 class="title">Updated title</h2>
          <img class="product-image" src="/img/b.webp" alt="">
          <span class="price">£12.50</span>
        </article>
        """,
        encoding="utf-8",
    )

    result = run_pipeline(str(source), tmp_path / "out")

    assert len(result.records) == 1
    assert result.records[0].title == "Updated title"
    assert result.records[0].availability == "out_of_stock"
    assert result.records[0].price_currency == "GBP"
    assert result.records[0].product_url == "/p/sku-001-updated"
    assert result.records[0].image_urls == ["/img/b.webp"]
    assert result.jsonl_path.exists()
    assert result.sql_path.exists()
    assert "ON CONFLICT (record_id) DO UPDATE" in result.sql_path.read_text("utf-8")
    [line] = result.jsonl_path.read_text("utf-8").splitlines()
    assert json.loads(line)["record_id"] == "sku-001"
