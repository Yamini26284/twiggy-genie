from fastapi import FastAPI
from sqlalchemy import text
from db import engine

from typing import Annotated, Literal
from fastapi import Query
from services import search_for_user, place_order
from services import view_profile, update_profile

from fastapi import HTTPException
from services import add_to_cart, view_cart, clear_cart, preview_order

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field, AfterValidator
from services import normalize_city
from auth import sign_up, log_in, delete_token, get_user_id, create_eval_user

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
City = Annotated[str, AfterValidator(normalize_city)]

class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1)
    city: City
    diet: Diet
    allergens: list[Allergen] = []
    budget: int = Field(gt=0)
    address: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class ProfileIn(BaseModel):
    name: str = Field(min_length=1)
    city: City
    diet: Diet
    allergens: list[Allergen]
    budget: int = Field(gt=0)
    address: str
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    
class EvalTokenIn(BaseModel):
    diet: Diet
    allergens: list[Allergen]
    city: City
    budget: int = Field(gt=0)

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

def current_user(token: str = Depends(current_token)):
    return get_user_id(token)

@app.get("/search")
def search(max_price: int | None = None, user_id: int = Depends(current_user)):
    return search_for_user(user_id, max_price)

@app.post("/cart")
def add(dish_id: str, quantity: Annotated[int, Query(ge=1, le=20)] = 1,
        user_id: int = Depends(current_user)):
    try:
        return add_to_cart(user_id, dish_id, quantity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/cart")
def cart(user_id: int = Depends(current_user)):
    return view_cart(user_id)

@app.delete("/cart")
def empty_cart(user_id: int = Depends(current_user)):
    return clear_cart(user_id)

@app.post("/preview")
def preview(user_id: int = Depends(current_user)):
    try:
        return preview_order(user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/order")
def order(confirmation_id: str, user_id: int = Depends(current_user)):
    try:
        return place_order(user_id, confirmation_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/profile")
def profile(user_id: int = Depends(current_user)):
    return view_profile(user_id)

@app.put("/profile")
def edit_profile(data: ProfileIn, user_id: int = Depends(current_user)):
    return update_profile(user_id, data.model_dump())

@app.post("/api/eval/token")
def eval_token(data: EvalTokenIn):
    return {"token": create_eval_user(**data.model_dump())}