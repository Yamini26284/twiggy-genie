from sqlalchemy import select
from sqlalchemy.orm import Session
from db import engine
from models import Dish, Restaurant

DIETS = {"veg": ["veg"], "jain": ["veg"], "eggetarian": ["veg", "egg"], "nonveg": ["veg", "egg", "nonveg"]}

def search_dishes(city, diet, allergens, max_price):
    query = (
        select(Dish.id, Dish.name, Dish.price, Dish.spice_level, Restaurant.name.label("restaurant"))
        .join(Restaurant)
        .where(
            Restaurant.city == city,
            Restaurant.is_open,
            Dish.veg_type.in_(DIETS[diet]),
            Dish.price <= max_price,
            ~Dish.allergens.overlap(allergens),
        )
    )
    if diet == "jain":
        query = query.where(Dish.jain_friendly)
    with Session(engine) as session:
        rows = session.execute(query.order_by(Dish.rating.desc()).limit(5))
        return [dict(row._mapping) for row in rows]