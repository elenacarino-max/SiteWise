"""
Módulo schemas.py: Punto central de contratos de datos y esquemas del sistema de agentes.

Incluye:
1. Esquemas Pydantic para argumentos de herramientas (Tools).
2. Esquema Pydantic estructurado para el veredicto del Supervisor (LLM Judge).
3. Esquema TypedDict para el estado compartido en el grafo (LangGraph).
4. Catálogo estructurado de especificaciones de herramientas para Function Calling.
"""

from enum import StrEnum
from typing import Any, TypedDict

from pydantic import BaseModel, ConfigDict, Field

# ==============================================================================
# 1. ESQUEMAS DE ENTRADA PARA LAS HERRAMIENTAS (TOOLS)
# ==============================================================================


class BuscarMunicipiosSchema(BaseModel):
    """Parámetros de búsqueda semántica e híbrida de municipios."""

    query: str = Field(
        ...,
        min_length=2,
        description="Descripción o consulta sobre el perfil del municipio o actividad económica buscada.",
    )
    k: int = Field(
        4,
        ge=1,
        le=6,
        description="Número de municipios a recuperar (por defecto 4, máximo 6).",
    )
    min_suelo_industrial_ha: float = Field(
        0.0,
        ge=0.0,
        description="Mínimo de hectáreas industriales cartografiadas (>= 0), sin verificar disponibilidad.",
    )
    max_estres_hidrico_pct: float = Field(
        100.0,
        ge=0.0,
        le=100.0,
        description=(
            "Porcentaje máximo de estrés hídrico tolerado (0 a 100). "
            "Si se reduce por debajo de 100, solo se devuelven municipios con dato de estrés hídrico registrado."
        ),
    )
    provincia: str | None = Field(
        None,
        description="Nombre opcional de la provincia (ej. 'Bizkaia', 'Madrid', 'Zaragoza').",
    )
    ccaa: str | None = Field(
        None,
        description="Nombre opcional de la Comunidad Autónoma (ej. 'País Vasco', 'Aragón', 'Navarra').",
    )
    cluster: str | None = Field(
        None,
        description="Identificador de clúster (p. ej. '0') o nombre exacto del perfil territorial.",
    )


class ConsultarMunicipioPorINESchema(BaseModel):
    """Parámetros para recuperar una ficha municipal exacta por código INE."""

    cod_ine: str = Field(
        ...,
        pattern=r"^\d{5}$",
        description="Código INE exacto de 5 dígitos del municipio a consultar (ej. '48083', '28079').",
    )


class ResolverMunicipioSchema(BaseModel):
    """Identifica un municipio por su nombre usando el catálogo de SiteWise."""

    nombre: str = Field(
        ...,
        min_length=2,
        max_length=150,
        description="Nombre del municipio indicado por el usuario.",
    )

    provincia: str | None = Field(
        default=None,
        max_length=150,
        description="Provincia para distinguir municipios con nombres iguales.",
    )


class ConsultarMetodologiaSchema(BaseModel):
    """Parámetros para consultar manuales y gobernanza de SiteWise."""

    query: str = Field(
        ...,
        min_length=2,
        description="Pregunta sobre la metodología de cálculo, fuentes o gobernanza del dataset de SiteWise.",
    )


class ConsultarApetitoSchema(ConsultarMunicipioPorINESchema):
    """Niveles elegidos por el usuario: 0 desactiva el bloque, 1 a 5 indican tolerancia."""

    hidrico: int = Field(0, ge=0, le=5)
    natural: int = Field(0, ge=0, le=5)
    logistico: int = Field(0, ge=0, le=5)
    digital: int = Field(0, ge=0, le=5)
    socioeconomico: int = Field(0, ge=0, le=5)


class ConsultarScoringSchema(ConsultarMunicipioPorINESchema):
    """Identifica una evaluación del motor de SiteWise."""

    actividad: str = Field(
        ...,
        pattern=r"^[a-z0-9][a-z0-9_-]{0,79}$",
        description="Identificador de actividad de SiteWise, por ejemplo 'centro_logistico'.",
    )


# ==============================================================================
# 2. ESQUEMA DE EVALUACIÓN Y AUDITORÍA DEL SUPERVISOR (LLM JUDGE)
# ==============================================================================


class DictamenGroq(BaseModel):
    """Campos que debe devolver el supervisor en su salida estructurada."""

    model_config = ConfigDict(extra="forbid", strict=True)

    aprobado: bool = Field(
        ...,
        description="True si la recomendación es sólida, fiel a los datos y analiza riesgos; False si contiene alucinaciones o deficiencias graves.",
    )
    puntuacion_calidad: int = Field(
        ...,
        ge=1,
        le=5,
        description="Puntuación global del 1 al 5 sobre la calidad y rigurosidad del análisis.",
    )
    datos_contrastados: bool = Field(
        ...,
        description="True si los datos numéricos citados (ha, km, % paro, etc.) coinciden con los datos reales devueltos por el sistema y no fueron inventados.",
    )
    analisis_riesgos_adecuado: bool = Field(
        ...,
        description="True si se analizan explícitamente los riesgos (hídrico, calidad de acuíferos, incendios, eventos extremos CNIH).",
    )
    analisis_logistica_adecuado: bool = Field(
        ...,
        description="True si se valora la distancia a autovía, terminales de mercancías (TTM) o conectividad.",
    )
    feedback_mejora: str = Field(
        ...,
        description="Explicación detallada de los puntos fuertes y de las correcciones necesarias que el agente debe corregir si aprobado es False.",
    )


class JudgeEvaluation(DictamenGroq):
    """Dictamen interno, con el estado técnico determinado por la aplicación."""

    fallo_tecnico: bool = False
    codigo_fallo: str | None = None
    reintentar_en: int | None = None


# ==============================================================================
# 3. ESQUEMA DEL ESTADO DEL GRAFO (LANGGRAPH STATE)
# ==============================================================================


class AlcanceEvaluacion(StrEnum):
    SECTORIAL = "evaluacion_sectorial"
    SIN_SCORING = "municipal_sin_scoring"
    MIXTO = "cobertura_mixta"
    ACLARACION = "aclaracion"
    NO_VERIFICABLE = "no_verificable"
    GENERAL = "general"


class SiteWiseGraphState(TypedDict):
    """Estado compartido en el grafo multi-agente supervisado."""

    user_query: str
    conversation_history: list[dict[str, str]]
    screen_context: str
    agent_response: str
    context_docs: list[str]
    judge_evaluation: dict[str, Any] | None
    feedback_history: list[str]
    revision_count: int
    is_approved: bool
    fallo_analista: str | None
    reintentar_en: int | None
    requires_supervision: bool
    alcance: AlcanceEvaluacion
    final_output: str


# ==============================================================================
# 4. ESPECIFICACIÓN JSON SCHEMA PARA FUNCTION CALLING (API DE MODELOS)
# ==============================================================================

AGENT_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "consultar_scoring_sitewise",
            "description": (
                "Consulta las notas de riesgo y atractivo del motor de SiteWise para un municipio "
                "y una actividad, junto con su cobertura, mínimos y estado de las reglas."
            ),
            "parameters": ConsultarScoringSchema.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "resolver_municipio_sitewise",
            "description": (
                "Busca un municipio por su nombre en el catálogo oficial "
                "de SiteWise y devuelve su código INE verificado. "
                "Debe utilizarse antes de consultar scoring, apetito o "
                "fichas municipales cuando el usuario proporciona un nombre "
                "en lugar de un código INE verificado."
            ),
            "parameters": ResolverMunicipioSchema.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "consultar_apetito_sitewise",
            "description": (
                "Consulta a la API el resultado y los umbrales de apetito para un municipio. "
                "Usa los niveles elegidos por el usuario: 0 desactivado y 1 a 5 de muy bajo a muy alto."
            ),
            "parameters": ConsultarApetitoSchema.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "buscar_municipios_sitewise",
            "description": (
                "Busca fichas municipales mediante semántica y filtros de suelo industrial "
                "cartografiado, estrés hídrico, provincia, CCAA o clúster."
            ),
            "parameters": BuscarMunicipiosSchema.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "consultar_municipio_ine",
            "description": "Recupera la ficha detallada de un municipio mediante su código INE exacto de 5 dígitos.",
            "parameters": ConsultarMunicipioPorINESchema.model_json_schema(),
        },
    },
    {
        "type": "function",
        "function": {
            "name": "consultar_metodologia_sitewise",
            "description": "Consulta la documentación técnica, manuales y gobernanza del proyecto SiteWise.",
            "parameters": ConsultarMetodologiaSchema.model_json_schema(),
        },
    },
]
