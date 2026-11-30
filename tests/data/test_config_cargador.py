import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from sitewise.db import cargador


@pytest.mark.parametrize(
    ("ruta_entorno", "ruta_explicita", "esperada"),
    [
        (None, None, "data/processed/sitewise_v04_candidata"),
        ("entrega_entorno", None, "entrega_entorno"),
        ("entrega_entorno", "entrega_explicita", "entrega_explicita"),
    ],
)
def test_cargador_elige_la_entrega_de_la_api(tmp_path, monkeypatch, ruta_entorno, ruta_explicita, esperada):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SITEWISE_DATA_DIR", raising=False)
    for version in ("sitewise_v03", "sitewise_v04_candidata"):
        carpeta = Path("data/processed") / version
        carpeta.mkdir(parents=True)
        for fichero in ("municipios.csv", "indicadores.csv", "valores_app.csv"):
            (carpeta / fichero).touch()
    if ruta_entorno:
        monkeypatch.setenv("SITEWISE_DATA_DIR", ruta_entorno)
    url = "postgresql://test@localhost/sitewise"
    argumentos = ["cargador.py", "--url", url]
    if ruta_explicita:
        argumentos.extend(["--datos", ruta_explicita])
    monkeypatch.setattr(sys, "argv", argumentos)
    carga = Mock(return_value={
        "municipios": 0, "indicadores": 0, "valores": 0, "perfiles": None,
        "cercanos": None, "postgis": False, "columnas_ignoradas": {},
    })
    monkeypatch.setattr(cargador, "cargar_csv", carga)

    cargador.main()

    assert carga.call_args.args[0] == Path(esperada)
