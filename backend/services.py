from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from db import engine
from models import Dish, Restaurant, User, CartItem, Confirmation, Order

import secrets
from datetime import datetime, timedelta, timezone
from math import radians, sin, cos, asin, sqrt, ceil

DIETS = {
    "veg": ["veg"],
    "jain": ["veg"],
    "eggetarian": ["veg", "egg"],
    "nonveg": ["veg", "egg", "nonveg"],
}

def normalize_city(city):
    with Session(engine) as session:
        cities = session.scalars(select(Restaurant.city).distinct()).all()
    for known in cities:
        if known.lower() == city.strip().lower():
            return known
    raise ValueError(f"Unknown city. Choose from: {', '.join(sorted(cities))}")

IST = timezone(timedelta(hours=5, minutes=30))

def is_open_now(restaurant, now=None):
    if not restaurant.is_open:
        return False
    start, end = [t.strip() for t in restaurant.open_hours.split("-")]
    now = now or datetime.now(IST).strftime("%H:%M")
    if start <= end:
        return start <= now < end
    return now >= start or now < end  # crosses midnight

def distance_km(lat1, lng1, lat2, lng2):
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))

def eta_minutes(prep_minutes, km):
    return prep_minutes + ceil(km * 3)

def search_dishes(city, diet, allergens, max_price, lat=None, lng=None):
    with Session(engine) as session:
        restaurants = session.scalars(select(Restaurant).where(Restaurant.city == city)).all()
        by_id = {r.id: r for r in restaurants}
        open_ids = [r.id for r in restaurants if is_open_now(r)]

        if lat is None or lng is None:
            lat = sum(r.lat for r in restaurants) / len(restaurants)
            lng = sum(r.lng for r in restaurants) / len(restaurants)

        query = (
            select(
                Dish.id,
                Dish.name,
                Dish.price,
                Dish.spice_level,
                Dish.allergens,
                Dish.prep_minutes,
                Dish.restaurant_id,
                Restaurant.name.label("restaurant"),
            )
            .join(Restaurant)
            .where(
                Restaurant.id.in_(open_ids),
                Dish.veg_type.in_(DIETS[diet]),
                Dish.price <= max_price,
                ~Dish.allergens.overlap(allergens),
            )
        )
        if diet == "jain":
            query = query.where(Dish.jain_friendly)

        rows = session.execute(query.order_by(Dish.rating.desc()).limit(5))
        results = [dict(row._mapping) for row in rows]

    for item in results:
        r = by_id[item["restaurant_id"]]
        km = distance_km(lat, lng, r.lat, r.lng)
        item["eta_minutes"] = eta_minutes(item.pop("prep_minutes"), km)
    return results

def search_for_user(user_id, max_price=None):
    with Session(engine) as session:
        user = session.get(User, user_id)
        city, diet, allergens, budget = user.city, user.diet, user.allergens, user.budget
        lat, lng = user.lat, user.lng
    if max_price is None:
        max_price = budget
    return search_dishes(city, diet, allergens, max_price, lat, lng)
    
def dish_problem(user, dish):
    if set(dish.allergens) & set(user.allergens):
        return "Contains one of your allergens"
    if dish.veg_type not in DIETS[user.diet] or (user.diet == "jain" and not dish.jain_friendly):
        return "Does not match your diet"
    return None

def item_problem(session, user, dish):
    restaurant = session.get(Restaurant, dish.restaurant_id)
    if not is_open_now(restaurant):
        return "Restaurant is closed"
    if restaurant.city != user.city:
        return "Restaurant is not in your city"
    return dish_problem(user, dish)

def view_cart(user_id):
    with Session(engine) as session:
        rows = session.execute(
            select(Dish.id, Dish.name, Dish.price, CartItem.quantity)
            .join(CartItem, CartItem.dish_id == Dish.id)
            .where(CartItem.user_id == user_id)
        )
        items = [dict(row._mapping) for row in rows]
    return {"items": items, "total": sum(i["price"] * i["quantity"] for i in items)}

def add_to_cart(user_id, dish_id, quantity):
    with Session(engine) as session:
        user = session.get(User, user_id)
        dish = session.get(Dish, dish_id)
        if dish is None:
            raise ValueError("Dish not found")
        problem = item_problem(session, user, dish)
        if problem:
            raise ValueError(problem)
        restaurant = session.get(Restaurant, dish.restaurant_id)
        
        items = session.scalars(select(CartItem).where(CartItem.user_id == user_id)).all()
        if any(session.get(Dish, i.dish_id).restaurant_id != restaurant.id for i in items):
            raise ValueError("Your cart has items from another restaurant")

        existing = next((i for i in items if i.dish_id == dish_id), None)
        if (existing.quantity if existing else 0) + quantity > 20:
            raise ValueError("You can order at most 20 of one dish")
        if existing:
            existing.quantity += quantity
        else:
            session.add(CartItem(user_id=user_id, dish_id=dish_id, quantity=quantity))
        session.commit()
    return view_cart(user_id)

def clear_cart(user_id):
    with Session(engine) as session:
        session.execute(delete(CartItem).where(CartItem.user_id == user_id))
        session.commit()
    return view_cart(user_id)

def preview_order(user_id):
    cart = view_cart(user_id)
    if not cart["items"]:
        raise ValueError("Your cart is empty")
    with Session(engine) as session:
        user = session.get(User, user_id)
        for item in cart["items"]:
            dish = session.get(Dish, item["id"])
            problem = item_problem(session, user, dish)
            if problem:
                raise ValueError(problem)

        confirmation = Confirmation(
            id=secrets.token_urlsafe(16),
            user_id=user_id,
            items=cart["items"],
            total=cart["total"],
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        session.add(confirmation)
        session.commit()
        return {"confirmation_id": confirmation.id, **cart,
                "over_budget": cart["total"] > user.budget, "expires_in_minutes": 10}
        
def place_order(user_id, confirmation_id):
    with Session(engine) as session:
        conf = session.get(Confirmation, confirmation_id, with_for_update=True)
        if conf is None or conf.user_id != user_id:
            raise ValueError("Invalid confirmation id")

        order = session.scalar(select(Order).where(Order.confirmation_id == confirmation_id))
        if order is None:
            now = datetime.now(timezone.utc)
            if conf.expires_at < now:
                raise ValueError("Preview expired, please preview again")
            key = lambda i: i["id"]
            if sorted(view_cart(user_id)["items"], key=key) != sorted(conf.items, key=key):
                raise ValueError("Cart changed, please preview again")

            user = session.get(User, user_id)
            for item in conf.items:
                dish = session.get(Dish, item["id"])
                problem = item_problem(session, user, dish)
                if problem:
                    raise ValueError(problem)

            order = Order(user_id=user_id, confirmation_id=conf.id, items=conf.items,
                          total=conf.total, status="PLACED", placed_at=now)
            session.add(order)
            session.execute(delete(CartItem).where(CartItem.user_id == user_id))
            session.commit()

        return {"order_id": order.id, "status": order.status, "total": order.total}
    
PROFILE_FIELDS = ["name", "email", "city", "diet", "allergens", "budget", "address", "lat", "lng"]

def view_profile(user_id):
    with Session(engine) as session:
        user = session.get(User, user_id)
        return {field: getattr(user, field) for field in PROFILE_FIELDS}

def update_profile(user_id, data):
    with Session(engine) as session:
        user = session.get(User, user_id)
        for field, value in data.items():
            setattr(user, field, value)
        session.commit()
    return view_profile(user_id)