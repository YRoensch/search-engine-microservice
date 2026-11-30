from __future__ import annotations

from dataclasses import dataclass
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


def normalize_query_and_category(query: str, category: str | None) -> tuple[str, str | None]:
    q = query.strip().lower()
    cat = category.strip().lower() if category else None
    return q, cat


def rank_key(product: Product) -> tuple[float, float, str]:
    return (-product.rating, product.price, product.id)


class DefaultSearchEngine:
    def __init__(self, products: list[Product]) -> None:
        self._products: list[Product] = list(products)

    def search(
        self,
        query: str,
        category: str | None = None,
        max_price: float | None = None,
        limit: int = 20,
    ) -> list[Product]:
        if limit <= 0:
            return []

        q, cat = normalize_query_and_category(query, category)
        matched = [
            p
            for p in self._products
            if (cat is None or p.category.lower() == cat)
            and (max_price is None or p.price <= max_price)
            and (not q or q in p.name.lower())
        ]
        matched.sort(key=rank_key)
        return matched[:limit]


class CatalogSearchService:
    def __init__(self, engine: SearchEngine) -> None:
        self._engine = engine

    def search_products(
        self,
        query: str,
        category: str | None = None,
        max_price: float | None = None,
        limit: int = 20,
    ) -> list[Product]:
        return self._engine.search(
            query=query,
            category=category,
            max_price=max_price,
            limit=limit,
        )