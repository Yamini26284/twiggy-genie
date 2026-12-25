from fastapi import FastAPI
from sqlalchemy import text
from db import engine

from typing import Annotated, Literal
from fastapi import Query
from services import search_dishes, place_order

from fastapi import HTTPException
from services import add_to_cart, view_cart, clear_cart, preview_order

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from auth import sign_up, log_in, delete_token, get_user_id

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/db-check")
def db_check():
    with engine.connect() as conn:
        return {"result": conn.execute(text("SELECT 1")).scalar()}

@app.get("/restaurants")
def list_restaurants(city: str):
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT id, name, cuisine, rating FROM restaurants WHERE city = :city LIMIT 5"),
            {"city": city},
        )
        return [dict(row._mapping) for row in rows]
    
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Allergen = Literal["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"]

class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1)
    city: str
    diet: Diet
    allergens: list[Allergen] = []
    budget: int = Field(gt=0)
    address: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

bearer = HTTPBearer(auto_error=False)

def current_token(creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if creds is None or get_user_id(creds.credentials) is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    return creds.credentials

@app.post("/signup")
def signup(data: SignupIn):
    try:
        return {"token": sign_up(**data.model_dump())}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/login")
def login(data: LoginIn):
    try:
        return {"token": log_in(data.email, data.password)}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

@app.post("/logout")
def logout(token: str = Depends(current_token)):
    delete_token(token)
    return {"status": "logged out"}

@app.get("/search")
def search(city: str, diet: Diet, max_price: int,
           allergens: Annotated[list[Allergen], Query()] = []):
    return search_dishes(city, diet, allergens, max_price)

@app.post("/cart")
def add(dish_id: str, quantity: Annotated[int, Query(ge=1, le=20)] = 1):
    try:
        return add_to_cart(1, dish_id, quantity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/cart")
def cart():
    return view_cart(1)

@app.delete("/cart")
def empty_cart():
    return clear_cart(1)

@app.post("/preview")
def preview():
    try:
        return preview_order(1)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/order")
def order(confirmation_id: str):
    try:
        return place_order(1, confirmation_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))