from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from .html_extract import extract_products


@dataclass(frozen=True)
class ProductRecord:
    record_id: str
    sku: str
    title: str
    price_amount: float | None
    price_currency: str | None
    availability: str
    product_url: str | None
    image_urls: list[str]
    source_url: str
    source_hash: str
    scraped_at: str


@dataclass(frozen=True)
class PipelineResult:
    records: list[ProductRecord]
    jsonl_path: Path
    sql_path: Path


def run_pipeline(source: str, out_dir: Path) -> PipelineResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    records: dict[str, ProductRecord] = {}
    scraped_at = datetime.now(timezone.utc).isoformat()

    for source_url, html in load_sources(source):
        source_hash = hashlib.sha256(html.encode("utf-8")).hexdigest()
        for raw in extract_products(html):
            record = normalize_record(raw, source_url, source_hash, scraped_at)
            records[record.record_id] = record

    ordered = [records[key] for key in sorted(records)]
    jsonl_path = out_dir / "records.jsonl"
    sql_path = out_dir / "load.sql"
    write_jsonl(ordered, jsonl_path)
    write_postgres_upserts(ordered, sql_path)
    return PipelineResult(ordered, jsonl_path, sql_path)


def load_sources(source: str) -> list[tuple[str, str]]:
    if source.startswith(("http://", "https://")):
        request = Request(source, headers={"User-Agent": "Photon101ScrapeStarter/0.1"})
        with urlopen(request, timeout=20) as response:
            return [(source, response.read().decode("utf-8", errors="replace"))]

    path = Path(source)
    if path.is_dir():
        return [(str(item), item.read_text("utf-8")) for item in sorted(path.glob("*.html"))]
    return [(str(path), path.read_text("utf-8"))]


def normalize_record(raw: dict[str, str], source_url: str, source_hash: str, scraped_at: str) -> ProductRecord:
    availability = normalize_availability(raw.get("availability", "unknown"))
    return ProductRecord(
        record_id=slug(raw["record_id"]),
        sku=raw["record_id"].strip(),
        title=" ".join(raw["title"].split()),
        price_amount=parse_price(raw.get("price", "")),
        price_currency=parse_currency(raw.get("price", "")),
        availability=availability,
        product_url=clean_optional(raw.get("product_url", "")),
        image_urls=split_urls(raw.get("image_urls", "")),
        source_url=source_url,
        source_hash=source_hash,
        scraped_at=scraped_at,
    )


def parse_price(value: str) -> float | None:
    match = re.search(r"([0-9]+(?:[.,][0-9]{1,2})?)", value.replace(",", ""))
    if not match:
        return None
    return round(float(match.group(1)), 2)


def parse_currency(value: str) -> str | None:
    symbols = {
        "£": "GBP",
        "$": "USD",
        "€": "EUR",
        "₹": "INR",
    }
    for symbol, currency in symbols.items():
        if symbol in value:
            return currency
    match = re.search(r"\b(GBP|USD|EUR|INR|CAD|AUD)\b", value, flags=re.IGNORECASE)
    if match:
        return match.group(1).upper()
    return None


def normalize_availability(value: str) -> str:
    lowered = value.strip().lower().replace(" ", "_").replace("-", "_")
    if lowered in {"available", "in_stock", "stock"}:
        return "in_stock"
    if lowered in {"sold_out", "out_of_stock", "unavailable"}:
        return "out_of_stock"
    if lowered in {"preorder", "pre_order"}:
        return "preorder"
    return "unknown"


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9._-]+", "-", value.strip().lower()).strip("-")


def clean_optional(value: str) -> str | None:
    cleaned = value.strip()
    return cleaned or None


def split_urls(value: str) -> list[str]:
    return [url.strip() for url in value.split("|") if url.strip()]


def write_jsonl(records: list[ProductRecord], path: Path) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def write_postgres_upserts(records: list[ProductRecord], path: Path) -> None:
    lines = [
        "\\i schema.sql",
        "",
    ]
    for record in records:
        price = "NULL" if record.price_amount is None else f"{record.price_amount:.2f}"
        currency = "NULL" if record.price_currency is None else sql(record.price_currency)
        product_url = "NULL" if record.product_url is None else sql(record.product_url)
        image_urls = "ARRAY[]::text[]" if not record.image_urls else "ARRAY[" + ", ".join(sql(url) for url in record.image_urls) + "]"
        lines.append(
            "INSERT INTO scraped_products "
            "(record_id, sku, title, price_amount, price_currency, availability, product_url, image_urls, source_url, source_hash, scraped_at) "
            f"VALUES ({sql(record.record_id)}, {sql(record.sku)}, {sql(record.title)}, {price}, {currency}, {sql(record.availability)}, "
            f"{product_url}, {image_urls}, {sql(record.source_url)}, {sql(record.source_hash)}, {sql(record.scraped_at)}::timestamptz) "
            "ON CONFLICT (record_id) DO UPDATE SET "
            "sku = EXCLUDED.sku, "
            "title = EXCLUDED.title, "
            "price_amount = EXCLUDED.price_amount, "
            "price_currency = EXCLUDED.price_currency, "
            "availability = EXCLUDED.availability, "
            "product_url = EXCLUDED.product_url, "
            "image_urls = EXCLUDED.image_urls, "
            "source_url = EXCLUDED.source_url, "
            "source_hash = EXCLUDED.source_hash, "
            "scraped_at = EXCLUDED.scraped_at;"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sql(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"
