import httpx
import pytest

from mlbb_stats.client import MAX_ATTEMPTS

from .factories import make_page, make_record


def ok(body):
    return httpx.Response(200, json=body)


def test_get_returns_body(make_client):
    client, _ = make_client(lambda request: ok(make_page([])))
    assert client.get("/x")["code"] == 0


def test_retries_503_with_backoff_then_succeeds(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else ok(make_page([]))

    client, sleeps = make_client(handler)
    client.get("/x")
    assert calls["n"] == 3
    assert sleeps == [2.0, 4.0]


def test_gives_up_after_max_attempts(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503)

    client, _ = make_client(handler)
    with pytest.raises(httpx.HTTPStatusError):
        client.get("/x")
    assert calls["n"] == MAX_ATTEMPTS


def test_does_not_retry_client_errors(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(404)

    client, _ = make_client(handler)
    with pytest.raises(httpx.HTTPStatusError):
        client.get("/x")
    assert calls["n"] == 1


def test_retries_transport_errors(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("boom", request=request)
        return ok(make_page([]))

    client, sleeps = make_client(handler)
    client.get("/x")
    assert calls["n"] == 2
    assert sleeps == [2.0]


def test_api_error_code_raises(make_client):
    client, _ = make_client(lambda request: ok({"code": 1, "message": "bad"}))
    with pytest.raises(RuntimeError, match="bad"):
        client.get("/x")


def test_paginate_stops_when_total_is_reached(make_client):
    records = [make_record(i, f"H{i}", 0.01, 0.5, 0.0) for i in range(5)]
    indexes = []

    def handler(request):
        index = int(request.url.params["index"])
        size = int(request.url.params["size"])
        indexes.append(index)
        chunk = records[(index - 1) * size : index * size]
        return ok(make_page(chunk, total=len(records)))

    client, _ = make_client(handler)
    pages = client.paginate("/p", page_size=2)
    assert indexes == [1, 2, 3]
    assert sum(len(p["data"]["records"]) for p in pages) == 5


def test_paginate_stops_on_empty_page_without_total(make_client):
    def handler(request):
        index = int(request.url.params["index"])
        records = [make_record(1, "A", 0.01, 0.5, 0.0)] if index == 1 else []
        return ok({"code": 0, "data": {"records": records}})

    client, _ = make_client(handler)
    assert len(client.paginate("/p")) == 2


def test_paginate_respects_max_pages(make_client):
    def handler(request):
        return ok(make_page([make_record(1, "A", 0.01, 0.5, 0.0)], total=1000))

    client, _ = make_client(handler)
    assert len(client.paginate("/p", max_pages=3)) == 3


def test_paginate_passes_filters_through(make_client):
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return ok(make_page([]))

    client, _ = make_client(handler)
    client.paginate("/p", days="7", rank="mythic")
    assert seen["days"] == "7"
    assert seen["rank"] == "mythic"