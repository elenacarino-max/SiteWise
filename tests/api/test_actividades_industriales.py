"""Regresiones con las reglas del proyecto y municipios sintéticos, sin servicios externos."""

import csv
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sitewise_api.config import Ajustes
from sitewise_api.main import crear_app

from sitewise.scoring.reglas import cargar_reglas

RUTA_REGLAS = Path(__file__).resolve().parents[2] / "configs/actividades/reglas_actividad.csv"
SUELO = "suelo_industrial_cartografiado_ha"
AUTOVIA = "dist_recta_eje_autovia_km"
INTERMODAL = "dist_recta_ttm_intermodal_km"
FIBRA = "cobertura_ftth_pct"
ACUIFERO_QUIMICO = "agua_subterranea_mal_estado_quimico_pct"
BLOQUEADAS = ("planta_solar_fotovoltaica", "parque_eolico", "centro_datos")
# Pesos en el orden de las tablas de reglas y mínimos por actividad.
APROBADAS_INTERNAMENTE = {
    "planta_procesado_alimentos": ([2, 3, 1], [3, 2, 2], {SUELO: 10, AUTOVIA: 30}),
    "almacen_frigorifico": ([2, 3, 1], [3, 2, 1], {SUELO: 10, AUTOVIA: 20}),
    "centro_distribucion": ([4, 3, 1], [2, 1, 1], {AUTOVIA: 20, SUELO: 10}),
    "plataforma_intermodal": ([4, 3, 2], [2, 1, 1], {INTERMODAL: 30, SUELO: 10, AUTOVIA: 20}),
    "industria_papelera": ([2, 2, 1], [3, 2, 1, 1, 1], {SUELO: 10, AUTOVIA: 30}),
    "fabrica_ceramica": ([3, 2, 1], [2, 2, 2], {SUELO: 10, AUTOVIA: 30}),
    "automocion": ([3, 3, 2, 1], [2, 1, 1], {SUELO: 10, AUTOVIA: 20}),
    "empresa_tecnologica": ([3, 2, 1], [2, 1, 1], {FIBRA: 85}),
    "industria_quimica": ([3, 2, 1], [3, 2, 2], {SUELO: 10, AUTOVIA: 30}),
}


@pytest.fixture(scope="module")
def cliente_industrial(tmp_path_factory):
    # Dos municipios con datos y un tercero con un indicador disponible y un cero del catálogo.
    carpeta = tmp_path_factory.mktemp("actividades_industriales")
    (carpeta / "municipios.csv").write_text(
        "cod_ine,nombre,cod_provincia,provincia,ccaa\n"
        "11014,Conil de la Frontera,11,Cádiz,Andalucía\n"
        "11020,Otro municipio,11,Cádiz,Andalucía\n"
        "28065,Getafe,28,Madrid,Comunidad de Madrid\n"
        '28030,"Cabrera, La",28,Madrid,Comunidad de Madrid\n',
        encoding="utf-8",
    )
    reglas = cargar_reglas(RUTA_REGLAS)
    indicadores = {r.id_indicador: r for a in reglas.actividades() for r in reglas.de(a)}
    with (carpeta / "indicadores.csv").open("w", encoding="utf-8", newline="") as fichero:
        escritor = csv.writer(fichero)
        escritor.writerow(["id_indicador", "nombre", "unidad"])
        escritor.writerows((i, i, r.unidad) for i, r in indicadores.items())
    conil = {SUELO: 10, AUTOVIA: 20, INTERMODAL: 30, FIBRA: 85}
    otro = {SUELO: 9, AUTOVIA: 31, INTERMODAL: 31, FIBRA: 84}
    with (carpeta / "valores.csv").open("w", encoding="utf-8", newline="") as fichero:
        escritor = csv.writer(fichero)
        escritor.writerow(["cod_ine", "id_indicador", "valor", "estado", "nivel_origen"])
        for i, r in indicadores.items():
            origen = "provincia" if i == "tiepi_horas_prov_2021" else "municipio"
            estado = "aproximado" if i in {AUTOVIA, INTERMODAL} else "real"
            if i != ACUIFERO_QUIMICO:
                escritor.writerow(["11014", i, conil.get(i, 20), estado, origen])
            segundo = 10 if r.uso == "atractivo" and r.sentido == "directa" else 30
            # La cobertura fija juega en contra del mejor municipio logístico.
            if i == "cobertura_1gbps_pct":
                segundo = 30
            escritor.writerow(["11020", i, otro.get(i, segundo), estado, origen])
        escritor.writerow(["28065", SUELO, 0, "sin_poligonos_en_catalogo", "municipio"])
        escritor.writerow(["28065", "estres_hidrico_pct", 50, "real", "municipio"])
    with TestClient(crear_app(Ajustes(carpeta, RUTA_REGLAS))) as cliente:
        yield cliente


def test_catalogos_distinguen_los_dos_tipos_de_aprobacion(cliente_industrial):
    catalogo = cliente_industrial.get("/actividades").json()["actividades"]
    estados = {a["actividad"]: a["tipo_aprobacion"] for a in catalogo}
    assert estados == {
        "centro_logistico": "firmadas_piloto", "industria_agua": "firmadas_piloto",
        **dict.fromkeys(APROBADAS_INTERNAMENTE, "aprobadas_internamente"),
    }
    assert all(a["estado_reglas"] == "aprobadas" for a in catalogo)
    selector = (RUTA_REGLAS.parents[2] / "apps/frontend/src/ConfiguracionInversion.tsx").read_text(encoding="utf-8")
    for codigo in (*estados, *BLOQUEADAS):
        assert f"    {codigo}: '" in selector


@pytest.mark.parametrize(("nombre", "ine"), [("Getafe", "28065"), ("La Cabrera", "28030"), ("Cabrera, La", "28030")])
def test_catalogo_identifica_getafe_y_la_cabrera(cliente_industrial, nombre, ine):
    coincidencias = cliente_industrial.get("/municipios", params={"q": nombre, "provincia": "Madrid"}).json()
    assert [m["cod_ine"] for m in coincidencias["municipios"]] == [ine]
    ficha = cliente_industrial.get(f"/municipios/{ine}/evaluacion/centro_logistico").json()
    assert ficha["municipio"]["cod_ine"] == ficha["evaluacion"]["cod_ine"] == ine


@pytest.mark.parametrize("actividad", APROBADAS_INTERNAMENTE)
def test_evaluacion_industrial_pesos_minimos_y_datos_faltantes(cliente_industrial, actividad):
    ruta = f"/municipios/{{ine}}/evaluacion/{actividad}"
    respuesta = cliente_industrial.get(ruta.format(ine="11014"))
    assert respuesta.status_code == 200
    evaluacion = respuesta.json()["evaluacion"]
    assert evaluacion["actividad"] == actividad
    assert evaluacion["reglas_provisionales"] is False
    assert evaluacion["tipo_aprobacion"] == "aprobadas_internamente"
    assert evaluacion["verificaciones_pendientes"]
    assert evaluacion["cumple_minimos"] == "cumple"
    atractivo, riesgo, minimos = APROBADAS_INTERNAMENTE[actividad]
    for dimension, pesos in {"atractivo": atractivo, "riesgo": riesgo}.items():
        nota = evaluacion[dimension]
        componentes = nota["componentes"]
        cobertura_parcial = dimension == "riesgo" and actividad in {"industria_papelera", "industria_quimica"}
        assert nota["estado"] == ("calculada_parcial" if cobertura_parcial else "calculada")
        assert [c["peso"] for c in componentes] == pesos
        aporte = sum(c["peso"] * (100 - c["percentil"] if c["sentido"] == "inversa" else c["percentil"])
                     for c in componentes if c["usado"])
        assert nota["nota"] == pytest.approx(aporte / sum(c["peso"] for c in componentes if c["usado"]), abs=0.005)
        if dimension == "riesgo":
            for c in componentes:
                if c["id_indicador"] == "tiepi_horas_prov_2021":
                    assert c["aproximado"] is True
    assert {m["id_indicador"]: m["umbral"] for m in evaluacion["minimos"]} == minimos
    for minimo in evaluacion["minimos"]:
        indicador = minimo["id_indicador"]
        assert minimo["operador"] == ("<=" if indicador in {AUTOVIA, INTERMODAL} else ">=")
        assert minimo["aproximado"] is (indicador in {AUTOVIA, INTERMODAL})
        assert minimo["aprobada"] is True

    falla = cliente_industrial.get(ruta.format(ine="11020")).json()["evaluacion"]
    assert falla["cumple_minimos"] == "no_cumple"
    assert falla["atractivo"]["nota"] is not None
    falta = cliente_industrial.get(ruta.format(ine="28065")).json()["evaluacion"]
    assert falta["cumple_minimos"] == "no_evaluable"
    for dimension in ("riesgo", "atractivo"):
        assert falta[dimension]["estado"] == "no_evaluable"
        assert falta[dimension]["nota"] is None
    if any(c["id_indicador"] == "estres_hidrico_pct" for c in falta["riesgo"]["componentes"]):
        assert "mínimo exigido: 60%" in falta["riesgo"]["motivo"]


@pytest.mark.parametrize("actividad", APROBADAS_INTERNAMENTE)
def test_ranking_mapa_filtros_y_comparacion(cliente_industrial, actividad):
    ranking = f"/actividades/{actividad}/ranking"
    datos = cliente_industrial.get(ranking, params={"ordenar_por": "riesgo"}).json()
    assert datos["tipo_aprobacion"] == "aprobadas_internamente"
    assert datos["sin_nota"] == 2
    assert [f["cod_ine"] for f in datos["filas"]] == ["11014", "11020"]
    peor = cliente_industrial.get(ranking, params={"ordenar_por": "riesgo", "orden": "peor_primero"}).json()
    assert [f["cod_ine"] for f in peor["filas"]] == ["11020", "11014"]
    mapa = cliente_industrial.get(f"/actividades/{actividad}/mapa", params={
        "provincia": "Cadiz", "ccaa": "Andalucia", "cumple_minimos": "cumple",
    }).json()
    assert [f["cod_ine"] for f in mapa["filas"]] == ["11014"]
    filtrado = cliente_industrial.get(ranking, params={"digital": 2, "vista_apetito": "todos"}).json()
    assert filtrado["resumen_apetito"] is not None
    comparacion = cliente_industrial.get("/comparar", params={
        "municipios": "11020,11014,28065", "actividad": actividad,
    }).json()
    assert comparacion["tipo_aprobacion"] == "aprobadas_internamente"
    assert [f["cod_ine"] for f in comparacion["resumen"]] == ["11020", "11014", "28065"]
    assert comparacion["resumen"][-1]["atractivo_nota"] is None
    assert not {c["id_indicador"] for c in comparacion["indicadores"]}.issuperset({INTERMODAL, "dist_recta_ttm_km"})


def test_laguna_critica_independiente_del_umbral_y_de_los_minimos(cliente_industrial):
    base = "/municipios/11014/evaluacion/"
    papel = cliente_industrial.get(base + "industria_papel").json()["evaluacion"]
    assert papel["actividad_canonica"] == "industria_papelera"
    assert papel["cumple_minimos"] == "cumple"
    assert papel["riesgo"]["confianza"] == 7 / 8
    assert papel["riesgo"]["estado"] == "calculada_parcial"
    criticos = {c["id_indicador"]: c for c in papel["indicadores_criticos"]}
    assert criticos[ACUIFERO_QUIMICO]["estado"] == "no_evaluable"
    frio = cliente_industrial.get(base + "almacen_frigorifico").json()["evaluacion"]
    tiepi = next(c for c in frio["indicadores_criticos"] if c["id_indicador"] == "tiepi_horas_prov_2021")
    assert tiepi["estado"] == "aproximado"
    assert "Proxy provincial" in tiepi["motivo"]
    assert frio["riesgo"]["confianza"] == 1
    assert all(m["id_indicador"] != tiepi["id_indicador"] for m in frio["minimos"])
    for recurso in ("mapa", "ranking"):
        filas = cliente_industrial.get(f"/actividades/industria_papelera/{recurso}").json()["filas"]
        conil = next(f for f in filas if f["cod_ine"] == "11014")
        assert conil["criticos_sin_datos"] == [criticos[ACUIFERO_QUIMICO]["nombre"]]
    comparacion = cliente_industrial.get("/comparar?municipios=11014,11020&actividad=industria_papelera").json()
    assert comparacion["resumen"][0]["criticos_sin_datos"] == [criticos[ACUIFERO_QUIMICO]["nombre"]]


@pytest.mark.parametrize("actividad", BLOQUEADAS)
def test_actividades_sin_evidencia_no_generan_evaluacion(cliente_industrial, actividad):
    for ruta in (
        f"/municipios/11014/evaluacion/{actividad}", f"/actividades/{actividad}/ranking",
        f"/actividades/{actividad}/mapa", f"/comparar?municipios=11014,11020&actividad={actividad}",
    ):
        respuesta = cliente_industrial.get(ruta)
        assert respuesta.status_code == 404
        assert respuesta.json()["error"] == "actividad_no_encontrada"


@pytest.mark.parametrize("segunda", [None, "centro_logistico", "parque_eolico", "automocion", "industria_quimica", "empresa_tecnologica"])
def test_asistente_conserva_evaluaciones_separadas_y_veto(cliente_industrial, monkeypatch, segunda):
    analizador = pytest.importorskip("sitewise.agent.analyzer")
    supervisor = pytest.importorskip("sitewise.agent.supervisor")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "pruebas")
    monkeypatch.setenv("GROQ_SUPERVISOR_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)
    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", lambda: None)
    proveedor_analista, proveedor_supervisor = MagicMock(), MagicMock()
    monkeypatch.setattr(analizador, "Groq", lambda **_: proveedor_analista)
    monkeypatch.setattr(supervisor, "Groq", lambda **_: proveedor_supervisor)
    redactar = proveedor_analista.with_options.return_value.chat.completions.create
    revisar = proveedor_supervisor.with_options.return_value.chat.completions.create

    def herramienta(funcion, **argumentos):
        llamada = MagicMock(id=funcion)
        llamada.function.name = funcion
        llamada.function.arguments = json.dumps(argumentos)
        mensaje = MagicMock(tool_calls=[llamada], content=None)
        return MagicMock(choices=[SimpleNamespace(message=mensaje, finish_reason="tool_calls")])

    # La actividad que proponga el analista puede usar un alias distinto del enviado por el selector.
    sectorial = cliente_industrial.get("/municipios/11014/evaluacion/industria_papelera").json()["evaluacion"]
    borrador = "La fábrica es apta y tiene una puntuación certificada de 99/100."
    for aprobado in (True, False):
        consultas = [herramienta("consultar_scoring_sitewise", actividad="industria_papel", cod_ine="11014")]
        if segunda:
            consultas.append(herramienta("consultar_scoring_sitewise", actividad=segunda, cod_ine="11014"))
        if len(consultas) > 1:
            consultas[0].choices[0].message.tool_calls.extend(consultas.pop().choices[0].message.tool_calls)
        redactar.side_effect = [
            herramienta("resolver_municipio_sitewise", nombre="Conil de la Frontera"),
            *consultas,
            MagicMock(choices=[SimpleNamespace(message=MagicMock(tool_calls=[], content=borrador), finish_reason="stop")]),
        ]
        revisar.return_value = MagicMock(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(
            content=json.dumps({
                "aprobado": aprobado, "puntuacion_calidad": 5 if aprobado else 1,
                "datos_contrastados": aprobado, "analisis_riesgos_adecuado": aprobado,
                "analisis_logistica_adecuado": aprobado, "feedback_mejora": "Contrastar con la API.",
            }),
        ))])
        respuesta = cliente_industrial.post("/asistente", json={
            "pregunta": f"Evalúa industria papelera{f' y {segunda}' if segunda else ''} en Conil de la Frontera.",
            "actividad": "industria_papelera",
        })
        evidencia = revisar.call_args.kwargs["messages"][1]["content"]
        assert "Identificadores de actividad con scoring en el catálogo actual:" in evidencia
        assert '"actividad":"industria_papel"' in evidencia
        assert '"tipo_aprobacion":"aprobadas_internamente"' in evidencia
        assert ('"estado":"sin_scoring_sectorial"' in evidencia) is (segunda == "parque_eolico")
        assert respuesta.status_code == (200 if aprobado else 502)
        if aprobado:
            texto = respuesta.json()["respuesta"]
            assert f"Riesgo relativo: {sectorial['riesgo']['nota']}/100" in texto
            assert "Valoración no concluyente" in texto
            assert "concesiones de agua, saneamiento y vertidos" in texto
            if segunda:
                parte = texto.split(segunda.replace("_", " "), 1)[1]
                if segunda == "parque_eolico":
                    assert "no dispone de una evaluación específica" in texto
                    assert "Riesgo relativo:" not in parte
                    assert "Atractivo relativo:" not in parte
                else:
                    assert "Riesgo relativo:" in parte
                    assert "Cumplimiento de mínimos:" in parte
        assert borrador not in respuesta.text
