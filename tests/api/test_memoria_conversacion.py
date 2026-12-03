from sitewise_api.memoria_conversacion import AlmacenConversaciones


def test_memoria_limita_ventana_y_separa_sesiones():
    almacen = AlmacenConversaciones(max_mensajes=4, ttl_segundos=3600, max_sesiones=10)
    primera = almacen.abrir(None)
    segunda = almacen.abrir(None)

    for indice in range(3):
        almacen.confirmar_turno(
            primera.conversacion_id, f"pregunta {indice}", f"respuesta {indice}", {"actividad": "papel"},
        )

    memoria_primera = almacen.abrir(primera.conversacion_id)
    memoria_segunda = almacen.abrir(segunda.conversacion_id)
    assert [mensaje["content"] for mensaje in memoria_primera.mensajes] == [
        "pregunta 1", "respuesta 1", "pregunta 2", "respuesta 2",
    ]
    assert memoria_primera.contexto_pantalla == {"actividad": "papel"}
    assert memoria_segunda.mensajes == []
