import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from db import engine
from models import Dish

HINTS = {
    "dairy": r"paneer|cheese|butter|cream|curd|lassi|ghee|kulfi|raita",
    "gluten": r"naan|bread|pasta|pizza|burger|sandwich|noodle",
    "soy": r"soy|tofu",
    "peanut": r"peanut|groundnut",
    "tree_nut": r"cashew|kaju|almond|badam|pista|walnut",
    "egg": r"\begg\b|omelette",
    "shellfish": r"prawn|shrimp|crab|lobster",
}

with Session(engine) as session:
    dishes = session.scalars(select(Dish)).all()

found = {}
for d in dishes:
    for allergen, pattern in HINTS.items():
        if re.search(pattern, d.name, re.IGNORECASE) and allergen not in d.allergens:
            found.setdefault((allergen, d.name), []).append(d.id)

for (allergen, name), ids in sorted(found.items()):
    print(f"{allergen:10} {name}  x{len(ids)}  e.g. {ids[0]}")
print("Suspicious name/allergen pairs:", len(found))