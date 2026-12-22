"""Genera un JWT_SECRET y el hash bcrypt de una contraseña, para pegar en tu .env.

    python -m scripts.generate_secrets            # pide la contraseña sin mostrarla
    python -m scripts.generate_secrets --jwt-only

No escribe ningún archivo: solo imprime en pantalla.
"""

import argparse
import getpass
import secrets

from app.security import hash_password


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jwt-only", action="store_true")
    args = ap.parse_args()
    print(f"JWT_SECRET={secrets.token_urlsafe(48)}")
    if args.jwt_only:
        return
    pw = getpass.getpass("Contraseña (mínimo 12 caracteres): ")
    if len(pw) < 12:
        raise SystemExit("Contraseña demasiado corta")
    if pw != getpass.getpass("Repetir: "):
        raise SystemExit("No coinciden")
    h = hash_password(pw)
    print(f"ADMIN_PASSWORD_HASH={h}")
    print("\nNota: en docker-compose / .env con interpolación, duplicá cada '$' del hash ($$).")


if __name__ == "__main__":
    main()
