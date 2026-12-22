"""Hash de contraseñas (bcrypt) y tokens JWT."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import Settings

# Hash válido de una contraseña aleatoria: se usa para igualar el tiempo de respuesta
# cuando el usuario no existe (evita enumerar usuarios por timing).
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt())


def hash_password(password: str, rounds: int = 12) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(rounds)).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    try:
        target = hashed.encode() if hashed else _DUMMY_HASH
        ok = bcrypt.checkpw(password.encode()[:72], target)
    except ValueError:  # hash mal formado en la configuración
        return False
    return ok and hashed is not None


def create_token(username: str, role: str, settings: Settings) -> tuple[str, int]:
    expires = timedelta(minutes=settings.jwt_expire_minutes)
    now = datetime.now(timezone.utc)
    payload = {"sub": username, "role": role, "iat": now, "exp": now + expires}
    return jwt.encode(payload, settings.jwt_secret, settings.jwt_algorithm), int(expires.total_seconds())


def decode_token(token: str, settings: Settings) -> dict:
    return jwt.decode(
        token, settings.jwt_secret, algorithms=[settings.jwt_algorithm], options={"require": ["exp", "sub", "role"]}
    )
