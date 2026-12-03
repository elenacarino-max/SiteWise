"""
Módulo supervisor.py: LLM Judge / Auditor de calidad y veracidad para SiteWise.
Evalúa de forma independiente las respuestas del Agente Analista contrastándolas
con los datos reales recuperados del RAG.
"""

import logging
import os

from dotenv import load_dotenv
from groq import APIStatusError, Groq, RateLimitError
from pydantic import ValidationError

from sitewise.agent.contexto import limitar_fragmentos
from sitewise.agent.groq_errores import (
    GeneracionIncompleta,
    comprobar_generacion,
    segundos_reintento,
)
from sitewise.agent.prompts import (
    SUPERVISOR_AUDIT_TEMPLATE,
    SUPERVISOR_SYSTEM_PROMPT,
)
from sitewise.agent.schemas import AlcanceEvaluacion, DictamenGroq, JudgeEvaluation

load_dotenv()
logger = logging.getLogger(__name__)
LIMITE_SALIDA_SUPERVISOR = 1024
MODELO_SUPERVISOR_POR_DEFECTO = "openai/gpt-oss-20b"
# Modelos con modo estricto según https://console.groq.com/docs/structured-outputs
MODELOS_SUPERVISOR_ESTRICTOS = frozenset({
    MODELO_SUPERVISOR_POR_DEFECTO,
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "meta-models/muse-spark-open",
})

# Se envían solo los tipos primitivos, sin metadatos ni restricciones de Pydantic.
_dictamen = DictamenGroq.model_json_schema()
FORMATO_DICTAMEN = {
    "type": "json_schema",
    "json_schema": {
        "name": "dictamen_sitewise",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                campo: {"type": propiedades["type"]}
                for campo, propiedades in _dictamen["properties"].items()
            },
            "required": _dictamen["required"],
            "additionalProperties": False,
        },
    },
}


def _fallo(codigo: str, espera: int | None = None) -> JudgeEvaluation:
    return JudgeEvaluation(
        aprobado=False,
        puntuacion_calidad=1,
        datos_contrastados=False,
        analisis_riesgos_adecuado=False,
        analisis_logistica_adecuado=False,
        feedback_mejora="No verificado: el supervisor no pudo completar la revisión.",
        fallo_tecnico=True,
        codigo_fallo=codigo,
        reintentar_en=espera,
    )


class ModeloSupervisorIncompatible(ValueError):
    """Configuración que no permite Structured Outputs en modo estricto."""


class SiteWiseSupervisor:
    """LLM Judge / Agente Supervisor que audita fidelidad factual, riesgos y adecuación logística."""

    SUPERVISOR_PROMPT = SUPERVISOR_SYSTEM_PROMPT

    def __init__(self, model_name: str | None = None):
        self.model = (
            (model_name or "").strip()
            or os.getenv("GROQ_SUPERVISOR_MODEL", "").strip()
            or MODELO_SUPERVISOR_POR_DEFECTO
        )
        if self.model not in MODELOS_SUPERVISOR_ESTRICTOS:
            raise ModeloSupervisorIncompatible(
                "GROQ_SUPERVISOR_MODEL debe ser compatible con Structured Outputs estricto. "
                "Configura un modelo compatible o deja la variable vacía para usar openai/gpt-oss-20b."
            )
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def supervisar(
        self,
        user_query: str,
        agent_response: str,
        context_docs: list[str],
        *,
        alcance: AlcanceEvaluacion = AlcanceEvaluacion.GENERAL,
    ) -> JudgeEvaluation:
        """
        Audita la respuesta del agente frente al contexto real devuelto por el RAG.
        Devuelve un objeto validado `JudgeEvaluation`.
        """
        docs_unicos = list(dict.fromkeys(doc for doc in context_docs if doc and doc.strip()))
        contexto_unificado = (
            "\n---\n".join(limitar_fragmentos(docs_unicos, 4200))
            if docs_unicos
            else "No se aportó contexto del retriever."
        )

        user_content = SUPERVISOR_AUDIT_TEMPLATE.format(
            alcance=alcance.value,
            user_query=user_query,
            contexto_unificado=contexto_unificado,
            agent_response=agent_response,
        )

        messages = [
            {"role": "system", "content": self.SUPERVISOR_PROMPT},
            {"role": "user", "content": user_content},
        ]

        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format=FORMATO_DICTAMEN,
                temperature=0.0,
                max_completion_tokens=LIMITE_SALIDA_SUPERVISOR,
                **({"reasoning_effort": "low"} if self.model.startswith("openai/gpt-oss-") else {}),
            )
            comprobar_generacion(completion, componente="supervisor", limite=LIMITE_SALIDA_SUPERVISOR)
            raw_json = completion.choices[0].message.content or ""
            dictamen = DictamenGroq.model_validate_json(raw_json)
            veredicto = JudgeEvaluation(**dictamen.model_dump())
            motivo = "aprobado"
            veto = False
            exigir_riesgos = alcance in {
                AlcanceEvaluacion.SECTORIAL, AlcanceEvaluacion.MIXTO, AlcanceEvaluacion.GENERAL,
            }
            if not dictamen.datos_contrastados:
                motivo = "fidelidad_no_confirmada"
            elif exigir_riesgos and not dictamen.analisis_riesgos_adecuado:
                motivo = "riesgos_sectoriales_insuficientes"
            elif not dictamen.aprobado:
                motivo = "rechazo_del_juez"
            if motivo in {"fidelidad_no_confirmada", "riesgos_sectoriales_insuficientes"}:
                veto = dictamen.aprobado
                veredicto.aprobado = False
            logger.log(
                logging.INFO if veredicto.aprobado else logging.WARNING,
                "Auditoría SiteWise: alcance=%s juez=%s fidelidad=%s riesgos=%s logística=%s veto=%s final=%s motivo=%s",
                alcance.value, dictamen.aprobado, dictamen.datos_contrastados,
                dictamen.analisis_riesgos_adecuado, dictamen.analisis_logistica_adecuado,
                veto, veredicto.aprobado, motivo,
            )
            return veredicto
        except GeneracionIncompleta:
            return _fallo("generacion_incompleta")
        except RateLimitError as error:
            espera = segundos_reintento(error)
            logger.warning("Groq supervisor: alcance=%s HTTP 429; espera=%s.", alcance.value, espera)
            return _fallo("limite_groq", espera)
        except APIStatusError as error:
            cuerpo = error.body if isinstance(error.body, dict) else {}
            detalle = cuerpo.get("error", cuerpo)
            json_invalido = isinstance(detalle, dict) and detalle.get("code") == "json_validate_failed"
            codigo = "json_validate_failed" if json_invalido else "error_groq"
            logger.warning("Groq supervisor: alcance=%s HTTP %s; motivo=%s.", alcance.value, error.status_code, codigo)
            return _fallo(codigo)
        except ValidationError:
            logger.warning("Groq supervisor: alcance=%s; motivo=dictamen_invalido.", alcance.value)
            return _fallo("dictamen_invalido")
        except Exception as error:  # noqa: BLE001 - La revisión falla de forma cerrada.
            logger.error("Groq supervisor: alcance=%s; fallo técnico de tipo %s.", alcance.value, type(error).__name__)
            return _fallo("error_groq")


if __name__ == "__main__":
    print("\n--- TEST UNITARIO DEL LLM SUPERVISOR ---")
    supervisor = SiteWiseSupervisor()

    query_test = "Quiero suelo industrial en Bizkaia con conexión a autovía."
    fake_docs = [
        "PERFIL MUNICIPAL DE ORDITXU (INE: 99999). Suelo industrial: 12 ha. Distancia a autovía: 3.2 km. Estrés hídrico: 45.0%. Siniestros forestales: 4."
    ]
    fake_response = (
        "Te recomiendo Orditxu (INE 99999). Tiene 80 hectáreas de suelo industrial y 0% de estrés hídrico."
    )

    veredicto = supervisor.supervisar(query_test, fake_response, fake_docs)
    print("\nDictamen del Supervisor:")
    print(f"Aprobado: {veredicto.aprobado}")
    print(f"Puntuación: {veredicto.puntuacion_calidad}/5")
    print(f"Datos contrastados: {veredicto.datos_contrastados}")
    print(f"Análisis de riesgos adecuado: {veredicto.analisis_riesgos_adecuado}")
    print(f"Feedback: {veredicto.feedback_mejora}")
