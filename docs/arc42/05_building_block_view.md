# 5. Building Block View

This chapter follows the [arc42](https://arc42.org) template. It describes how the
catalog search service is split into building blocks and how they depend on each other.

All file paths below are relative to the project folder `search-engine-microservice/`.

## 5.1 Whitebox: overall system (level 1)

### Overview diagram

```mermaid
flowchart TD
    Client["Client code"] --> Service["CatalogSearchService<br/><i>service.py</i>"]
    Service --> Protocol["SearchEngine protocol<br/><i>search() contract</i>"]

    Protocol -. implements .- Default["DefaultSearchEngine<br/><i>service.py</i>"]
    Protocol -. implements .- A["PrecomputedTopKEngine<br/><i>Candidate A</i>"]
    Protocol -. implements .- B["InvertedIndexEngine<br/><i>Candidate B</i>"]

    subgraph Tooling["Dev tooling (not deployed)"]
        Factory["tests/catalog_factory.py"]
        Bench["benchmark.py"]
        Tests["tests/test_search_engines.py"]
    end

    Bench --> A
    Bench --> B
    Tests --> A
    Tests --> B
    Bench --> Factory
    Tests --> Factory
```

Solid arrows mean "calls or uses". Dashed lines mean "implements the protocol".

### Motivation

Search logic sits behind one small interface, the `SearchEngine` protocol, so that
different search strategies can be swapped in without changing callers.
`CatalogSearchService` is the only entry point that client code should depend on. It
receives an engine when it is constructed and passes every call through to it.

Two candidate engines are being evaluated as faster replacements for
`DefaultSearchEngine`. The dev tooling measures their latency and checks that they
return the same results, and the outcome is meant to be recorded in `DECISION.md`.

### Contained building blocks

| Building block | Location | Responsibility |
|---|---|---|
| `CatalogSearchService` | `service.py` | Public entry point (facade). Passes `search_products(...)` through to the injected engine. |
| `SearchEngine` | `service.py` (copied into each candidate file) | Protocol: `search(query, category=None, max_price=None, limit=20) -> list[Product]`. |
| `Product` | `service.py` (copied into each candidate file) | Frozen dataclass: `id`, `name`, `category`, `price`, `rating`. |
| `DefaultSearchEngine` | `service.py` | Baseline engine. Scans every product on each search and sorts all matches. |
| `PrecomputedTopKEngine` | `candidate_a_precomputed_keys.py` | Candidate A. Lowercases names and categories once at startup and picks the top results with a heap. |
| `InvertedIndexEngine` | `candidate_b_inverted_index.py` | Candidate B. Builds word and category indexes at startup and only looks at products that match. |
| Catalog factory | `tests/catalog_factory.py` | Builds a synthetic catalog (`build_catalog(size)`) for tests and benchmarks. |
| Benchmark | `benchmark.py` | Measures p50/p95/p99 latency against a budget, checks that A and B return the same results, and appends a summary to `logs/benchmark_run.log` and `DECISION.md`. |
| Test suite | `tests/test_search_engines.py` | Pytest checks for ranking, filters, limits and A/B result parity. |

### Important interfaces

**`SearchEngine.search`** is the contract every engine must follow:

- `query` and `category` are trimmed and compared case-insensitively.
- `max_price` keeps products whose price is at or below the limit.
- A `limit` of zero or less returns `[]`.
- Results are ordered by `rating` (highest first), then `price` (lowest first), then `id`.

The contract does not say how `query` should match a name. The baseline and candidate A
match any substring of the name. Candidate B requires every word in the query to appear
as a whole word (see 5.2.3).

## 5.2 Level 2: search engines

### 5.2.1 DefaultSearchEngine

- **Startup:** copies the product list.
- **Per search:** checks every product (lowercasing each name and category again), sorts
  all matches with `rank_key`, and returns the first `limit`.
- **Cost per search:** grows with catalog size, plus a full sort of the matches.

### 5.2.2 PrecomputedTopKEngine (Candidate A)

- **Startup:** wraps each product in a `_PrecomputedItem` holding lowercase copies of its
  name and category.
- **Per search:** checks every product, with no lowercasing, then picks the best `limit`
  items with `heapq.nsmallest`.
- **Results:** the same as `DefaultSearchEngine`.

### 5.2.3 InvertedIndexEngine (Candidate B)

- **Startup:** builds three maps: product id → product, word → product ids, and
  category → product ids.
- **Per search:** combines the id sets for the category and each query word, filters by
  price, then picks the best `limit` items with `heapq.nsmallest`.
- **Results:** can differ from the baseline:
  - Query words must match whole words, in any order. For example, `"shoe"` does not
    match "Shoes", and `"sho"` matches nothing.
  - A query with no letters or digits (for example `"!!!"`) applies no text filter and
    returns the whole catalog.
  - If two products share an `id`, only the last one is kept in the id map, but the word
    index still holds both. A search can then return the wrong product.

## Open issues

These belong in arc42 chapter 11 (Risks and Technical Debt) once that chapter exists.

- `tests/test_search_engines.py` does not run. Line 5 is not valid Python
  (`import build_catalog from tests.catalog_factory`), and line 9 imports `build_catalog`
  from `service`, which does not define it.
- `Product`, `SearchEngine` and the helper functions are copied into each candidate file
  instead of being imported from `service.py`. A `Product` from one module is therefore a
  different class from another module's `Product`.
- `candidate_a_precomputed_keys.py` runs `assert` statements when it is imported
  (lines 79–81).
- `benchmark.py` labels candidate B "Inverted+Sort", but it picks results with a heap,
  not a full sort.
- `DECISION.md` is still empty, so no benchmark result has been recorded yet.
