"""Errores con un formato fijo, para que el frontend y el agente los distingan.

Todos los errores de la API devuelven:  {"error": "<codigo>", "mensaje": "<texto>"}
El `codigo` es estable (se puede comparar en código); el `mensaje` es para personas.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ErrorApi(Exception):
    def __init__(
        self, estado_http: int, codigo: str, mensaje: str,
        *, cabeceras: dict[str, str] | None = None,
    ):
        self.estado_http = estado_http
        self.codigo = codigo
        self.mensaje = mensaje
        self.cabeceras = cabeceras


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorApi)
    async def _manejar(_: Request, error: ErrorApi) -> JSONResponse:
        return JSONResponse(
            status_code=error.estado_http,
            headers=error.cabeceras,
            content={"error": error.codigo, "mensaje": error.mensaje},
        )

    @app.exception_handler(RequestValidationError)
    async def _manejar_validacion(_: Request, error: RequestValidationError) -> JSONResponse:
        # Mismo formato que el resto de errores; se conserva `detail` por compatibilidad.
        detalle = jsonable_encoder(error.errors())
        primero = detalle[0] if detalle else {}
        campo = ".".join(str(p) for p in primero.get("loc", []) if p != "body") or "petición"
        return JSONResponse(
            status_code=422,
            content={
                "error": "parametro_invalido",
                "mensaje": f"Parámetro no válido ({campo}): {primero.get('msg', 'valor incorrecto')}.",
                "detail": detalle,
            },
        )