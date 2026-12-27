import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8000"

def call(method, path, token=None, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body else None
    try:
        with urlopen(Request(BASE + path, data=data, headers=headers, method=method)) as r:
            return r.status, json.load(r)
    except HTTPError as e:
        return e.code, json.load(e)

def together(*paths):
    with ThreadPoolExecutor() as pool:
        return list(pool.map(lambda p: call("POST", p, token), paths))

profile = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}
token = call("POST", "/api/eval/token", body=profile)[1]["token"]

print("--- double order ---")
call("POST", "/cart?dish_id=D0101", token)
ids = [call("POST", "/preview", token)[1]["confirmation_id"] for _ in range(2)]
for result in together(*[f"/order?confirmation_id={i}" for i in ids]):
    print(result)

print("--- two restaurants at once ---")
call("DELETE", "/cart", token)
for result in together("/cart?dish_id=D0101", "/cart?dish_id=D0251"):
    print(result)