import math
import time
from collections.abc import Callable
from typing import Self

import httpx

from .config import BASE_URL, TIMEOUT

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4
BACKOFF = 2.0  # seconds, doubles each retry: 2, 4, 8
MAX_RETRY_AFTER = 60.0  # never wait longer than this because a server asked us to


class IncompleteFetch(RuntimeError):
    """A paginated fetch ended before reaching the end of the data."""


def retry_delay(response: httpx.Response, attempt: int) -> float:
    """Exponential backoff, but never shorter than what the server asked for."""
    delay = BACKOFF * 2 ** (attempt - 1)
    header = response.headers.get("Retry-After")
    if header:
        try:
            asked = float(header)
        except ValueError:
            return delay  # an HTTP date or junk: keep our own backoff
        if math.isfinite(asked) and asked > 0:
            return min(max(asked, delay), MAX_RETRY_AFTER)
    return delay


class ArenaClient:
    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: float = TIMEOUT,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._sleep = sleep
        # Retries live in get() only; the transport must not add its own.
        self._http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": "mlbb-stats/0.1"},
        )

    def get(self, path: str, **params) -> dict:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                r = self._http.get(path, params=params or None)
            except httpx.TransportError:  # timeouts, resets, DNS hiccups
                if attempt == MAX_ATTEMPTS:
                    raise
                self._sleep(BACKOFF * 2 ** (attempt - 1))
                continue
            if r.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS:
                self._sleep(retry_delay(r, attempt))
                continue
            r.raise_for_status()
            break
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
        """Fetch every page. Raises IncompleteFetch rather than return a partial result."""
        pages: list[dict] = []
        seen = 0
        for index in range(1, max_pages + 1):
            body = self.get(path, size=page_size, index=index, **params)
            pages.append(body)
            records = body["data"].get("records") or []
            seen += len(records)
            total = body["data"].get("total")
            if total is not None and seen >= total:
                return pages
            if not records:
                if total is not None:
                    raise IncompleteFetch(
                        f"{path}: the API reported {total} records but only {seen} came back"
                    )
                return pages  # no total to compare with: an empty page is the end
            self._sleep(delay)
        raise IncompleteFetch(
            f"{path}: stopped after {max_pages} pages ({seen} records) before reaching the end"
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc) -> None:
        self.close()