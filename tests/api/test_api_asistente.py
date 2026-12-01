import json

import pytest


@pytest.fixture
def cuota_asistente(monkeypatch, tmp_path):
    monkeypatch.setenv("SITEWISE_ASISTENTE_DB", str(tmp_path / "cuotas.sqlite3"))
    monkeypatch.setenv("SITEWISE_ASISTENTE_POR_MINUTO", "1")
    monkeypatch.setenv("SITEWISE_ASISTENTE_POR_DIA", "2")


def test_asistente_valida_pregunta_y_contexto(cliente):
    assert cliente.post("/asistente", json={"pregunta": "  "}).status_code == 422
    respuesta = cliente.post("/asistente", json={"pregunta": "Hola", "municipio": "1001"})
    assert respuesta.status_code == 422


def test_asistente_conecta_el_agente_sin_codigo_y_respeta_la_cuota(cliente_con_reglas, monkeypatch, cuota_asistente):
    cliente = cliente_con_reglas
    ruta = "/municipios/01001/evaluacion/logistica_prueba"
    oficial = cliente.get(ruta).json()["evaluacion"]
    grafo = pytest.importorskip("sitewise.agent.agent_graph")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)

    class GrafoSimulado:
        def __init__(self, analista, supervisor, max_turnos_analista, consultas_ine_adicionales):
            assert max_turnos_analista == 2
            assert consultas_ine_adicionales == 0
            self.analista = analista

        def run(self, consulta):
            assert "Municipio seleccionado (INE): 01001" in consulta
            assert "Municipios comparados (INE): 01001, 28001" in consulta
            assert "'natural': 2" in consulta
            evidencia = self.analista.tool_consultar_apetito("01001", natural=2)
            assert '"estado": "no_evaluable"' in evidencia
            fuente, contenido = self.analista.available_tools["consultar_scoring_sitewise"](
                cod_ine="01001", actividad="logistica_prueba",
            ).split("\n", 1)
            assert fuente == f"Fuente: API SiteWise {ruta}"
            evaluacion = json.loads(contenido)["evaluacion"]
            for campo in ("riesgo", "atractivo"):
                assert evaluacion[campo]["nota"] == oficial[campo]["nota"]
                assert evaluacion[campo]["estado"] == oficial[campo]["estado"]
            assert evaluacion["cumple_minimos"] == oficial["cumple_minimos"]
            assert evaluacion["reglas_provisionales"] is True
            assert "No se pudo obtener" in self.analista.tool_consultar_scoring("01001", "sin_reglas")
            return {"agent_response": "Consulta simulada.", "is_approved": True, "revision_count": 1}

    monkeypatch.setattr(grafo, "SiteWiseGraphOrchestrator", GrafoSimulado)
    respuesta = cliente.post("/asistente", json={
        "pregunta": "Consulta el apetito natural",
        "municipio": "01001",
        "comparados": ["01001", "28001"],
        "apetito": {"natural": 2},
    })
    assert respuesta.status_code == 200
    assert respuesta.json() == {"respuesta": "Consulta simulada.", "aprobada": True, "revisiones": 1, "aviso": None}
    repetida = cliente.post("/asistente", json={"pregunta": "Hola"})
    assert repetida.status_code == 429


def test_cuota_global_diaria_persiste_y_reinicia_en_utc(cuota_asistente, monkeypatch):
    from sitewise_api import cuotas_asistente as acceso
    from sitewise_api.errores import ErrorApi

    for instante in [86400, 86461]:
        monkeypatch.setattr(acceso.time, "time", lambda instante=instante: instante)
        acceso.consumir_cuota()
    monkeypatch.setattr(acceso.time, "time", lambda: 86525)
    with pytest.raises(ErrorApi) as exc:
        acceso.consumir_cuota()
    assert exc.value.estado_http == 429
    monkeypatch.setattr(acceso.time, "time", lambda: 172800)
    acceso.consumir_cuota()
