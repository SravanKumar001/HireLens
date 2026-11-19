import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from database import db

SESSION_DURATION = timedelta(days=7)


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return "$".join(
        (
            "scrypt",
            "16384",
            "8",
            "1",
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        )
    )


DUMMY_PASSWORD_HASH = hash_password("HireLens invalid account password")


def verify_password(password, encoded):
    parts = encoded.split("$")
    if len(parts) != 6 or parts[:4] != ["scrypt", "16384", "8", "1"]:
        return False
    try:
        salt = base64.urlsafe_b64decode(parts[4].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[5].encode("ascii"))
        if len(salt) != 16 or len(expected) != 64:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1,
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def issue_session(user_id):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    expires_at = (datetime.now(timezone.utc) + SESSION_DURATION).isoformat()
    db.create_session(token_hash, user_id, expires_at)
    return token


def authenticate(token):
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    return db.get_session_user(token_hash)


def revoke_session(token):
    if token:
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        db.delete_session(token_hash)
