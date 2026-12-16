"""Dependencias de autenticación/autorización.

Roles: `admin` (lectura y escritura) y `viewer` (solo lectura, opcional).
- Catálogo (productos, categorías): público si PUBLIC_READ=true.
- Datos de negocio (stock, órdenes, estadísticas): siempre requieren token.
- Escrituras: solo admin.
"""

from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from app.config import Settings, get_settings
from app.security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)


@dataclass
class Usuario:
    username: str
    role: str


def _usuario_desde_token(token: str | None, settings: Settings) -> Usuario | None:
    if not token:
        return None
    try:
        data = decode_token(token, settings)
    except jwt.PyJWTError:
        raise HTTPException(401, "Token inválido o vencido", headers={"WWW-Authenticate": "Bearer"})
    return Usuario(data["sub"], data["role"])


def usuario_actual(token: str | None = Depends(oauth2), settings: Settings = Depends(get_settings)) -> Usuario:
    user = _usuario_desde_token(token, settings)
    if user is None:
        raise HTTPException(401, "Falta autenticación", headers={"WWW-Authenticate": "Bearer"})
    return user


def lectura_catalogo(token: str | None = Depends(oauth2), settings: Settings = Depends(get_settings)) -> Usuario | None:
    user = _usuario_desde_token(token, settings)
    if user is None and not settings.public_read:
        raise HTTPException(401, "Falta autenticación", headers={"WWW-Authenticate": "Bearer"})
    return user


def solo_admin(user: Usuario = Depends(usuario_actual)) -> Usuario:
    if user.role != "admin":
        raise HTTPException(403, "Se requiere rol admin")
    return user
