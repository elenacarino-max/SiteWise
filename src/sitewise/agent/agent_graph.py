"""
Módulo agent_graph.py: Orquestación multi-agente supervisada con LangGraph
y exportación opcional a PDF mediante SiteWiseReportWritter.
"""

import logging
from pathlib import Path
from typing import Any

import pandas as pd
from langgraph.graph import END, START, StateGraph

from sitewise.agent.analyzer import ErrorModeloAnalista, SiteWiseAgentDirect
from sitewise.agent.schemas import SiteWiseGraphState
from sitewise.agent.supervisor import SiteWiseSupervisor
from sitewise.common.writter import ErrorExportacionPDF, SiteWiseReportWritter

logger = logging.getLogger(__name__)


def formatear_tabla_entrada(tabla: str | pd.DataFrame | list[dict[str, Any]] | None) -> str:
    """Convierte datos tabulados en texto Markdown legible para el analista y el supervisor."""
    if tabla is None:
        return ""
    if isinstance(tabla, pd.DataFrame):
        return "" if tabla.empty else tabla.to_markdown(index=False)
    if isinstance(tabla, list):
        return "" if not tabla else pd.DataFrame(tabla).to_markdown(index=False)
    return tabla.strip()


class SiteWiseGraphOrchestrator:
    """Orquestador LangGraph que integra Analista, Supervisor y exportador PDF."""

    def __init__(
        self,
        analyst_agent: SiteWiseAgentDirect | None = None,
        supervisor: SiteWiseSupervisor | None = None,
        report_writter: SiteWiseReportWritter | None = None,
        ruta_pdf_defecto: str | Path = "informe_sitewise.pdf",
        max_revisions: int = 2,
        max_turnos_analista: int = 5,
        consultas_ine_adicionales: int = 2,
    ):
        self.analyst = analyst_agent or SiteWiseAgentDirect()
        self.supervisor = supervisor or SiteWiseSupervisor()
        self.writter = report_writter or SiteWiseReportWritter()
        self.ruta_pdf_defecto = Path(ruta_pdf_defecto)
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
                max_turns=self.max_turnos_analista,
                max_ine_consults=self.consultas_ine_adicionales,
            )
        except ErrorModeloAnalista as exc:
            return {"fallo_analista": exc.codigo, "is_approved": False}

        # Conserva documentos previos (p. ej. tabla de entrada) junto con los recuperados en tools
        docs_combinados = list(dict.fromkeys(list(state.get("context_docs", [])) + docs))

        return {
            "agent_response": response_text,
            "context_docs": docs_combinados,
            "fallo_analista": None,
        }

    def node_supervisor(self, state: SiteWiseGraphState) -> dict[str, Any]:
        """Nodo del LLM Judge: audita fidelidad de datos, riesgos y logística."""
        logger.info("LLM Judge auditando la propuesta del analista...")

        veredicto = self.supervisor.supervisar(
            user_query=state["user_query"],
            agent_response=state["agent_response"],
            context_docs=state.get("context_docs", []),
        )

        feedback_list = list(state.get("feedback_history", []))
        if not veredicto.aprobado and veredicto.feedback_mejora:
            feedback_list.append(veredicto.feedback_mejora)

        revision_count = state.get("revision_count", 0) + 1

        return {
            "judge_evaluation": veredicto.model_dump(),
            "is_approved": veredicto.aprobado,
            "feedback_history": feedback_list,
            "revision_count": revision_count,
        }

    def node_export_pdf(self, state: SiteWiseGraphState) -> dict[str, Any]:
        """Exporta a PDF el análisis ya revisado por el supervisor."""
        if not state.get("agent_response"):
            return {"pdf_path": None}

        destino = Path(state.get("ruta_pdf") or self.ruta_pdf_defecto)
        try:
            ruta = self.writter.generar_pdf(
                contenido_informe=state["agent_response"],
                ruta_pdf=destino,
                subtitulo=f"Consulta: {state['user_query'][:120]}",
            )
            return {"pdf_path": str(ruta)}
        except ErrorExportacionPDF as exc:
            logger.error("Fallo al exportar PDF: %s", exc)
            return {"pdf_path": None}

    def node_finalizer(self, state: SiteWiseGraphState) -> dict[str, Any]:
        """Nodo de cierre: formatea la respuesta con la acreditación del Juez y el PDF si aplica."""
        if not state["agent_response"] and state.get("fallo_analista"):
            aviso = (
                "Groq alcanzó su límite de uso. Espera un minuto y vuelve a intentarlo."
                if state["fallo_analista"] == "limite"
                else "El modelo analista no pudo responder."
            )
            return {"final_output": aviso}

        dictamen = state.get("judge_evaluation") or {}
        puntuacion = dictamen.get("puntuacion_calidad", 1)
        aprobado = state.get("is_approved", False)
        revisado = state.get("revision_count", 1)

        insignia_estado = (
            "Aprobado y contrastado con datos reales ✅"
            if aprobado
            else "Revisado con advertencias ⚠️"
        )

        feedback_history = state.get("feedback_history", [])
        aviso_pendiente = ""
        if not aprobado and feedback_history:
            aviso_pendiente = f"\n- **Observaciones pendientes:** {feedback_history[-1]}"

        linea_pdf = ""
        if state.get("generar_pdf"):
            linea_pdf = (
                f"\n- **Informe PDF:** `{state['pdf_path']}`"
                if state.get("pdf_path")
                else "\n- **Informe PDF:** No pudo generarse"
            )

        pie_supervision = (
            f"\n\n---\n"
            f"🛡️ **Control de Calidad SiteWise (LLM Judge):** {insignia_estado}\n"
            f"- **Puntuación de rigor técnico:** {puntuacion}/5\n"
            f"- **Auditoría de riesgos y logística:** {'Completa' if dictamen.get('analisis_riesgos_adecuado') else 'Parcial'}\n"
            f"- **Fidelidad de datos verificada:** {'100% verificada' if dictamen.get('datos_contrastados') else 'Requiere verificación manual'}\n"
            f"- **Iteraciones de supervisión:** {revisado}"
            f"{linea_pdf}"
            f"{aviso_pendiente}"
        )

        return {"final_output": state["agent_response"] + pie_supervision}

    def route_after_supervisor(self, state: SiteWiseGraphState) -> str:
        """Decide si se corrige con el analista o se pasa al cierre/PDF."""
        is_approved = state.get("is_approved", False)
        revision_count = state.get("revision_count", 0)

        if state.get("fallo_analista") or (state.get("judge_evaluation") or {}).get("fallo_tecnico"):
            return "pdf" if state.get("generar_pdf") else "finalizar"
        if is_approved or revision_count >= self.max_revisions:
            return "pdf" if state.get("generar_pdf") else "finalizar"

        return "corregir"

    def _build_graph(self):
        workflow = StateGraph(SiteWiseGraphState)

        workflow.add_node("analista", self.node_analyst)
        workflow.add_node("supervisor", self.node_supervisor)
        workflow.add_node("exportar_pdf", self.node_export_pdf)
        workflow.add_node("finalizador", self.node_finalizer)

        workflow.add_edge(START, "analista")
        workflow.add_conditional_edges(
            "analista",
            lambda state: "finalizar" if state.get("fallo_analista") else "supervisor",
            {"supervisor": "supervisor", "finalizar": "finalizador"},
        )
        workflow.add_conditional_edges(
            "supervisor",
            self.route_after_supervisor,
            {
                "corregir": "analista",
                "pdf": "exportar_pdf",
                "finalizar": "finalizador",
            },
        )
        workflow.add_edge("exportar_pdf", "finalizador")
        workflow.add_edge("finalizador", END)

        return workflow.compile()

    def run(
        self,
        user_query: str,
        generar_pdf: bool = False,
        datos_tabulados: str | pd.DataFrame | list[dict[str, Any]] | None = None,
        ruta_pdf: str | Path | None = None,
    ) -> dict[str, Any]:
        """Ejecuta el grafo completo (con datos de RAG/API y/o tabla de entrada) y devuelve el estado final."""
        tabla_texto = formatear_tabla_entrada(datos_tabulados)
        query_final = (
            f"{user_query.strip()}\n\n=== TABLA DE DATOS ===\n{tabla_texto}"
            if tabla_texto
            else user_query
        )
        docs_iniciales = [tabla_texto] if tabla_texto else []

        initial_state: SiteWiseGraphState = {
            "user_query": query_final,
            "generar_pdf": generar_pdf,
            "ruta_pdf": str(ruta_pdf) if ruta_pdf else str(self.ruta_pdf_defecto),
            "agent_response": "",
            "context_docs": docs_iniciales,
            "judge_evaluation": None,
            "feedback_history": [],
            "revision_count": 0,
            "is_approved": False,
            "fallo_analista": None,
            "pdf_path": None,
            "final_output": "",
        }
        return self.graph.invoke(initial_state)


if __name__ == "__main__":
    orquestador = SiteWiseGraphOrchestrator(max_revisions=2)
    resultado = orquestador.run(
        user_query="Redacta un informe de emplazamiento en Bizkaia con al menos 15 ha y evalúa riesgos hídricos.",
        generar_pdf=True,
        ruta_pdf="informe_bizkaia.pdf",
    )
    print(resultado["final_output"])