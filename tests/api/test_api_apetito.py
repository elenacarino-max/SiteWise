from sitewise.scoring.apetito import FiltroApetito, cargar_reglas_apetito


def test_umbrales_percentiles_y_cautelas():
    reglas = cargar_reglas_apetito()
    filtro = FiltroApetito(reglas, [
        ("01001", "jrc_t100_area_positiva_pct", 0, "real", None),
        ("01002", "jrc_t100_area_positiva_pct", 10, "real", None),
        ("01003", "jrc_t100_area_positiva_pct", 1000, "pendiente", None),
        ("01001", "incendios_ge1ha_100km2_anio", 2, "aproximado_modelo", None),
        ("01002", "incendios_ge1ha_100km2_anio", 2, "real", None),
        ("01003", "incendios_ge1ha_100km2_anio", 50, "real", None),
        ("01001", "cobertura_ftth_pct", 70, "real", None),
        ("01001", "cobertura_5g_pct", 69, "real", None),
    ])
    estado, detalles = filtro.evaluar("01001", {"natural": 2})
    assert estado == "compatible_con_cautelas"
    assert detalles[0]["umbral"] == 4
    assert filtro.evaluar("01002", {"natural": 2})[0] == "fuera_de_tolerancia"
    estado_incompleto, indicadores = filtro.evaluar("01003", {"natural": 2})
    assert estado_incompleto == "no_evaluable"
    assert indicadores[1]["estado"] == "fuera_de_tolerancia"
    assert filtro.cobertura("natural", {"01001", "01002", "01003"})["con_datos_completos"] == 2
    assert filtro.evaluar("01003", {"natural": 5})[0] == "compatible_con_cautelas"
    assert filtro.evaluar("01001", {"digital": 3})[0] == "fuera_de_tolerancia"


def test_api_distingue_minimos_y_datos_ausentes(cliente_con_reglas):
    cliente = cliente_con_reglas
    configuracion = cliente.get("/apetito/configuracion").json()
    assert len(configuracion["reglas"]) == 10
    assert len(configuracion["perfiles"]) == 8
    cobertura = cliente.get("/apetito/cobertura/natural").json()
    assert cobertura["municipios"] == 3
    assert cobertura["con_datos_completos"] == 0
    assert cliente.get("/municipios/01001/apetito?natural=6").status_code == 422
    assert cliente.get("/municipios/01001/apetito?natural=2").json()["estado"] == "no_evaluable"
    base = "/actividades/logistica_prueba/"
    sin_filtro = cliente.get(base + "mapa").json()
    assert sin_filtro["resumen_apetito"] is None
    for ruta in ("mapa", "ranking"):
        invalido = cliente.get(base + ruta + "?natural=0&vista_apetito=fuera_de_tolerancia")
        assert invalido.status_code == 422
        assert invalido.json()["error"] == "vista_apetito_sin_niveles"
    compatibles = cliente.get(base + "mapa?natural=5").json()
    assert compatibles["filas"]
    assert all(f["cumple_minimos"] == "cumple" for f in compatibles["filas"])
    separados = cliente.get(base + "ranking?natural=2&vista_apetito=no_evaluable").json()
    assert separados["total"] > 0
    assert all(f["apetito_estado"] == "no_evaluable" for f in separados["filas"])
