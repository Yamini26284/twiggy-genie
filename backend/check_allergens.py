from collections import Counter
from sqlalchemy import select
from sqlalchemy.orm import Session
from db import engine
from models import Dish

with Session(engine) as session:
    values = session.scalars(select(Dish.allergens)).all()

print("Total dishes:", len(values))
print("Missing (null):", sum(v is None for v in values))
print("Empty list:", sum(v == [] for v in values))
print("Values:", Counter(a for v in values if v for a in v))