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


# Matches runs of lowercase letters and digits; everything else splits words.
_TOKEN_RE = re.compile(r"[a-z0-9]+")


# Breaks text into a set of unique lowercase words.
def _tokenize(text: str) -> set[str]:
    # Lowercase it, grab every word, drop the duplicates.
    return set(_TOKEN_RE.findall(text.lower()))


# Candidate B: a search engine built on an inverted index.
class InvertedIndexEngine(SearchEngine):
    # Runs once at startup and builds all the indexes.
    def __init__(self, products: list[Product]) -> None:
        # Quick lookup from id to product (a repeated id keeps only the last one).
        self._by_id: dict[str, Product] = {p.id: p for p in products}
        # Word -> ids of the products whose name contains it.
        self._token_to_ids: dict[str, set[str]] = defaultdict(set)
        # Category -> ids of the products in it.
        self._category_to_ids: dict[str, set[str]] = defaultdict(set)

        # Go through every product once.
        for p in products:
            # File it under its category.
            self._category_to_ids[p.category.lower()].add(p.id)
            # Then under each word in its name.
            for tok in _tokenize(p.name):
                # Add its id to that word's list.
                self._token_to_ids[tok].add(p.id)

    # Runs for every search.
    def search(
        # The engine itself.
        self,
        # The text to look for.
        query: str,
        # Only this category, if given.
        category: str | None = None,
        # Only products at or under this price, if given.
        max_price: float | None = None,
        # How many results at most.
        limit: int = 20,
    # Gives back the best matches first.
    ) -> list[Product]:
        # Asking for no results? We're done.
        if limit <= 0:
            # Nothing to return.
            return []

        # None means "no filter yet", not "nothing matched".
        matched_ids: set[str] | None = None

        # If a category was given, start from its products.
        if category:
            # Look it up the way it was stored; an unknown one gives nothing.
            cat_ids = self._category_to_ids.get(category.strip().lower(), set())
            # Copy it so we don't change the index.
            matched_ids = set(cat_ids)

        # Split the query into words, just like the names.
        tokens = _tokenize(query)
        # Narrow things down one word at a time.
        for tok in tokens:
            # Products that have this word.
            tok_ids = self._token_to_ids.get(tok, set())
            # Start with those, or keep only products that have every word so far.
            matched_ids = set(tok_ids) if matched_ids is None else (matched_ids & tok_ids)

        # No category and no words? Then nothing was filtered.
        if matched_ids is None:
            # So look at the whole catalog.
            pool = self._by_id.values()
        # Otherwise...
        else:
            # ...only look at the products that survived.
            pool = (self._by_id[pid] for pid in matched_ids)

        # Drop anything over the price limit.
        filtered = [
            # Go through what's left...
            p for p in pool
            # ...and keep it if there's no limit or it's within it.
            if (max_price is None or p.price <= max_price)
        # Done filtering.
        ]

        # Return the best few by rating, then price, then id, without a full sort.
        return heapq.nsmallest(limit, filtered, key=rank_key)