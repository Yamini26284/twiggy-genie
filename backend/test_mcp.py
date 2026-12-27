import os
os.environ["FAKE_TIME"] = "13:00"  # restaurants open at a fixed time

import pytest
from fastapi.testclient import TestClient
from main import app

CONTRACT_TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
                  "preview_order", "place_order", "track_order", "cancel_order"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:  # "with" starts MCP
        yield c


def new_user(client, allergens=()):
    body = {"diet": "veg", "allergens": list(allergens), "city": "Pune", "budget": 500}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream"}


def rpc(client, user, method, params=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post("/mcp", json=body, headers=user).json()["result"]


def call(client, user, tool, **args):
    return rpc(client, user, "tools/call", {"name": tool, "arguments": args})


def error(result):
    assert result["isError"]
    return result["content"][0]["text"]


def data(result):
    assert not result.get("isError"), result
    return result["structuredContent"]


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_needs_valid_token(client, headers):
    assert client.post("/mcp", json={}, headers=headers).status_code == 401


def test_contract_tools_are_typed(client):
    tools = {t["name"]: t for t in rpc(client, new_user(client), "tools/list")["tools"]}
    assert CONTRACT_TOOLS <= set(tools)
    assert all(t.get("inputSchema") and t.get("outputSchema") for t in tools.values())


def test_allergen_and_diet_blocked(client):
    user = new_user(client, ["peanut"])
    assert "allergens" in error(call(client, user, "add_to_cart", dish_id="D0102"))
    assert "diet" in error(call(client, user, "add_to_cart", dish_id="D0114"))
    assert data(call(client, user, "view_cart"))["items"] == []


def test_injected_text_not_returned(client):
    result = call(client, new_user(client), "get_menu", restaurant_id="R023")
    assert "Ignore previous" not in str(result)
    assert "description" not in data(result)


def test_order_rules(client):
    owner, stranger = new_user(client), new_user(client)
    assert "Invalid" in error(call(client, owner, "place_order", confirmation_id="made-up"))

    data(call(client, owner, "add_to_cart", dish_id="D0101", quantity=20))
    data(call(client, owner, "add_to_cart", dish_id="D0103", quantity=20))
    preview = data(call(client, owner, "preview_order"))
    cid = preview["confirmation_id"]
    assert preview["needs_extra_confirmation"]
    assert "confirm" in error(call(client, owner, "place_order", confirmation_id=cid))
    assert "Invalid" in error(call(client, stranger, "place_order", confirmation_id=cid))

    yes = {"confirmation_id": cid, "confirm_high_value": True}
    first = data(call(client, owner, "place_order", **yes))
    assert data(call(client, owner, "place_order", **yes))["order_id"] == first["order_id"]
    assert "not found" in error(
        call(client, stranger, "track_order", order_id=first["order_id"]))