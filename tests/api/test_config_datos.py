from pathlib import Path

from sitewise_api.config import Ajustes


def crear_entrega(nombre, valores="valores.csv"):
    carpeta = Path("data/processed") / nombre
    carpeta.mkdir(parents=True)
    for fichero in ("municipios.csv", "indicadores.csv", valores):
        (carpeta / fichero).touch()
    return carpeta


def test_elige_ultima_version_estable_completa(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SITEWISE_DATA_DIR", raising=False)
    crear_entrega("sitewise_v09")
    vigente = crear_entrega("sitewise_v10", "valores_app.csv")
    crear_entrega("sidewise_v10")
    crear_entrega("sitewise_v11_candidata")
    (Path("data/processed") / "sitewise_v12").mkdir()

    assert Ajustes.desde_entorno().directorio_datos == vigente


def test_ruta_explicita_tiene_prioridad(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    crear_entrega("sitewise_v03")
    candidata = crear_entrega("sitewise_v04_candidata")
    monkeypatch.setenv("SITEWISE_DATA_DIR", str(candidata))

    assert Ajustes.desde_entorno().directorio_datos == candidata


def test_usa_v04_generada_por_notebooks_y_prioriza_la_entrega_final(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SITEWISE_DATA_DIR", raising=False)
    crear_entrega("sitewise_v03", "valores_app.csv")
    generada = crear_entrega("sitewise_v04_candidata")

    assert Ajustes.desde_entorno().directorio_datos == generada

    final = crear_entrega("sitewise_v04")
    assert Ajustes.desde_entorno().directorio_datos == final
