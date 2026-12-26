import uuid
from datetime import datetime, timezone

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)


def secret() -> str:
    return get_settings().secret_key.get_secret_value()


def test_password_is_hashed_with_argon2_and_verifies():
    hashed = hash_password("a-long-test-password")
    assert hashed.startswith("$argon2id$")
    assert verify_password("a-long-test-password", hashed)
    assert not verify_password("another-password", hashed)


def test_same_password_gets_different_hashes():
    assert hash_password("same-password-123") != hash_password("same-password-123")


def test_access_token_round_trip_and_claims():
    user_id = uuid.uuid4()
    payload = decode_access_token(create_access_token(user_id))
    assert payload["sub"] == str(user_id)
    assert set(payload) == {"sub", "type", "iat", "exp"}  


def test_tokens_cannot_be_swapped():
    user_id = uuid.uuid4()
    refresh, jti, _ = create_refresh_token(user_id)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(refresh)
    with pytest.raises(jwt.InvalidTokenError):
        decode_refresh_token(create_access_token(user_id))
    assert decode_refresh_token(refresh)["jti"] == jti


def test_tampered_token_is_rejected():
    token = create_access_token(uuid.uuid4())
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token[:-4] + "AAAA")


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(get_settings(), "access_token_expire_minutes", -1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(create_access_token(uuid.uuid4()))


def test_unsigned_token_with_alg_none_is_rejected():
    now = datetime.now(timezone.utc)
    payload = {"sub": str(uuid.uuid4()), "type": "access", "iat": now, "exp": now.replace(year=now.year + 1)}
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(jwt.encode(payload, "", algorithm="none"))


def test_token_without_expiry_is_rejected():
    payload = {"sub": str(uuid.uuid4()), "type": "access", "iat": datetime.now(timezone.utc)}
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(jwt.encode(payload, secret(), algorithm="HS256"))


def test_short_secret_key_stops_startup():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, secret_key="too-short")