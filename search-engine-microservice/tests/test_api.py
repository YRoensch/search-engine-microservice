from __future__ import annotations

import os

os.environ.setdefault("CATALOG_SIZE", "500")

from fastapi.testclient import TestClient

from app import app


def _ids(client: TestClient, **params: object) -> list[str]:
    response = client.get("/search", params=params)
    assert response.status_code == 200, response.text
    return [p["id"] for p in response.json()["results"]]


def test_health() -> None:
    with TestClient(app) as client:
        body = client.get("/health").json()
        assert body == {"status": "ok", "catalog_size": 500}


def test_all_engines_agree_on_whole_word_queries() -> None:
    with TestClient(app) as client:
        for params in (
            {"q": "monitor"},
            {"q": "pro dock", "category": "audio"},
            {"q": "", "max_price": 100, "limit": 5},
            {"q": "headset", "category": "Displays", "max_price": 300},
        ):
            expected = _ids(client, engine="default", **params)
            assert _ids(client, engine="a", **params) == expected
            assert _ids(client, engine="b", **params) == expected


def test_results_are_ranked_and_limited() -> None:
    with TestClient(app) as client:
        results = client.get("/search", params={"q": "mouse", "limit": 3}).json()["results"]
        assert len(results) == 3
        keys = [(-r["rating"], r["price"], r["id"]) for r in results]
        assert keys == sorted(keys)


def test_limit_zero_returns_nothing() -> None:
    with TestClient(app) as client:
        assert _ids(client, q="mouse", limit=0) == []


def test_bad_input_is_rejected() -> None:
    with TestClient(app) as client:
        assert client.get("/search", params={"engine": "c"}).status_code == 422
        assert client.get("/search", params={"limit": -1}).status_code == 422
        assert client.get("/search", params={"max_price": "cheap"}).status_code == 422
