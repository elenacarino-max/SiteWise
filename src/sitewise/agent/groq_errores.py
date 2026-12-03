"""Metadatos de Groq seguros para la gestión de errores."""

import logging
import math

from groq import RateLimitError
from groq.types.chat import ChatCompletion

logger_generacion = logging.getLogger("uvicorn.error")


class GeneracionIncompleta(RuntimeError):
    """Groq no confirmó que hubiera terminado la generación."""


def comprobar_generacion(
    respuesta: ChatCompletion, *, componente: str, limite: int, admite_herramientas: bool = False,
) -> None:
    motivo = respuesta.choices[0].finish_reason if respuesta.choices else None
    validos = ("stop", "tool_calls", "function_call", "length", "content_filter")
    motivo_seguro = motivo if motivo in validos else "desconocido"
    tokens = getattr(respuesta.usage, "completion_tokens", None)
    aceptables = ("stop", "tool_calls", "function_call") if admite_herramientas else ("stop",)
    completa = motivo_seguro in aceptables
    logger_generacion.log(
        logging.INFO if completa else logging.WARNING,
        "Generación Groq: componente=%s finish_reason=%s tokens_salida=%s límite=%d",
        componente, motivo_seguro, tokens if isinstance(tokens, int) else None, limite,
    )
    if not completa:
        raise GeneracionIncompleta(motivo_seguro)


def segundos_reintento(error: RateLimitError) -> int | None:
    try:
        segundos = float(error.response.headers.get("retry-after", ""))
    except ValueError:
        return None
    return max(1, math.ceil(segundos)) if math.isfinite(segundos) and segundos >= 0 else None
