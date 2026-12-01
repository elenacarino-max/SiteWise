from pathlib import Path

import pandas as pd

from sitewise.rag.loader import SiteWiseLoader


def test_rag_carga_la_entrega_v04_y_conserva_la_calidad(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SITEWISE_DATA_DIR", raising=False)
    for nombre in ("sitewise_v03", "sitewise_v04_candidata"):
        entrega = Path("data/processed") / nombre
        entrega.mkdir(parents=True)
        for csv in ("municipios.csv", "indicadores.csv", "valores.csv"):
            (entrega / csv).touch()
    pd.DataFrame([{
        "cod_ine": "01001",
        "nombre": "Municipio de prueba",
        "jrc_t100_area_positiva_pct": 2.5,
        "estado__jrc_t100_area_positiva_pct": "aproximado",
        "miteco_t100_area_pct": 0,
        "estado__miteco_t100_area_pct": "pendiente",
        "siniestros_forestales_2006_2015_n": 5,
        "incendios_ge1ha_registrados_2002_2021_n": 3,
    }]).to_csv(entrega / "dataset_municipal.csv", index=False)

    ficha, = SiteWiseLoader().load_csv_municipalities()
    assert ficha["metadata"]["cod_ine"] == "01001"
    assert ficha["metadata"]["source"].endswith("sitewise_v04_candidata/dataset_municipal.csv")
    assert "JRC superficie inundable T100: 2.500% (aproximado)" in ficha["content"]
    assert "MITECO superficie inundable T100: dato no disponible" in ficha["content"]
    assert "Serie EGIF 2006–2015: 5 siniestros forestales" in ficha["content"]
    assert "Civio 2002–2021, incendios de al menos 1 ha: 3" in ficha["content"]


def test_rag_usa_el_extracto_app_de_la_entrega_explicita(tmp_path, monkeypatch):
    monkeypatch.setenv("SITEWISE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SITEWISE_PERFILES_DIR", str(tmp_path / "sin_perfiles"))
    (tmp_path / "valores_app.csv").touch()
    (tmp_path / "dataset_municipal_app.csv").write_text("cod_ine,nombre\n01001,Prueba\n", encoding="utf-8")

    ficha, = SiteWiseLoader().load_csv_municipalities()
    assert ficha["metadata"]["source"].endswith("/dataset_municipal_app.csv")


def test_rag_cruza_perfiles_por_ine_y_conserva_municipios_sin_asignar(tmp_path, monkeypatch):
    carpeta = tmp_path / "perfiles"
    carpeta.mkdir()
    monkeypatch.setenv("SITEWISE_PERFILES_DIR", str(carpeta))
    (tmp_path / "dataset_municipal.csv").write_text(
        "cod_ine,nombre\n1001,Ejemplo\n01002,Sin perfil\n", encoding="utf-8",
    )
    (carpeta / "perfiles_municipios_v02.csv").write_text(
        "cod_ine,cluster,cluster_perfil,es_atipico,version_modelo\n01001,0,Acceso logístico,1,v02\n",
        encoding="utf-8",
    )
    (carpeta / "perfiles_definicion_v02.csv").write_text(
        "cluster,descripcion,version_modelo\n0,Descripción de grupo,v02\n", encoding="utf-8",
    )

    ficha, sin_perfil = SiteWiseLoader(tmp_path).load_csv_municipalities()
    assert ficha["metadata"]["cod_ine"] == "01001"
    assert ficha["metadata"]["cluster"] == "0"
    assert ficha["metadata"]["perfil_busqueda"] == "acceso logistico"
    assert ficha["metadata"]["perfil_version"] == "v02"
    assert ficha["metadata"]["perfil_atipico"] is True
    assert "Descripción de grupo" in ficha["content"]
    assert sin_perfil["metadata"]["cluster"] == "Pendiente de asignar"


def test_rag_excluye_documentos_de_archivo(tmp_path):
    docs = tmp_path / "docs"
    archivo = docs / "archivo" / "historico"
    archivo.mkdir(parents=True)
    contenido = "Documento técnico de prueba con texto suficiente para ser indexado."
    (docs / "metodologia.md").write_text(contenido, encoding="utf-8")
    (archivo / "antiguo.md").write_text(contenido, encoding="utf-8")

    documento, = SiteWiseLoader().load_markdown_docs(str(docs))
    assert documento["metadata"]["document_name"] == "metodologia.md"
