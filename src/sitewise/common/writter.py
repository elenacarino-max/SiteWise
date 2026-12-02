"""
Módulo writter.py: Exportador a PDF con ReportLab para informes ya analizados
y supervisados de SiteWise (sin duplicar análisis ni llamadas LLM).
"""

import logging
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

logger = logging.getLogger(__name__)


class ErrorExportacionPDF(RuntimeError):
    def __init__(self, causa: Exception, codigo: str = "error"):
        self.codigo = codigo
        super().__init__("No se pudo generar el documento PDF del informe.")


class SiteWiseReportWritter:
    """Convierte un informe o análisis ya redactado y validado a PDF usando ReportLab."""

    def __init__(self, titulo_defecto: str = "Informe de Emplazamiento y Riesgos — SiteWise"):
        self.titulo_defecto = titulo_defecto

    @staticmethod
    def _es_fila_separador(linea: str) -> bool:
        limpia = linea.strip().strip("|").strip()
        if not limpia:
            return False
        partes = [p.strip() for p in limpia.split("|")]
        return all(bool(re.fullmatch(r":?-+:?", p)) for p in partes)

    @staticmethod
    def _parsear_fila_tabla(linea: str) -> list[str]:
        limpia = linea.strip()
        limpia = limpia.removeprefix("|")
        limpia = limpia.removesuffix("|")
        return [celda.strip() for celda in limpia.split("|")]

    def _construir_tabla(
        self,
        filas_raw: list[list[str]],
        estilo_celda: ParagraphStyle,
        ancho_util: float,
    ) -> Table | None:
        if not filas_raw:
            return None

        num_cols = max(len(f) for f in filas_raw)
        if num_cols <= 0:
            return None

        col_widths = [ancho_util / num_cols] * num_cols
        matriz: list[list[Any]] = []

        for idx, fila in enumerate(filas_raw):
            celdas = fila[:num_cols] + [""] * max(0, num_cols - len(fila))
            if idx == 0:
                matriz.append([Paragraph(f"<b>{escape(c)}</b>", estilo_celda) for c in celdas])
            else:
                matriz.append([Paragraph(escape(c), estilo_celda) for c in celdas])

        tabla = Table(matriz, colWidths=col_widths, repeatRows=1)
        tabla.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        return tabla

    def generar_pdf(
        self,
        contenido_informe: str,
        ruta_pdf: str | Path,
        titulo: str | None = None,
        subtitulo: str | None = None,
    ) -> Path:
        """Genera un PDF limpio en `ruta_pdf` a partir del texto ya auditado."""
        destino = Path(ruta_pdf)
        destino.parent.mkdir(parents=True, exist_ok=True)

        margen = 18 * mm
        ancho_pagina, _ = A4
        ancho_util = ancho_pagina - (2 * margen)

        doc = SimpleDocTemplate(
            str(destino),
            pagesize=A4,
            leftMargin=margen,
            rightMargin=margen,
            topMargin=margen,
            bottomMargin=margen,
        )

        styles = getSampleStyleSheet()
        titulo_style = ParagraphStyle(
            "TituloPDF",
            parent=styles["Heading1"],
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=4,
        )
        subtitulo_style = ParagraphStyle(
            "SubtituloPDF",
            parent=styles["Normal"],
            fontSize=10,
            leading=13.5,
            textColor=colors.HexColor("#475569"),
            spaceAfter=10,
        )
        h2_style = ParagraphStyle(
            "SeccionPDF",
            parent=styles["Heading2"],
            fontSize=12,
            leading=15.5,
            textColor=colors.HexColor("#1E3A5F"),
            spaceBefore=9,
            spaceAfter=5,
        )
        cuerpo_style = ParagraphStyle(
            "CuerpoPDF",
            parent=styles["Normal"],
            fontSize=9.8,
            leading=13.8,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=5,
        )
        celda_style = ParagraphStyle(
            "CeldaPDF",
            parent=styles["Normal"],
            fontSize=8.3,
            leading=11,
            textColor=colors.HexColor("#0F172A"),
        )

        story: list[Any] = [Paragraph(escape(titulo or self.titulo_defecto), titulo_style)]
        if subtitulo:
            story.append(Paragraph(escape(subtitulo), subtitulo_style))
        story.append(Spacer(1, 2 * mm))

        lineas = contenido_informe.splitlines()
        i = 0
        while i < len(lineas):
            linea = lineas[i].strip()

            if not linea or linea == "---":
                i += 1
                continue

            if "|" in linea and i + 1 < len(lineas) and self._es_fila_separador(lineas[i + 1]):
                filas_tabla = [self._parsear_fila_tabla(linea)]
                i += 2
                while i < len(lineas) and "|" in lineas[i]:
                    if not self._es_fila_separador(lineas[i]):
                        filas_tabla.append(self._parsear_fila_tabla(lineas[i]))
                    i += 1
                tabla = self._construir_tabla(filas_tabla, celda_style, ancho_util)
                if tabla is not None:
                    story.append(Spacer(1, 2 * mm))
                    story.append(tabla)
                    story.append(Spacer(1, 4 * mm))
                continue

            if linea.startswith("### "):
                story.append(Paragraph(escape(linea[4:].strip()), h2_style))
            elif linea.startswith("## "):
                story.append(Paragraph(escape(linea[3:].strip()), h2_style))
            elif linea.startswith("# "):
                story.append(Paragraph(escape(linea[2:].strip()), h2_style))
            elif linea.startswith(("- ", "* ")):
                story.append(Paragraph(f"• {escape(linea[2:].strip())}", cuerpo_style))
            else:
                story.append(Paragraph(escape(linea), cuerpo_style))

            i += 1

        try:
            doc.build(story)
        except Exception as e:
            logger.error("Error al compilar PDF con ReportLab en '%s': %s", destino, e)
            raise ErrorExportacionPDF(e) from e

        return destino