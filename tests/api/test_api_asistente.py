import json
from unittest.mock import MagicMock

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
    from sitewise_api.schemas import ValorIndicador
    from sitewise_api.servicio import Servicio

    cliente = cliente_con_reglas
    ruta = "/municipios/01001/evaluacion/logistica_prueba"
    oficial = cliente.get(ruta).json()["evaluacion"]
    grafo = pytest.importorskip("sitewise.agent.agent_graph")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)
    ficha_original = Servicio.ficha

    def ficha_con_riesgos(servicio, cod_ine):
        ficha = ficha_original(servicio, cod_ine)
        ficha.indicadores.extend([
            ValorIndicador(
                id_indicador="estres_hidrico_pct", valor=303.1296, unidad="%",
                aproximado=True, fuente_id="aqueduct4", fecha_dato="2019",
            ),
            ValorIndicador(
                id_indicador="siniestros_forestales_100km2_2006_2015",
                valor=27.9554, fuente_id="egif", fecha_dato="2006-2015",
            ),
            ValorIndicador(
                id_indicador="eventos_cnih_2000_2023_n", valor=8,
                fuente_id="cnih", fecha_dato="2000-2023",
            ),
            ValorIndicador(
                id_indicador="agua_subterranea_mal_estado_quimico_pct",
                valor=0, utilizable=False, motivo_no_utilizable="valor censurado",
            ),
        ])
        return ficha

    monkeypatch.setattr(Servicio, "ficha", ficha_con_riesgos)

    class GrafoSimulado:
        def __init__(self, analista, supervisor, max_revisions, max_turnos_analista, consultas_ine_adicionales):
            assert max_revisions == 1
            assert max_turnos_analista == 3
            assert consultas_ine_adicionales == 0
            self.analista = analista

        def run(self, consulta, conversation_history, screen_context):
            assert consulta == "Consulta el apetito natural"
            assert conversation_history == []
            assert "Municipio seleccionado (INE): 01001" in screen_context
            assert "Municipios comparados (INE): 01001, 28001" in screen_context
            assert "Municipio de pantalla verificado: Villaverde Alta (01001)" in screen_context
            resolucion = self.analista.tool_resolver_municipio("villaverde álta", "Álava")
            identidad = json.loads(resolucion.split("\n", 1)[1])
            assert identidad["cod_ine"] == "01001"
            assert "'natural': 2" in screen_context
            evidencia = self.analista.tool_consultar_apetito("01001", natural=2)
            assert '"estado": "no_evaluable"' in evidencia
            fuente, contenido = self.analista.available_tools["consultar_scoring_sitewise"](
                cod_ine="01001", actividad="logistica_prueba",
            ).split("\n", 1)
            assert fuente == f"Fuente: API SiteWise {ruta}"
            datos = json.loads(contenido)
            evaluacion = datos["evaluacion"]
            for campo in ("riesgo", "atractivo"):
                assert evaluacion[campo]["nota"] == oficial[campo]["nota"]
                assert evaluacion[campo]["estado"] == oficial[campo]["estado"]
            assert evaluacion["cumple_minimos"] == oficial["cumple_minimos"]
            assert evaluacion["reglas_provisionales"] is True
            riesgos = "\n".join(datos["riesgos_ambientales"])
            assert "Estrés hídrico: 303.1296 % (aproximado) [aqueduct4, 2019]" in riesgos
            assert "Incendios EGIF: tasa por 100 km²: 27.9554 [egif, 2006-2015]" in riesgos
            assert "Eventos extremos registrados por CNIH: 8.0 [cnih, 2000-2023]" in riesgos
            assert "mal estado químico: no evaluable (valor censurado)" in riesgos
            assert f"{fuente}\n{contenido}" in self.analista.ultimos_datos_recuperados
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


@pytest.mark.parametrize("con_scoring", [False, True])
def test_sin_scoring_sectorial_se_supervisa_y_reutiliza_en_el_siguiente_turno(
    cliente, cliente_con_reglas, monkeypatch, con_scoring,
):
    from sitewise_api.servicio import Servicio

    analizador = pytest.importorskip("sitewise.agent.analyzer")
    supervisor = pytest.importorskip("sitewise.agent.supervisor")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setenv("GROQ_SUPERVISOR_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)
    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", lambda: None)

    if con_scoring:
        cliente = cliente_con_reglas
        oficial = cliente.get("/municipios/01001/evaluacion/logistica_prueba").json()["evaluacion"]
        evaluar_original = Servicio.evaluar_con_reglas

        def evaluar(servicio, cod_ine, actividad):
            if actividad != "centro_logistico":
                return evaluar_original(servicio, cod_ine, actividad)
            respuesta = evaluar_original(servicio, cod_ine, "logistica_prueba")
            return respuesta.model_copy(update={
                "evaluacion": respuesta.evaluacion.model_copy(update={"actividad": actividad}),
            })

        monkeypatch.setattr(Servicio, "evaluar_con_reglas", evaluar)

    original_buscar, original_ficha = Servicio.buscar, Servicio.ficha
    buscar = MagicMock(side_effect=original_buscar)
    ficha = MagicMock(side_effect=original_ficha)
    monkeypatch.setattr(Servicio, "buscar", lambda servicio, *args: buscar(servicio, *args))
    monkeypatch.setattr(Servicio, "ficha", lambda servicio, *args: ficha(servicio, *args))
    cliente_analista, cliente_supervisor = MagicMock(), MagicMock()
    monkeypatch.setattr(analizador, "Groq", lambda **_: cliente_analista)
    monkeypatch.setattr(supervisor, "Groq", lambda **_: cliente_supervisor)
    crear = cliente_analista.with_options.return_value.chat.completions.create
    auditar = cliente_supervisor.with_options.return_value.chat.completions.create

    def herramienta(funcion, **argumentos):
        llamada = MagicMock(id=funcion)
        llamada.function.name = funcion
        llamada.function.arguments = json.dumps(argumentos)
        return MagicMock(choices=[MagicMock(message=MagicMock(tool_calls=[llamada]), finish_reason="tool_calls")])

    aviso = "SiteWise no dispone de una evaluación específica para la actividad «industria papelera»."
    cierre = MagicMock(choices=[MagicMock(
        message=MagicMock(tool_calls=[], content="Datos consultados."), finish_reason="stop",
    )])
    ultimo_paso = (
        herramienta("consultar_scoring_sitewise", cod_ine="01001", actividad="centro_logistico")
        if con_scoring else cierre
    )
    crear.side_effect = [
        herramienta("resolver_municipio_sitewise", nombre="Villaverde Alta"),
        herramienta("consultar_scoring_sitewise", cod_ine="01001", actividad="industria_papelera"),
        ultimo_paso,
    ] * 2

    def dictamen(**kwargs):
        contexto = kwargs["messages"][1]["content"]
        alcance = "cobertura_mixta" if con_scoring else "municipal_sin_scoring"
        assert f"Alcance de herramientas confirmado por SiteWise: {alcance}" in contexto
        assert '"estado":"sin_scoring_sectorial"' in contexto
        assert ('"evaluacion"' in contexto) == con_scoring
        assert aviso in contexto
        return MagicMock(choices=[MagicMock(finish_reason="stop", message=MagicMock(content=json.dumps({
            "aprobado": True, "puntuacion_calidad": 5, "datos_contrastados": True,
            "analisis_riesgos_adecuado": con_scoring, "analisis_logistica_adecuado": True,
            "feedback_mejora": "Explica la cobertura con los datos disponibles.",
        })))])

    auditar.side_effect = dictamen
    pregunta = (
        "Compara centro logístico e industria papelera en Villaverde Alta."
        if con_scoring else "¿Puedo instalar una papelera en Villaverde Alta?"
    )
    primera = cliente.post("/asistente", json={"pregunta": pregunta})
    assert primera.status_code == 200
    segunda = cliente.post("/asistente", json={
        "conversacion_id": primera.json()["conversacion_id"], "pregunta": "¿Y hay una nota específica?",
    })
    assert segunda.status_code == 200
    assert segunda.json()["aprobada"] is True
    assert aviso in segunda.json()["respuesta"]
    assert primera.json()["respuesta"] == segunda.json()["respuesta"]
    assert auditar.call_count == 2
    assert buscar.call_count == 1
    assert ficha.call_count == (2 if con_scoring else 1)
    assert crear.call_count == 6
    if con_scoring:
        sectorial, parcial = segunda.json()["respuesta"].split(aviso)
        assert "centro logistico" in sectorial
        assert f"Riesgo relativo: {oficial['riesgo']['nota']}/100" in sectorial
        assert f"Atractivo relativo: {oficial['atractivo']['nota']}/100" in sectorial
        assert f"Cumplimiento de mínimos: {oficial['cumple_minimos']}" in sectorial
        assert "Cumplimiento de mínimos" not in parcial
        assert "/100" not in parcial
    assert any(
        m["role"] == "assistant" and "Villaverde Alta (INE 01001)" in m["content"]
        for m in crear.call_args_list[3].kwargs["messages"]
    )


def test_asistente_rechaza_supervisor_incompatible_antes_de_llamar_a_groq(cliente, monkeypatch):
    analizador = pytest.importorskip("sitewise.agent.analyzer")
    supervisor = pytest.importorskip("sitewise.agent.supervisor")
    groq = MagicMock()
    monkeypatch.setattr(analizador, "Groq", groq)
    monkeypatch.setattr(supervisor, "Groq", groq)
    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", lambda: None)
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setenv("GROQ_SUPERVISOR_MODEL", "llama-3.1-8b-instant")

    respuesta = cliente.post("/asistente", json={"pregunta": "Analiza dos actividades."})

    assert respuesta.status_code == 503
    assert respuesta.json()["error"] == "modelo_supervisor_incompatible"
    groq.assert_not_called()


@pytest.mark.parametrize("defecto", ["omision_cobertura", "umbral", "aptitud", "frase_incompleta"])
def test_veto_de_publicacion_aunque_el_supervisor_apruebe(cliente, monkeypatch, defecto):
    grafo = pytest.importorskip("sitewise.agent.agent_graph")
    rag = pytest.importorskip("sitewise.rag.retriever")
    monkeypatch.setenv("GROQ_API_KEY", "clave-ficticia")
    monkeypatch.setattr(rag, "SiteWiseRetriever", object)
    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", lambda: None)

    class GrafoSimulado:
        def __init__(self, analista, *args, **kwargs):
            self.analista = analista

        def run(self, *args, **kwargs):
            self.analista.tool_resolver_municipio("Villaverde Alta")
            self.analista.tool_consultar_scoring("01001", "industria_papelera")
            texto = self.analista.respuesta_sin_scoring()
            assert texto
            variantes = {
                "omision_cobertura": "\n\n".join(texto.split("\n\n")[:1] + texto.split("\n\n")[2:]),
                "umbral": texto + "\nEl estrés supera el umbral sectorial aprobado del 75 %.",
                "aptitud": texto + "\nEl municipio podría ser viable para una papelera.",
                "frase_incompleta": texto + "\nDe lo contrario, los riesgos podrían hacer que la ubicación",
            }
            return {
                "agent_response": variantes[defecto],
                "is_approved": True,
                "requires_supervision": True,
                "judge_evaluation": {"aprobado": True},
                "revision_count": 1,
            }

    monkeypatch.setattr(grafo, "SiteWiseGraphOrchestrator", GrafoSimulado)
    respuesta = cliente.post("/asistente", json={"pregunta": "Quiero instalar una fábrica de papel"})
    assert respuesta.status_code == 502
    assert respuesta.json()["error"] == "analisis_no_verificado"
    assert "respuesta" not in respuesta.json()


@pytest.mark.parametrize("tipo_fallo", ["error", "limite", "supervisor", "cuota_supervisor", "json_supervisor"])
def test_fallo_del_modelo_no_corrompe_el_historial(cliente, monkeypatch, tipo_fallo):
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
                if tipo_fallo == "limite":
                    return {"fallo_analista": "limite", "reintentar_en": 14}
                if tipo_fallo == "supervisor":
                    return {
                        "agent_response": "Análisis municipal mal atribuido.",
                        "is_approved": False, "requires_supervision": True,
                    }
                if tipo_fallo in {"cuota_supervisor", "json_supervisor"}:
                    return {
                        "agent_response": "Análisis pendiente de revisión.",
                        "is_approved": False,
                        "requires_supervision": True,
                        "judge_evaluation": {
                            "codigo_fallo": "limite_groq" if tipo_fallo == "cuota_supervisor" else "json_validate_failed",
                            "reintentar_en": 14,
                            "fallo_tecnico": True,
                        },
                    }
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

    es_cuota = tipo_fallo in {"limite", "cuota_supervisor"}
    assert fallo.status_code == (429 if es_cuota else 502)
    if es_cuota:
        assert fallo.headers["Retry-After"] == "14"
        assert "14 segundos" in fallo.json()["mensaje"]
    if tipo_fallo == "supervisor":
        assert fallo.json()["error"] == "analisis_no_verificado"
        assert "mal atribuido" not in fallo.text
    if tipo_fallo == "json_supervisor":
        assert fallo.json()["error"] == "dictamen_invalido"
        assert "Análisis pendiente" not in fallo.text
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
