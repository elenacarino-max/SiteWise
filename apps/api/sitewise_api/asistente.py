"""Entrada web para el agente supervisado de SiteWise."""

import logging
import os
from threading import Lock
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from .apetito import ConsultaApetito, respuesta_apetito
from .cuotas_asistente import consumir_cuota
from .errores import ErrorApi
from .servicio import Servicio

logger = logging.getLogger(__name__)
Codigo = Annotated[str, StringConstraints(pattern=r"^[0-9]{5}$")]
TextoPregunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class PeticionAsistente(BaseModel):
    pregunta: TextoPregunta
    municipio: Codigo | None = None
    comparados: list[Codigo] = Field(default_factory=list, max_length=3)
    actividad: str | None = Field(default=None, max_length=80, pattern=r"^[a-z0-9_]+$")
    apetito: ConsultaApetito | None = None

    def consulta(self) -> str:
        contexto = []
        if self.municipio:
            contexto.append(f"Municipio seleccionado (INE): {self.municipio}")
        if self.comparados:
            contexto.append(f"Municipios comparados (INE): {', '.join(self.comparados)}")
        if self.actividad:
            contexto.append(f"Actividad elegida: {self.actividad}")
        if self.apetito and any(self.apetito.niveles().values()):
            contexto.append(f"Niveles de apetito configurados (0 = desactivado): {self.apetito.niveles()}")
        return "\n".join([self.pregunta, *contexto])


class RespuestaAsistente(BaseModel):
    respuesta: str
    aprobada: bool
    revisiones: int
    aviso: str | None = None


class AsistenteWeb:
    def __init__(self):
        self.retriever = None
        self.candado = Lock()

    def responder(self, peticion: PeticionAsistente, servicio: Servicio) -> RespuestaAsistente:
        if not self.candado.acquire(blocking=False):
            raise ErrorApi(429, "asistente_ocupado", "El asistente está atendiendo otra consulta. Inténtalo de nuevo.")
        try:
            consumir_cuota()
            return self._responder(peticion, servicio)
        finally:
            self.candado.release()

    def _responder(self, peticion: PeticionAsistente, servicio: Servicio) -> RespuestaAsistente:
        try:
            from sitewise.agent.agent_graph import SiteWiseGraphOrchestrator
            from sitewise.agent.analyzer import SiteWiseAnalyzer
            from sitewise.agent.supervisor import SiteWiseSupervisor
            from sitewise.rag.retriever import SiteWiseRetriever
        except ImportError as exc:
            logger.exception("Faltan dependencias del asistente al importar módulos.")
            raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del asistente.") from exc
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise ErrorApi(503, "asistente_no_configurado", "El asistente no tiene configurado Groq.")

        if self.retriever is None:
            try:
                self.retriever = SiteWiseRetriever()
            except (RuntimeError, OSError, ValueError) as exc:
                logger.warning("No se pudo abrir el índice del asistente (%s).", type(exc).__name__)
                raise ErrorApi(503, "indice_no_disponible", "El índice del asistente no está disponible.") from exc

        def consultar_apetito(cod_ine: str, niveles: dict[str, int]) -> dict:
            try:
                return respuesta_apetito(servicio, cod_ine, niveles)
            except ErrorApi as exc:
                raise ValueError(exc.mensaje) from exc

        def consultar_scoring(cod_ine: str, actividad: str) -> dict:
            try:
                return servicio.evaluar_con_reglas(cod_ine, actividad).model_dump(mode="json")
            except ErrorApi as exc:
                raise ValueError(exc.mensaje) from exc

        try:
            analista = SiteWiseAnalyzer(
                retriever=self.retriever, consultar_apetito=consultar_apetito,
                consultar_scoring=consultar_scoring,
            )
            supervisor = SiteWiseSupervisor()
            analista.client = analista.client.with_options(timeout=15, max_retries=0)
            supervisor.client = supervisor.client.with_options(timeout=15, max_retries=0)
            resultado = SiteWiseGraphOrchestrator(
                analista, supervisor, max_turnos_analista=2, consultas_ine_adicionales=0,
            ).run(peticion.consulta())
        except Exception as exc:
            logger.error("Error en el asistente (%s).", type(exc).__name__)
            raise ErrorApi(502, "asistente_error", "No se pudo completar la consulta al asistente.") from exc
        texto = (resultado.get("agent_response") or "").strip()
        if not texto and resultado.get("fallo_analista") == "limite":
            raise ErrorApi(429, "limite_groq", "Groq alcanzó su límite de uso. Espera un minuto y vuelve a intentarlo.")
        if not texto:
            raise ErrorApi(502, "asistente_error", "El modelo no pudo responder. Inténtalo de nuevo.")
        fallo_tecnico = resultado.get("fallo_analista") or (resultado.get("judge_evaluation") or {}).get("fallo_tecnico")
        return RespuestaAsistente(
            respuesta=texto, aprobada=resultado["is_approved"], revisiones=resultado["revision_count"],
            aviso="La revisión automática quedó incompleta por un problema con el modelo." if fallo_tecnico else None,
        )
