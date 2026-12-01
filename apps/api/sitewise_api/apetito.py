"""Contrato HTTP del filtro de apetito de riesgo."""

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from sitewise.scoring.apetito import BLOQUES

from .errores import ErrorApi

if TYPE_CHECKING:
    from .servicio import Servicio

AVISO_APETITO = (
    "Umbrales orientativos pendientes de validación. "
    "La tolerancia empresarial no sustituye los requisitos mínimos ni acredita seguridad."
)


class ConsultaApetito(BaseModel):
    hidrico: int = Field(default=0, ge=0, le=5)
    natural: int = Field(default=0, ge=0, le=5)
    logistico: int = Field(default=0, ge=0, le=5)
    digital: int = Field(default=0, ge=0, le=5)
    socioeconomico: int = Field(default=0, ge=0, le=5)
    vista_apetito: Literal[
        "compatibles", "no_evaluable", "fuera_de_tolerancia", "no_cumple_minimos", "todos"
    ] = "compatibles"

    def niveles(self) -> dict[str, int]:
        return self.model_dump(include=set(BLOQUES))

    def niveles_para_vista(self) -> dict[str, int]:
        niveles = self.niveles()
        if self.vista_apetito != "compatibles" and not any(niveles.values()):
            raise ErrorApi(
                422, "vista_apetito_sin_niveles",
                "Activa al menos un nivel de apetito para consultar esa vista.",
            )
        return niveles


def respuesta_apetito(servicio: "Servicio", cod_ine: str, niveles: dict[str, int]) -> dict:
    if servicio.municipio(cod_ine) is None:
        raise ErrorApi(404, "municipio_no_encontrado", f"No existe el municipio '{cod_ine}'.")
    estado, indicadores = servicio.apetito.evaluar(cod_ine, niveles)
    return {
        "cod_ine": cod_ine, "niveles": niveles, "estado": estado if indicadores else None,
        "indicadores": indicadores, "aviso": AVISO_APETITO,
    }
