"""Memoria efímera, acotada y aislada para las conversaciones del asistente."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from threading import RLock
from typing import Any
from uuid import UUID, uuid4

CacheHerramientas = dict[tuple[str, ...], tuple[float, dict[str, Any]]]


@dataclass
class SesionConversacion:
    conversacion_id: str
    mensajes: list[dict[str, str]] = field(default_factory=list)
    contexto_pantalla: dict[str, Any] = field(default_factory=dict)
    actualizada_en: float = field(default_factory=time.monotonic)
    herramientas: CacheHerramientas = field(default_factory=dict)


class ConversacionNoEncontrada(LookupError):
    """La conversación no existe o ya caducó."""


class AlmacenConversaciones:
    """Almacén en memoria con TTL y límites para controlar privacidad y tokens."""

    def __init__(
        self,
        max_mensajes: int | None = None,
        ttl_segundos: int | None = None,
        max_sesiones: int | None = None,
    ):
        ventana = max(4, min(max_mensajes or int(os.getenv("SITEWISE_CHAT_MENSAJES", "12")), 24))
        self.max_mensajes = ventana - ventana % 2
        self.ttl_segundos = max(300, ttl_segundos or int(os.getenv("SITEWISE_CHAT_TTL_SEGUNDOS", "7200")))
        self.max_sesiones = max(10, max_sesiones or int(os.getenv("SITEWISE_CHAT_MAX_SESIONES", "200")))
        self._sesiones: dict[str, SesionConversacion] = {}
        self._candado = RLock()

    @staticmethod
    def validar_id(conversacion_id: str) -> str:
        valor = UUID(conversacion_id)
        if valor.version != 4 or str(valor) != conversacion_id.lower():
            raise ValueError("El identificador de conversación no es válido.")
        return str(valor)

    def abrir(self, conversacion_id: str | None) -> SesionConversacion:
        """Crea una sesión o devuelve una copia segura de una sesión vigente."""
        with self._candado:
            self._purgar_caducadas()
            if conversacion_id is None:
                self._hacer_hueco()
                conversacion_id = str(uuid4())
                self._sesiones[conversacion_id] = SesionConversacion(conversacion_id)
            else:
                conversacion_id = self.validar_id(conversacion_id)
                if conversacion_id not in self._sesiones:
                    raise ConversacionNoEncontrada(conversacion_id)
            sesion = self._sesiones[conversacion_id]
            return SesionConversacion(
                conversacion_id=sesion.conversacion_id,
                mensajes=[dict(mensaje) for mensaje in sesion.mensajes],
                contexto_pantalla=dict(sesion.contexto_pantalla),
                actualizada_en=sesion.actualizada_en,
                herramientas=dict(sesion.herramientas),
            )

    def confirmar_turno(
        self,
        conversacion_id: str,
        pregunta: str,
        respuesta: str,
        contexto_pantalla: dict[str, Any],
        herramientas: CacheHerramientas | None = None,
    ) -> None:
        """Guarda un turno completo; nunca deja una pregunta huérfana tras un fallo."""
        with self._candado:
            sesion = self._sesiones.get(self.validar_id(conversacion_id))
            if sesion is None:
                raise ConversacionNoEncontrada(conversacion_id)
            sesion.mensajes.extend((
                {"role": "user", "content": pregunta},
                {"role": "assistant", "content": respuesta},
            ))
            sesion.mensajes = sesion.mensajes[-self.max_mensajes:]
            sesion.contexto_pantalla = dict(contexto_pantalla)
            sesion.actualizada_en = time.monotonic()
            sesion.herramientas.update(herramientas or {})
            vigentes = sorted(
                ((clave, entrada) for clave, entrada in sesion.herramientas.items()
                 if entrada[0] > sesion.actualizada_en),
                key=lambda item: item[1][0],
                reverse=True,
            )
            sesion.herramientas = dict(vigentes[:12])

    def _purgar_caducadas(self) -> None:
        limite = time.monotonic() - self.ttl_segundos
        for identificador in [
            clave for clave, sesion in self._sesiones.items() if sesion.actualizada_en < limite
        ]:
            del self._sesiones[identificador]

    def _hacer_hueco(self) -> None:
        if len(self._sesiones) < self.max_sesiones:
            return
        mas_antigua = min(self._sesiones.values(), key=lambda sesion: sesion.actualizada_en)
        del self._sesiones[mas_antigua.conversacion_id]
