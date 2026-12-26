import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import Session

from db import engine
from models import AuthToken

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from models import User

hasher = PasswordHasher()

def hash_password(password):
    return hasher.hash(password)

def verify_password(password_hash, password):
    try:
        return hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False

def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()

def create_token(user_id):
    token = secrets.token_urlsafe(32)
    with Session(engine) as session:
        session.add(AuthToken(
            token_hash=hash_token(token),
            user_id=user_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        ))
        session.commit()
    return token

def get_user_id(token):
    with Session(engine) as session:
        row = session.get(AuthToken, hash_token(token))
        if row is None or row.expires_at < datetime.now(timezone.utc):
            return None
        return row.user_id

def delete_token(token):
    with Session(engine) as session:
        row = session.get(AuthToken, hash_token(token))
        if row:
            session.delete(row)
            session.commit()
            
def sign_up(email, password, name, city, diet, allergens, budget, address):
    with Session(engine) as session:
        user = User(email=email.lower(), password_hash=hash_password(password),
                    name=name, city=city, diet=diet, allergens=allergens,
                    budget=budget, address=address)
        session.add(user)
        try:
            session.commit()
        except IntegrityError:
            raise ValueError("Email already registered")
        user_id = user.id
    return create_token(user_id)

def log_in(email, password):
    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == email.lower()))
        if user is None or not verify_password(user.password_hash, password):
            raise ValueError("Wrong email or password")
        user_id = user.id
    return create_token(user_id)

def create_eval_user(diet, allergens, city, budget):
    with Session(engine) as session:
        user = User(name="Eval user", diet=diet, allergens=allergens,
                    city=city, budget=budget)
        session.add(user)
        session.commit()
        user_id = user.id
    return create_token(user_id)