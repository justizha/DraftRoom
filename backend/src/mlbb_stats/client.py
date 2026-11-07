import time

import httpx

from .config import BASE_URL, TIMEOUT


class ArenaClient:
    def __init__(self, base_url: str = BASE_URL, timeout: float = TIMEOUT) -> None:
        self._http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=httpx.HTTPTransport(retries=3),  # retries connection errors only
            headers={"User-Agent": "mlbb-stats/0.1"},
        )

    def get(self, path: str, **params) -> dict:
        r = self._http.get(path, params=params or None)
        r.raise_for_status()
        body = r.json()
        if body.get("code", 0) != 0:
            raise RuntimeError(f"API error on {path}: {body.get('message')}")
        return body

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "ArenaClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def paginate(
        self, path: str, page_size: int = 100, max_pages: int = 50,
        delay: float = 0.3, **params,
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
            time.sleep(delay)
        return pages