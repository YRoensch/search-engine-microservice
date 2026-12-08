"""FastAPI front end for the catalog search engines.

Run it from this folder with:
    python3 -m uvicorn app:app --reload

Then open http://127.0.0.1:8000/docs to try the endpoints.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from enum import Enum
import importlib.util
import os
from pathlib import Path
import sys
from typing import Annotated

from fastapi import FastAPI, Query, Request
from pydantic import BaseModel

from candidate_a_precomputed_keys import PrecomputedTopKEngine
from service import CatalogSearchService, DefaultSearchEngine, Product
from tests.catalog_factory import build_catalog

# Candidate B lives in the docs folder, not next to the other engines, so load it by path.
CANDIDATE_B_PATH = Path(__file__).resolve().parent.parent / "docs" / "arc42" / "OLD_candidate_b_inverted_index.py"


def _load_candidate_b():
    spec = importlib.util.spec_from_file_location("candidate_b_inverted_index", CANDIDATE_B_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load candidate B from {CANDIDATE_B_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses need the module registered before it runs
    spec.loader.exec_module(module)
    return module.InvertedIndexEngine


InvertedIndexEngine = _load_candidate_b()


class EngineName(str, Enum):
    default = "default"  # service.py: DefaultSearchEngine (full sort)
    a = "a"  # candidate A: PrecomputedTopKEngine
    b = "b"  # candidate B: InvertedIndexEngine


class ProductOut(BaseModel):
    id: str
    name: str
    category: str
    price: float
    rating: float


class SearchResponse(BaseModel):
    engine: EngineName
    count: int
    results: list[ProductOut]


def build_services(products: list[Product]) -> dict[EngineName, CatalogSearchService]:
    return {
        EngineName.default: CatalogSearchService(DefaultSearchEngine(products)),
        EngineName.a: CatalogSearchService(PrecomputedTopKEngine(products)),
        EngineName.b: CatalogSearchService(InvertedIndexEngine(products)),
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    size = int(os.environ.get("CATALOG_SIZE", "5000"))
    app.state.catalog_size = size
    app.state.services = build_services(build_catalog(size))
    yield


app = FastAPI(title="Catalog Search", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health(request: Request) -> dict[str, object]:
    return {"status": "ok", "catalog_size": request.app.state.catalog_size}


@app.get("/search", response_model=SearchResponse)
def search(
    request: Request,
    q: Annotated[str, Query(description="Text to look for in product names")] = "",
    category: Annotated[str | None, Query(description="Only this category")] = None,
    max_price: Annotated[float | None, Query(ge=0, description="Only products at or under this price")] = None,
    limit: Annotated[int, Query(ge=0, le=100, description="How many results at most")] = 20,
    engine: Annotated[EngineName, Query(description="Which engine to use")] = EngineName.default,
) -> SearchResponse:
    service: CatalogSearchService = request.app.state.services[engine]
    products = service.search_products(query=q, category=category, max_price=max_price, limit=limit)
    results = [
        ProductOut(id=p.id, name=p.name, category=p.category, price=p.price, rating=p.rating)
        for p in products
    ]
    return SearchResponse(engine=engine, count=len(results), results=results)
