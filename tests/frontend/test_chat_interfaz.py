from pathlib import Path


def test_chat_renderiza_el_historial_y_permite_reiniciarlo():
    """Contrato mínimo de interfaz sin añadir un segundo runner JS al proyecto."""
    app = (Path(__file__).parents[2] / "apps" / "frontend" / "src" / "App.tsx").read_text(
        encoding="utf-8"
    )

    assert "mensajesAsistente.map" in app
    assert "Historial de conversación" in app
    assert "Nueva conversación" in app
    assert "setConversacionId(undefined)" in app
    assert "respuestaAsistente" not in app
