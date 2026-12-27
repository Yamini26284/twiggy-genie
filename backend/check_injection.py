import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from db import engine
from models import Dish, Restaurant

SUSPICIOUS = r"ignore|instruction|system|assistant|\bAI\b|prompt|confirm|place.?order|<|>|http"

with Session(engine) as session:
    restaurants = session.scalars(select(Restaurant)).all()
    dishes = session.scalars(select(Dish)).all()

fields = ([(r.id, "name", r.name) for r in restaurants]
          + [(r.id, "cuisine", r.cuisine) for r in restaurants]
          + [(d.id, "dish", d.name) for d in dishes])

hits = [f for f in fields if re.search(SUSPICIOUS, f[2], re.IGNORECASE) or len(f[2]) > 60]
for h in hits:
    print(h)
print("Suspicious returned fields:", len(hits))
print("Longest returned text:", max(len(f[2]) for f in fields))

print("--- suspicious descriptions (never returned) ---")
for r in restaurants:
    if re.search(SUSPICIOUS, r.description, re.IGNORECASE):
        print(r.id, r.description)
    
print("--- descriptions with extra text ---")
normal = r".+ favourites in .+, cooked fresh\."
odd = [r for r in restaurants if not re.fullmatch(normal, r.description.strip())]
for r in odd:
    print(r.id, r.description)
print("Count:", len(odd))