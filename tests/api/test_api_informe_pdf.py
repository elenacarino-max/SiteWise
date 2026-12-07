"""Los informes PDF se generan solo con los datos del motor, sin Groq ni supervisor."""

import pytest

pytest.importorskip("groq")
pytest.importorskip("reportlab")


@pytest.fixture
def sin_modelo(monkeypatch):
    """Cualquier uso de la cuota de Groq o del supervisor haría fallar la prueba."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("SITEWISE_PDF_CON_IA", raising=False)

    def prohibido(*args, **kwargs):
        raise AssertionError("El informe PDF no debe llamar al modelo.")

    monkeypatch.setattr("sitewise_api.asistente.consumir_cuota", prohibido)
    monkeypatch.setattr("sitewise_api.asistente.AsistenteWeb._responder", prohibido)


def test_informe_individual_se_genera_sin_modelo(cliente_con_reglas, sin_modelo):
    respuesta = cliente_con_reglas.post(
        "/asistente/informe-pdf", json={"municipio": "01001", "actividad": "logistica_prueba"},
    )
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.content.startswith(b"%PDF")
    assert "informe_01001_logistica_prueba.pdf" in respuesta.headers["content-disposition"]


def test_informe_comparativo_se_genera_sin_modelo(cliente_con_reglas, sin_modelo):
    respuesta = cliente_con_reglas.post(
        "/asistente/comparar-pdf", json={"municipios": ["01001", "28001"], "actividad": "logistica_prueba"},
    )
    assert respuesta.status_code == 200
    assert respuesta.content.startswith(b"%PDF")
    assert "comparativa_01001_28001_logistica_prueba.pdf" in respuesta.headers["content-disposition"]


def test_texto_del_informe_usa_la_evaluacion_oficial(cliente_con_reglas, sin_modelo):
    from sitewise_api.asistente import informe_sin_modelo

    oficial = cliente_con_reglas.get("/municipios/01001/evaluacion/logistica_prueba").json()["evaluacion"]
    servicio = cliente_con_reglas.app.state.servicio  # se carga con la primera petición
    texto = informe_sin_modelo(servicio, ["01001", "28001"], "logistica_prueba")
    assert "(INE 01001)" in texto and "(INE 28001)" in texto
    assert f"{oficial['riesgo']['nota']}/100" in texto
    assert "Riesgos del municipio" in texto
    assert "## Resumen comparativo" in texto
    assert "no propone un ganador único" in texto
    assert texto.count("[[salto-de-pagina]]") == 1  # solo entre los dos municipios
    assert "[[salto-de-pagina]]" not in informe_sin_modelo(servicio, ["01001"], "logistica_prueba")
    assert "## Resumen comparativo" not in informe_sin_modelo(servicio, ["01001"], "logistica_prueba")


def test_informe_rechaza_municipio_o_actividad_desconocidos(cliente_con_reglas, sin_modelo):
    sin_municipio = cliente_con_reglas.post(
        "/asistente/informe-pdf", json={"municipio": "99999", "actividad": "logistica_prueba"},
    )
    assert sin_municipio.status_code == 404
    sin_actividad = cliente_con_reglas.post(
        "/asistente/informe-pdf", json={"municipio": "01001", "actividad": "no_existe"},
    )
    assert sin_actividad.status_code == 404
    repetido = cliente_con_reglas.post(
        "/asistente/comparar-pdf", json={"municipios": ["01001", "01001"], "actividad": "logistica_prueba"},
    )
    assert repetido.status_code == 400


def test_interruptor_recupera_el_flujo_con_modelo(cliente_con_reglas, monkeypatch, tmp_path):
    monkeypatch.setenv("SITEWISE_PDF_CON_IA", "1")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("SITEWISE_ASISTENTE_DB", str(tmp_path / "cuotas.sqlite3"))
    respuesta = cliente_con_reglas.post(
        "/asistente/informe-pdf", json={"municipio": "01001", "actividad": "logistica_prueba"},
    )
    assert respuesta.status_code == 503
    assert respuesta.json()["error"] == "asistente_no_configurado"
