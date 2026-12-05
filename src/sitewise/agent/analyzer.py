"""
Módulo analyzer.py: Agente de análisis municipal para recomendación de emplazamientos
y evaluación de riesgos de SiteWise con Groq, RAG y soporte para feedback del supervisor.
"""

import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import load_dotenv
from groq import Groq, RateLimitError
from pydantic import ValidationError

from sitewise.agent.contexto import abreviar, limitar_fragmentos
from sitewise.agent.groq_errores import (
    GeneracionIncompleta,
    comprobar_generacion,
    segundos_reintento,
)
from sitewise.agent.prompts import (
    ANALYST_FEEDBACK_HISTORY_TEMPLATE,
    ANALYST_FEEDBACK_TEMPLATE,
    ANALYST_SYSTEM_PROMPT,
    CONVERSATION_CONTEXT_TEMPLATE,
)
from sitewise.agent.schemas import (
    AGENT_TOOLS_SCHEMA,
    AlcanceEvaluacion,
    BuscarMunicipiosSchema,
    ConsultarApetitoSchema,
    ConsultarMetodologiaSchema,
    ConsultarMunicipioPorINESchema,
    ConsultarScoringSchema,
    ResolverMunicipioSchema,
)

if TYPE_CHECKING:
    from sitewise.rag.retriever import SiteWiseRetriever

load_dotenv()
logger = logging.getLogger(__name__)
NOTA_SUELO_CARTOGRAFIADO = (
    "Las hectáreas de suelo industrial de esta ficha son superficie cartografiada en el catálogo. "
    "La ficha no informa de suelo libre, disponibilidad de parcelas ni aptitud urbanística."
)
INDICADORES_RIESGO = {
    "estres_hidrico_pct": "Estrés hídrico",
    "agotamiento_hidrico_pct": "Agotamiento hídrico",
    "agua_subterranea_mal_estado_cuantitativo_pct": "Acuíferos: mal estado cuantitativo",
    "agua_subterranea_mal_estado_quimico_pct": "Acuíferos: mal estado químico",
    "siniestros_forestales_100km2_2006_2015": "Incendios EGIF: tasa por 100 km²",
    "incendios_ge1ha_registrados_2002_2021_n": "Incendios Civio de al menos 1 ha",
    "eventos_cnih_2000_2023_n": "Eventos extremos registrados por CNIH",
    "jrc_t100_area_positiva_pct": "Huella municipal de inundación modelizada JRC T100",
}
LIMITE_SALIDA_ANALISTA = 700


@dataclass(frozen=True)
class FichaSinScoring:
    municipio: str
    cod_ine: str
    actividad: str
    indicadores: tuple[str, ...]

    def redactar(self) -> str:
        actividad = self.actividad.replace("_", " ")
        indicadores = "\n".join(f"- {indicador}" for indicador in self.indicadores)
        return (
            f"**{self.municipio} (INE {self.cod_ine})**\n\n"
            f"SiteWise no dispone de una evaluación específica para la actividad «{actividad}».\n\n"
            f"**Indicadores municipales de SiteWise**\n\n{indicadores}\n\n"
            "Estos datos describen el municipio. No acreditan la disponibilidad de parcelas, "
            "el suministro de agua ni la aptitud para esa actividad. Las distancias en línea recta "
            "no acreditan accesos efectivos."
        )


@dataclass(frozen=True)
class FichaConScoring:
    municipio: str
    cod_ine: str
    actividad: str
    evaluacion: dict[str, Any]
    aviso_alcance: str
    riesgos: tuple[str, ...]

    def cautelas(self) -> list[str]:
        lineas = []
        tipo = self.evaluacion.get("tipo_aprobacion")
        if tipo == "aprobadas_internamente":
            lineas.append("Criterios preliminares aprobados por el equipo, pendientes de calibración sectorial externa.")
        elif tipo == "firmadas_piloto":
            lineas.append("Reglas firmadas del piloto.")
        elif self.evaluacion.get("reglas_provisionales"):
            lineas.append("Evaluación con reglas provisionales.")
        lagunas = [
            f"{dato['nombre']} ({dato['motivo']})" for dato in self.evaluacion.get("indicadores_criticos", [])
            if dato["estado"] != "utilizable"
        ]
        if lagunas:
            lineas.append(f"Valoración no concluyente en estos aspectos críticos: {', '.join(lagunas)}.")
        if verificaciones := self.evaluacion.get("verificaciones_pendientes"):
            coberturas = ", ".join(f"{d} {self.evaluacion[d]['confianza']:.1%}" for d in ("atractivo", "riesgo"))
            lineas.append(f"Cobertura ponderada: {coberturas}.")
            lineas.append(verificaciones)
        return lineas

    def redactar(self, *, incluir_riesgos: bool) -> str:
        lineas = [f"**{self.municipio} (INE {self.cod_ine}) — {self.actividad.replace('_', ' ')}**"]
        for dimension in ("riesgo", "atractivo"):
            nota = self.evaluacion[dimension]
            valor = nota["nota"]
            texto = f"{valor}/100 ({nota['estado']})" if valor is not None else nota["estado"]
            lineas.append(f"- {dimension.capitalize()} relativo: {texto}. {nota['motivo']}".rstrip())
        if estado := self.evaluacion.get("cumple_minimos"):
            lineas.append(f"- Cumplimiento de mínimos: {estado}. {self.evaluacion.get('motivo_minimos', '')}".rstrip())
        for minimo in self.evaluacion.get("minimos", []):
            nombre = minimo["id_indicador"].replace("_", " ")
            unidad = minimo["unidad"]
            if minimo["operador"] is not None and minimo["umbral"] is not None:
                requisito = f" ({minimo['operador']} {_numero(minimo['umbral'], 2)} {unidad})"
            else:
                requisito = ""
            valor = minimo["valor"]
            dato = ("sin dato utilizable para el mínimo" if minimo["estado"] == "no_evaluable" or valor is None
                    else f"{_numero(valor, 2)} {unidad}".strip())
            if minimo["aproximado"]:
                dato += " (aproximado)"
            aviso = minimo["aviso"] or minimo["motivo"]
            lineas.append(f"  - {nombre}{requisito}: {dato}, {minimo['estado']}. {aviso}".rstrip())
        lineas.extend(f"- {cautela}" for cautela in self.cautelas())
        if incluir_riesgos and self.riesgos:
            lineas.extend(("", "**Riesgos del municipio**", *(f"- {riesgo}" for riesgo in self.riesgos)))
        lineas.extend(("", self.aviso_alcance))
        return "\n".join(lineas).strip()


def _numero(valor: Any, decimales: int = 1) -> str:
    """Redondea una cifra para mostrarla. Un valor entero no lleva decimales y un texto se deja como está.

    Entre 0 y 1 se usan dos decimales para no convertir un valor pequeño en 0.
    """
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return str(valor)
    if decimales == 1 and 0 < abs(valor) < 1:
        decimales = 2
    texto = f"{valor:.{decimales}f}"
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    return "0" if texto == "-0" else texto


def _resumir_indicadores(indicadores: list[dict[str, Any]], nombres: dict[str, str]) -> list[str]:
    por_id = {dato["id_indicador"]: dato for dato in indicadores}
    resumen = []
    for codigo, nombre in nombres.items():
        dato = por_id.get(codigo, {})
        valor = dato.get("valor")
        procedencia = ", ".join(filter(None, (dato.get("fuente_id"), dato.get("fecha_dato"))))
        if valor is None or not dato.get("utilizable"):
            motivo = dato.get("motivo_no_utilizable") or "sin dato utilizable"
            descripcion = f"no evaluable ({motivo})"
        else:
            descripcion = f"{_numero(valor)} {dato.get('unidad') or ''}".rstrip()
            if dato.get("estimado"):
                descripcion += " (estimado)"
            elif dato.get("aproximado"):
                descripcion += " (aproximado)"
        resumen.append(f"{nombre}: {descripcion}" + (f" [{procedencia}]" if procedencia else ""))
    return resumen


class ErrorModeloAnalista(RuntimeError):
    def __init__(self, causa: Exception):
        self.codigo = "limite" if isinstance(causa, RateLimitError) else "error"
        if isinstance(causa, GeneracionIncompleta):
            self.codigo = "generacion_incompleta"
        self.reintentar_en = segundos_reintento(causa) if isinstance(causa, RateLimitError) else None
        super().__init__("El modelo analista no pudo responder.")


def _mensajes_para_modelo(messages: list[Any]) -> list[Any]:
    indices = [
        i for i, mensaje in enumerate(messages)
        if isinstance(mensaje, dict) and mensaje["role"] == "tool"
    ]
    fragmentos = limitar_fragmentos([messages[i]["content"] for i in indices], 3200)
    salida = messages.copy()
    for indice, fragmento in zip(indices, fragmentos):
        salida[indice] = {**messages[indice], "content": fragmento or "Evidencia abreviada."}
    return salida


class SiteWiseAnalyzer:
    """Agente analista experto en recomendación de emplazamientos empresariales y evaluación de riesgos."""

    SYSTEM_PROMPT = ANALYST_SYSTEM_PROMPT

    def __init__(
        self,
        model_name: str | None = None,
        retriever: "SiteWiseRetriever | None" = None,
        consultar_apetito: Callable[[str, dict[str, int]], dict] | None = None,
        consultar_scoring: Callable[[str, str], dict] | None = None,
        resolver_municipio: Callable[[str, str | None], dict] | None = None,
    ):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = model_name or os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        self.consultar_apetito = consultar_apetito
        self.consultar_scoring = consultar_scoring
        self.resolver_municipio = resolver_municipio
        self.codigos_ine_verificados: set[str] = set()
        if retriever is not None:
            self.retriever = retriever
        else:
            from sitewise.rag.retriever import SiteWiseRetriever

            self.retriever = SiteWiseRetriever()
        self.ultimos_datos_recuperados: list[str] = []
        self._alcances: set[AlcanceEvaluacion] = set()
        self._fichas_sin_scoring: dict[tuple[str, str], FichaSinScoring] = {}
        self._fichas_con_scoring: dict[tuple[str, str], FichaConScoring] = {}

    def respuesta_sin_scoring(self) -> str | None:
        """Compone la salida cuando alguna combinación carece de scoring sectorial."""
        if not self._fichas_sin_scoring:
            return None
        municipios_con_perfil = {ficha.cod_ine for ficha in self._fichas_sin_scoring.values()}
        bloques = [
            ficha.redactar(incluir_riesgos=ficha.cod_ine not in municipios_con_perfil)
            for ficha in self._fichas_con_scoring.values()
        ]
        bloques.extend(ficha.redactar() for ficha in self._fichas_sin_scoring.values())
        return "\n\n".join(bloques)

    def _respuesta_sectorial_verificada(self) -> str | None:
        fichas = list(self._fichas_con_scoring.values())
        if len(fichas) > 1 or any(
            any(dato["estado"] == "no_evaluable" for dato in ficha.evaluacion.get("indicadores_criticos", []))
            or (ficha.evaluacion.get("minimos") and ficha.evaluacion.get("cumple_minimos") != "cumple")
            for ficha in fichas
        ):
            return "\n\n".join(ficha.redactar(incluir_riesgos=True) for ficha in fichas)
        return None

    def _anadir_cautelas_sectoriales(self, texto: str) -> str:
        ficha = next(iter(self._fichas_con_scoring.values()), None)
        if texto and ficha and ficha.evaluacion.get("verificaciones_pendientes"):
            return "\n\n".join((texto, " ".join(ficha.cautelas()), ficha.aviso_alcance))
        return texto

    @property
    def alcance(self) -> AlcanceEvaluacion:
        if self._alcances.issuperset({AlcanceEvaluacion.SECTORIAL, AlcanceEvaluacion.SIN_SCORING}):
            return AlcanceEvaluacion.MIXTO
        for alcance in (
            AlcanceEvaluacion.SECTORIAL, AlcanceEvaluacion.SIN_SCORING,
            AlcanceEvaluacion.ACLARACION, AlcanceEvaluacion.NO_VERIFICABLE,
        ):
            if alcance in self._alcances:
                return alcance
        return AlcanceEvaluacion.GENERAL

    def tool_buscar_municipios(
        self,
        query: str,
        k: int = 4,
        min_suelo_industrial_ha: float = 0.0,
        max_estres_hidrico_pct: float = 100.0,
        provincia: str | None = None,
        ccaa: str | None = None,
        cluster: str | None = None,
    ) -> str:
        """Busca fichas municipales detalladas en SiteWise por semántica y filtros combinados."""
        k_seguro = min(max(1, k), 3)
        resultados = self.retriever.buscar(
            query=query,
            k=k_seguro,
            source_type="ficha_municipal",
            min_suelo_industrial_ha=min_suelo_industrial_ha if min_suelo_industrial_ha > 0 else None,
            max_estres_hidrico_pct=max_estres_hidrico_pct if max_estres_hidrico_pct < 100 else None,
            provincia=provincia if provincia else None,
            ccaa=ccaa if ccaa else None,
            cluster=cluster if cluster else None,
        )

        if not resultados:
            return "No se han encontrado municipios que cumplan con todos los criterios especificados."

        salida = []
        for i, res in enumerate(resultados, 1):
            meta = res["metadata"]
            cod_ine = str(meta.get("cod_ine", ""))
            if len(cod_ine) == 5 and cod_ine.isascii() and cod_ine.isdigit() and meta.get("nombre"):
                self.codigos_ine_verificados.add(cod_ine)
            contenido = f"{res['content']}\n{NOTA_SUELO_CARTOGRAFIADO}"
            bloque = (
                f"--- Resultado {i} ---\n"
                f"Municipio: {meta.get('nombre')} (INE: {meta.get('cod_ine')}, {meta.get('provincia')}, {meta.get('ccaa')})\n"
                f"Puntuación de similitud: {res['distance_score']}\n"
                f"{contenido}\n"
            )
            salida.append(bloque)
            self.ultimos_datos_recuperados.append(bloque)

        return "\n".join(salida)

    def _formatear_historial_feedback(
        self,
        feedback_history: list[str] | None = None,
        feedback_supervisor: str | None = None,
    ) -> str | None:
        if feedback_history:
            bloques = [
                f"--- Ronda {idx} ---\n{item.strip()}"
                for idx, item in enumerate(feedback_history, start=1)
                if item and item.strip()
            ]
            if bloques:
                return ANALYST_FEEDBACK_HISTORY_TEMPLATE.format(
                    historial_formateado="\n\n".join(bloques)
                )

        if feedback_supervisor and feedback_supervisor.strip():
            return ANALYST_FEEDBACK_TEMPLATE.format(feedback=feedback_supervisor.strip())

        return None

    def tool_resolver_municipio(
        self,
        nombre: str,
        provincia: str | None = None,
    ) -> str:
        """Obtiene el código INE verificado desde el catálogo municipal."""

        consulta = ResolverMunicipioSchema(
            nombre=nombre,
            provincia=provincia,
        )

        if self.resolver_municipio is None:
            return "Error: el catálogo municipal no está conectado."

        try:
            resultado = self.resolver_municipio(
                consulta.nombre,
                consulta.provincia,
            )
        except Exception:  # noqa: BLE001 - La herramienta informa de fallos del catálogo sin revelar detalles.
            logger.warning("No se pudo resolver el municipio en el catálogo.")
            return "Error: no se pudo consultar el catálogo municipal."

        if resultado.get("estado") == "encontrado":
            codigo = resultado.get("cod_ine")
            if not isinstance(codigo, str) or not (
                len(codigo) == 5 and codigo.isascii() and codigo.isdigit() and resultado.get("nombre")
            ):
                return "Error: el catálogo no devolvió una identificación municipal válida."
            self.codigos_ine_verificados.add(codigo)
        elif resultado.get("estado") in {"ambiguo", "no_encontrado"}:
            self._alcances.add(AlcanceEvaluacion.ACLARACION)

        evidencia = "Fuente: catálogo municipal de SiteWise\n" + json.dumps(resultado, ensure_ascii=False)
        self.ultimos_datos_recuperados.append(evidencia)
        return evidencia

    def tool_consultar_municipio_ine(self, cod_ine: str) -> str:
        """Recupera la ficha completa y exacta de un municipio dado su código INE."""
        if cod_ine not in self.codigos_ine_verificados:
            return self._rechazar_ine(cod_ine)

        ficha = self.retriever.buscar_municipio_por_ine(cod_ine)
        if not ficha:
            self._alcances.add(AlcanceEvaluacion.NO_VERIFICABLE)
            return f"No se encontró ningún municipio con el código INE '{cod_ine}'."

        contenido = f"{ficha['content']}\n{NOTA_SUELO_CARTOGRAFIADO}"
        evidencia = f"--- Ficha Municipal Exacta (INE {cod_ine}) ---\n{contenido}"
        self.ultimos_datos_recuperados.append(evidencia)
        return evidencia

    def tool_consultar_metodologia(self, query: str) -> str:
        """Consulta la documentación técnica, fuentes y metodologías de SiteWise."""
        resultados = self.retriever.buscar_documentacion(query=query, k=2)
        if not resultados:
            return "No se ha encontrado documentación técnica relacionada."

        salida = []
        for res in resultados:
            bloque = f"Fuente: {res['metadata'].get('source')}\n{res['content']}\n"
            salida.append(bloque)
            self.ultimos_datos_recuperados.append(res["content"])

        return "\n---\n".join(salida)

    def tool_consultar_apetito(self, cod_ine: str, **niveles: int) -> str:
        """Recupera de la API la evaluación determinista de la tolerancia."""
        if cod_ine not in self.codigos_ine_verificados:
            return self._rechazar_ine(cod_ine)

        consulta = ConsultarApetitoSchema(cod_ine=cod_ine, **niveles)
        base = os.environ.get("API_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
        niveles_validados = consulta.model_dump(exclude={"cod_ine"})
        parametros = urlencode(niveles_validados)
        ruta = f"/municipios/{consulta.cod_ine}/apetito?{parametros}"
        try:
            if self.consultar_apetito is not None:
                datos = self.consultar_apetito(consulta.cod_ine, niveles_validados)
            else:
                with urlopen(base + ruta, timeout=8) as respuesta:
                    datos = json.load(respuesta)
        except (URLError, TimeoutError, ValueError):
            return "No se pudo consultar la API de apetito. La compatibilidad queda sin verificar."
        fuente = f"Fuente: API SiteWise {ruta}\n{json.dumps(datos, ensure_ascii=False)}"
        self.ultimos_datos_recuperados.append(fuente)
        return fuente

    def tool_consultar_scoring(self, cod_ine: str, actividad: str) -> str:
        """Lee la evaluación del motor y conserva sus motivos y cautelas."""
        if cod_ine not in self.codigos_ine_verificados:
            return self._rechazar_ine(cod_ine)

        consulta = ConsultarScoringSchema(cod_ine=cod_ine, actividad=actividad)
        ruta = f"/municipios/{consulta.cod_ine}/evaluacion/{consulta.actividad}"
        try:
            if self.consultar_scoring is not None:
                datos = self.consultar_scoring(consulta.cod_ine, consulta.actividad)
            else:
                base = os.environ.get("API_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
                with urlopen(base + ruta, timeout=8) as respuesta:
                    datos = json.load(respuesta)

            if datos.get("estado") == "sin_scoring_sectorial":
                resumen = {
                    "estado": "sin_scoring_sectorial",
                    "municipio": datos["municipio"]["nombre"],
                    "cod_ine": consulta.cod_ine,
                    "actividad": consulta.actividad,
                    "alcance": "Sin evaluación para esta actividad. Los indicadores describen el municipio.",
                    "perfil_territorial": _resumir_indicadores(datos["indicadores"], {
                        "suelo_industrial_cartografiado_ha": "Superficie industrial cartografiada (sin verificar disponibilidad)",
                        "dist_recta_eje_autovia_km": "Distancia en línea recta al eje de autovía",
                    }),
                    "riesgos_ambientales": _resumir_indicadores(datos["indicadores"], INDICADORES_RIESGO),
                }
                if (
                    datos.get("cod_ine") != consulta.cod_ine
                    or datos.get("actividad") != consulta.actividad
                    or datos["municipio"].get("cod_ine") != consulta.cod_ine
                ):
                    raise ValueError("Identidad municipal o actividad incoherente.")
                self._fichas_sin_scoring[(consulta.cod_ine, consulta.actividad)] = FichaSinScoring(
                    resumen["municipio"], consulta.cod_ine, consulta.actividad,
                    tuple(resumen["perfil_territorial"] + resumen["riesgos_ambientales"]),
                )
                return self._registrar_scoring(ruta, resumen)

            evaluacion = datos["evaluacion"].copy()
            # La revisión necesita las notas y su explicación, sin repetir el desglose de cada peso.
            for dimension in ("riesgo", "atractivo"):
                evaluacion[dimension] = {
                    campo: evaluacion[dimension][campo]
                    for campo in ("nota", "estado", "confianza", "motivo")
                }
            resumen = {
                "municipio": datos["municipio"]["nombre"],
                "evaluacion": evaluacion,
                "aviso_alcance": datos["aviso_alcance"],
            }
            if "indicadores" in datos:
                resumen["riesgos_ambientales"] = _resumir_indicadores(datos["indicadores"], INDICADORES_RIESGO)
            if (
                datos["municipio"].get("cod_ine", consulta.cod_ine) != consulta.cod_ine
                or evaluacion.get("cod_ine", consulta.cod_ine) != consulta.cod_ine
                or evaluacion.get("actividad", consulta.actividad) != consulta.actividad
            ):
                raise ValueError("Identidad municipal o actividad incoherente.")
            canonica = evaluacion.get("actividad_canonica") or consulta.actividad
            self._fichas_con_scoring[(consulta.cod_ine, canonica)] = FichaConScoring(
                resumen["municipio"], consulta.cod_ine, canonica, evaluacion,
                resumen["aviso_alcance"], tuple(resumen.get("riesgos_ambientales", [])),
            )
        except (URLError, TimeoutError, ValueError, KeyError, TypeError):
            self._alcances.add(AlcanceEvaluacion.NO_VERIFICABLE)
            return "No se pudo obtener el scoring de la API. Comprueba el municipio y la actividad."

        return self._registrar_scoring(ruta, resumen)

    def _registrar_scoring(self, ruta: str, resumen: dict) -> str:
        self._alcances.add(
            AlcanceEvaluacion.SIN_SCORING if resumen.get("estado") == "sin_scoring_sectorial"
            else AlcanceEvaluacion.SECTORIAL
        )
        fuente = (
            f"Fuente: API SiteWise {ruta}\n"
            f"{json.dumps(resumen, ensure_ascii=False, separators=(',', ':'))}"
        )
        self.ultimos_datos_recuperados.append(fuente)
        return fuente

    def _rechazar_ine(self, cod_ine: str) -> str:
        self._alcances.add(AlcanceEvaluacion.NO_VERIFICABLE)
        aviso = (
            f"Error: el código INE {cod_ine} no está verificado y no se consultaron sus datos. "
            "Usa resolver_municipio_sitewise con el nombre indicado por el usuario."
        )
        self.ultimos_datos_recuperados.append(aviso)
        return aviso

    @property
    def available_tools(self):
        return {
            "buscar_municipios_sitewise": self.tool_buscar_municipios,
            "consultar_municipio_ine": self.tool_consultar_municipio_ine,
            "consultar_metodologia_sitewise": self.tool_consultar_metodologia,
            "consultar_apetito_sitewise": self.tool_consultar_apetito,
            "consultar_scoring_sitewise": self.tool_consultar_scoring,
            "resolver_municipio_sitewise": self.tool_resolver_municipio,
        }

    @property
    def tools_schema(self):
        return AGENT_TOOLS_SCHEMA

    def ejecutar(
        self,
        user_prompt: str,
        feedback_supervisor: str | None = None,
        feedback_history: list[str] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
        screen_context: str = "Sin contexto de pantalla seleccionado.",
        max_turns: int = 5,
        max_ine_consults: int = 2,
    ) -> tuple[str, list[str]]:
        """
        Ejecuta la consulta del usuario.
        Devuelve una tupla (respuesta_texto, lista_de_datos_recuperados_crudos).
        """
        self.ultimos_datos_recuperados = []
        self._alcances.clear()
        self._fichas_sin_scoring.clear()
        self._fichas_con_scoring.clear()

        messages: list[dict[str, Any]] = [{"role": "system", "content": self.SYSTEM_PROMPT}]
        messages.append({
            "role": "system",
            "content": CONVERSATION_CONTEXT_TEMPLATE.format(screen_context=screen_context),
        })
        historial_valido = [
            mensaje for mensaje in conversation_history or []
            if mensaje.get("role") in {"user", "assistant"} and mensaje.get("content")
        ][-4:]
        for mensaje in historial_valido:
            limite = 360 if mensaje["role"] == "user" else 180
            messages.append({
                "role": mensaje["role"],
                "content": abreviar(mensaje["content"], limite, conservar_final=True),
            })
        messages.append({"role": "user", "content": user_prompt})

        bloque_feedback = self._formatear_historial_feedback(
            feedback_history=feedback_history,
            feedback_supervisor=feedback_supervisor,
        )
        if bloque_feedback:
            messages.append({
                "role": "user",
                "content": abreviar(bloque_feedback, 1100, conservar_final=True),
            })

        turn = 0
        opciones = {"reasoning_effort": "low"} if self.model.startswith("openai/gpt-oss-") else {}
        ine_consults = 0
        reintentos_disponibles = 2
        espera_disponible = 24

        def completar(**parametros: Any) -> Any:
            nonlocal reintentos_disponibles, espera_disponible
            while True:
                try:
                    return self.client.chat.completions.create(**parametros)
                except RateLimitError as exc:
                    espera = segundos_reintento(exc)
                    if not reintentos_disponibles or espera is None or espera > min(20, espera_disponible):
                        raise
                    reintentos_disponibles -= 1
                    espera_disponible -= espera
                    logger.info("Cuota transitoria de Groq. Reintento en %d segundos.", espera)
                    time.sleep(espera)

        while turn < max_turns:
            try:
                response = completar(
                    model=self.model,
                    messages=_mensajes_para_modelo(messages),
                    tools=self.tools_schema,
                    tool_choice="auto",
                    temperature=0.1,
                    max_completion_tokens=getattr(self, "max_tokens_respuesta", LIMITE_SALIDA_ANALISTA),
                    **opciones,
                )
                comprobar_generacion(
                    response, componente="analista", limite=getattr(self, "max_tokens_respuesta", LIMITE_SALIDA_ANALISTA),
                    admite_herramientas=bool(response.choices and response.choices[0].message.tool_calls),
                )
            except Exception as e:
                logger.warning("Groq analista: fallo de tipo %s; HTTP %s.", type(e).__name__, getattr(e, "status_code", None))
                raise ErrorModeloAnalista(e) from e

            response_message = response.choices[0].message
            messages.append(response_message)

            tool_calls = response_message.tool_calls or []
            if not tool_calls:
                docs_unicos = list(dict.fromkeys(self.ultimos_datos_recuperados))
                verificada = self.respuesta_sin_scoring() or self._respuesta_sectorial_verificada()
                return verificada or self._anadir_cautelas_sectoriales(response_message.content or ""), docs_unicos

            solo_ine = all(
                tc.function.name == "consultar_municipio_ine" for tc in tool_calls
            )

            for tool_call in tool_calls:
                function_name = tool_call.function.name
                tool_output = ""

                try:
                    raw_args = json.loads(tool_call.function.arguments)

                    if function_name == "resolver_municipio_sitewise":
                        validated_args = ResolverMunicipioSchema(**raw_args).model_dump()
                    elif function_name == "buscar_municipios_sitewise":
                        validated_args = BuscarMunicipiosSchema(**raw_args).model_dump()
                    elif function_name == "consultar_municipio_ine":
                        validated_args = ConsultarMunicipioPorINESchema(**raw_args).model_dump()
                    elif function_name == "consultar_metodologia_sitewise":
                        validated_args = ConsultarMetodologiaSchema(**raw_args).model_dump()
                    elif function_name == "consultar_apetito_sitewise":
                        validated_args = ConsultarApetitoSchema(**raw_args).model_dump()
                    elif function_name == "consultar_scoring_sitewise":
                        validated_args = ConsultarScoringSchema(**raw_args).model_dump()
                    else:
                        validated_args = raw_args

                except (json.JSONDecodeError, ValidationError, TypeError):
                    tool_output = "Error: argumentos de herramienta no válidos."
                    validated_args = {}

                if function_name in self.available_tools and not tool_output.startswith("Error:"):
                    try:
                        tool_to_call = self.available_tools[function_name]
                        tool_output = tool_to_call(**validated_args)
                    except Exception as te:  # noqa: BLE001
                        logger.error("Herramienta %s: fallo de tipo %s.", function_name, type(te).__name__)
                        tool_output = f"Error al ejecutar {function_name}."
                elif not tool_output.startswith("Error:"):
                    tool_output = "Error: herramienta no disponible."

                if tool_output.startswith("Error:"):
                    self._alcances.add(AlcanceEvaluacion.NO_VERIFICABLE)

                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": tool_output,
                })

            if solo_ine and ine_consults < max_ine_consults:
                ine_consults += 1
            else:
                turn += 1

        docs_unicos = list(dict.fromkeys(self.ultimos_datos_recuperados))
        if respuesta_verificada := self.respuesta_sin_scoring() or self._respuesta_sectorial_verificada():
            return respuesta_verificada, docs_unicos

        if docs_unicos:
            logger.warning(
                "Se alcanzó el límite de %d turnos; forzando redacción final sin herramientas con datos recuperados.",
                max_turns,
            )
            messages.append({
                "role": "user",
                "content": (
                    "Se ha alcanzado el límite de pasos de búsqueda. Con los datos reales ya recuperados "
                    "en esta conversación, redacta ahora la respuesta final completa, estructurada y contrastada "
                    "sin solicitar más herramientas."
                ),
            })
            try:
                final_response = completar(
                    model=self.model,
                    messages=_mensajes_para_modelo(messages),
                    temperature=0.1,
                    max_completion_tokens=getattr(self, "max_tokens_respuesta", LIMITE_SALIDA_ANALISTA),
                    **opciones,
                )
                comprobar_generacion(
                    final_response, componente="analista_cierre", limite=getattr(self, "max_tokens_respuesta", LIMITE_SALIDA_ANALISTA),
                )
                final_msg = final_response.choices[0].message
                return self._anadir_cautelas_sectoriales(final_msg.content or ""), docs_unicos
            except Exception as fe:
                logger.warning("Groq analista, redacción final: fallo de tipo %s.", type(fe).__name__)
                raise ErrorModeloAnalista(fe) from fe

        logger.warning("Se alcanzó el límite máximo de %d turnos sin completar la respuesta.", max_turns)
        return (
            (
                "No pude verificar los datos necesarios para responder. "
                "Si estás comparando municipios, indica sus nombres y el indicador que quieres comparar."
            ),
            docs_unicos,
        )


SiteWiseAgentDirect = SiteWiseAnalyzer


if __name__ == "__main__":
    print("\n--- TEST AGENTE ANALIZADOR ---")
    agente = SiteWiseAnalyzer()
    pregunta = (
        "Quiero montar una planta de producción industrial en Bizkaia que requiere al menos 15 ha de suelo "
        "y buena conexión por autovía. Evalúa los riesgos hídricos y ambientales."
    )
    respuesta, docs = agente.ejecutar(pregunta)
    print("\n" + "=" * 80)
    print("RESPUESTA:\n", respuesta)
    print("=" * 80)
    print(f"Total fragmentos recuperados para supervisión: {len(docs)}")
