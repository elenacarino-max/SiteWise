"""Filtro de tolerancia empresarial independiente de las notas."""

import csv
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import NamedTuple

import numpy as np

from sitewise.scoring.calidad import es_aproximado, motivo_no_utilizable

BLOQUES = {
    "hidrico": "Hídrico",
    "natural": "Natural",
    "logistico": "Logístico",
    "digital": "Digital",
    "socioeconomico": "Socioeconómico",
}
NIVELES = ("muy_bajo", "bajo", "moderado", "alto", "muy_alto")
DIRECTORIO = Path("configs/riesgos")


@dataclass(frozen=True)
class ReglaApetito:
    bloque: str
    id_indicador: str
    nombre: str
    unidad: str
    operador: str
    tipo: str
    niveles: tuple[float | None, ...]


class Dato(NamedTuple):
    valor: float
    aproximado: bool


def _filas(nombre: str) -> list[dict[str, str]]:
    with (DIRECTORIO / nombre).open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


def cargar_reglas_apetito() -> list[ReglaApetito]:
    return [
        ReglaApetito(
            fila["bloque"], fila["id_indicador"], fila["nombre"], fila["unidad"],
            fila["operador"], fila["tipo"],
            tuple(float(fila[nivel]) if fila[nivel] else None for nivel in NIVELES),
        )
        for fila in _filas("apetito_riesgo_v01.csv")
    ]


def perfiles_apetito() -> list[dict]:
    return [
        {"id": fila["id"], "nombre": fila["nombre"],
         "niveles": {bloque: int(fila[bloque]) for bloque in BLOQUES}}
        for fila in _filas("perfiles_apetito_v01.csv")
    ]


class FiltroApetito:
    def __init__(self, reglas: list[ReglaApetito], observaciones):
        self.reglas = reglas
        self.datos: dict[str, dict[str, Dato]] = {regla.id_indicador: {} for regla in reglas}
        for codigo, indicador, valor, estado, origen in observaciones:
            if valor is None or not isfinite(valor) or motivo_no_utilizable(valor, estado, origen):
                continue
            self.datos[indicador][codigo] = Dato(float(valor), es_aproximado(estado, origen))
        self.percentiles: dict[str, dict[float, float]] = {}
        for regla in reglas:
            datos = self.datos[regla.id_indicador]
            if regla.tipo == "percentil" and datos:
                valores = [dato.valor for dato in datos.values()]
                self.percentiles[regla.id_indicador] = {
                    p: float(np.percentile(valores, p)) for p in regla.niveles if p is not None
                }

    def evaluar(self, codigo: str, niveles: dict[str, int]) -> tuple[str, list[dict]]:
        detalles = []
        for regla in self.reglas:
            nivel = niveles.get(regla.bloque, 0)
            if not nivel:
                continue
            corte = regla.niveles[nivel - 1]
            percentil = corte if regla.tipo == "percentil" else None
            umbral = self.percentiles.get(regla.id_indicador, {}).get(percentil) if percentil else corte
            dato = self.datos[regla.id_indicador].get(codigo)
            valor = dato.valor if dato else None
            if corte is None:
                estado = "compatible_con_cautelas" if not dato or dato.aproximado else "compatible"
                motivo = "Sin límite. Dato no disponible." if not dato else (
                    "Sin límite. Dato aproximado." if dato.aproximado else "Sin límite seleccionado.")
            elif valor is None or umbral is None:
                estado, motivo = "no_evaluable", "Falta un valor utilizable o cobertura para el umbral."
            elif (regla.operador == "<=" and valor > umbral) or (regla.operador == ">=" and valor < umbral):
                estado = "fuera_de_tolerancia"
                motivo = "El dato aproximado queda fuera del umbral." if dato.aproximado else "Fuera del umbral seleccionado."
            elif dato.aproximado:
                estado, motivo = "compatible_con_cautelas", "El valor utilizable es aproximado."
            else:
                estado, motivo = "compatible", "Dentro del umbral seleccionado."
            detalles.append({
                "id_indicador": regla.id_indicador, "nombre": regla.nombre, "unidad": regla.unidad,
                "operador": regla.operador, "valor": valor, "umbral": umbral, "percentil": percentil,
                "estado": estado, "motivo": motivo,
            })
        estados = {detalle["estado"] for detalle in detalles}
        for estado in ("no_evaluable", "fuera_de_tolerancia", "compatible_con_cautelas"):
            if estado in estados:
                return estado, detalles
        return "compatible", detalles

    def cobertura(self, bloque: str, codigos: set[str]) -> dict:
        """Cuenta los municipios con datos utilizables para todos los indicadores del bloque."""
        conjuntos = {
            regla.id_indicador: codigos.intersection(self.datos[regla.id_indicador])
            for regla in self.reglas if regla.bloque == bloque
        }
        comunes = codigos.intersection(*conjuntos.values()) if conjuntos else set()
        return {
            "municipios": len(codigos),
            "con_datos_completos": len(comunes),
            "por_indicador": {indicador: len(disponibles) for indicador, disponibles in conjuntos.items()},
        }
