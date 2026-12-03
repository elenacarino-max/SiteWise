"""
Módulo agent_graph.py: Orquestación multi-agente supervisada con LangGraph.
Implementa el ciclo de recomendación, auditoría con LLM Judge y feedback reflexivo.
"""

import logging
from typing import Any

from langgraph.graph import END, START, StateGraph

from sitewise.agent.analyzer import ErrorModeloAnalista, SiteWiseAgentDirect
from sitewise.agent.schemas import AlcanceEvaluacion, SiteWiseGraphState
from sitewise.agent.supervisor import SiteWiseSupervisor

logger = logging.getLogger(__name__)


class SiteWiseGraphOrchestrator:
    """Orquestador LangGraph que integra el Agente Analista y el LLM Judge."""

    def __init__(
        self,
        analyst_agent: SiteWiseAgentDirect | None = None,
        supervisor: SiteWiseSupervisor | None = None,
        max_revisions: int = 2,
        max_turnos_analista: int = 5,
        consultas_ine_adicionales: int = 2,
    ):
        self.analyst = analyst_agent or SiteWiseAgentDirect()
        self.supervisor = supervisor or SiteWiseSupervisor()
        self.max_revisions = max_revisions
        self.max_turnos_analista = max_turnos_analista
        self.consultas_ine_adicionales = consultas_ine_adicionales
        self.graph = self._build_graph()

    def node_analyst(self, state: SiteWiseGraphState) -> dict[str, Any]:
        """Nodo del Agente Analista: busca datos y redacta o refina la recomendación."""
        user_query = state["user_query"]
        feedback_history = state.get("feedback_history", [])
        revision_count = state.get("revision_count", 0)

        if feedback_history:
            logger.info(
                "Analista ejecutando ronda de corrección #%d con %d entrada(s) de feedback...",
                revision_count,
                len(feedback_history),
            )
        else:
            logger.info("Analista iniciando primera prospección para el usuario...")

        try:
            response_text, docs = self.analyst.ejecutar(
                user_prompt=user_query,
                feedback_history=feedback_history,
                conversation_history=state.get("conversation_history", []),
                screen_context=state.get("screen_context", ""),
                max_turns=self.max_turnos_analista,
                max_ine_consults=self.consultas_ine_adicionales,
            )
        except ErrorModeloAnalista as exc:
            return {
                "fallo_analista": exc.codigo, "reintentar_en": exc.reintentar_en,
                "is_approved": False,
                "alcance": AlcanceEvaluacion.NO_VERIFICABLE,
            }

        alcance = self.analyst.alcance
        return {
            "agent_response": response_text,
            "context_docs": docs,
            "fallo_analista": None,
            "reintentar_en": None,
            "requires_supervision": bool(docs) or alcance == AlcanceEvaluacion.NO_VERIFICABLE,
            "alcance": alcance if isinstance(alcance, AlcanceEvaluacion) else AlcanceEvaluacion.GENERAL,
        }

    def node_supervisor(self, state: SiteWiseGraphState) -> dict[str, Any]:
        """Nodo del LLM Judge: audita la fidelidad de datos, análisis de riesgos y logística."""
        logger.info("LLM Judge auditando la propuesta del analista...")

        veredicto = self.supervisor.supervisar(
            user_query=(
                f"Contexto conversacional:\n{state.get('screen_context', '')}\n\n"
                f"Mensaje actual:\n{state['user_query']}"
            ),
            agent_response=state["agent_response"],
            context_docs=state.get("context_docs", []),
            alcance=state.get("alcance", AlcanceEvaluacion.GENERAL),
        )

        feedback_list = list(state.get("feedback_history", []))
        if not veredicto.aprobado and veredicto.feedback_mejora:
            feedback_list.append(veredicto.feedback_mejora)

        revision_count = state.get("revision_count", 0) + 1

        logger.info(
            "Dictamen del Juez: Aprobado=%s | Calidad=%d/5 | Datos verificados=%s | Riesgos evaluados=%s",
            veredicto.aprobado,
            veredicto.puntuacion_calidad,
            veredicto.datos_contrastados,
            veredicto.analisis_riesgos_adecuado,
        )

        if not veredicto.aprobado:
            logger.warning(
                "Rechazo del Juez (iteración %d) | Logística adecuada=%s | Fallo técnico=%s",
                revision_count,
                veredicto.analisis_logistica_adecuado,
                veredicto.fallo_tecnico,
            )

        return {
            "judge_evaluation": veredicto.model_dump(),
            "is_approved": veredicto.aprobado,
            "feedback_history": feedback_list,
            "revision_count": revision_count,
        }

    def node_finalizer(self, state: SiteWiseGraphState) -> dict[str, Any]:
        """Nodo de cierre: formatea la respuesta con la acreditación de auditoría del Juez."""
        if not state["agent_response"] and state.get("fallo_analista"):
            aviso = (
                "Groq alcanzó su límite de uso. Vuelve a intentarlo más tarde."
                if state["fallo_analista"] == "limite" else "El modelo analista no pudo responder."
            )
            return {"final_output": aviso}
        if not state.get("requires_supervision", False):
            return {"final_output": state["agent_response"]}
        dictamen = state.get("judge_evaluation") or {}
        puntuacion = dictamen.get("puntuacion_calidad", 1)
        aprobado = state.get("is_approved", False)
        revisado = state.get("revision_count", 1)

        insignia_estado = "Aprobado y contrastado con datos reales ✅" if aprobado else "Revisado con advertencias ⚠️"

        feedback_history = state.get("feedback_history", [])
        aviso_pendiente = ""
        if not aprobado and feedback_history:
            aviso_pendiente = f"\n- **Observaciones pendientes:** {feedback_history[-1]}"

        pie_supervision = (
            f"\n\n---\n"
            f"🛡️ **Control de Calidad SiteWise (LLM Judge):** {insignia_estado}\n"
            f"- **Puntuación de rigor técnico:** {puntuacion}/5\n"
            f"- **Auditoría de riesgos y logística:** {'Completa' if dictamen.get('analisis_riesgos_adecuado') else 'Parcial'}\n"
            f"- **Fidelidad de datos verificada:** {'100% verificada' if dictamen.get('datos_contrastados') else 'Requiere verificación manual'}\n"
            f"- **Iteraciones de supervisión:** {revisado}"
            f"{aviso_pendiente}"
        )

        final_text = state["agent_response"] + pie_supervision
        return {"final_output": final_text}

    def route_decision(self, state: SiteWiseGraphState) -> str:
        """Determina si la propuesta pasa la auditoría o necesita volver al analista."""
        is_approved = state.get("is_approved", False)
        revision_count = state.get("revision_count", 0)

        if state.get("fallo_analista") or (state.get("judge_evaluation") or {}).get("fallo_tecnico"):
            return "finalizar"
        if is_approved:
            logger.info("Recomendación APROBADA por el supervisor. Finalizando...")
            return "finalizar"

        if revision_count >= self.max_revisions:
            logger.warning("Alcanzado límite de %d revisiones. Entregando con aviso...", self.max_revisions)
            return "finalizar"

        logger.info("Recomendación RECHAZADA. Reenviando al analista con instrucciones de mejora...")
        return "corregir"

    def _build_graph(self):
        workflow = StateGraph(SiteWiseGraphState)

        workflow.add_node("analista", self.node_analyst)
        workflow.add_node("supervisor", self.node_supervisor)
        workflow.add_node("finalizador", self.node_finalizer)

        workflow.add_edge(START, "analista")
        workflow.add_conditional_edges(
            "analista", lambda state: (
                "finalizar" if state.get("fallo_analista") or not state.get("requires_supervision")
                else "supervisor"
            ),
            {"supervisor": "supervisor", "finalizar": "finalizador"},
        )

        workflow.add_conditional_edges(
            "supervisor",
            self.route_decision,
            {
                "finalizar": "finalizador",
                "corregir": "analista",
            },
        )

        workflow.add_edge("finalizador", END)

        return workflow.compile()

    def run(
        self,
        user_query: str,
        conversation_history: list[dict[str, str]] | None = None,
        screen_context: str = "",
    ) -> dict[str, Any]:
        """Punto de entrada principal para ejecutar la consulta del usuario en el grafo."""
        initial_state: SiteWiseGraphState = {
            "user_query": user_query,
            "conversation_history": conversation_history or [],
            "screen_context": screen_context,
            "agent_response": "",
            "context_docs": [],
            "judge_evaluation": None,
            "feedback_history": [],
            "revision_count": 0,
            "is_approved": False,
            "fallo_analista": None,
            "reintentar_en": None,
            "requires_supervision": False,
            "alcance": AlcanceEvaluacion.GENERAL,
            "final_output": "",
        }

        final_state = self.graph.invoke(initial_state)
        return final_state


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("DEMOSTRACIÓN DEL GRAFO MULTI-AGENTE SUPERVISADO (SITEWISE + LANGGRAPH)")
    print("=" * 80)

    orquestador = SiteWiseGraphOrchestrator(max_revisions=2)

    pregunta = (
        "Quiero establecer una fábrica de conservas vegetales en Navarra o Aragón con al menos 8 ha de suelo. "
        "El acceso a agua limpia y buen enlace con autovía son vitales. Analiza las alternativas y los riesgos hídricos."
    )

    print(f"\nConsulta recibida: '{pregunta}'\n")
    resultado = orquestador.run(pregunta)

    print("\n" + "=" * 80)
    print("RESULTADO FINAL SUPERVISADO ENTREGADO AL USUARIO:")
    print("=" * 80)
    print(resultado["final_output"])
