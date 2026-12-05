"""الأمان: تجزئة كلمات المرور والتواريخ وكلمات المرور المؤقتة."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """هل يجب إعادة تجزئة كلمة المرور بمعايير Argon2 المحدَّثة؟"""
    try:
        return _hasher.check_needs_rehash(password_hash)
    except (InvalidHashError, VerificationError):
        return False


def generate_temp_password(length: int = 12) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def future_timestamp(minutes: int) -> str:
    return (datetime.now() + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


def minutes_until(timestamp: str | None) -> int:
    if not timestamp:
        return 0
    try:
        until = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return 0
    import math
    return max(0, math.ceil((until - datetime.now()).total_seconds() / 60))
