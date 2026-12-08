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


_TOKEN_RE = re.compile(r"[a-z0-9]+")  # Matches runs of lowercase letters and digits; everything else splits words.


def _tokenize(text: str) -> set[str]:  # Breaks text into a set of unique lowercase words.
    return set(_TOKEN_RE.findall(text.lower()))  # Lowercase it, grab every word, drop the duplicates.


class InvertedIndexEngine(SearchEngine):  # Candidate B: a search engine built on an inverted index.
    def __init__(self, products: list[Product]) -> None:  # Runs once at startup and builds all the indexes.
        self._by_id: dict[str, Product] = {p.id: p for p in products}  # Quick lookup from id to product (a repeated id keeps only the last one).
        self._token_to_ids: dict[str, set[str]] = defaultdict(set)  # Word -> ids of the products whose name contains it.
        self._category_to_ids: dict[str, set[str]] = defaultdict(set)  # Category -> ids of the products in it.

        for p in products:  # Go through every product once.
            self._category_to_ids[p.category.lower()].add(p.id)  # File it under its category.
            for tok in _tokenize(p.name):  # Then under each word in its name.
                self._token_to_ids[tok].add(p.id)  # Add its id to that word's list.

    def search(  # Runs for every search.
        self,  # The engine itself.
        query: str,  # The text to look for.
        category: str | None = None,  # Only this category, if given.
        max_price: float | None = None,  # Only products at or under this price, if given.
        limit: int = 20,  # How many results at most.
    ) -> list[Product]:  # Gives back the best matches first.
        if limit <= 0:  # Asking for no results? We're done.
            return []  # Nothing to return.

        matched_ids: set[str] | None = None  # None means "no filter yet", not "nothing matched".

        if category:  # If a category was given, start from its products.
            cat_ids = self._category_to_ids.get(category.strip().lower(), set())  # Look it up the way it was stored; an unknown one gives nothing.
            matched_ids = set(cat_ids)  # Copy it so we don't change the index.

        tokens = _tokenize(query)  # Split the query into words, just like the names.
        for tok in tokens:  # Narrow things down one word at a time.
            tok_ids = self._token_to_ids.get(tok, set())  # Products that have this word.
            matched_ids = set(tok_ids) if matched_ids is None else (matched_ids & tok_ids)  # Start with those, or keep only products that have every word so far.

        if matched_ids is None:  # No category and no words? Then nothing was filtered.
            pool = self._by_id.values()  # So look at the whole catalog.
        else:  # Otherwise...
            pool = (self._by_id[pid] for pid in matched_ids)  # ...only look at the products that survived.

        filtered = [  # Drop anything over the price limit.
            p for p in pool  # Go through what's left...
            if (max_price is None or p.price <= max_price)  # ...and keep it if there's no limit or it's within it.
        ]  # Done filtering.

        return heapq.nsmallest(limit, filtered, key=rank_key)  # Return the best few by rating, then price, then id, without a full sort.