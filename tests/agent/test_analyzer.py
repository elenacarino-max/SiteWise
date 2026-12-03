"""
Pruebas unitarias para el Agente Analista (SiteWiseAnalyzer) con LLM y Retriever simulados.
"""

import json
import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch

from groq import RateLimitError
from httpx import Request, Response

from sitewise.agent.analyzer import (
    ErrorModeloAnalista,
    SiteWiseAnalyzer,
    _mensajes_para_modelo,
)


class TestSiteWiseAnalyzer(unittest.TestCase):
    """Batería de pruebas para las herramientas y el loop de ejecución del Analista."""

    def test_descarta_frase_cortada_y_registra_solo_metadatos(self):
        incompleto = "Los riesgos hídricos podrían hacer que la ubicación"
        crear = self.mock_client.chat.completions.create
        crear.return_value = MagicMock(
            usage=MagicMock(completion_tokens=700),
            choices=[MagicMock(
                finish_reason="length", message=MagicMock(tool_calls=[], content=incompleto),
            )],
        )
        with (
            self.assertLogs("uvicorn.error", level="WARNING") as registro,
            self.assertRaises(ErrorModeloAnalista) as capturado,
        ):
            self.analyzer.ejecutar("Analiza Conil de la Frontera para una fábrica de papel.")

        self.assertEqual(capturado.exception.codigo, "generacion_incompleta")
        self.assertIn("finish_reason=length tokens_salida=700 límite=700", registro.output[0])
        self.assertNotIn(incompleto, registro.output[0])
        self.assertEqual(crear.call_count, 1)

    def test_acota_evidencia_sin_perder_el_identificador_de_la_herramienta(self):
        mensajes = [
            {"role": "user", "content": "Compara ambos municipios."},
            {"role": "tool", "tool_call_id": "a", "content": "fuente A " + "x" * 8000},
            {"role": "tool", "tool_call_id": "b", "content": "fuente B con indicador de riesgo"},
        ]
        salida = _mensajes_para_modelo(mensajes)
        self.assertEqual(salida[0], mensajes[0])
        self.assertEqual(salida[1]["tool_call_id"], "a")
        self.assertIn("fuente A", salida[1]["content"])
        self.assertEqual(salida[2], mensajes[2])
        self.assertLessEqual(sum(len(m["content"]) for m in salida[1:]), 3200)
        self.assertGreater(len(mensajes[1]["content"]), 8000)

    def test_usa_el_tiempo_de_espera_de_groq(self):
        respuesta = Response(
            429, headers={"Retry-After": "13.215"},
            request=Request("POST", "https://api.groq.com/"),
        )
        error = ErrorModeloAnalista(RateLimitError("Cuota", response=respuesta, body=None))
        self.assertEqual(error.codigo, "limite")
        self.assertEqual(error.reintentar_en, 14)

    def test_reintenta_solo_la_llamada_cuando_groq_pide_una_espera_breve(self):
        create = self.mock_client.chat.completions.create
        mensaje = MagicMock(tool_calls=[], content="Consulta completada.")
        create.side_effect = [
            RateLimitError("Cuota", response=Response(
                429, headers={"Retry-After": "3.9075"},
                request=Request("POST", "https://api.groq.com/"),
            ), body=None),
            MagicMock(choices=[MagicMock(message=mensaje, finish_reason="stop")]),
        ]
        with patch("sitewise.agent.analyzer.time.sleep") as dormir:
            texto, _ = self.analyzer.ejecutar("Consulta de prueba")

        dormir.assert_called_once_with(4)
        self.assertEqual(create.call_count, 2)
        self.assertEqual(create.call_args_list[0], create.call_args_list[1])
        self.assertEqual(texto, "Consulta completada.")

    def test_apetito_consulta_api_y_guarda_evidencia(self):
        self.analyzer.codigos_ine_verificados.add("01001")
        with patch(
            "sitewise.agent.analyzer.urlopen",
            return_value=BytesIO(b'{"estado":"no_evaluable"}'),
        ) as llamada:
            salida = self.analyzer.tool_consultar_apetito("01001", natural=2)

        url = llamada.call_args.args[0]
        self.assertIn("/municipios/01001/apetito?", url)
        self.assertIn("natural=2", url)
        self.assertIn("no_evaluable", salida)
        self.assertIn(salida, self.analyzer.ultimos_datos_recuperados)

    def test_acota_el_historial_y_conserva_la_pregunta_actual(self):
        create = self.mock_client.chat.completions.create
        create.return_value = MagicMock(choices=[MagicMock(
            message=MagicMock(tool_calls=[], content="Respuesta"), finish_reason="stop",
        )])
        historial = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": f"Turno {i} " + "x" * 1000}
            for i in range(12)
        ]
        self.analyzer.ejecutar("Pregunta actual", conversation_history=historial)
        mensajes = create.call_args.kwargs["messages"]
        self.assertEqual(len(mensajes), 7)
        self.assertLessEqual(sum(len(m["content"]) for m in mensajes[2:-1]), 1080)
        self.assertIn("Turno 8", mensajes[2]["content"])
        self.assertEqual(mensajes[-1]["content"], "Pregunta actual")

    def test_reintentos_tienen_un_presupuesto_acumulado(self):
        create = self.mock_client.chat.completions.create
        create.side_effect = RateLimitError("Cuota", response=Response(
            429, headers={"Retry-After": "15"}, request=Request("POST", "https://api.groq.com/"),
        ), body=None)
        with patch("sitewise.agent.analyzer.time.sleep") as dormir, self.assertRaises(ErrorModeloAnalista):
            self.analyzer.ejecutar("Pregunta")
        dormir.assert_called_once_with(15)
        self.assertEqual(create.call_count, 2)

    def test_scoring_consulta_api_y_conserva_la_nota_no_evaluable(self):
        self.analyzer.codigos_ine_verificados.add("01001")
        nota = {"nota": None, "estado": "no_evaluable", "confianza": 0.0, "motivo": "Faltan datos."}
        datos = {
            "municipio": {"nombre": "Prueba"},
            "evaluacion": {"riesgo": nota, "atractivo": nota, "reglas_provisionales": True},
            "aviso_alcance": "Valoración municipal.",
        }
        with patch(
            "sitewise.agent.analyzer.urlopen",
            return_value=BytesIO(json.dumps(datos).encode("utf-8")),
        ) as llamada:
            salida = self.analyzer.tool_consultar_scoring("01001", "centro_logistico")

        self.assertIn("/municipios/01001/evaluacion/centro_logistico", llamada.call_args.args[0])
        evidencia = json.loads(salida.split("\n", 1)[1])
        self.assertIsNone(evidencia["evaluacion"]["riesgo"]["nota"])
        self.assertIn(salida, self.analyzer.ultimos_datos_recuperados)

    def test_salida_mixta_mantiene_minimos_distintos_para_cada_actividad(self):
        cod_ine = "11014"
        municipio = {"cod_ine": cod_ine, "nombre": "Conil de la Frontera"}
        self.analyzer.codigos_ine_verificados.add(cod_ine)

        def evaluar(codigo, actividad):
            if actividad == "industria_papelera":
                return {
                    "estado": "sin_scoring_sectorial", "cod_ine": codigo, "actividad": actividad,
                    "municipio": municipio, "indicadores": [],
                }
            logistica = actividad == "centro_logistico"
            nota = {"nota": 70 if logistica else 42, "estado": "calculada", "confianza": 1, "motivo": ""}
            estado = "cumple" if logistica else "no_cumple"
            return {
                "municipio": municipio, "aviso_alcance": "Evaluación orientativa a escala municipal.",
                "evaluacion": {
                    "cod_ine": codigo, "actividad": actividad, "riesgo": nota, "atractivo": nota,
                    "cumple_minimos": estado, "reglas_provisionales": not logistica,
                    "minimos": [{
                        "id_indicador": "suelo_industrial_cartografiado_ha", "operador": ">=",
                        "umbral": 10 if logistica else 80, "unidad": "ha", "valor": 51,
                        "estado": estado, "aproximado": True, "aviso": "", "motivo": "",
                    }],
                },
            }

        self.analyzer.consultar_scoring = evaluar
        for actividad in ("centro_logistico", "industria_papelera", "industria_agua"):
            self.analyzer.tool_consultar_scoring(cod_ine, actividad)

        texto = self.analyzer.respuesta_sin_scoring()
        logistica, agua_y_papel = texto.split("— industria agua**")
        agua, papel = agua_y_papel.split("SiteWise no dispone")
        self.assertIn("— centro logistico**", logistica)
        self.assertIn("Riesgo relativo: 70/100", logistica)
        self.assertIn("(>= 10 ha): 51 ha (aproximado), cumple", logistica)
        self.assertNotIn(">= 80 ha", logistica)
        self.assertIn("Riesgo relativo: 42/100", agua)
        self.assertIn("(>= 80 ha): 51 ha (aproximado), no_cumple", agua)
        self.assertIn("Evaluación con reglas provisionales", agua)
        self.assertNotIn(">= 10 ha", agua)
        self.assertIn("«industria papelera»", papel)
        self.assertNotIn("/100", papel)

    def setUp(self):
        with patch("sitewise.agent.analyzer.Groq"):
            self.mock_retriever = MagicMock()
            self.analyzer = SiteWiseAnalyzer(
                model_name="mock-llama",
                retriever=self.mock_retriever,
            )
            self.mock_client = MagicMock()
            self.analyzer.client = self.mock_client

    # --- Pruebas de las herramientas individuales ---
    def test_tool_buscar_municipios_con_resultados(self):
        """Verifica que la herramienta formatee correctamente los resultados devueltos por el retriever."""
        self.mock_retriever.buscar.return_value = [
            {
                "content": "PERFIL DE ORTUELLA...",
                "metadata": {
                    "nombre": "Ortuella",
                    "cod_ine": "48083",
                    "provincia": "Bizkaia",
                    "ccaa": "País Vasco",
                },
                "distance_score": 0.12,
            }
        ]

        resultado = self.analyzer.tool_buscar_municipios(
            query="Bizkaia suelo industrial",
            k=4,
            min_suelo_industrial_ha=10.0,
            provincia="Bizkaia",
        )

        self.assertIn("Ortuella", resultado)
        self.assertIn("48083", resultado)
        self.assertEqual(len(self.analyzer.ultimos_datos_recuperados), 1)
        self.assertIn("superficie cartografiada", self.analyzer.ultimos_datos_recuperados[0])

    def test_tool_buscar_municipios_sin_resultados(self):
        """Verifica el mensaje retornado cuando no hay municipios que cumplan los filtros."""
        self.mock_retriever.buscar.return_value = []

        resultado = self.analyzer.tool_buscar_municipios(query="inexistente")
        self.assertIn("No se han encontrado municipios", resultado)

    def test_tool_consultar_municipio_ine_existente(self):
        """Verifica la recuperación exacta de un municipio por INE."""
        self.analyzer.codigos_ine_verificados.add("48083")
        self.mock_retriever.buscar_municipio_por_ine.return_value = {
            "content": "PERFIL EXACTO ORTUELLA",
            "metadata": {"nombre": "Ortuella"},
        }

        resultado = self.analyzer.tool_consultar_municipio_ine("48083")
        self.assertIn("Ficha Municipal Exacta (INE 48083)", resultado)
        self.assertIn("PERFIL EXACTO ORTUELLA", resultado)
        self.assertIn("no informa de suelo libre", resultado)

    def test_tool_consultar_municipio_ine_no_encontrado(self):
        """Verifica el mensaje cuando el código INE no existe."""
        self.analyzer.codigos_ine_verificados.add("99999")
        self.mock_retriever.buscar_municipio_por_ine.return_value = None

        resultado = self.analyzer.tool_consultar_municipio_ine("99999")
        self.assertIn("No se encontró ningún municipio", resultado)

    # --- Pruebas del bucle de ejecución con LLM simulado ---
    def test_ejecutar_respuesta_directa_sin_tools(self):
        """Verifica que el agente devuelva la respuesta si el LLM no solicita herramientas."""
        mock_msg = MagicMock()
        mock_msg.tool_calls = None
        mock_msg.content = "Respuesta directa del consultor."
        self.mock_client.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=mock_msg, finish_reason="stop")]
        )

        respuesta, docs = self.analyzer.ejecutar("Pregunta directa")
        self.assertEqual(respuesta, "Respuesta directa del consultor.")
        self.assertEqual(docs, [])

    def test_ejecutar_incluye_historial_y_contexto_antes_del_mensaje_actual(self):
        mock_msg = MagicMock()
        mock_msg.tool_calls = None
        mock_msg.content = "Palencia mantiene el contexto de la fábrica papelera."
        self.mock_client.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=mock_msg, finish_reason="stop")]
        )

        self.analyzer.ejecutar(
            "¿Cuál tiene menos riesgo hídrico?",
            conversation_history=[
                {"role": "user", "content": "Quiero instalar una fábrica papelera."},
                {"role": "assistant", "content": "¿Tienes provincias preferidas?"},
                {"role": "user", "content": "Valladolid y Palencia."},
                {"role": "assistant", "content": "Las tendré en cuenta."},
            ],
            screen_context="Actividad elegida: industria_papelera",
        )

        mensajes = self.mock_client.chat.completions.create.call_args.kwargs["messages"]
        self.assertIn("no es evidencia factual", mensajes[1]["content"])
        mensajes_entrada = [mensaje for mensaje in mensajes if isinstance(mensaje, dict)]
        self.assertEqual(mensajes_entrada[-1]["content"], "¿Cuál tiene menos riesgo hídrico?")
        self.assertEqual(mensajes_entrada[-2]["role"], "assistant")

    def test_ejecutar_con_llamada_a_herramienta(self):
        """Verifica el flujo completo donde el LLM llama a buscar_municipios y luego responde."""
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_123"
        mock_tool_call.function.name = "buscar_municipios_sitewise"
        mock_tool_call.function.arguments = json.dumps({
            "query": "suelo industrial Bizkaia",
            "k": 2,
            "min_suelo_industrial_ha": 15.0,
            "provincia": "Bizkaia",
        })

        turn1_msg = MagicMock()
        turn1_msg.tool_calls = [mock_tool_call]
        turn1_msg.content = None

        turn2_msg = MagicMock()
        turn2_msg.tool_calls = None
        turn2_msg.content = "Basado en los datos, recomiendo Ortuella."

        self.mock_client.chat.completions.create.side_effect = [
            MagicMock(choices=[MagicMock(message=turn1_msg, finish_reason="tool_calls")]),
            MagicMock(choices=[MagicMock(message=turn2_msg, finish_reason="stop")]),
        ]

        self.mock_retriever.buscar.return_value = [
            {
                "content": "Ficha Ortuella: 56.5 ha suelo",
                "metadata": {
                    "nombre": "Ortuella",
                    "cod_ine": "48083",
                    "provincia": "Bizkaia",
                    "ccaa": "País Vasco",
                },
                "distance_score": 0.1,
            }
        ]

        respuesta, docs = self.analyzer.ejecutar("Busca suelo en Bizkaia")
        self.assertEqual(respuesta, "Basado en los datos, recomiendo Ortuella.")
        self.assertEqual(len(docs), 1)

    def test_agotar_tres_pasos_sin_evidencia_da_una_respuesta_util(self):
        self.analyzer.codigos_ine_verificados.add("99999")
        herramienta = MagicMock()
        herramienta.id = "call_ine"
        herramienta.function.name = "consultar_municipio_ine"
        herramienta.function.arguments = '{"cod_ine": "99999"}'
        mensaje = MagicMock(tool_calls=[herramienta])
        self.mock_client.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=mensaje, finish_reason="tool_calls")]
        )
        self.mock_retriever.buscar_municipio_por_ine.return_value = None

        respuesta, evidencia = self.analyzer.ejecutar(
            "¿Cuál de los dos tiene menos riesgo?", max_turns=3, max_ine_consults=0,
        )

        self.assertEqual(self.mock_client.chat.completions.create.call_count, 3)
        self.assertEqual(evidencia, [])
        self.assertIn("No pude verificar", respuesta)
        self.assertIn("indica sus nombres", respuesta)

    def test_scoring_de_getafe_bloquea_el_codigo_de_la_cabrera(self):
        self.analyzer.resolver_municipio = MagicMock(return_value={
            "estado": "encontrado", "nombre": "Getafe", "provincia": "Madrid", "cod_ine": "28065",
        })
        nota = {"nota": 45, "estado": "calculada", "confianza": 1, "motivo": "Dato de prueba"}
        self.analyzer.consultar_scoring = MagicMock(return_value={
            "municipio": {"nombre": "Getafe"},
            "evaluacion": {"riesgo": nota, "atractivo": nota, "cumple_minimos": "cumple"},
            "aviso_alcance": "Valoración municipal.",
        })
        self.analyzer.tool_resolver_municipio("Getafe", "Madrid")
        self.assertIn("no está verificado", self.analyzer.tool_consultar_scoring("28030", "centro_logistico"))
        self.assertIn("no está verificado", self.analyzer.tool_consultar_apetito("28030", natural=2))
        self.assertIn("no está verificado", self.analyzer.tool_consultar_municipio_ine("28030"))
        self.analyzer.consultar_scoring.assert_not_called()
        self.mock_retriever.buscar_municipio_por_ine.assert_not_called()
        self.assertTrue(any("Getafe" in doc and "28065" in doc for doc in self.analyzer.ultimos_datos_recuperados))
        evidencia = self.analyzer.tool_consultar_scoring("28065", "centro_logistico")
        self.assertIn("Getafe", evidencia)
        self.assertIn("/municipios/28065/evaluacion/", evidencia)
        self.analyzer.consultar_scoring.assert_called_once_with("28065", "centro_logistico")

    def test_resolver_homonimos_no_autoriza_ningun_candidato(self):
        self.analyzer.resolver_municipio = MagicMock(return_value={
            "estado": "ambiguo", "candidatos": [{"cod_ine": "28030"}, {"cod_ine": "28065"}],
        })
        self.assertIn("ambiguo", self.analyzer.tool_resolver_municipio("Municipio de prueba"))
        self.assertEqual(self.analyzer.codigos_ine_verificados, set())

    def test_el_analista_corrige_una_llamada_con_ine_equivocado(self):
        nota = {"nota": 45, "estado": "calculada", "confianza": 1, "motivo": "Dato de prueba"}
        self.analyzer.resolver_municipio = MagicMock(return_value={
            "estado": "encontrado", "nombre": "Getafe", "provincia": "Madrid", "cod_ine": "28065",
        })
        self.analyzer.consultar_scoring = MagicMock(return_value={
            "municipio": {"nombre": "Getafe"},
            "evaluacion": {"riesgo": nota, "atractivo": nota, "cumple_minimos": "cumple"},
            "aviso_alcance": "Valoración municipal.",
        })
        pasos = [
            ("consultar_scoring_sitewise", {"cod_ine": "28030", "actividad": "centro_logistico"}),
            ("resolver_municipio_sitewise", {"nombre": "Getafe"}),
            ("consultar_scoring_sitewise", {"cod_ine": "28065", "actividad": "centro_logistico"}),
        ]
        respuestas = []
        for i, (nombre, argumentos) in enumerate(pasos):
            llamada = MagicMock(id=f"call_{i}")
            llamada.function.name = nombre
            llamada.function.arguments = json.dumps(argumentos)
            respuestas.append(MagicMock(choices=[
                MagicMock(message=MagicMock(tool_calls=[llamada]), finish_reason="tool_calls"),
            ]))
        respuestas.append(MagicMock(choices=[
            MagicMock(message=MagicMock(tool_calls=[], content="Getafe cumple los mínimos."), finish_reason="stop"),
        ]))
        self.mock_client.chat.completions.create.side_effect = respuestas

        texto, evidencia = self.analyzer.ejecutar("Analiza Getafe para logística", max_turns=3)

        self.analyzer.consultar_scoring.assert_called_once_with("28065", "centro_logistico")
        self.assertIn("Getafe cumple", texto)
        self.assertTrue(any("28030" in doc and "no se consultaron" in doc for doc in evidencia))
        self.assertTrue(any("Getafe" in doc and "28065" in doc for doc in evidencia))

    def test_esquemas_de_resolucion_y_scoring_son_independientes(self):
        herramientas = {t["function"]["name"]: t["function"] for t in self.analyzer.tools_schema}
        self.assertEqual(herramientas["resolver_municipio_sitewise"]["parameters"]["required"], ["nombre"])
        self.assertEqual(
            set(herramientas["consultar_scoring_sitewise"]["parameters"]["required"]), {"cod_ine", "actividad"},
        )

    def test_ejecutar_con_feedback_supervisor(self):
        """Verifica que el feedback del supervisor se incluya en los mensajes enviados al LLM."""
        mock_msg = MagicMock()
        mock_msg.tool_calls = None
        mock_msg.content = "He corregido el análisis incluyendo los riesgos hídricos."
        self.mock_client.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=mock_msg, finish_reason="stop")]
        )

        respuesta, _ = self.analyzer.ejecutar(
            user_prompt="Fábrica en Navarra",
            feedback_supervisor="Falta evaluar el estrés hídrico de la zona.",
        )

        self.assertIn("He corregido", respuesta)
        llamada_args = self.mock_client.chat.completions.create.call_args[1]
        mensajes_enviados = llamada_args["messages"]
        contenidos = [m.get("content", "") for m in mensajes_enviados if isinstance(m, dict)]
        self.assertTrue(any("FEEDBACK DEL SUPERVISOR" in c for c in contenidos))


if __name__ == "__main__":
    unittest.main()
