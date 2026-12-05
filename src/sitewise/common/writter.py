"""
Módulo writter.py: Exportador a PDF con ReportLab para informes ya analizados
y supervisados de SiteWise (sin duplicar análisis ni llamadas LLM).
"""

from __future__ import annotations

import io
import logging
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logger = logging.getLogger(__name__)

# Línea que, escrita sola en el texto del informe, empieza una página nueva.
SALTO_DE_PAGINA = "[[salto-de-pagina]]"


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

    _REEMPLAZOS_UNICODE = str.maketrans({
        "\u2010": "-",   # hyphen
        "\u2011": "-",   # non-breaking hyphen (muy común en respuestas de LLM: A‑42)
        "\u2012": "-",   # figure dash
        "\u2013": "-",   # en dash
        "\u2014": "-",   # em dash
        "\u2212": "-",   # minus sign
        "\u00a0": " ",   # non-breaking space
        "\u202f": " ",   # narrow no-break space
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
        # Helvetica no tiene estas marcas: salian como cuadro negro.
        "\u2713": "Sí", "\u2714": "Sí", "\u2705": "Sí",
        "\u2717": "No", "\u2718": "No", "\u274c": "No",
    })

    # Los exponentes y subíndices Unicode no existen en la fuente estándar (salen como cuadro negro
    # o desaparecen). Se pasan a las etiquetas <super> y <sub> de ReportLab.
    _A_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
    _A_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-")
    _RE_SUPER = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+")
    _RE_SUB = re.compile("[₀₁₂₃₄₅₆₇₈₉₊₋]+")

    @classmethod
    def _formatear_inline(cls, texto: str) -> str:
        normalizado = texto.translate(cls._REEMPLAZOS_UNICODE)
        seguro = escape(normalizado)
        seguro = cls._RE_SUPER.sub(lambda m: f"<super>{m.group().translate(cls._A_SUPER)}</super>", seguro)
        seguro = cls._RE_SUB.sub(lambda m: f"<sub>{m.group().translate(cls._A_SUB)}</sub>", seguro)
        seguro = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", seguro)
        seguro = seguro.replace("**", "")  # negritas que cruzan líneas: sin esto quedan asteriscos sueltos
        seguro = re.sub(r"(?<![\*\w])\*(?!\s)([^*]+?)(?<!\s)\*(?![\*\w])", r"<i>\1</i>", seguro)
        seguro = re.sub(r"`(.+?)`", r"<font name='Courier'>\1</font>", seguro)
        return seguro

    @staticmethod
    def _cabecera_marca():
        """Logotipo SiteWise dibujado en vectorial (icono de capas + nombre), sin archivos de imagen."""
        from reportlab.graphics.shapes import Drawing, PolyLine, String

        azul = colors.HexColor("#2563A8")
        oscuro = colors.HexColor("#102A43")
        escala = 18 / 24

        def punto(x: float, y: float) -> tuple[float, float]:
            return x * escala, 3 + (24 - y) * escala

        dibujo = Drawing(110, 24)
        for puntos in (
            [(12, 2), (2, 7), (12, 12), (22, 7), (12, 2)],
            [(2, 17), (12, 22), (22, 17)],
            [(2, 12), (12, 17), (22, 12)],
        ):
            plano = [c for pt in puntos for c in punto(*pt)]
            dibujo.add(PolyLine(plano, strokeColor=azul, strokeWidth=1.4, strokeLineCap=1, strokeLineJoin=1))
        dibujo.add(String(24, 6, "SiteWise", fontName="Helvetica-Bold", fontSize=15, fillColor=oscuro))
        dibujo.hAlign = "LEFT"
        return dibujo

    def _construir_historia(
        self,
        contenido_informe: str,
        titulo: str | None = None,
        subtitulo: str | None = None,
    ) -> list:
        estilos = getSampleStyleSheet()
        estilo_titulo = ParagraphStyle(
            "SWTitle",
            parent=estilos["Title"],
            fontSize=17,
            leading=21,
            textColor=colors.HexColor("#102A43"),
            spaceAfter=4,
        )
        estilo_subtitulo = ParagraphStyle(
            "SWSubtitle",
            parent=estilos["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#486581"),
            spaceAfter=12,
        )
        estilo_h2 = ParagraphStyle(
            "SWH2",
            parent=estilos["Heading2"],
            fontSize=12.5,
            leading=16,
            textColor=colors.HexColor("#102A43"),
            spaceBefore=10,
            spaceAfter=4,
        )
        estilo_h3 = ParagraphStyle(
            "SWH3",
            parent=estilos["Heading3"],
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#243B53"),
            spaceBefore=7,
            spaceAfter=3,
        )
        estilo_cuerpo = ParagraphStyle(
            "SWBody",
            parent=estilos["Normal"],
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1F2933"),
            spaceAfter=5,
        )
        estilo_lista = ParagraphStyle(
            "SWList",
            parent=estilo_cuerpo,
            leftIndent=12,
            bulletIndent=4,
            spaceAfter=3,
        )

        story: list = [
            self._cabecera_marca(),
            Spacer(1, 6),
            Paragraph(self._formatear_inline(titulo or self.titulo_defecto), estilo_titulo),
        ]
        if subtitulo:
            story.append(Paragraph(self._formatear_inline(subtitulo), estilo_subtitulo))
        else:
            story.append(Spacer(1, 6))

        lineas = contenido_informe.splitlines()
        i = 0
        while i < len(lineas):
            linea = lineas[i].strip()
            if not linea:
                i += 1
                continue

            if linea.startswith("|") and "|" in linea[1:]:
                filas_tabla: list[list[str]] = []
                while i < len(lineas) and lineas[i].strip().startswith("|"):
                    fila_raw = lineas[i].strip()
                    if not self._es_fila_separador(fila_raw):
                        celdas = [c.strip() for c in fila_raw.strip("|").split("|")]
                        filas_tabla.append(celdas)
                    i += 1
                if filas_tabla:
                    n_cols = max(len(f) for f in filas_tabla)
                    normalizadas = [
                        [Paragraph(self._formatear_inline(c), estilo_cuerpo) for c in (f + [""] * (n_cols - len(f)))]
                        for f in filas_tabla
                    ]
                    tabla = Table(normalizadas, repeatRows=1)
                    tabla.setStyle(
                        TableStyle([
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6EFF7")),
                            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BCCCDC")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ])
                    )
                    story.append(tabla)
                    story.append(Spacer(1, 6))
                continue

            if linea == SALTO_DE_PAGINA:
                story.append(PageBreak())
                i += 1
                continue

            encabezado = re.match(r"^(#{1,6})\s+(.+)$", linea)
            if encabezado:
                estilo = estilo_h3 if len(encabezado.group(1)) >= 3 else estilo_h2
                story.append(Paragraph(self._formatear_inline(encabezado.group(2)), estilo))
            elif re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", linea):
                story.append(HRFlowable(width="100%", thickness=0.4, color=colors.HexColor("#BCCCDC"),
                                        spaceBefore=4, spaceAfter=6))
            elif linea.startswith(("- ", "* ")):
                story.append(Paragraph(f"• {self._formatear_inline(linea[2:])}", estilo_lista))
            elif re.match(r"^\d+[.)]\s", linea):
                story.append(Paragraph(self._formatear_inline(linea), estilo_lista))
            elif linea.startswith(">"):
                story.append(Paragraph(self._formatear_inline(linea.lstrip("> ").strip()), estilo_lista))
            else:
                story.append(Paragraph(self._formatear_inline(linea), estilo_cuerpo))
            i += 1

        return story

    def generar_pdf_bytes(
        self,
        contenido_informe: str,
        titulo: str | None = None,
        subtitulo: str | None = None,
    ) -> bytes:
        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                leftMargin=18 * mm,
                rightMargin=18 * mm,
                topMargin=16 * mm,
                bottomMargin=16 * mm,
            )
            doc.build(self._construir_historia(contenido_informe, titulo=titulo, subtitulo=subtitulo))
            return buffer.getvalue()
        except Exception as exc:
            logger.exception("Error al generar PDF en memoria.")
            raise ErrorExportacionPDF(exc) from exc

    def generar_pdf(
        self,
        contenido_informe: str,
        ruta_pdf: str | Path,
        titulo: str | None = None,
        subtitulo: str | None = None,
    ) -> Path:
        destino = Path(ruta_pdf)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(self.generar_pdf_bytes(contenido_informe, titulo=titulo, subtitulo=subtitulo))
        return destino
