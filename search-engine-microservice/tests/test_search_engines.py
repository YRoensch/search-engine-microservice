from __future__ import annotations

import time
import pytest
import build_catalog from tests.catalog_factory

from candidate_a_precomputed_keys import PrecomputedTopKEngine
from candidate_b_inverted_index import InvertedIndexEngine
from service import Product, SearchEngine, build_catalog


@pytest.fixture(params=["candidate_a", "candidate_b"])
def engine(request: pytest.FixtureRequest) -> SearchEngine:
    catalog = build_catalog(size=500)
    if request.param == "candidate_a":
        return PrecomputedTopKEngine(catalog)
    return InvertedIndexEngine(catalog)


def test_deterministic_ranking_and_tie_breakers() -> None:
    items = [
        Product(id="sku-002", name="Pro Dock", category="peripherals", price=120.0, rating=4.5),
        Product(id="sku-001", name="Pro Dock", category="peripherals", price=120.0, rating=4.5),
        Product(id="sku-003", name="Pro Dock", category="peripherals", price=99.0, rating=4.5),
        Product(id="sku-004", name="Pro Dock", category="peripherals", price=50.0, rating=4.8),
    ]
    engine = PrecomputedTopKEngine(items)

    results = engine.search("pro dock", category="peripherals", max_price=200.0, limit=10)

    assert [p.id for p in results] == ["sku-004", "sku-003", "sku-001", "sku-002"]


def test_filters_and_limit_bounds(engine: SearchEngine) -> None:
    results = engine.search(
        query="keyboard",
        category="peripherals",
        max_price=150.0,
        limit=5,
    )

    assert len(results) <= 5
    for item in results:
        assert item.category == "peripherals"
        assert item.price <= 150.0
        assert "keyboard" in item.name.lower()


def test_zero_or_negative_limit_returns_empty(engine: SearchEngine) -> None:
    assert engine.search("pro", category=None, max_price=None, limit=0) == []
    assert engine.search("pro", category=None, max_price=None, limit=-3) == []


def test_candidate_parity_on_full_word_queries() -> None:
    catalog = build_catalog(size=1000)
    engine_a = PrecomputedTopKEngine(catalog)
    engine_b = InvertedIndexEngine(catalog)

    queries = [
        ("keyboard", "peripherals", 150.0, 20),
        ("pro", None, 300.0, 20),
        ("", "audio", 200.0, 15),
        ("studio monitor", "displays", None, 10),
    ]

    for query, category, max_price, limit in queries:
        assert engine_a.search(query, category, max_price, limit) == engine_b.search(
            query, category, max_price, limit
        )


def test_candidate_a_meets_single_query_budget() -> None:
    catalog = build_catalog(size=5000)
    engine_a = PrecomputedTopKEngine(catalog)

    start = time.perf_counter()
    engine_a.search("keyboard", category="peripherals", max_price=150.0, limit=20)
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert elapsed_ms < 25.0