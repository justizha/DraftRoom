import httpx
import pytest

from mlbb_stats.client import MAX_ATTEMPTS, MAX_RETRY_AFTER, IncompleteFetch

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


def test_paginate_raises_when_max_pages_is_hit_before_the_end(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return ok(make_page([make_record(1, "A", 0.01, 0.5, 0.0)], total=1000))

    client, _ = make_client(handler)
    with pytest.raises(IncompleteFetch, match="stopped after 3 pages"):
        client.paginate("/p", max_pages=3)
    assert calls["n"] == 3


def test_paginate_raises_when_pages_run_out_before_the_reported_total(make_client):
    def handler(request):
        index = int(request.url.params["index"])
        records = [make_record(1, "A", 0.01, 0.5, 0.0)] * 2 if index == 1 else []
        return ok(make_page(records, total=5))

    client, _ = make_client(handler)
    with pytest.raises(IncompleteFetch, match="5"):
        client.paginate("/p", page_size=2)


def test_paginate_without_a_total_raises_if_it_never_sees_the_end(make_client):
    def handler(request):
        return ok({"code": 0, "data": {"records": [make_record(1, "A", 0.01, 0.5, 0.0)]}})

    client, _ = make_client(handler)
    with pytest.raises(IncompleteFetch):
        client.paginate("/p", max_pages=2)


def test_paginate_is_fine_when_the_total_is_reached_on_the_last_allowed_page(make_client):
    records = [make_record(i, f"H{i}", 0.01, 0.5, 0.0) for i in range(4)]

    def handler(request):
        index = int(request.url.params["index"])
        size = int(request.url.params["size"])
        return ok(make_page(records[(index - 1) * size : index * size], total=4))

    client, _ = make_client(handler)
    assert len(client.paginate("/p", page_size=2, max_pages=2)) == 2


def retry_after_handler(value):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": value})
        return ok(make_page([]))

    return handler


@pytest.mark.parametrize(
    "header, expected",
    [
        ("7", 7.0),                              # the server asks for more than our backoff
        ("1", 2.0),                              # never shorter than our own backoff
        ("9999", MAX_RETRY_AFTER),               # but never an unbounded wait
        ("Wed, 21 Oct 2026 07:28:00 GMT", 2.0),  # HTTP dates fall back to our backoff
        ("nan", 2.0),
        ("-5", 2.0),
    ],
)
def test_retry_after_is_honoured_within_limits(make_client, header, expected):
    client, sleeps = make_client(retry_after_handler(header))
    client.get("/x")
    assert sleeps == [expected]


def test_paginate_passes_filters_through(make_client):
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return ok(make_page([]))

    client, _ = make_client(handler)
    client.paginate("/p", days="7", rank="mythic")
    assert seen["days"] == "7"
    assert seen["rank"] == "mythic"