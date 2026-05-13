from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="web-scrape-pipeline",
        description="Extract product-like records from HTML files and write JSONL/Postgres load SQL.",
    )
    parser.add_argument("source", help="HTML file, directory of .html files, or HTTP(S) URL")
    parser.add_argument("--out", default="scrape-output", help="Output directory")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_pipeline(args.source, Path(args.out))
    print(f"records={len(result.records)}")
    print(f"jsonl={result.jsonl_path}")
    print(f"sql={result.sql_path}")
    return 0

