import pytest

pytest.importorskip("reportlab")

from reportlab.platypus import HRFlowable, Paragraph

from sitewise.common.writter import SiteWiseReportWritter

fmt = SiteWiseReportWritter._formatear_inline


def test_exponentes_y_subindices_usan_etiquetas_de_reportlab():
    assert fmt("kg·m⁻²") == "kg·m<super>-2</super>"
    assert fmt("km²") == "km<super>2</super>"
    assert fmt("CO₂") == "CO<sub>2</sub>"


def test_negrita_y_cursiva():
    assert fmt("**negrita**") == "<b>negrita</b>"
    assert fmt("*cursiva*") == "<i>cursiva</i>"
    assert fmt("2 * 3 * 4") == "2 * 3 * 4"


def test_encabezados_y_reglas_no_dejan_marcas_literales():
    historia = SiteWiseReportWritter()._construir_historia("#### Título\n---\n> cita\ntexto")
    textos = [p.getPlainText() for p in historia if isinstance(p, Paragraph)]
    assert not any("####" in t or t.startswith(">") for t in textos)
    assert any(isinstance(elemento, HRFlowable) for elemento in historia)


def test_genera_un_pdf_valido_con_caracteres_especiales():
    contenido = "## Prueba\n- 5 ≤ 10 y kg·m⁻² y CO₂\n| A | B |\n|---|---|\n| ≥ 40 % | 1,5 km² |"
    pdf = SiteWiseReportWritter().generar_pdf_bytes(contenido, titulo="Informe")
    assert pdf.startswith(b"%PDF")
