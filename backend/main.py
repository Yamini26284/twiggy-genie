from fastapi import FastAPI
from sqlalchemy import text
from db import engine

from contextlib import asynccontextmanager
from mcp_server import mcp, mcp_app

from typing import Annotated, Literal
from fastapi import Query
from services import search_for_user, search_restaurants, place_order
from services import view_profile, update_profile, track_order
from services import list_cities

from fastapi import HTTPException
from services import add_to_cart, view_cart, clear_cart, preview_order
from services import get_menu, cancel_order
from services import set_quantity, remove_item, Allergen

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field, AfterValidator
from services import normalize_city
from auth import sign_up, log_in, delete_token, get_user_id, create_eval_user

from chat_api import router as chat_router

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():   # starts and stops MCP with the app
        yield

app = FastAPI(lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/cities")
def cities():
    return list_cities()

@app.get("/db-check")
def db_check():
    with engine.connect() as conn:
        return {"result": conn.execute(text("SELECT 1")).scalar()}
    
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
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
    limit(f"login:{data.email.lower()}", 5)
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

def search_filters(max_price: int | None = None, cuisine: str | None = None,
                   q: str | None = None, veg_only: bool = False, max_eta: int | None = None,
                   max_spice: Annotated[int | None, Query(ge=0, le=5)] = None):
    return {"max_price": max_price, "cuisine": cuisine, "q": q, "veg_only": veg_only,
            "max_eta": max_eta, "max_spice": max_spice}

@app.get("/search")
def search(min_rating: float | None = None, filters: dict = Depends(search_filters),
           user_id: int = Depends(current_user)):
    return search_for_user(user_id, min_rating, **filters)

@app.get("/restaurants")
def restaurants(min_rating: float | None = None, filters: dict = Depends(search_filters),
                user_id: int = Depends(current_user)):
    return search_restaurants(user_id, min_rating, **filters)

@app.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user_id: int = Depends(current_user)):
    try:
        return get_menu(user_id, restaurant_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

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

@app.put("/cart/{dish_id}")
def change_quantity(dish_id: str, quantity: int, user_id: int = Depends(current_user)):
    try:
        return set_quantity(user_id, dish_id, quantity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/cart/{dish_id}")
def remove(dish_id: str, user_id: int = Depends(current_user)):
    try:
        return remove_item(user_id, dish_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
@app.post("/preview")
def preview(user_id: int = Depends(current_user)):
    try:
        return preview_order(user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/order")
def order(confirmation_id: str, confirm_high_value: bool = False,
          user_id: int = Depends(current_user)):
    try:
        return place_order(user_id, confirmation_id, confirm_high_value)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/orders/{order_id}")
def track(order_id: int, user_id: int = Depends(current_user)):
    try:
        return track_order(user_id, order_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    
@app.post("/orders/{order_id}/cancel")
def cancel(order_id: int, user_id: int = Depends(current_user)):
    try:
        return cancel_order(user_id, order_id)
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

app.include_router(chat_router)
app.mount("/", mcp_app)   # serves /mcp; this is the last line