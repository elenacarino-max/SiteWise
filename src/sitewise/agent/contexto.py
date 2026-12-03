"""Límites de texto para el contexto enviado al proveedor."""

MARCA_RECORTE = "\n[… contexto abreviado …]\n"


def abreviar(texto: str, limite: int, *, conservar_final: bool = False) -> str:
    if len(texto) <= limite:
        return texto
    disponible = max(0, limite - len(MARCA_RECORTE))
    if conservar_final:
        inicio = disponible // 2
        return texto[:inicio] + MARCA_RECORTE + texto[len(texto) - (disponible - inicio):]
    return texto[:disponible] + MARCA_RECORTE


def limitar_fragmentos(fragmentos: list[str], presupuesto: int) -> list[str]:
    """Reparte el espacio entre las fuentes y permite que las cortas cedan su espacio."""
    limites = [0] * len(fragmentos)
    pendientes = sorted(range(len(fragmentos)), key=lambda i: len(fragmentos[i]))
    for restantes, indice in zip(range(len(fragmentos), 0, -1), pendientes):
        cuota = presupuesto // restantes
        limites[indice] = min(len(fragmentos[indice]), cuota)
        presupuesto -= limites[indice]
    return [
        abreviar(texto, limite, conservar_final=True) if limite > len(MARCA_RECORTE) else ""
        for texto, limite in zip(fragmentos, limites)
    ]
