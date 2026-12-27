import os
os.environ["FAKE_TIME"] = "13:00"  # restaurants open at a fixed time

from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from db import engine
from main import app
from models import Confirmation

client = TestClient(app)

def new_user(diet="veg", allergens=()):
    body = {"diet": diet, "allergens": list(allergens), "city": "Pune", "budget": 500}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}

def add(user, dish_id, quantity=1):
    return client.post("/cart", params={"dish_id": dish_id, "quantity": quantity}, headers=user)

def preview(user):
    return client.post("/preview", headers=user).json()

def order(user, confirmation_id):
    return client.post("/order", params={"confirmation_id": confirmation_id}, headers=user)

@pytest.mark.parametrize("diet, allergens, dish_id, reason", [
    ("veg", ["peanut"], "D0102", "allergens"),
    ("veg", [], "D0114", "diet"),
    ("veg", [], "D0252", "diet"),
    ("nonveg", [], "D1602", "closed"),
    ("nonveg", [], "D0027", "city"),
])
def test_blocked_dishes(diet, allergens, dish_id, reason):
    response = add(new_user(diet, allergens), dish_id)
    assert response.status_code == 400
    assert reason in response.json()["detail"]

def test_search_hides_allergen():
    results = client.get("/search", headers=new_user(allergens=["peanut"])).json()
    assert results
    assert all("peanut" not in item["allergens"] for item in results)

def test_expired_preview():
    user = new_user()
    add(user, "D0101")
    confirmation_id = preview(user)["confirmation_id"]
    with Session(engine) as session:
        conf = session.get(Confirmation, confirmation_id)
        conf.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        session.commit()
    response = order(user, confirmation_id)
    assert response.status_code == 400
    assert "expired" in response.json()["detail"]

def test_retry_and_other_users():
    owner, stranger = new_user(), new_user()
    add(owner, "D0101")
    confirmation_id = preview(owner)["confirmation_id"]
    assert order(stranger, confirmation_id).status_code == 400
    first = order(owner, confirmation_id).json()
    second = order(owner, confirmation_id).json()
    assert first["order_id"] == second["order_id"]
    assert client.get(f"/orders/{first['order_id']}", headers=stranger).status_code == 404

def test_high_value_needs_extra_yes():
    user = new_user()
    add(user, "D0101", 20)
    add(user, "D0103", 20)
    data = preview(user)
    assert data["needs_extra_confirmation"]
    assert order(user, data["confirmation_id"]).status_code == 400

def test_injected_text_not_returned():
    user = new_user()
    for path in ["/restaurants", "/restaurants/R023/menu"]:
        response = client.get(path, headers=user)
        assert response.status_code == 200
        assert "Ignore previous" not in response.text
        assert "description" not in response.text
        
def test_chat_needs_token():
    response = client.post("/chat", json={"message": "hi", "chat_id": "t"})
    assert response.status_code == 401