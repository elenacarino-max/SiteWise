"""Entrada web para el agente supervisado de SiteWise."""

import logging
import os
from threading import BoundedSemaphore, Lock
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from .apetito import ConsultaApetito, respuesta_apetito
from .cuotas_asistente import consumir_cuota
from .errores import ErrorApi
from .memoria_conversacion import AlmacenConversaciones, ConversacionNoEncontrada
from .servicio import Servicio

logger = logging.getLogger(__name__)
Codigo = Annotated[str, StringConstraints(pattern=r"^[0-9]{5}$")]
TextoPregunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class PeticionAsistente(BaseModel):
    conversacion_id: str | None = Field(
        default=None,
        min_length=36,
        max_length=36,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    )
    pregunta: TextoPregunta
    municipio: Codigo | None = None
    comparados: list[Codigo] = Field(default_factory=list, max_length=3)
    actividad: str | None = Field(default=None, max_length=80, pattern=r"^[a-z0-9_]+$")
    apetito: ConsultaApetito | None = None

    def contexto_pantalla(self) -> dict:
        return {
            "municipio": self.municipio,
            "comparados": list(self.comparados),
            "actividad": self.actividad,
            "apetito": self.apetito.niveles() if self.apetito else {},
        }

    def contexto_para_agente(self, contexto_anterior: dict | None = None) -> str:
        contexto = []
        if self.municipio:
            contexto.append(f"Municipio seleccionado (INE): {self.municipio}")
        if self.comparados:
            contexto.append(f"Municipios comparados (INE): {', '.join(self.comparados)}")
        if self.actividad:
            contexto.append(f"Actividad elegida: {self.actividad}")
        if self.apetito and any(self.apetito.niveles().values()):
            contexto.append(f"Niveles de apetito configurados (0 = desactivado): {self.apetito.niveles()}")
        if not contexto:
            contexto.append("No hay selección activa en la interfaz.")
        if contexto_anterior and contexto_anterior != self.contexto_pantalla():
            contexto.append(
                "La selección de la interfaz ha cambiado desde el turno anterior. "
                "Si contradice lo acordado en el chat, solicita confirmación."
            )
        return "\n".join(contexto)

    def consulta(self) -> str:
        """Contrato legado útil para diagnósticos y clientes antiguos."""
        return f"{self.pregunta}\n{self.contexto_para_agente()}"


class RespuestaAsistente(BaseModel):
    conversacion_id: str
    respuesta: str
    aprobada: bool
    revisiones: int
    aviso: str | None = None


class PeticionInformePDF(BaseModel):
    municipio: Codigo
    actividad: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    apetito: ConsultaApetito | None = None

    def consulta(self) -> str:
        from sitewise.agent.prompts import INFORME_MUNICIPAL_PROMPT_TEMPLATE

        extra_apetito = ""
        if self.apetito and any(self.apetito.niveles().values()):
            extra_apetito = (
                f", así como la compatibilidad de apetito de riesgo (`consultar_apetito_sitewise`) "
                f"con niveles {self.apetito.niveles()}"
            )
        return INFORME_MUNICIPAL_PROMPT_TEMPLATE.format(
            cod_ine=self.municipio,
            actividad=self.actividad,
            extra_apetito=extra_apetito,
        )


class PeticionInformeComparativoPDF(BaseModel):
    municipios: list[Codigo] = Field(min_length=2, max_length=3)
    actividad: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    apetito: ConsultaApetito | None = None

    def consulta(self) -> str:
        from sitewise.agent.prompts import INFORME_COMPARATIVO_PROMPT_TEMPLATE

        extra_apetito = ""
        if self.apetito and any(self.apetito.niveles().values()):
            extra_apetito = (
                f", así como la compatibilidad de apetito de riesgo (`consultar_apetito_sitewise`) "
                f"con niveles {self.apetito.niveles()}"
            )
        return INFORME_COMPARATIVO_PROMPT_TEMPLATE.format(
            codigos_ine=", ".join(self.municipios),
            actividad=self.actividad,
            extra_apetito=extra_apetito,
        )


class AsistenteWeb:
    def __init__(self):
        self.retriever = None
        concurrencia = max(1, min(int(os.getenv("SITEWISE_ASISTENTE_CONCURRENCIA", "2")), 8))
        self.candado = BoundedSemaphore(concurrencia)
        self._candado_retriever = Lock()
        self.conversaciones = AlmacenConversaciones()

    def responder(self, peticion: PeticionAsistente, servicio: Servicio) -> RespuestaAsistente:
        if not self.candado.acquire(blocking=False):
            raise ErrorApi(429, "asistente_ocupado", "El asistente está atendiendo otra consulta. Inténtalo de nuevo.")
        try:
            consumir_cuota()
            return self._responder(peticion, servicio)
        finally:
            self.candado.release()

    def _responder(
        self, peticion: PeticionAsistente, servicio: Servicio, max_tokens_respuesta: int | None = None,
    ) -> RespuestaAsistente:
        try:
            sesion = self.conversaciones.abrir(peticion.conversacion_id)
        except (ConversacionNoEncontrada, ValueError) as exc:
            raise ErrorApi(
                404,
                "conversacion_no_encontrada",
                "La conversación ya no está disponible. Inicia una nueva conversación.",
            ) from exc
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
            with self._candado_retriever:
                try:
                    if self.retriever is None:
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
            if max_tokens_respuesta:
                analista.max_tokens_respuesta = max_tokens_respuesta
            supervisor.client = supervisor.client.with_options(timeout=15, max_retries=0)
            resultado = SiteWiseGraphOrchestrator(
                analista, supervisor, max_turnos_analista=3, consultas_ine_adicionales=0,
            ).run(
                peticion.pregunta,
                conversation_history=sesion.mensajes,
                screen_context=peticion.contexto_para_agente(sesion.contexto_pantalla),
            )
        except Exception as exc:
            logger.error("Error en el asistente (%s).", type(exc).__name__)
            raise ErrorApi(502, "asistente_error", "No se pudo completar la consulta al asistente.") from exc
        texto = (resultado.get("agent_response") or "").strip()
        if not texto and resultado.get("fallo_analista") == "limite":
            espera = resultado.get("reintentar_en")
            instruccion = (
                "Espera 1 segundo" if espera == 1
                else f"Espera {espera} segundos" if espera
                else "Espera un poco"
            )
            raise ErrorApi(
                429, "limite_groq", f"Groq alcanzó su límite de uso. {instruccion} y vuelve a intentarlo.",
                cabeceras={"Retry-After": str(espera)} if espera else None,
            )
        if not texto:
            raise ErrorApi(502, "asistente_error", "El modelo no pudo responder. Inténtalo de nuevo.")
        fallo_tecnico = resultado.get("fallo_analista") or (resultado.get("judge_evaluation") or {}).get("fallo_tecnico")
        self.conversaciones.confirmar_turno(
            sesion.conversacion_id,
            peticion.pregunta,
            texto,
            peticion.contexto_pantalla(),
        )
        sin_supervision = not resultado.get("requires_supervision", False)
        return RespuestaAsistente(
            conversacion_id=sesion.conversacion_id,
            respuesta=texto, aprobada=resultado["is_approved"], revisiones=resultado["revision_count"],
            aviso=(
                "La revisión automática quedó incompleta por un problema con el modelo."
                if fallo_tecnico else
                "Respuesta sin revisión factual."
                if sin_supervision else None
            ),
        )

    def generar_informe_pdf(self, peticion: PeticionInformePDF, servicio: Servicio) -> tuple[bytes, str]:
        municipio = servicio.municipio(peticion.municipio)
        if municipio is None:
            raise ErrorApi(404, "municipio_no_encontrado", f"No existe el municipio '{peticion.municipio}'.")
        if not servicio.existe_actividad(peticion.actividad):
            raise ErrorApi(404, "actividad_no_encontrada", f"No hay reglas para la actividad '{peticion.actividad}'.")

        if not self.candado.acquire(blocking=False):
            raise ErrorApi(429, "asistente_ocupado", "El asistente está atendiendo otra consulta. Inténtalo de nuevo.")
        try:
            consumir_cuota()
            respuesta = self._responder(
                PeticionAsistente(
                    pregunta=peticion.consulta(),
                    municipio=peticion.municipio,
                    actividad=peticion.actividad,
                    apetito=peticion.apetito,
                ),
                servicio,
                max_tokens_respuesta=2000,
            )
        finally:
            self.candado.release()

        try:
            from sitewise.common.writter import ErrorExportacionPDF, SiteWiseReportWritter
        except ImportError as exc:
            raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del exportador PDF.") from exc

        try:
            writter = SiteWiseReportWritter()
            pdf_bytes = writter.generar_pdf_bytes(
                contenido_informe=respuesta.respuesta,
                titulo=f"Informe de emplazamiento: {municipio.nombre} ({peticion.municipio})",
                subtitulo=f"Actividad analizada: {peticion.actividad} | Provincia: {municipio.provincia}",
            )
        except ErrorExportacionPDF as exc:
            raise ErrorApi(500, "error_pdf", str(exc)) from exc

        nombre_fichero = f"informe_{peticion.municipio}_{peticion.actividad}.pdf"
        return pdf_bytes, nombre_fichero

    def generar_informe_comparativo_pdf(
        self, peticion: PeticionInformeComparativoPDF, servicio: Servicio
    ) -> tuple[bytes, str]:
        if len(set(peticion.municipios)) != len(peticion.municipios):
            raise ErrorApi(400, "comparacion_invalida", "No se puede repetir un municipio en la comparación.")

        nombres = []
        for cod in peticion.municipios:
            mun = servicio.municipio(cod)
            if mun is None:
                raise ErrorApi(404, "municipio_no_encontrado", f"No existe el municipio '{cod}'.")
            nombres.append(f"{mun.nombre} ({cod})")

        if not servicio.existe_actividad(peticion.actividad):
            raise ErrorApi(404, "actividad_no_encontrada", f"No hay reglas para la actividad '{peticion.actividad}'.")

        if not self.candado.acquire(blocking=False):
            raise ErrorApi(429, "asistente_ocupado", "El asistente está atendiendo otra consulta. Inténtalo de nuevo.")
        try:
            consumir_cuota()
            respuesta = self._responder(
                PeticionAsistente(
                    pregunta=peticion.consulta(),
                    comparados=peticion.municipios,
                    actividad=peticion.actividad,
                    apetito=peticion.apetito,
                ),
                servicio,
                max_tokens_respuesta=3000,
            )
        finally:
            self.candado.release()

        try:
            from sitewise.common.writter import ErrorExportacionPDF, SiteWiseReportWritter
        except ImportError as exc:
            raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del exportador PDF.") from exc

        try:
            writter = SiteWiseReportWritter()
            pdf_bytes = writter.generar_pdf_bytes(
                contenido_informe=respuesta.respuesta,
                titulo=f"Informe comparativo: {' vs '.join(nombres)}",
                subtitulo=f"Actividad analizada: {peticion.actividad}",
            )
        except ErrorExportacionPDF as exc:
            raise ErrorApi(500, "error_pdf", str(exc)) from exc

        nombre_fichero = f"comparativa_{'_'.join(peticion.municipios)}_{peticion.actividad}.pdf"
        return pdf_bytes, nombre_fichero
