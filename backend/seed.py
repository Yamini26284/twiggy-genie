import json
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from db import engine
from models import Restaurant, Dish

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

with Session(engine) as session:
    for model, path in [(Restaurant, "data/restaurants.json"), (Dish, "data/dishes.json")]:
        rows = load(path)
        session.execute(insert(model).values(rows).on_conflict_do_nothing())
        print(f"Processed {len(rows)} rows from {path}")
    session.commit()