from fastapi import FastAPI
from sqlalchemy import text
from db import engine

from typing import Annotated, Literal
from fastapi import Query
from services import search_dishes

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

@app.get("/search")
def search(city: str, diet: Diet, max_price: int,
           allergens: Annotated[list[Allergen], Query()] = []):
    return search_dishes(city, diet, allergens, max_price)