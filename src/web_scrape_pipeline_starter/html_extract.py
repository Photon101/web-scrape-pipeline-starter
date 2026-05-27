from __future__ import annotations

from html.parser import HTMLParser


class ProductHTMLParser(HTMLParser):
    """Extract product cards from simple semantic HTML/data attributes."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._field: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        classes = set(attr.get("class", "").split())
        if tag == "article" and "product-card" in classes:
            self._current = {
                "record_id": attr.get("data-sku", "").strip(),
                "product_url": attr.get("data-url", "").strip(),
                "availability": attr.get("data-availability", "").strip(),
            }
            return
        if self._current is None:
            return
        if tag == "a" and "product-link" in classes:
            self._current["product_url"] = attr.get("href", "").strip()
        elif tag == "img" and "product-image" in classes:
            image_urls = self._current.setdefault("image_urls", "")
            urls = [url for url in [image_urls, attr.get("src", "").strip()] if url]
            self._current["image_urls"] = "|".join(urls)
        if "title" in classes:
            self._start_field("title")
        elif "price" in classes:
            self._start_field("price")
        elif "availability" in classes:
            self._start_field("availability")

    def handle_data(self, data: str) -> None:
        if self._field:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._current is None:
            return
        if self._field and tag in {"h1", "h2", "h3", "p", "span", "div"}:
            value = " ".join("".join(self._text).split())
            if value:
                self._current[self._field] = value
            self._field = None
            self._text = []
            return
        if tag == "article":
            if self._current.get("record_id") and self._current.get("title"):
                self.records.append(dict(self._current))
            self._current = None
            self._field = None
            self._text = []

    def _start_field(self, field: str) -> None:
        self._field = field
        self._text = []


def extract_products(html: str) -> list[dict[str, str]]:
    parser = ProductHTMLParser()
    parser.feed(html)
    return parser.records
