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
    desconocida = cliente.post("/asistente", json={
        "pregunta": "Hola", "conversacion_id": "00000000-0000-4000-8000-000000000000",
    })
    assert desconocida.status_code == 404
    assert desconocida.json()["error"] == "conversacion_no_encontrada"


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
            assert max_turnos_analista == 3
            assert consultas_ine_adicionales == 0
            self.analista = analista

        def run(self, consulta, conversation_history, screen_context):
            assert consulta == "Consulta el apetito natural"
            assert conversation_history == []
            assert "Municipio seleccionado (INE): 01001" in screen_context
            assert "Municipios comparados (INE): 01001, 28001" in screen_context
            assert "'natural': 2" in screen_context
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
            return {
                "agent_response": "Consulta simulada.", "is_approved": True,
                "revision_count": 1, "requires_supervision": True,
            }

    monkeypatch.setattr(grafo, "SiteWiseGraphOrchestrator", GrafoSimulado)
    respuesta = cliente.post("/asistente", json={
        "pregunta": "Consulta el apetito natural",
        "municipio": "01001",
        "comparados": ["01001", "28001"],
        "apetito": {"natural": 2},
    })
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo.pop("conversacion_id")
    assert cuerpo == {"respuesta": "Consulta simulada.", "aprobada": True, "revisiones": 1, "aviso": None}
    repetida = cliente.post("/asistente", json={"pregunta": "Hola"})
    assert repetida.status_code == 429


def test_conversaciones_continuas_aisladas_y_reinicio(cliente, monkeypatch):
    grafo = pytest.importorskip("sitewise.agent.agent_graph")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)
    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", lambda: None)
    llamadas = []

    class GrafoSimulado:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, consulta, conversation_history, screen_context):
            llamadas.append((consulta, list(conversation_history), screen_context))
            return {
                "agent_response": f"Respuesta a: {consulta}", "is_approved": False,
                "revision_count": 0, "requires_supervision": False,
            }

    monkeypatch.setattr(grafo, "SiteWiseGraphOrchestrator", GrafoSimulado)
    primera = cliente.post("/asistente", json={"pregunta": "Fábrica papelera", "comparados": []})
    conversacion_a = primera.json()["conversacion_id"]
    segunda = cliente.post("/asistente", json={
        "conversacion_id": conversacion_a, "pregunta": "¿Y en Palencia?", "comparados": [],
    })
    nueva = cliente.post("/asistente", json={"pregunta": "Nueva consulta", "comparados": []})

    assert segunda.status_code == nueva.status_code == 200
    assert segunda.json()["conversacion_id"] == conversacion_a
    assert nueva.json()["conversacion_id"] != conversacion_a
    assert llamadas[0][1] == []
    assert [mensaje["content"] for mensaje in llamadas[1][1]] == [
        "Fábrica papelera", "Respuesta a: Fábrica papelera",
    ]
    assert llamadas[2][1] == []


@pytest.mark.parametrize("con_limite", [False, True])
def test_fallo_del_modelo_no_corrompe_el_historial(cliente, monkeypatch, con_limite):
    grafo = pytest.importorskip("sitewise.agent.agent_graph")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)
    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", lambda: None)
    historiales = []

    class GrafoSimulado:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, consulta, conversation_history, screen_context):
            historiales.append(list(conversation_history))
            if consulta == "provoca fallo":
                if con_limite:
                    return {"fallo_analista": "limite", "reintentar_en": 14}
                raise RuntimeError("fallo simulado")
            return {
                "agent_response": "Respuesta estable", "is_approved": False,
                "revision_count": 0, "requires_supervision": False,
            }

    monkeypatch.setattr(grafo, "SiteWiseGraphOrchestrator", GrafoSimulado)
    primera = cliente.post("/asistente", json={"pregunta": "primer turno", "comparados": []})
    identificador = primera.json()["conversacion_id"]
    fallo = cliente.post("/asistente", json={
        "conversacion_id": identificador, "pregunta": "provoca fallo", "comparados": [],
    })
    recuperada = cliente.post("/asistente", json={
        "conversacion_id": identificador, "pregunta": "continúa", "comparados": [],
    })

    assert fallo.status_code == (429 if con_limite else 502)
    if con_limite:
        assert fallo.headers["Retry-After"] == "14"
        assert "14 segundos" in fallo.json()["mensaje"]
    assert recuperada.status_code == 200
    assert historiales[1] == historiales[2]
    assert all(mensaje["content"] != "provoca fallo" for mensaje in historiales[2])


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
