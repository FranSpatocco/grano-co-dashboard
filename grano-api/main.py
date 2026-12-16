"""Punto de entrada compatible: `uvicorn main:app`. La aplicación vive en el paquete `app`."""

from app.main import app  # noqa: F401
