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