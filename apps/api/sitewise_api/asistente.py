"""Entrada web para el agente supervisado de SiteWise."""

import logging
import os
import time
from collections.abc import Callable
from threading import BoundedSemaphore, Lock
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from sitewise.db.repositorio import normalizar_nombre_municipal

from .apetito import ConsultaApetito, respuesta_apetito
from .cuotas_asistente import consumir_cuota
from .errores import ErrorApi
from .memoria_conversacion import AlmacenConversaciones, ConversacionNoEncontrada
from .servicio import Servicio

logger = logging.getLogger(__name__)
Codigo = Annotated[str, StringConstraints(pattern=r"^[0-9]{5}$")]
TextoPregunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


def datos_scoring(servicio: Servicio, cod_ine: str, actividad: str) -> dict:
    """Reúne la evaluación del motor y los indicadores que el informe necesita. No usa ningún modelo."""
    from sitewise.agent.analyzer import INDICADORES_RIESGO

    try:
        evaluacion = servicio.evaluar_con_reglas(cod_ine, actividad).model_dump(mode="json")
    except ErrorApi as exc:
        if exc.codigo != "actividad_no_encontrada":
            raise ValueError(exc.mensaje) from exc
        evaluacion = {"estado": "sin_scoring_sectorial", "cod_ine": cod_ine, "actividad": actividad}
    ficha = servicio.ficha(cod_ine)
    if ficha and "municipio" not in evaluacion:
        evaluacion["municipio"] = ficha.municipio.model_dump()
    if ficha is None and "municipio" not in evaluacion:
        raise ValueError("No se pudo verificar el municipio.")
    evaluacion["indicadores"] = [
        indicador.model_dump(exclude_none=True) for indicador in ficha.indicadores
        if indicador.id_indicador in INDICADORES_RIESGO or indicador.id_indicador in {
            "suelo_industrial_cartografiado_ha", "dist_recta_eje_autovia_km",
        }
    ] if ficha else []
    return evaluacion


def informe_sin_modelo(servicio: Servicio, codigos: list[str], actividad: str) -> str:
    """Redacta el informe solo con los datos del motor: no llama a Groq ni pasa por el supervisor."""
    try:
        from sitewise.agent.analyzer import SiteWiseAnalyzer
        from sitewise.common.writter import SALTO_DE_PAGINA
    except ImportError as exc:
        raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del informe.") from exc

    # El analista se usa solo como contenedor de fichas: sin cliente de Groq y sin índice RAG.
    analista = SiteWiseAnalyzer.__new__(SiteWiseAnalyzer)
    analista.codigos_ine_verificados = set(codigos)
    analista.consultar_scoring = lambda cod, act: datos_scoring(servicio, cod, act)
    analista.ultimos_datos_recuperados = []
    analista._alcances = set()
    analista._fichas_sin_scoring = {}
    analista._fichas_con_scoring = {}
    for cod in codigos:
        analista.tool_consultar_scoring(cod, actividad)
    texto = analista.respuesta_sin_scoring()
    if not texto and analista._fichas_con_scoring:
        fichas = list(analista._fichas_con_scoring.values())
        bloques = [ficha.redactar(incluir_riesgos=True) for ficha in fichas]
        if len(fichas) > 1:
            resumen = ["## Resumen comparativo", ""]
            for ficha in fichas:
                evaluacion = ficha.evaluacion

                def nota(dimension: str, evaluacion: dict = evaluacion) -> str:
                    valor = evaluacion[dimension]["nota"]
                    return "no evaluable" if valor is None else f"{valor}/100"

                resumen.append(
                    f"- {ficha.municipio} (INE {ficha.cod_ine}): riesgo relativo {nota('riesgo')}, "
                    f"atractivo relativo {nota('atractivo')}, "
                    f"mínimos: {evaluacion.get('cumple_minimos') or 'sin mínimos'}."
                )
            resumen += [
                "",
                (
                    "Las notas son relativas al conjunto de municipios y se leen por separado: "
                    "este informe no propone un ganador único. "
                    "Un mayor riesgo relativo indica más riesgo en este modelo."
                ),
            ]
            # El resumen comparte página con el primer municipio; cada uno de los demás empieza la suya.
            texto = "\n\n".join(("\n".join(resumen), bloques[0]))
            texto += "".join(f"\n\n{SALTO_DE_PAGINA}\n\n{bloque}" for bloque in bloques[1:])
        else:
            texto = bloques[0]
    if not texto:
        raise ErrorApi(502, "informe_no_disponible", "No se pudo obtener la evaluación de los municipios.")
    return texto


def pdf_con_ia() -> bool:
    """Devuelve True si se pide el flujo antiguo, con redacción del modelo y revisión del supervisor."""
    return os.getenv("SITEWISE_PDF_CON_IA", "").strip() == "1"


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
        max_turnos_analista: int = 3,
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
            from sitewise.agent.schemas import AlcanceEvaluacion
            from sitewise.agent.supervisor import ModeloSupervisorIncompatible, SiteWiseSupervisor
            from sitewise.rag.retriever import SiteWiseRetriever
        except ImportError as exc:
            logger.exception("Faltan dependencias del asistente al importar módulos.")
            raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del asistente.") from exc
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise ErrorApi(503, "asistente_no_configurado", "El asistente no tiene configurado Groq.")

        try:
            supervisor = SiteWiseSupervisor()
        except ModeloSupervisorIncompatible as exc:
            raise ErrorApi(503, "modelo_supervisor_incompatible", str(exc)) from exc

        if self.retriever is None:
            with self._candado_retriever:
                try:
                    if self.retriever is None:
                        self.retriever = SiteWiseRetriever()
                except (RuntimeError, OSError, ValueError) as exc:
                    logger.warning("No se pudo abrir el índice del asistente (%s).", type(exc).__name__)
                    raise ErrorApi(503, "indice_no_disponible", "El índice del asistente no está disponible.") from exc

        def resolver_municipio(
            nombre: str,
            provincia: str | None = None,
        ) -> dict:
            """Resuelve el código INE usando el catálogo municipal de SiteWise."""

            exactos = []
            nombre_normalizado = normalizar_nombre_municipal(nombre)
            for desplazamiento in range(0, 10000, 200):
                resultados = servicio.buscar(nombre, provincia, None, 200, desplazamiento)
                exactos.extend(
                    municipio for municipio in resultados.municipios
                    if normalizar_nombre_municipal(municipio.nombre) == nombre_normalizado
                )
                if desplazamiento + 200 >= resultados.total:
                    break

            if len(exactos) == 1:
                municipio = exactos[0]
                return {
                    "estado": "encontrado",
                    "cod_ine": municipio.cod_ine,
                    "nombre": municipio.nombre,
                    "provincia": municipio.provincia,
                }

            if len(exactos) > 1:
                return {
                    "estado": "ambiguo",
                    "candidatos": [
                        {
                            "cod_ine": m.cod_ine,
                            "nombre": m.nombre,
                            "provincia": m.provincia,
                        }
                        for m in exactos
                    ],
                }

            return {
                "estado": "no_encontrado",
                "mensaje": f"No se ha identificado exactamente '{nombre}'.",
            }

        def consultar_apetito(cod_ine: str, niveles: dict[str, int]) -> dict:
            try:
                return respuesta_apetito(servicio, cod_ine, niveles)
            except ErrorApi as exc:
                raise ValueError(exc.mensaje) from exc

        def reutilizar(clave: tuple[str, ...], consultar: Callable[[], dict]) -> dict:
            entrada = sesion.herramientas.get(clave)
            if entrada and entrada[0] > time.monotonic():
                return entrada[1]
            datos = consultar()
            if datos.get("estado") not in {"ambiguo", "no_encontrado"}:
                # TTL corto. Un reinicio o conversación nueva descarta esta caché.
                sesion.herramientas[clave] = (time.monotonic() + 300, datos)
            return datos

        def consultar_scoring(cod_ine: str, actividad: str) -> dict:
            return datos_scoring(servicio, cod_ine, actividad)

        try:
            analista = SiteWiseAnalyzer(
                retriever=self.retriever,
                consultar_apetito=consultar_apetito,
                consultar_scoring=lambda ine, actividad: reutilizar(
                    ("scoring", ine, actividad), lambda: consultar_scoring(ine, actividad),
                ),
                resolver_municipio=lambda nombre, provincia: reutilizar(
                    ("municipio", nombre.casefold().strip(), (provincia or "").casefold().strip()),
                    lambda: resolver_municipio(nombre, provincia),
                ),
            )
            contexto = peticion.contexto_para_agente(sesion.contexto_pantalla)
            actividades = servicio.reglas.actividades()
            if actividades:
                contexto += "\nIdentificadores de actividad con scoring en el catálogo actual: " + ", ".join(actividades)
            seleccion = dict.fromkeys([peticion.municipio, *peticion.comparados])
            for codigo in seleccion:
                municipio = servicio.municipio(codigo) if codigo else None
                if municipio:
                    analista.codigos_ine_verificados.add(municipio.cod_ine)
                    contexto += f"\nMunicipio de pantalla verificado: {municipio.nombre} ({municipio.cod_ine})"
            analista.client = analista.client.with_options(timeout=15, max_retries=0)
            if max_tokens_respuesta:
                analista.max_tokens_respuesta = max_tokens_respuesta
            supervisor.client = supervisor.client.with_options(timeout=15, max_retries=0)
            resultado = SiteWiseGraphOrchestrator(
                analista, supervisor, max_revisions=1,
                max_turnos_analista=max_turnos_analista, consultas_ine_adicionales=0,
            ).run(
                peticion.pregunta,
                conversation_history=sesion.mensajes,
                screen_context=contexto,
            )
        except Exception as exc:
            logger.error("Error en el asistente (%s).", type(exc).__name__)
            raise ErrorApi(502, "asistente_error", "No se pudo completar la consulta al asistente.") from exc
        texto = (resultado.get("agent_response") or "").strip()
        dictamen = resultado.get("judge_evaluation") or {}
        limite_supervisor = dictamen.get("codigo_fallo") == "limite_groq"
        if limite_supervisor or (not texto and resultado.get("fallo_analista") == "limite"):
            espera = dictamen.get("reintentar_en") if limite_supervisor else resultado.get("reintentar_en")
            instruccion = (
                "Espera 1 segundo" if espera == 1
                else f"Espera {espera} segundos" if espera
                else "Espera un poco"
            )
            raise ErrorApi(
                429, "limite_groq",
                (
                    "Groq alcanzó su límite durante la revisión de la respuesta. "
                    if limite_supervisor else "Groq alcanzó su límite de uso. "
                ) + f"{instruccion} y vuelve a intentarlo.",
                cabeceras={"Retry-After": str(espera)} if espera else None,
            )
        if dictamen.get("codigo_fallo") in {"json_validate_failed", "dictamen_invalido"}:
            raise ErrorApi(
                502, "dictamen_invalido",
                "Groq no devolvió un dictamen de revisión válido. Inténtalo de nuevo más tarde.",
            )
        if "generacion_incompleta" in {resultado.get("fallo_analista"), dictamen.get("codigo_fallo")}:
            raise ErrorApi(
                502, "generacion_incompleta", "La generación no terminó. No se publicaron conclusiones incompletas.",
            )
        if not texto:
            raise ErrorApi(502, "asistente_error", "El modelo no pudo responder. Inténtalo de nuevo.")
        ficha_sin_scoring = analista.respuesta_sin_scoring()
        sin_cobertura = ficha_sin_scoring or resultado.get("alcance") in {
            AlcanceEvaluacion.SIN_SCORING, AlcanceEvaluacion.MIXTO,
        }
        if sin_cobertura and (
            texto != ficha_sin_scoring
            or not resultado.get("requires_supervision")
            or not dictamen.get("aprobado")
        ):
            logger.warning("Publicación bloqueada: alcance=municipal_sin_scoring; motivo=respuesta_sin_garantia.")
            raise ErrorApi(502, "analisis_no_verificado", "No se pudo verificar la respuesta de alcance municipal.")
        if resultado.get("requires_supervision") and not resultado.get("is_approved"):
            raise ErrorApi(
                502,
                "analisis_no_verificado",
                "El supervisor no ha podido validar el análisis. "
                "No se mostrarán conclusiones sin verificar. "
                "Inténtalo de nuevo o concreta tu consulta.",
            )
        fallo_tecnico = resultado.get("fallo_analista") or (resultado.get("judge_evaluation") or {}).get("fallo_tecnico")
        self.conversaciones.confirmar_turno(
            sesion.conversacion_id,
            peticion.pregunta,
            texto,
            peticion.contexto_pantalla(),
            herramientas=sesion.herramientas,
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

        if pdf_con_ia():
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
            texto = respuesta.respuesta
        else:
            texto = informe_sin_modelo(servicio, [peticion.municipio], peticion.actividad)

        try:
            from sitewise.common.writter import ErrorExportacionPDF, SiteWiseReportWritter
        except ImportError as exc:
            raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del exportador PDF.") from exc

        try:
            writter = SiteWiseReportWritter()
            pdf_bytes = writter.generar_pdf_bytes(
                contenido_informe=texto,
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

        if pdf_con_ia():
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
                    max_turnos_analista=6,
                )
            finally:
                self.candado.release()
            texto = respuesta.respuesta
        else:
            texto = informe_sin_modelo(servicio, list(peticion.municipios), peticion.actividad)

        try:
            from sitewise.common.writter import ErrorExportacionPDF, SiteWiseReportWritter
        except ImportError as exc:
            raise ErrorApi(503, "asistente_no_configurado", "Faltan las dependencias del exportador PDF.") from exc

        try:
            writter = SiteWiseReportWritter()
            pdf_bytes = writter.generar_pdf_bytes(
                contenido_informe=texto,
                titulo=f"Informe comparativo: {' vs '.join(nombres)}",
                subtitulo=f"Actividad analizada: {peticion.actividad}",
            )
        except ErrorExportacionPDF as exc:
            raise ErrorApi(500, "error_pdf", str(exc)) from exc

        nombre_fichero = f"comparativa_{'_'.join(peticion.municipios)}_{peticion.actividad}.pdf"
        return pdf_bytes, nombre_fichero
