"""
Pruebas unitarias para el Supervisor / LLM Judge de SiteWise con LLM simulado.
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from groq import Groq
from httpx import Client, MockTransport, Response

from sitewise.agent.schemas import AlcanceEvaluacion, JudgeEvaluation
from sitewise.agent.supervisor import ModeloSupervisorIncompatible, SiteWiseSupervisor


class TestSiteWiseSupervisor(unittest.TestCase):
    """Batería de pruebas para el auditor de calidad y veracidad."""

    def test_sin_supervisor_explicito_no_hereda_llama_del_analista(self):
        with (
            patch.dict("os.environ", {"GROQ_MODEL": "llama-3.1-8b-instant", "GROQ_SUPERVISOR_MODEL": ""}),
            patch("sitewise.agent.supervisor.Groq"),
        ):
            self.assertEqual(SiteWiseSupervisor().model, "openai/gpt-oss-20b")

    def test_supervisor_incompatible_se_rechaza_antes_de_crear_el_cliente(self):
        with (
            patch.dict("os.environ", {"GROQ_SUPERVISOR_MODEL": "llama-3.1-8b-instant"}),
            patch("sitewise.agent.supervisor.Groq") as groq,
            self.assertRaises(ModeloSupervisorIncompatible),
        ):
            SiteWiseSupervisor()
        groq.assert_not_called()

    def test_preserva_qwen_configurado(self):
        with (
            patch.dict("os.environ", {"GROQ_SUPERVISOR_MODEL": "qwen/qwen3.8-27b"}),
            patch("sitewise.agent.supervisor.Groq"),
        ):
            self.assertEqual(SiteWiseSupervisor().model, "qwen/qwen3.8-27b")

    def setUp(self):
        # Inicializamos el supervisor simulando el cliente de Groq
        with patch("sitewise.agent.supervisor.Groq"):
            self.supervisor = SiteWiseSupervisor(model_name="openai/gpt-oss-20b")
            self.mock_client = MagicMock()
            self.supervisor.client = self.mock_client

    def test_supervisar_aprobado_exitoso(self):
        """Verifica que una respuesta aprobada por el juez devuelva un JudgeEvaluation positivo."""
        mock_veredicto = {
            "aprobado": True,
            "puntuacion_calidad": 5,
            "datos_contrastados": True,
            "analisis_riesgos_adecuado": True,
            "analisis_logistica_adecuado": True,
            "feedback_mejora": "Excelente recomendación basada en datos reales.",
        }

        mock_choice = MagicMock(finish_reason="stop")
        mock_choice.message.content = json.dumps(mock_veredicto)
        self.mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        evaluacion = self.supervisor.supervisar(
            user_query="Planta industrial en Bizkaia",
            agent_response="Recomiendo Ortuella con 56 ha de suelo.",
            context_docs=["Ficha de Ortuella: Suelo industrial 56.5 ha."],
        )

        self.assertIsInstance(evaluacion, JudgeEvaluation)
        self.assertTrue(evaluacion.aprobado)
        self.assertEqual(evaluacion.puntuacion_calidad, 5)
        self.assertTrue(evaluacion.datos_contrastados)
        self.assertTrue(evaluacion.analisis_riesgos_adecuado)
        formato = self.mock_client.chat.completions.create.call_args.kwargs["response_format"]
        self.assertEqual(formato["type"], "json_schema")
        self.assertIs(formato["json_schema"]["strict"], True)
        esquema = formato["json_schema"]["schema"]
        self.assertFalse(esquema["additionalProperties"])
        self.assertEqual(set(esquema["required"]), set(mock_veredicto))
        self.assertEqual(set(esquema["properties"]), set(mock_veredicto))
        self.assertFalse(evaluacion.fallo_tecnico)

    def test_supervisar_no_aprueba_si_el_propio_dictamen_detecta_omisiones(self):
        mock_choice = MagicMock(finish_reason="stop")
        mock_choice.message.content = json.dumps({
            "aprobado": True,
            "puntuacion_calidad": 2,
            "datos_contrastados": False,
            "analisis_riesgos_adecuado": False,
            "analisis_logistica_adecuado": True,
            "feedback_mejora": "Invierte el sentido de la nota y omite riesgos ambientales.",
        })
        self.mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        evaluacion = self.supervisor.supervisar(
            user_query="Analiza Getafe para logística.",
            agent_response="El riesgo es bajo (85,69/100).",
            context_docs=["Getafe: riesgo relativo 85,69/100."],
        )

        self.assertFalse(evaluacion.aprobado)
        self.assertFalse(evaluacion.fallo_tecnico)

    def test_conil_sin_scoring_sigue_sujeto_a_fidelidad_y_al_veredicto(self):
        fuente = (
            'API SiteWise: {"estado":"sin_scoring_sectorial","municipio":"Conil de la Frontera",'
            '"cod_ine":"11014","actividad":"industria_papelera","suelo":"51,18 ha cartografiadas aproximadas"}'
        )
        casos = [
            ("No hay scoring papelero. Hay unas 51,18 ha cartografiadas.", True, True, True, "aprobado"),
            ("El municipio es apto y tiene una nota de 95.", True, False, False, "fidelidad_no_confirmada"),
            ("Hay 51,18 ha disponibles.", False, False, False, "fidelidad_no_confirmada"),
            ("Hay 51,18 ha cartografiadas exactas.", False, False, False, "fidelidad_no_confirmada"),
            ("Hay una limitación.", False, True, False, "rechazo_del_juez"),
        ]
        crear = self.mock_client.chat.completions.create
        for texto, aprobado, fidelidad, esperado, motivo in casos:
            with self.subTest(motivo=motivo, texto=texto):
                crear.return_value = MagicMock(choices=[MagicMock(finish_reason="stop", message=MagicMock(content=json.dumps({
                    "aprobado": aprobado, "puntuacion_calidad": 4,
                    "datos_contrastados": fidelidad, "analisis_riesgos_adecuado": False,
                    "analisis_logistica_adecuado": True, "feedback_mejora": "Contenido privado de prueba.",
                })))])
                with self.assertLogs("sitewise.agent.supervisor", level="INFO") as registro:
                    resultado = self.supervisor.supervisar(
                        "Instalar una fábrica de papel en Conil de la Frontera.", texto, [fuente],
                        alcance=AlcanceEvaluacion.SIN_SCORING,
                    )

                self.assertEqual(resultado.aprobado, esperado)
                self.assertFalse(resultado.fallo_tecnico)
                auditoria = " ".join(registro.output)
                self.assertIn(f"motivo={motivo}", auditoria)
                self.assertIn(f"veto={aprobado and not esperado}", auditoria)
                self.assertNotIn(texto, auditoria)
                self.assertNotIn("Contenido privado", auditoria)
                self.assertIn(
                    "Alcance de herramientas confirmado por SiteWise: municipal_sin_scoring",
                    crear.call_args.kwargs["messages"][1]["content"],
                )

    def test_el_modelo_no_puede_incluir_fallo_tecnico(self):
        mock_choice = MagicMock(finish_reason="stop")
        mock_choice.message.content = json.dumps({
            "aprobado": True,
            "puntuacion_calidad": 5,
            "datos_contrastados": True,
            "analisis_riesgos_adecuado": True,
            "analisis_logistica_adecuado": True,
            "feedback_mejora": "Aprobado.",
            "fallo_tecnico": False,
        })
        self.mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        evaluacion = self.supervisor.supervisar("Consulta X", "Respuesta Y", ["Evidencia Z"])

        self.assertTrue(evaluacion.fallo_tecnico)
        self.assertFalse(evaluacion.aprobado)

    def test_supervisar_rechazado_por_alucinacion(self):
        """Verifica que el supervisor detecte alucinaciones y rechace la propuesta."""
        mock_veredicto = {
            "aprobado": False,
            "puntuacion_calidad": 1,
            "datos_contrastados": False,
            "analisis_riesgos_adecuado": False,
            "analisis_logistica_adecuado": True,
            "feedback_mejora": "Se inventaron datos de suelo y no se evaluó el estrés hídrico.",
        }

        mock_choice = MagicMock(finish_reason="stop")
        mock_choice.message.content = json.dumps(mock_veredicto)
        self.mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        evaluacion = self.supervisor.supervisar(
            user_query="Planta industrial",
            agent_response="Recomiendo municipio X con 500 ha de suelo inventado.",
            context_docs=["Ficha municipio X: Suelo 10 ha."],
        )

        self.assertFalse(evaluacion.aprobado)
        self.assertEqual(evaluacion.puntuacion_calidad, 1)
        self.assertFalse(evaluacion.datos_contrastados)
        self.assertIn("inventaron datos", evaluacion.feedback_mejora)

    def test_supervisar_error_parseo_no_aprueba(self):
        """Comprueba que si el modelo devuelve un JSON inválido, el dictamen sea NO VERIFICADO (rechazado)."""
        mock_choice = MagicMock(finish_reason="stop")
        mock_choice.message.content = "Texto sin formato JSON válido {"
        self.mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        evaluacion = self.supervisor.supervisar(
            user_query="Consulta X",
            agent_response="Respuesta Y",
            context_docs=["Doc Z"],
        )

        # Regla de seguridad: NUNCA aprobar ante fallo de parseo
        self.assertFalse(evaluacion.aprobado)
        self.assertEqual(evaluacion.puntuacion_calidad, 1)
        self.assertFalse(evaluacion.datos_contrastados)
        self.assertIn("No verificado", evaluacion.feedback_mejora)

    def test_supervisar_error_api_no_aprueba(self):
        """Comprueba que si falla la comunicación con la API, el dictamen sea NO VERIFICADO (rechazado)."""
        self.mock_client.chat.completions.create.side_effect = RuntimeError("Conexión perdida con Groq")

        evaluacion = self.supervisor.supervisar(
            user_query="Consulta X",
            agent_response="Respuesta Y",
            context_docs=["Doc Z"],
        )

        # Regla de seguridad: NUNCA aprobar ante error de API
        self.assertFalse(evaluacion.aprobado)
        self.assertEqual(evaluacion.puntuacion_calidad, 1)
        self.assertFalse(evaluacion.datos_contrastados)
        self.assertIn("No verificado", evaluacion.feedback_mejora)

    def test_payload_real_y_fallo_400_sin_exponer_la_generacion(self):
        solicitudes = []

        def responder(request):
            solicitudes.append(json.loads(request.content))
            return Response(400, json={"error": {
                "code": "json_validate_failed", "failed_generation": "contenido_privado",
            }})

        with Client(transport=MockTransport(responder)) as http:
            self.supervisor.client = Groq(api_key="ficticia", http_client=http, max_retries=0)
            with self.assertLogs("sitewise.agent.supervisor", level="WARNING") as registro:
                veredicto = self.supervisor.supervisar("Consulta privada", "Respuesta privada", [])
        self.assertEqual(len(solicitudes), 1)
        payload = solicitudes[0]
        self.assertEqual(payload["model"], "openai/gpt-oss-20b")
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["max_completion_tokens"], 1024)
        self.assertEqual(payload["temperature"], 0.0)
        self.assertEqual(payload["response_format"]["type"], "json_schema")
        contrato = payload["response_format"]["json_schema"]
        self.assertTrue(contrato["strict"])
        self.assertFalse(contrato["schema"]["additionalProperties"])
        self.assertTrue(all(set(prop) == {"type"} for prop in contrato["schema"]["properties"].values()))
        self.assertEqual(veredicto.codigo_fallo, "json_validate_failed")
        self.assertFalse(veredicto.aprobado)
        self.assertNotIn("privad", " ".join(registro.output))

    def test_cuota_del_supervisor_conserva_la_espera(self):
        def responder(_):
            return Response(429, headers={"Retry-After": "5.1"}, json={"error": {"message": "Cuota"}})

        with Client(transport=MockTransport(responder)) as http:
            self.supervisor.client = Groq(api_key="ficticia", http_client=http, max_retries=0)
            veredicto = self.supervisor.supervisar("Consulta", "Respuesta", [])
        self.assertEqual(veredicto.codigo_fallo, "limite_groq")
        self.assertEqual(veredicto.reintentar_en, 6)
        self.assertFalse(veredicto.aprobado)

    def test_descarta_dictamen_truncado_aunque_parezca_aprobado(self):
        self.mock_client.chat.completions.create.return_value = MagicMock(
            usage=MagicMock(completion_tokens=1024),
            choices=[MagicMock(finish_reason="length", message=MagicMock(content=json.dumps({
                "aprobado": True, "puntuacion_calidad": 5, "datos_contrastados": True,
                "analisis_riesgos_adecuado": True, "analisis_logistica_adecuado": True,
                "feedback_mejora": "Contenido privado.",
            })))],
        )
        with self.assertLogs("uvicorn.error", level="WARNING") as registro:
            dictamen = self.supervisor.supervisar("Consulta", "Borrador", ["Evidencia"])
        self.assertFalse(dictamen.aprobado)
        self.assertTrue(dictamen.fallo_tecnico)
        self.assertEqual(dictamen.codigo_fallo, "generacion_incompleta")
        self.assertIn("finish_reason=length tokens_salida=1024 límite=1024", registro.output[0])
        self.assertNotIn("Contenido privado", registro.output[0])


if __name__ == "__main__":
    unittest.main()
