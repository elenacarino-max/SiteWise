"""Forma de las respuestas de la API (lo que reciben el frontend y el agente)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from sitewise.scoring.modelos import Evaluacion, TipoAprobacion

AVISO_ALCANCE = (
    "Evaluación orientativa a escala municipal. "
    "El modelo no garantiza la aptitud de una parcela concreta. "
    "El suelo cartografiado es superficie municipal registrada y no acredita parcelas disponibles, continuas o aptas. "
    "Las distancias son en línea recta y no acreditan trayectos ni accesos efectivos. "
    "Un mayor riesgo relativo indica más riesgo en este modelo. Las notas no son comparables entre actividades."
)


class Salud(BaseModel):
    estado: str  # "ok"
    datos_cargados: bool
    origen: str | None = None  # "csv" o "postgresql"
    valores_fichero: str | None = None  # "valores_app.csv" o "valores.csv" (solo con origen csv)
    municipios: int | None = None
    indicadores: int | None = None
    observaciones: int | None = None
    perfiles_version: str | None = None  # versión del modelo de perfiles cargado (null si no hay perfiles)
    detalle: str = ""


class Municipio(BaseModel):
    cod_ine: str
    nombre: str
    cod_provincia: str | None = None
    provincia: str | None = None
    ccaa: str | None = None
    superficie_km2: float | None = None
    lat: float | None = None
    lon: float | None = None


class ListaMunicipios(BaseModel):
    total: int  # cuántos cumplen el filtro (no solo los de esta página)
    limite: int
    desplazamiento: int
    municipios: list[Municipio]


class ValorIndicador(BaseModel):
    """Un indicador de un municipio, con su trazabilidad.

    `utilizable` dice si el dato sirve para calcular; si no, `motivo_no_utilizable` explica por qué.
    Un valor NUNCA se interpreta como 0 cuando falta: `valor` es null y el estado lo explica.
    """

    id_indicador: str
    nombre: str | None = None
    bloque: str | None = None
    tipo: str | None = None
    unidad: str | None = None
    limitaciones: str | None = None
    valor: float | None = None
    estado: str | None = None
    nivel_origen: str | None = None
    fecha_dato: str | None = None
    fuente_id: str | None = None
    fuente: str | None = None
    url_fuente: str | None = None
    naturaleza: str | None = None
    aproximado: bool = False
    # Valor estimado con los vecinos (agua subterránea, notebook 09): cómo se estimó y con qué distancias.
    estimado: bool = False
    metodo: str | None = None
    vecinos: int | None = None
    distancia_media_km: float | None = None
    distancia_maxima_km: float | None = None
    utilizable: bool = True
    motivo_no_utilizable: str | None = None


AVISO_PERFIL = (
    "El perfil describe a qué otros municipios se parece este (agrupación exploratoria). "
    "No es una nota de riesgo ni de atractivo y no dice si el municipio es adecuado para una actividad."
)


class PerfilMunicipio(BaseModel):
    """El perfil de un municipio según el clustering de Helen. Es descriptivo: no es una nota."""

    cluster: int
    nombre: str
    descripcion: str | None = None
    es_atipico: bool = False  # solo una pista: DBSCAN lo consideró ruido en una prueba inicial
    version_modelo: str | None = None
    aviso: str = AVISO_PERFIL


class DefinicionPerfil(BaseModel):
    cluster: int
    nombre: str
    descripcion: str | None = None
    n_municipios: int | None = None
    medianas: dict[str, float | None]  # mediana de cada variable en el perfil, p. ej. estres_hidrico_pct
    indices: dict[str, float | None] = {}  # índice medio del perfil (0-100): logistica, hidrica, conectividad
    version_modelo: str | None = None


class ListaPerfiles(BaseModel):
    perfiles: list[DefinicionPerfil]
    aviso: str = AVISO_PERFIL


class MunicipioSimilar(Municipio):
    distancia_km: float | None = None  # en línea recta desde el municipio consultado


class MunicipioCercano(Municipio):
    posicion: int  # 1 = el más próximo
    distancia_km: float | None = None  # en línea recta desde el municipio consultado


class RespuestaCercanos(BaseModel):
    municipio: Municipio
    cercanos: list[MunicipioCercano]
    criterio: str = "Los municipios geográficamente más próximos (distancia en línea recta), sin mirar el perfil."


class RespuestaSimilares(BaseModel):
    municipio: Municipio
    perfil: PerfilMunicipio
    total: int  # cuántos municipios similares hay con el filtro (no solo los de esta página)
    limite: int
    desplazamiento: int
    similares: list[MunicipioSimilar]
    criterio: str = "Mismo perfil, ordenados por distancia en línea recta."


class FichaMunicipio(BaseModel):
    municipio: Municipio
    perfil: PerfilMunicipio | None = None
    indicadores: list[ValorIndicador]
    aviso_alcance: str = AVISO_ALCANCE


class ResumenActividad(BaseModel):
    """Una actividad y el estado de sus reglas (para listarla antes de evaluar nada)."""

    actividad: str
    estado_reglas: str  # "aprobadas" solo si TODAS las reglas están firmadas; si no, "provisionales"
    n_reglas: int
    n_minimos: int
    n_puntuables: int
    n_aprobadas: int
    version_reglas: str
    tipo_aprobacion: TipoAprobacion | None = None


class ListaActividades(BaseModel):
    actividades: list[ResumenActividad]
    aviso: str = ""  # por ejemplo: todavía no hay reglas, o hay reglas provisionales


class RespuestaEvaluacion(BaseModel):
    """Evaluación de un municipio para una actividad: riesgo y atractivo por separado."""

    municipio: Municipio
    perfil: PerfilMunicipio | None = None
    evaluacion: Evaluacion
    aviso_alcance: str = AVISO_ALCANCE


class FilaResumen(BaseModel):
    """Una fila de la tabla comparativa: lo esencial de cada municipio, sin mezclar riesgo y atractivo."""

    cod_ine: str
    nombre: str
    riesgo_nota: float | None = None
    riesgo_estado: str
    riesgo_confianza: float = 0.0
    atractivo_nota: float | None = None
    atractivo_estado: str
    atractivo_confianza: float = 0.0
    cumple_minimos: str
    criticos_sin_datos: list[str] = []


class IndicadorComparado(BaseModel):
    """Un indicador de las reglas con el valor de cada municipio (clave = cod_ine).

    Si un municipio no tiene observación de ese indicador, su valor es null.
    """

    id_indicador: str
    nombre: str | None = None
    unidad: str | None = None
    uso: str  # riesgo | atractivo | contexto, según las reglas de la actividad
    valores: dict[str, ValorIndicador | None]


class RespuestaComparacion(BaseModel):
    actividad: str
    version_reglas: str
    reglas_provisionales: bool
    resumen: list[FilaResumen]
    indicadores: list[IndicadorComparado]
    evaluaciones: list[RespuestaEvaluacion]
    aviso_comparacion: str = (
        "Riesgo y atractivo se muestran por separado: no hay nota única ni un municipio 'ganador'."
    )
    aviso_alcance: str = AVISO_ALCANCE
    tipo_aprobacion: TipoAprobacion | None = None


class FilaMapa(BaseModel):
    """Un municipio con sus dos notas para una actividad. Pensada para pintar un mapa o una tabla."""

    cod_ine: str
    nombre: str
    provincia: str | None = None
    ccaa: str | None = None
    lat: float | None = None
    lon: float | None = None
    riesgo_nota: float | None = None
    riesgo_estado: str
    riesgo_confianza: float = 0.0
    atractivo_nota: float | None = None
    atractivo_estado: str
    atractivo_confianza: float = 0.0
    cumple_minimos: str
    apetito_estado: str | None = None
    criticos_sin_datos: list[str] = []


class FilaRanking(FilaMapa):
    posicion: int  # 1 = primero según el orden pedido


class RespuestaRanking(BaseModel):
    actividad: str
    ordenado_por: str  # atractivo | riesgo
    orden: str  # mejor_primero | peor_primero
    total: int  # filas paginables; el filtro de apetito permite incluir municipios sin nota
    sin_nota: int  # municipios de la vista sin nota en esa dimensión
    limite: int
    desplazamiento: int
    filas: list[FilaRanking]
    resumen_apetito: dict[str, int] | None = None
    version_reglas: str
    reglas_provisionales: bool
    aviso_comparacion: str = (
        "Se ordena por una sola dimensión cada vez: riesgo y atractivo no se mezclan en una nota única."
    )
    aviso_alcance: str = AVISO_ALCANCE
    tipo_aprobacion: TipoAprobacion | None = None


class RespuestaMapa(BaseModel):
    actividad: str
    total: int
    filas: list[FilaMapa]
    criterios: dict[str, list[str]] = Field(default_factory=dict)
    resumen_apetito: dict[str, int] | None = None
    version_reglas: str
    reglas_provisionales: bool
    aviso_alcance: str = AVISO_ALCANCE
    tipo_aprobacion: TipoAprobacion | None = None
