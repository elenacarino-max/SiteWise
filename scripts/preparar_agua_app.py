"""Aplica a la entrega activa las estimaciones de agua del notebook 08."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from sitewise.db.repositorio import directorio_csv_desde_entorno
from sitewise.scoring.calidad import ESTADOS_APROXIMADOS, ESTADOS_SIN_VALOR

INDICADOR = "agua_subterranea_mal_estado_cuantitativo_pct"
ESTIMACIONES = Path("data/processed/sitewise_ml/agua_estimada_vecinos_v01.csv")
RAIZ = Path(__file__).resolve().parents[1]
MEDIDAS = ["valor_estimado_pct", "k_vecinos", "distancia_media_km", "distancia_maxima_km"]


def preparar(directorio: Path, estimaciones: Path) -> int:
    valores = pd.read_csv(directorio / "valores.csv", dtype={"cod_ine": str}, low_memory=False)
    ancho = pd.read_csv(
        directorio / "dataset_municipal.csv",
        dtype={"cod_ine": str, "cod_provincia": str},
        low_memory=False,
    )
    estimados = pd.read_csv(estimaciones, dtype={"cod_ine": str}).set_index("cod_ine")
    if "entrega_dataset" in estimados and not estimados["entrega_dataset"].eq(directorio.name).all():
        raise ValueError("El notebook 08 generó las estimaciones con otra entrega CSV.")
    estimados[MEDIDAS] = estimados[MEDIDAS].apply(pd.to_numeric, errors="raise")
    if (
        not len(estimados)
        or not estimados.index.is_unique
        or not estimados.index.str.fullmatch(r"[0-9]{5}", na=False).all()
        or not np.isfinite(estimados[MEDIDAS]).to_numpy().all()
        or not estimados["valor_estimado_pct"].between(0, 100).all()
        or not estimados["k_vecinos"].eq(5).all()
        or not estimados["distancia_media_km"].ge(0).all()
        or not estimados["distancia_maxima_km"].ge(estimados["distancia_media_km"]).all()
        or not estimados["estado_propuesto"].eq("aproximado").all()
        or not estimados["metodo"].fillna("").str.strip().ne("").all()
    ):
        raise ValueError("El fichero de estimaciones no cumple el contrato del notebook 08.")

    objetivo = valores["id_indicador"].eq(INDICADOR) & valores["estado"].eq("sin_masa_catalogada")
    if (
        valores.duplicated(["cod_ine", "id_indicador"]).any()
        or not ancho["cod_ine"].is_unique
        or set(ancho["cod_ine"]) != set(valores["cod_ine"])
        or set(estimados.index) != set(valores.loc[objetivo, "cod_ine"])
        or valores.loc[objetivo, "valor"].notna().any()
    ):
        raise ValueError("Las estimaciones no corresponden a los huecos de agua cuantitativa de esta entrega.")
    destino = ancho["cod_ine"].isin(estimados.index)
    if ancho.loc[destino, INDICADOR].notna().any():
        raise ValueError("La exportación sobrescribiría valores de agua del dataset original.")

    aproximados = ESTADOS_APROXIMADOS | {"calculado_sobre_masas_catalogadas", "sin_poligonos_en_catalogo"}
    reales = {"real", "publicado", "derivado_mismos_meses", "agregado_fusion_documentada"}
    correspondencia = pd.Series({
        **dict.fromkeys(sorted(ESTADOS_SIN_VALOR - aproximados), "pendiente"),
        **dict.fromkeys(sorted(aproximados), "aproximado"),
        **dict.fromkeys(sorted(reales), "real"),
    }, name="estado_app").rename_axis("estado_original")
    desconocidos = set(valores["estado"].dropna()) - reales - aproximados - ESTADOS_SIN_VALOR
    if desconocidos:
        raise ValueError(f"Estados sin clasificación para la app: {sorted(desconocidos)}")
    valores["estado_app"] = valores["estado"].map(correspondencia).fillna("pendiente")
    for columna in ("valor", "metodo", "naturaleza"):
        valores[columna + "_original"] = valores[columna]
    valores["estimado_app"] = objetivo
    valores["fuente_estimacion"] = ""
    origen = estimaciones.resolve()
    if origen.is_relative_to(RAIZ):
        origen = origen.relative_to(RAIZ)
    valores.loc[objetivo, "fuente_estimacion"] = origen.as_posix()
    valores.loc[objetivo, "estado_app"] = "aproximado"
    valores.loc[objetivo, "naturaleza"] = "estimado_vecinos_geograficos"
    valores.loc[objetivo, "valor"] = valores.loc[objetivo, "cod_ine"].map(estimados["valor_estimado_pct"])
    valores.loc[objetivo, "metodo"] = valores.loc[objetivo, "cod_ine"].map(estimados["metodo"])
    for metrica in MEDIDAS[1:]:
        valores[metrica] = valores["cod_ine"].where(objetivo).map(estimados[metrica])

    ancho[f"valor_original__{INDICADOR}"] = ancho[INDICADOR]
    ancho.loc[destino, INDICADOR] = ancho.loc[destino, "cod_ine"].map(estimados["valor_estimado_pct"])
    estados = valores.pivot(index="cod_ine", columns="id_indicador", values="estado_app").add_prefix("estado_app__")
    ancho = ancho.join(estados, on="cod_ine", validate="one_to_one")
    ancho[f"estimado_app__{INDICADOR}"] = destino
    for metrica in ("metodo", *MEDIDAS[1:]):
        ancho[f"{metrica}_estimacion__{INDICADOR}"] = ancho["cod_ine"].map(estimados[metrica])

    with TemporaryDirectory(dir=directorio) as temporal:
        salidas = {
            "correspondencia_estados.csv": correspondencia.reset_index(),
            "dataset_municipal_app.csv": ancho,
            "valores_app.csv": valores,
        }
        for nombre, tabla in salidas.items():
            tabla.to_csv(Path(temporal) / nombre, index=False, encoding="utf-8")
        for nombre in salidas:
            (Path(temporal) / nombre).replace(directorio / nombre)
    return int(objetivo.sum())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=directorio_csv_desde_entorno())
    parser.add_argument("--estimaciones", type=Path, default=ESTIMACIONES)
    args = parser.parse_args()
    print(f"{preparar(args.datos, args.estimaciones)} estimaciones exportadas en {args.datos}")
