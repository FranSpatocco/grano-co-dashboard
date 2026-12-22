from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

_s = get_settings()

# Almacenamiento en memoria: suficiente para una instancia. Con varias réplicas,
# usar storage_uri="redis://..." (slowapi/limits lo soportan sin cambiar el código).
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[_s.rate_limit_default],
    enabled=_s.rate_limit_enabled,
)
