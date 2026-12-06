from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import heapq
import re
from typing import Protocol


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    category: str
    price: float
    rating: float


class SearchEngine(Protocol):
    def search(
        self,
        query: str,
        category: str | None = None,
        max_price: float | None = None,
        limit: int = 20,
    ) -> list[Product]:
        ...


def rank_key(product: Product) -> tuple[float, float, str]:
    return (-product.rating, product.price, product.id)


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


class InvertedIndexEngine(SearchEngine):
    def __init__(self, products: list[Product]) -> None:
        self._by_id: dict[str, Product] = {p.id: p for p in products}
        self._token_to_ids: dict[str, set[str]] = defaultdict(set)
        self._category_to_ids: dict[str, set[str]] = defaultdict(set)

        for p in products:
            self._category_to_ids[p.category.lower()].add(p.id)
            for tok in _tokenize(p.name):
                self._token_to_ids[tok].add(p.id)

    def search(
        self,
        query: str,
        category: str | None = None,
        max_price: float | None = None,
        limit: int = 20,
    ) -> list[Product]:
        if limit <= 0:
            return []

        matched_ids: set[str] | None = None

        if category:
            cat_ids = self._category_to_ids.get(category.strip().lower(), set())
            matched_ids = set(cat_ids)

        tokens = _tokenize(query)
        for tok in tokens:
            tok_ids = self._token_to_ids.get(tok, set())
            matched_ids = set(tok_ids) if matched_ids is None else (matched_ids & tok_ids)

        if matched_ids is None:
            pool = self._by_id.values()
        else:
            pool = (self._by_id[pid] for pid in matched_ids)

        filtered = [
            p for p in pool
            if (max_price is None or p.price <= max_price)
        ]

        return heapq.nsmallest(limit, filtered, key=rank_key)