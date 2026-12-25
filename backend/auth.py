import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import Session

from db import engine
from models import AuthToken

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