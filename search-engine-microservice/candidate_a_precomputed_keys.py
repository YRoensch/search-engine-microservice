import heapq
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


def rank_key(product: Product) -> tuple[float, float, str]:
    return (-product.rating, product.price, product.id)
    
def normalize_query_and_category(query: str, category: str | None) -> tuple[str, str | None]:
    q = query.strip().lower()
    cat = category.strip().lower() if category else None
    return q, cat


@dataclass(frozen=True)
class _PrecomputedItem:
    product: Product
    name_lower: str
    category_lower: str


class PrecomputedTopKEngine(SearchEngine):
    def __init__(self, products: list[Product]) -> None:
        self._items: list[_PrecomputedItem] = [
            _PrecomputedItem(
                product=p,
                name_lower=p.name.lower(),
                category_lower=p.category.lower(),
            )
            for p in products
        ]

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
        matches: list[_PrecomputedItem] = []
        for item in self._items:
            if cat is not None and item.category_lower != cat:
                continue
            if max_price is not None and item.product.price > max_price:
                continue
            if q and q not in item.name_lower:
                continue
            matches.append(item)

        top_items = heapq.nsmallest(limit, matches, key=lambda item: rank_key(item.product))
        return [item.product for item in top_items]


eng = PrecomputedTopKEngine([])
assert eng.search("anything") == []
assert eng.search("anything", limit=0) == []