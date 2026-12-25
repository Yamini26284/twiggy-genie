from sqlalchemy.orm import Session
from db import engine
from models import User

with Session(engine) as session:
    user = User(name="Test", city="Pune", diet="veg", allergens=["peanut"], budget=500)
    session.add(user)
    session.commit()
    print("Created user", user.id)
    