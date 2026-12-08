"""Une el repositorio de datos con las respuestas de la API.

No guarda ningún dato de una petición entre una llamada y otra: así varias peticiones a la vez
no se pisan (el problema que tenía el estado compartido del analista del agente).
"""

from __future__ import annotations

import threading
from collections import Counter
from functools import cached_property

from sitewise.db.repositorio import RepositorioCSV, sin_acentos
from sitewise.scoring.apetito import FiltroApetito, cargar_reglas_apetito
from sitewise.scoring.calidad import es_aproximado, motivo_no_utilizable
from sitewise.scoring.motor import MotorPuntuacion
from sitewise.scoring.normalizacion import Normalizador
from sitewise.scoring.reglas import ConjuntoReglas

from .errores import ErrorApi
from .schemas import (
    DefinicionPerfil,
    FichaMunicipio,
    FilaMapa,
    FilaRanking,
    FilaResumen,
    IndicadorComparado,
    ListaActividades,
    ListaMunicipios,
    ListaPerfiles,
    Municipio,
    MunicipioCercano,
    MunicipioSimilar,
    PerfilMunicipio,
    RespuestaCercanos,
    RespuestaComparacion,
    RespuestaEvaluacion,
    RespuestaMapa,
    RespuestaRanking,
    RespuestaSimilares,
    ResumenActividad,
    Salud,
    ValorIndicador,
)


class Servicio:
    def __init__(self, repositorio: RepositorioCSV, reglas: ConjuntoReglas | None = None):
        self.repo = repositorio
        self.reglas = reglas or ConjuntoReglas([])
        # El normalizador aprende UNA vez cómo se reparten los valores en España (tarda unos
        # segundos con los datos reales). Después no cambia: las peticiones solo lo leen.
        self.motor = MotorPuntuacion(self.reglas, Normalizador(repositorio.valores))
        # Evaluar los 8.132 municipios tarda un rato: lo hago UNA vez por actividad y guardo el resultado.
        # Las reglas no cambian mientras la API está arrancada, así que la caché no se queda vieja.
        self._cache_actividades: dict[str, list[FilaMapa]] = {}
        self._candado_cache = threading.Lock()

    @cached_property
    def apetito(self) -> FiltroApetito:
        reglas = cargar_reglas_apetito()
        valores = self.repo.valores
        ids = {regla.id_indicador for regla in reglas}
        filas = valores.loc[valores["id_indicador"].isin(ids)]
        columnas = ["cod_ine", "id_indicador", "valor", "estado", "nivel_origen"]
        registros = filas.reindex(columns=columnas)
        registros = registros.astype(object).where(registros.notna(), None)
        return FiltroApetito(reglas, registros.itertuples(index=False, name=None))

    def filtrar_apetito(self, filas, niveles, vista):
        if not niveles or not any(niveles.values()):
            return filas, None
        resumen = Counter()
        salida = []
        for fila in filas:
            estado, _ = self.apetito.evaluar(fila.cod_ine, niveles)
            if fila.cumple_minimos == "no_cumple":
                grupo = "no_cumple_minimos"
            elif estado == "fuera_de_tolerancia":
                grupo = estado
            elif fila.cumple_minimos == "no_evaluable" or estado == "no_evaluable":
                grupo = "no_evaluable"
            else:
                grupo = estado
            resumen[grupo] += 1
            if (vista == "todos" or vista == grupo or
                vista == "compatibles" and grupo in {"compatible", "compatible_con_cautelas"}):
                salida.append(fila.model_copy(update={"apetito_estado": estado}))
        return salida, dict(resumen)

    def salud(self) -> Salud:
        info = self.repo.info()
        return Salud(
            estado="ok",
            datos_cargados=True,
            origen=info["origen"],
            valores_fichero=info.get("valores_fichero"),
            municipios=info["municipios"],
            indicadores=info["indicadores"],
            observaciones=info["observaciones"],
            perfiles_version=info.get("perfiles_version"),
        )

    def buscar(self, q, provincia, ccaa, limite: int, desplazamiento: int) -> ListaMunicipios:
        total, pagina = self.repo.buscar_municipios(q, provincia, ccaa, limite, desplazamiento)
        return ListaMunicipios(
            total=total,
            limite=limite,
            desplazamiento=desplazamiento,
            municipios=[Municipio(**m) for m in pagina],
        )

    def municipio(self, cod_ine: str) -> Municipio | None:
        datos = self.repo.municipio(cod_ine)
        return Municipio(**datos) if datos else None

    def ficha(self, cod_ine: str) -> FichaMunicipio | None:
        municipio = self.municipio(cod_ine)
        if municipio is None:
            return None
        indicadores = [self._valor_indicador(d) for d in self.repo.detalle_indicadores(cod_ine)]
        return FichaMunicipio(municipio=municipio, perfil=self.perfil(cod_ine), indicadores=indicadores)

    # --------------------------------------------------------------------- perfiles

    def perfil(self, cod_ine: str) -> PerfilMunicipio | None:
        datos = self.repo.perfil(cod_ine)
        return PerfilMunicipio(**datos) if datos else None

    def perfiles(self) -> ListaPerfiles:
        return ListaPerfiles(perfiles=[DefinicionPerfil(**d) for d in self.repo.definiciones_perfiles()])

    def similares(self, cod_ine, provincia, ccaa, limite: int, desplazamiento: int) -> RespuestaSimilares | None:
        """Municipios con el mismo perfil. None si el municipio no tiene perfil."""
        perfil = self.perfil(cod_ine)
        if perfil is None:
            return None
        total, pagina = self.repo.similares(cod_ine, provincia, ccaa, limite, desplazamiento)
        return RespuestaSimilares(
            municipio=self.municipio(cod_ine),
            perfil=perfil,
            total=total,
            limite=limite,
            desplazamiento=desplazamiento,
            similares=[MunicipioSimilar(**m) for m in pagina],
        )

    def cercanos(self, cod_ine) -> RespuestaCercanos | None:
        """Los municipios más próximos. None si no hay datos de cercanos para ese municipio."""
        datos = self.repo.cercanos(cod_ine)
        if datos is None:
            return None
        return RespuestaCercanos(
            municipio=self.municipio(cod_ine),
            cercanos=[MunicipioCercano(**m) for m in datos],
        )

    @staticmethod
    def _valor_indicador(d: dict) -> ValorIndicador:
        """Convierte una fila del repositorio en un valor con su trazabilidad y su utilizabilidad."""
        motivo = motivo_no_utilizable(d["valor"], d["estado"], d["nivel_origen"])
        return ValorIndicador(
            **d,
            aproximado=es_aproximado(d["estado"], d["nivel_origen"]),
            utilizable=motivo is None,
            motivo_no_utilizable=motivo,
        )

    # ------------------------------------------------------------------ actividades

    def existe_actividad(self, actividad: str) -> bool:
        return self.reglas.existe(actividad)

    def actividades(self) -> ListaActividades:
        resumenes = [ResumenActividad(**self.reglas.resumen(a)) for a in self.reglas.actividades()]
        if not resumenes:
            aviso = "Todavía no hay reglas de actividad cargadas: las aprueba el equipo."
        elif any(r.estado_reglas == "provisionales" for r in resumenes):
            aviso = "Hay reglas provisionales (sin aprobar): los resultados no son definitivos."
        else:
            aviso = ""
        return ListaActividades(actividades=resumenes, aviso=aviso)

    def evaluar(self, cod_ine: str, actividad: str) -> RespuestaEvaluacion | None:
        """Evalúa un municipio para una actividad. None si el municipio no existe.

        Quien llama debe comprobar antes que la actividad existe (`existe_actividad`).
        """
        municipio = self.municipio(cod_ine)
        if municipio is None:
            return None
        evaluacion = self.motor.evaluar(cod_ine, actividad, self.repo.observaciones(cod_ine))
        return RespuestaEvaluacion(municipio=municipio, perfil=self.perfil(cod_ine), evaluacion=evaluacion)

    def evaluar_con_reglas(self, cod_ine: str, actividad: str) -> RespuestaEvaluacion:
        """Punto de entrada común para la ruta de evaluación y el asistente web."""
        if self.municipio(cod_ine) is None:
            raise ErrorApi(404, "municipio_no_encontrado", f"No existe el municipio '{cod_ine}'.")
        if not self.existe_actividad(actividad):
            raise ErrorApi(404, "actividad_no_encontrada", f"No hay reglas para la actividad '{actividad}'.")
        evaluacion = self.evaluar(cod_ine, actividad)
        assert evaluacion is not None
        return evaluacion

    def comparar(self, codigos: list[str], actividad: str) -> RespuestaComparacion:
        """Compara varios municipios (ya validados) para una actividad, en el orden pedido.

        Quien llama debe comprobar antes que los municipios y la actividad existen.
        """
        evaluaciones = [self.evaluar(cod, actividad) for cod in codigos]
        resumen = [
            FilaResumen(
                cod_ine=e.municipio.cod_ine,
                nombre=e.municipio.nombre,
                riesgo_nota=e.evaluacion.riesgo.nota,
                riesgo_estado=e.evaluacion.riesgo.estado,
                riesgo_confianza=e.evaluacion.riesgo.confianza,
                atractivo_nota=e.evaluacion.atractivo.nota,
                atractivo_estado=e.evaluacion.atractivo.estado,
                atractivo_confianza=e.evaluacion.atractivo.confianza,
                cumple_minimos=e.evaluacion.cumple_minimos.value,
                criticos_sin_datos=e.evaluacion.criticos_sin_datos,
            )
            for e in evaluaciones
        ]

        # Tabla indicador a indicador: solo los que usan las reglas de la actividad.
        detalle = {
            cod: {d["id_indicador"]: self._valor_indicador(d) for d in self.repo.detalle_indicadores(cod)}
            for cod in codigos
        }
        indicadores: list[IndicadorComparado] = []
        vistos: set[str] = set()
        for regla in self.reglas.de(actividad):
            if regla.id_indicador in vistos:
                continue
            vistos.add(regla.id_indicador)
            valores = {cod: detalle[cod].get(regla.id_indicador) for cod in codigos}
            ejemplo = next((v for v in valores.values() if v is not None), None)
            indicadores.append(IndicadorComparado(
                id_indicador=regla.id_indicador,
                nombre=ejemplo.nombre if ejemplo else None,
                unidad=(ejemplo.unidad if ejemplo else None) or regla.unidad or None,
                uso=regla.uso,
                valores=valores,
            ))

        primera = evaluaciones[0].evaluacion
        return RespuestaComparacion(
            actividad=actividad,
            version_reglas=primera.version_reglas,
            reglas_provisionales=primera.reglas_provisionales,
            tipo_aprobacion=primera.tipo_aprobacion,
            resumen=resumen,
            indicadores=indicadores,
            evaluaciones=evaluaciones,
        )

    # ------------------------------------------------------------- ranking y mapa

    def _todos(self, actividad: str) -> list[FilaMapa]:
        """Todos los municipios evaluados para una actividad (se calcula la primera vez)."""
        if actividad not in self._cache_actividades:
            with self._candado_cache:
                if actividad not in self._cache_actividades:
                    filas = []
                    for cod, m in self.repo.municipios.iterrows():
                        ev = self.motor.evaluar(cod, actividad, self.repo.observaciones(cod))
                        datos = Municipio(**self.repo.municipio(cod))
                        filas.append(FilaMapa(
                            cod_ine=cod,
                            nombre=datos.nombre,
                            provincia=datos.provincia,
                            ccaa=datos.ccaa,
                            lat=datos.lat,
                            lon=datos.lon,
                            riesgo_nota=ev.riesgo.nota,
                            riesgo_estado=ev.riesgo.estado,
                            riesgo_confianza=ev.riesgo.confianza,
                            atractivo_nota=ev.atractivo.nota,
                            atractivo_estado=ev.atractivo.estado,
                            atractivo_confianza=ev.atractivo.confianza,
                            cumple_minimos=ev.cumple_minimos.value,
                            criticos_sin_datos=ev.criticos_sin_datos,
                        ))
                    self._cache_actividades[actividad] = filas
        return self._cache_actividades[actividad]

    def _filtrar(self, actividad: str, provincia, ccaa, cumple_minimos) -> list[FilaMapa]:
        filas = self._todos(actividad)
        if provincia:
            filas = [f for f in filas if sin_acentos(f.provincia or "") == sin_acentos(provincia)]
        if ccaa:
            filas = [f for f in filas if sin_acentos(f.ccaa or "") == sin_acentos(ccaa)]
        if cumple_minimos:
            filas = [f for f in filas if f.cumple_minimos == cumple_minimos]
        return filas

    def _estado_reglas(self, actividad: str) -> tuple[str, bool]:
        resumen = self.reglas.resumen(actividad)
        return self.reglas.version, resumen["estado_reglas"] != "aprobadas"

    def ranking(
        self, actividad, ordenar_por, orden, provincia, ccaa, cumple_minimos, limite, desplazamiento,
        niveles=None, vista="compatibles",
    ) -> RespuestaRanking:
        """Ordena por una sola dimensión. Atractivo: más alto es mejor. Riesgo: más bajo es mejor."""
        filtradas = self._filtrar(actividad, provincia, ccaa, cumple_minimos)
        filtradas, resumen = self.filtrar_apetito(filtradas, niveles, vista)
        campo = f"{ordenar_por}_nota"
        con_nota = [f for f in filtradas if getattr(f, campo) is not None]
        sin_nota = [f for f in filtradas if getattr(f, campo) is None]
        signo = -1 if ordenar_por == "atractivo" else 1  # atractivo: de mayor a menor; riesgo: de menor a mayor
        # Empates: desempato por código INE para que el orden sea siempre el mismo.
        con_nota.sort(key=lambda f: (signo * getattr(f, campo), f.cod_ine))
        if orden == "peor_primero":
            con_nota.reverse()
        ordenadas = con_nota + sin_nota if resumen is not None else con_nota
        pagina = ordenadas[desplazamiento : desplazamiento + limite]
        version, provisionales = self._estado_reglas(actividad)
        return RespuestaRanking(
            actividad=actividad,
            ordenado_por=ordenar_por,
            orden=orden,
            total=len(ordenadas),
            sin_nota=len(sin_nota),
            limite=limite,
            desplazamiento=desplazamiento,
            filas=[
                FilaRanking(**f.model_dump(), posicion=desplazamiento + i + 1)
                for i, f in enumerate(pagina)
            ],
            resumen_apetito=resumen,
            version_reglas=version,
            reglas_provisionales=provisionales,
            tipo_aprobacion=self.reglas.tipo_aprobacion(actividad),
        )

    def mapa(self, actividad, provincia, ccaa, cumple_minimos, niveles=None, vista="compatibles") -> RespuestaMapa:
        filtradas = self._filtrar(actividad, provincia, ccaa, cumple_minimos)
        filtradas, resumen = self.filtrar_apetito(filtradas, niveles, vista)
        version, provisionales = self._estado_reglas(actividad)
        criterios: dict[str, list[str]] = {"riesgo": [], "atractivo": []}
        for regla in self.reglas.de(actividad):
            if not regla.puntuable:
                continue
            indicador = regla.id_indicador
            nombre = None
            if indicador in self.repo.indicadores.index:
                nombre = self.repo.indicadores.loc[indicador].get("nombre")
            etiqueta = nombre.strip() if isinstance(nombre, str) and nombre.strip() else indicador
            if etiqueta not in criterios[regla.uso]:
                criterios[regla.uso].append(etiqueta)
        return RespuestaMapa(
            actividad=actividad,
            total=len(filtradas),
            filas=filtradas,
            criterios=criterios,
            resumen_apetito=resumen,
            version_reglas=version,
            reglas_provisionales=provisionales,
            tipo_aprobacion=self.reglas.tipo_aprobacion(actividad),
        )
