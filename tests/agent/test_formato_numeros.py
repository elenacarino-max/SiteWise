"""Las cifras que ve el usuario (chat y PDF) se muestran redondeadas, sin perder el sentido del mínimo."""

import pytest

from sitewise.agent.analyzer import FichaConScoring, _numero, _resumir_indicadores


@pytest.mark.parametrize(("valor", "decimales", "esperado"), [
    (19.18717304679545, 1, "19.2"),
    (12.658250592970427, 1, "12.7"),
    (105.13400375269909, 1, "105.1"),
    (84.0, 1, "84"),
    (8, 1, "8"),
    (0, 1, "0"),
    (0.0449, 1, "0.04"),
    (1.0848458139907076, 1, "1.1"),
    (9.96, 2, "9.96"),
    (10.0, 2, "10"),
    ("sin dato", 1, "sin dato"),
])
def test_numero_redondea_para_mostrar(valor, decimales, esperado):
    assert _numero(valor, decimales) == esperado


def test_resumen_de_indicadores_no_arrastra_decimales_de_coma_flotante():
    lineas = _resumir_indicadores(
        [
            {"id_indicador": "estres", "valor": 12.658250592970427, "unidad": "%", "utilizable": True,
             "aproximado": True, "fuente_id": "aqueduct4"},
            {"id_indicador": "incendios", "valor": 84.0, "unidad": "incendios", "utilizable": True},
        ],
        {"estres": "Estrés hídrico", "incendios": "Incendios Civio"},
    )
    assert lineas == [
        "Estrés hídrico: 12.7 % (aproximado) [aqueduct4]",
        "Incendios Civio: 84 incendios",
    ]


def test_ficha_conserva_dos_decimales_en_los_minimos():
    evaluacion = {
        "riesgo": {"nota": 47.93, "estado": "calculada", "motivo": ""},
        "atractivo": {"nota": 34.54, "estado": "calculada", "motivo": ""},
        "cumple_minimos": "no_cumple",
        "minimos": [{
            "id_indicador": "suelo_industrial_cartografiado_ha", "unidad": "ha", "operador": ">=",
            "umbral": 10.0, "valor": 9.96, "estado": "no_cumple", "aproximado": False, "aviso": "", "motivo": "",
        }, {
            "id_indicador": "dist_recta_eje_autovia_km", "unidad": "km", "operador": "<=",
            "umbral": 20.0, "valor": 19.18717304679545, "estado": "cumple", "aproximado": True,
            "aviso": "", "motivo": "",
        }],
    }
    texto = FichaConScoring("Baña, A", "15007", "centro_logistico", evaluacion, "Aviso.", ()).redactar(
        incluir_riesgos=False,
    )
    assert "suelo industrial cartografiado ha (>= 10 ha): 9.96 ha, no_cumple." in texto
    assert "dist recta eje autovia km (<= 20 km): 19.19 km (aproximado), cumple." in texto
    assert "19.18717" not in texto
