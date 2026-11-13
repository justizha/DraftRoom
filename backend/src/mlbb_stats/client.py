import time
from collections.abc import Callable

import httpx

from .config import BASE_URL, TIMEOUT

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4
BACKOFF = 2.0  # seconds, doubles each retry: 2, 4, 8


class ArenaClient:
    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: float = TIMEOUT,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._sleep = sleep
        self._http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport or httpx.HTTPTransport(retries=3),
            headers={"User-Agent": "mlbb-stats/0.1"},
        )

    def get(self, path: str, **params) -> dict:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                r = self._http.get(path, params=params or None)
                if r.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS:
                    self._sleep(BACKOFF * 2 ** (attempt - 1))
                    continue
                r.raise_for_status()
                break
            except httpx.TransportError:  # timeouts, resets, DNS hiccups
                if attempt == MAX_ATTEMPTS:
                    raise
                self._sleep(BACKOFF * 2 ** (attempt - 1))
        body = r.json()
        if body.get("code", 0) != 0:
            raise RuntimeError(f"API error on {path}: {body.get('message')}")
        return body

    def paginate(
        self,
        path: str,
        page_size: int = 100,
        max_pages: int = 50,
        delay: float = 0.3,
        **params,
    ) -> list[dict]:
        pages: list[dict] = []
        seen = 0
        for index in range(1, max_pages + 1):
            body = self.get(path, size=page_size, index=index, **params)
            pages.append(body)
            records = body["data"].get("records") or []
            seen += len(records)
            total = body["data"].get("total")
            if not records or (total is not None and seen >= total):
                break
            self._sleep(delay)
        return pages

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "ArenaClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()