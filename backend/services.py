import os
from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from db import engine
from models import Dish, Restaurant, User, CartItem, Confirmation, Order
import secrets
from datetime import datetime, timedelta, timezone
from math import radians, sin, cos, asin, sqrt, ceil
from typing import Literal

DIETS = {
    "veg": ["veg"],
    "jain": ["veg"],
    "eggetarian": ["veg", "egg"],
    "nonveg": ["veg", "egg", "nonveg"],
}

HIGH_VALUE_LIMIT = 2000
Allergen = Literal["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"]

def normalize_city(city):
    with Session(engine) as session:
        cities = session.scalars(select(Restaurant.city).distinct()).all()
    for known in cities:
        if known.lower() == city.strip().lower():
            return known
    raise ValueError(f"Unknown city. Choose from: {', '.join(sorted(cities))}")

def list_cities():
    with Session(engine) as session:
        return sorted(session.scalars(select(Restaurant.city).distinct()).all())
    
IST = timezone(timedelta(hours=5, minutes=30))

def is_open_now(restaurant, now=None):
    if not restaurant.is_open:
        return False
    start, end = [t.strip() for t in restaurant.open_hours.split("-")]
    now = now or os.getenv("FAKE_TIME") or datetime.now(IST).strftime("%H:%M")
    if start <= end:
        return start <= now < end
    return now >= start or now < end  # crosses midnight

def distance_km(lat1, lng1, lat2, lng2):
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))

def eta_minutes(prep_minutes, km):
    return prep_minutes + ceil(km * 3)

def user_location(user, restaurants):
    if user.lat is not None and user.lng is not None:
        return user.lat, user.lng
    return (sum(r.lat for r in restaurants) / len(restaurants),
            sum(r.lng for r in restaurants) / len(restaurants))

def current_status(order):
    if order.status == "CANCELLED":
        return "CANCELLED"
    speed = float(os.getenv("SIM_SPEED", "1"))
    minutes = (datetime.now(timezone.utc) - order.placed_at).total_seconds() / 60 * speed
    prep, eta = order.prep_minutes or 20, order.eta_minutes or 35  # defaults for old orders
    if minutes < 1:
        return "PLACED"
    if minutes < 2:
        return "ACCEPTED"
    if minutes < prep:
        return "PREPARING"
    if minutes < eta:
        return "OUT_FOR_DELIVERY"
    return "DELIVERED"

def track_order(user_id, order_id):
    with Session(engine) as session:
        order = session.get(Order, order_id)
        if order is None or order.user_id != user_id:
            raise ValueError("Order not found")
        return {"order_id": order.id, "status": current_status(order), "items": order.items,
                "total": order.total, "eta_minutes": order.eta_minutes,
                "placed_at": order.placed_at}

def find_dishes(user_id, max_price=None, cuisine=None, q=None, veg_only=False,max_eta=None, max_spice=None, min_spice=None, exclude_allergens=None):
    with Session(engine) as session:
        user = session.get(User, user_id)
        restaurants = session.scalars(select(Restaurant).where(Restaurant.city == user.city)).all()
        by_id = {r.id: r for r in restaurants}
        open_ids = [r.id for r in restaurants if is_open_now(r)]

        lat, lng = user_location(user, restaurants)
        query = (
            select(Dish.id, Dish.name, Dish.price, Dish.spice_level, Dish.allergens,
                   Dish.rating, Dish.prep_minutes, Dish.restaurant_id, Dish.veg_type, Dish.jain_friendly,
                   Restaurant.name.label("restaurant"))
            .join(Restaurant)
            .where(
                Restaurant.id.in_(open_ids),
                Dish.veg_type.in_(DIETS[user.diet]),
                Dish.price <= (user.budget if max_price is None else max_price),
                ~Dish.allergens.overlap(user.allergens + (exclude_allergens or [])),
            )
        )
        if user.diet == "jain":
            query = query.where(Dish.jain_friendly)
        if veg_only:
            query = query.where(Dish.veg_type == "veg")
        if cuisine:
            query = query.where(Restaurant.cuisine.ilike(f"%{cuisine}%"))
        if q:
            query = query.where(Dish.name.ilike(f"%{q}%"))
        if max_spice is not None:
            query = query.where(Dish.spice_level <= max_spice)
        if min_spice is not None:
            query = query.where(Dish.spice_level >= min_spice)

        rows = session.execute(query.order_by(Dish.rating.desc(), Dish.id))
        results = [dict(row._mapping) for row in rows]

    for item in results:
        r = by_id[item["restaurant_id"]]
        item["eta_minutes"] = eta_minutes(item.pop("prep_minutes"), distance_km(lat, lng, r.lat, r.lng))
    if max_eta is not None:
        results = [i for i in results if i["eta_minutes"] <= max_eta]
    return results

def search_for_user(user_id, min_rating=None, **filters):
    results = find_dishes(user_id, **filters)
    if min_rating is not None:
        results = [i for i in results if i["rating"] >= min_rating]
    return results[:5]

def search_restaurants(user_id, min_rating=None, **filters):
    matches = {}
    for d in find_dishes(user_id, **filters):  # already sorted by dish rating
        matches.setdefault(d["restaurant_id"], []).append(d)
    with Session(engine) as session:
        query = select(Restaurant).where(Restaurant.id.in_(list(matches)))
        if min_rating is not None:
            query = query.where(Restaurant.rating >= min_rating)
        query = query.order_by(Restaurant.rating.desc(), Restaurant.id).limit(5)
        return [{"id": r.id, "name": r.name, "cuisine": r.cuisine, "rating": r.rating,
                 "eta_minutes": min(d["eta_minutes"] for d in matches[r.id]),
                 "dishes": matches[r.id][:3]}
                for r in session.scalars(query)]
    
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
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")
    with Session(engine) as session:
        user = session.get(User, user_id, with_for_update=True)
        dish = session.get(Dish, dish_id)
        if dish is None:
            raise ValueError("Dish not found")
        problem = item_problem(session, user, dish)
        if problem:
            raise ValueError(problem)
        restaurant = session.get(Restaurant, dish.restaurant_id)
        
        items = session.scalars(select(CartItem).where(CartItem.user_id == user_id)).all()
        if any(session.get(Dish, i.dish_id).restaurant_id != restaurant.id for i in items):
            raise ValueError("Your cart has items from another restaurant. Remove them before adding this dish")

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

def set_quantity(user_id, dish_id, quantity):
    if not 1 <= quantity <= 20:
        raise ValueError("Quantity must be between 1 and 20")
    with Session(engine) as session:
        user = session.get(User, user_id, with_for_update=True)  # one at a time per user
        item = session.scalar(select(CartItem).where(
            CartItem.user_id == user_id, CartItem.dish_id == dish_id))
        if item is None:
            raise ValueError("Dish is not in your cart")
        problem = item_problem(session, user, session.get(Dish, dish_id))
        if problem:
            raise ValueError(problem)
        item.quantity = quantity
        session.commit()
    return view_cart(user_id)

def remove_item(user_id, dish_id):
    with Session(engine) as session:
        result = session.execute(delete(CartItem).where(
            CartItem.user_id == user_id, CartItem.dish_id == dish_id))
        if result.rowcount == 0:
            raise ValueError("Dish is not in your cart")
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
                "over_budget": cart["total"] > user.budget,
                "needs_extra_confirmation": cart["total"] > HIGH_VALUE_LIMIT,
                "expires_in_minutes": 10}
        
def place_order(user_id, confirmation_id, confirm_high_value=False):
    with Session(engine) as session:
        session.get(User, user_id, with_for_update=True)  # one at a time per user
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
            if conf.total > HIGH_VALUE_LIMIT and not confirm_high_value:
                raise ValueError(f"Order total ₹{conf.total} is above ₹{HIGH_VALUE_LIMIT}. "
                                 "Ask the user to confirm again, then retry with confirm_high_value=true")
            user = session.get(User, user_id)
            for item in conf.items:
                dish = session.get(Dish, item["id"])
                problem = item_problem(session, user, dish)
                if problem:
                    raise ValueError(problem)

            dishes = [session.get(Dish, item["id"]) for item in conf.items]
            restaurant = session.get(Restaurant, dishes[0].restaurant_id)
            nearby = session.scalars(select(Restaurant).where(Restaurant.city == user.city)).all()
            lat, lng = user_location(user, nearby)
            prep = max(d.prep_minutes for d in dishes)
            eta = eta_minutes(prep, distance_km(lat, lng, restaurant.lat, restaurant.lng))

            order = Order(user_id=user_id, confirmation_id=conf.id, items=conf.items,
                          total=conf.total, status="PLACED", placed_at=now,
                          prep_minutes=prep, eta_minutes=eta)
            session.add(order)
            session.execute(delete(CartItem).where(CartItem.user_id == user_id))
            session.commit()

        return {"order_id": order.id, "status": current_status(order), "total": order.total}
    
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

def get_menu(user_id, restaurant_id):
    with Session(engine) as session:
        user = session.get(User, user_id)
        restaurant = session.get(Restaurant, restaurant_id)
        if restaurant is None:
            raise ValueError("Restaurant not found")
        if restaurant.city != user.city:
            raise ValueError("Restaurant is not in your city")

        dishes = session.scalars(
            select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)
        )
        return {
            "restaurant_id": restaurant.id,
            "name": restaurant.name,
            "is_open": is_open_now(restaurant),
            "dishes": [
                {"id": d.id, "name": d.name, "price": d.price, "rating": d.rating,"veg_type": d.veg_type,
                "spice_level": d.spice_level, "allergens": d.allergens, "jain_friendly": d.jain_friendly,
                 "blocked_reason": dish_problem(user, d)}
                for d in dishes
            ],
        }

def cancel_order(user_id, order_id):
    with Session(engine) as session:
        order = session.get(Order, order_id, with_for_update=True)
        if order is None or order.user_id != user_id:
            raise ValueError("Order not found")
        status = current_status(order)
        if status != "CANCELLED":
            if status not in ("PLACED", "ACCEPTED"):
                raise ValueError("Too late to cancel, the order is already " + status)
            order.status = "CANCELLED"
            session.commit()
    return track_order(user_id, order_id)