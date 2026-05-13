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
    title: str
    price_gbp: float | None
    availability: str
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
        title=" ".join(raw["title"].split()),
        price_gbp=parse_price(raw.get("price", "")),
        availability=availability,
        source_url=source_url,
        source_hash=source_hash,
        scraped_at=scraped_at,
    )


def parse_price(value: str) -> float | None:
    match = re.search(r"([0-9]+(?:[.,][0-9]{1,2})?)", value.replace(",", ""))
    if not match:
        return None
    return round(float(match.group(1)), 2)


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
        price = "NULL" if record.price_gbp is None else f"{record.price_gbp:.2f}"
        lines.append(
            "INSERT INTO scraped_products "
            "(record_id, title, price_gbp, availability, source_url, source_hash, scraped_at) "
            f"VALUES ({sql(record.record_id)}, {sql(record.title)}, {price}, {sql(record.availability)}, "
            f"{sql(record.source_url)}, {sql(record.source_hash)}, {sql(record.scraped_at)}::timestamptz) "
            "ON CONFLICT (record_id) DO UPDATE SET "
            "title = EXCLUDED.title, "
            "price_gbp = EXCLUDED.price_gbp, "
            "availability = EXCLUDED.availability, "
            "source_url = EXCLUDED.source_url, "
            "source_hash = EXCLUDED.source_hash, "
            "scraped_at = EXCLUDED.scraped_at;"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sql(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"

