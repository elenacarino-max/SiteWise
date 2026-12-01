"""Cuotas persistentes para el asistente."""

import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv

from .errores import ErrorApi


def consumir_cuota() -> None:
    """Reserva una consulta antes de llamar a Groq, incluso si el proveedor falla."""
    load_dotenv()
    try:
        por_minuto = int(os.getenv("SITEWISE_ASISTENTE_POR_MINUTO", "15"))
        por_dia = int(os.getenv("SITEWISE_ASISTENTE_POR_DIA", "50"))
        if not 1 <= por_minuto <= por_dia:
            raise ValueError("Cuotas incoherentes")
        ruta = Path(os.getenv("SITEWISE_ASISTENTE_DB", "data/interim/asistente_cuotas.sqlite3"))
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ahora = int(time.time())
        inicio_dia = ahora - ahora % 86400
        with closing(sqlite3.connect(ruta, timeout=3)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS consultas (instante INTEGER NOT NULL)")
            db.execute("DELETE FROM consultas WHERE instante < ?", (min(inicio_dia, ahora - 59),))
            minuto, dia = db.execute(
                "SELECT COUNT(CASE WHEN instante >= ? THEN 1 END), "
                "COUNT(CASE WHEN instante >= ? THEN 1 END) FROM consultas",
                (ahora - 59, inicio_dia),
            ).fetchone()
            if minuto >= por_minuto or dia >= por_dia:
                raise ErrorApi(429, "cuota_asistente_agotada", "Se ha alcanzado el límite de consultas del asistente.")
            db.execute("INSERT INTO consultas VALUES (?)", (ahora,))
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise ErrorApi(503, "cuota_no_disponible", "El control de uso del asistente no está disponible.") from exc
