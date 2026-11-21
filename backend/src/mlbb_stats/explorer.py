import json

import httpx

BASE = "https://arena.rone.dev"

r = httpx.get(BASE + "/api/heroes/rank", timeout=30)

print(r.status_code, r.url)
print(json.dumps(r.json(), indent=2)[:3000])

