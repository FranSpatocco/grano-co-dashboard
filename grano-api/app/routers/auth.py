
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm

from app.config import Settings, get_settings
from app.deps import Usuario, usuario_actual
from app.ratelimit import limiter
from app.schemas import Token, Yo
from app.security import create_token, verify_password

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=Token, summary="Iniciar sesión y obtener un JWT")
@limiter.limit(lambda: get_settings().rate_limit_login)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    settings: Settings = Depends(get_settings),
):
    """Credenciales por formulario (`username`, `password`), compatible con el botón *Authorize* de Swagger.
    Devuelve un Bearer token. Limitado por IP (`RATE_LIMIT_LOGIN`) para frenar fuerza bruta."""
    cuentas = {settings.admin_username: (settings.admin_password_hash, "admin")}
    if settings.viewer_username and settings.viewer_password_hash:
        cuentas[settings.viewer_username] = (settings.viewer_password_hash, "viewer")

    hash_, role = cuentas.get(form.username, (None, ""))
    # Se verifica siempre (contra un hash señuelo si no existe) para igualar tiempos.
    if not verify_password(form.password, hash_):
        raise HTTPException(401, "Usuario o contraseña incorrectos", headers={"WWW-Authenticate": "Bearer"})
    token, expires_in = create_token(form.username, role, settings)
    return Token(access_token=token, expires_in=expires_in, role=role)


@router.get("/me", response_model=Yo, summary="Usuario autenticado")
def me(user: Usuario = Depends(usuario_actual)):
    return Yo(username=user.username, role=user.role)
