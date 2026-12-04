#!/usr/bin/env python3
"""
Arranca el entorno completo de SiteWise en Docker:
1. Valida .env e instala `requirements.txt` si falta alguna dependencia local para carga/RAG.
2. Levanta PostgreSQL/PostGIS (`docker compose up -d db`) y carga el dataset.
3. Indexa el sistema RAG en ChromaDB (`data/interim/vector_db`) si no existe o con `--reindexar`.
4. Levanta `api` y `frontend` con `docker compose up -d` y espera a `/health`.

Uso desde la raíz del repositorio:
    python scripts/arrancar_todo.py

    Configuración:
- Asegúrate de tener Docker y Docker Compose instalados.
- Crea un archivo `.env` en la raíz del repositorio basado en `.env.example`.
- Define las siguientes variables en `.env`:
  - `POSTGRES_PASSWORD`: Contraseña para la base de datos PostgreSQL.
  - `SITEWISE_DATABASE_URL` (opcional): URL de la base de datos PostgreSQL. Si no se define, se usa CSV.
  - `GROQ_API_KEY` (opcional): Clave de API para Groq. Necesaria para el Asistente IA.

Opciones adicionales:
- `--omitir-carga-bd`: Omite la carga de CSV en PostgreSQL.
- `--sin-rag`: Omite la comprobación/indexación del RAG.
- `--reindexar`: Fuerza la reconstrucción del índice vectorial en `data/interim/vector_db`.
- `--instalar-deps`: Fuerza la instalación de `requirements.txt`.
- `--build`: Reconstruye las imágenes Docker (`docker compose up -d --build`).

Ejemplos de uso:
- Iniciar todo sin opciones adicionales:
    python scripts/arrancar_todo.py
- Iniciar todo y forzar la instalación de dependencias:
    python scripts/arrancar_todo.py --instalar-deps
- Iniciar todo y reconstruir el índice RAG:
    python scripts/arrancar_todo.py --reindexar

"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _asegurar_venv() -> None:
    """Re-ejecuta el script con el Python de `.venv` si existe y no está activo."""
    venv_python = REPO_ROOT / ".venv" / "bin" / "python"
    if not venv_python.is_file():
        venv_python = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    if venv_python.is_file() and Path(sys.executable).resolve() != venv_python.resolve():
        os.execv(str(venv_python), [str(venv_python), __file__, *sys.argv[1:]])


def _entorno_con_src(base: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(base if base is not None else os.environ)
    src_dir = str(REPO_ROOT / "src")
    pythonpath = env.get("PYTHONPATH", "")
    partes = [p for p in pythonpath.split(os.pathsep) if p]
    if src_dir not in partes:
        env["PYTHONPATH"] = os.pathsep.join([src_dir, *partes])
    return env


def _cargar_env() -> None:
    env_file = REPO_ROOT / ".env"
    if env_file.is_file():
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)


def _paso(titulo: str) -> None:
    print(f"\n==> {titulo}", flush=True)


def _asegurar_dependencias_python(forzar: bool) -> None:
    """Instala `requirements.txt` si falta alguna dependencia clave para carga/RAG (o con `--instalar-deps`)."""
    faltan = False
    for modulo in ("psycopg", "chromadb"):
        try:
            __import__(modulo)
        except ImportError:
            faltan = True
            break

    if not faltan and not forzar:
        return

    req_file = REPO_ROOT / "requirements.txt"
    if not req_file.is_file():
        raise RuntimeError(f"No encuentro '{req_file}'.")

    _paso("0/3 Instalando dependencias de requirements.txt")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(req_file)], cwd=REPO_ROOT, check=True)


def _comprobar_datos() -> Path:
    from sitewise.db.repositorio import FICHEROS, directorio_csv_desde_entorno, fichero_valores

    carpeta = directorio_csv_desde_entorno(REPO_ROOT)
    faltan = [f for f in FICHEROS if not (carpeta / f).is_file()]
    if not fichero_valores(carpeta).is_file():
        faltan.append("valores_app.csv o valores.csv")
    if faltan:
        raise RuntimeError(
            f"Faltan datos procesados en '{carpeta}': {', '.join(faltan)}. "
            "Consulta docs/data/REPRODUCCION.md o ejecuta scripts/ejecutar_notebooks.py."
        )
    print(f"Dataset detectado: {carpeta.relative_to(REPO_ROOT) if carpeta.is_relative_to(REPO_ROOT) else carpeta}")
    return carpeta


def _levantar_y_cargar_bd(env: dict[str, str], omitir_carga: bool) -> None:
    _paso("1/3 Base de datos PostgreSQL/PostGIS (Docker)")

    if not env.get("SITEWISE_DATABASE_URL") and not env.get("POSTGRES_PASSWORD", "").strip():
        raise RuntimeError(
            "Falta POSTGRES_PASSWORD (o SITEWISE_DATABASE_URL) en .env. "
            "Copia '.env.example' a '.env' y configura POSTGRES_PASSWORD."
        )

    subprocess.run(["docker", "compose", "up", "-d", "db"], cwd=REPO_ROOT, env=env, check=True)

    import psycopg

    from sitewise.db.esquema import con_tiempo_limite, url_desde_entorno

    os.environ.update(env)
    db_url = url_desde_entorno()
    env["SITEWISE_DATABASE_URL"] = db_url

    print("Esperando a que PostgreSQL acepte conexiones...", flush=True)
    for _ in range(45):
        try:
            with psycopg.connect(con_tiempo_limite(db_url, segundos=2)) as conn:
                conn.execute("SELECT 1")
            break
        except psycopg.Error:
            time.sleep(1)
    else:
        raise RuntimeError("PostgreSQL no respondió en 45 segundos tras 'docker compose up -d db'.")

    if omitir_carga:
        print("Omitiendo carga de CSV en PostgreSQL (--omitir-carga-bd).")
        return

    print("Cargando CSV, perfiles y municipios cercanos en PostgreSQL...", flush=True)
    subprocess.run(
        [sys.executable, "-m", "sitewise.db.cargador"],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )


def _indexar_rag(env: dict[str, str], persist_dir: Path, forzar: bool) -> None:
    _paso("2/3 Índice vectorial RAG (ChromaDB)")
    existe = persist_dir.is_dir() and any(persist_dir.iterdir())
    if existe and not forzar:
        print(f"Índice existente detectado en '{persist_dir}'. Usa '--reindexar' para reconstruirlo.")
        return

    print(
        f"Generando índice vectorial en '{persist_dir}' "
        "(la primera vez descarga el modelo de embeddings)...",
        flush=True,
    )
    subprocess.run(
        [sys.executable, "-m", "sitewise.rag.indexer"],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )


def _consultar_salud(api_url: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"{api_url}/health", timeout=10.0) as resp:
            if 200 <= resp.status < 300:
                return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return None
    return None


def _levantar_stack_docker(env: dict[str, str], build: bool) -> None:
    _paso("3/3 Levantando API y Frontend en Docker")
    if not env.get("GROQ_API_KEY", "").strip():
        print(
            "AVISO: GROQ_API_KEY no está definida en .env. "
            "La web funcionará, pero el Asistente IA devolverá error 503 hasta configurarla.",
            flush=True,
        )

    cmd = ["docker", "compose", "up", "-d"]
    if build:
        cmd.append("--build")
    subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Carga PostgreSQL, indexa el RAG y levanta db, api y frontend en Docker."
    )
    parser.add_argument("--omitir-carga-bd", action="store_true", help="Omite ejecutar sitewise.db.cargador.")
    parser.add_argument("--sin-rag", action="store_true", help="Omite la comprobación/indexación del RAG.")
    parser.add_argument(
        "--reindexar",
        action="store_true",
        help="Fuerza la reconstrucción del índice vectorial en data/interim/vector_db.",
    )
    parser.add_argument(
        "--instalar-deps",
        action="store_true",
        help="Fuerza la instalación de `requirements.txt`.",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="Reconstruye las imágenes Docker (`docker compose up -d --build`).",
    )
    return parser.parse_args()


def main() -> int:
    _asegurar_venv()
    sys.path.insert(0, str(REPO_ROOT / "src"))
    os.chdir(REPO_ROOT)

    _cargar_env()
    args = parse_args()
    env = _entorno_con_src()

    if not shutil.which("docker"):
        print("Error: No encuentro 'docker' en PATH. Inicia Docker Desktop / Docker Engine.", file=sys.stderr)
        return 1

    try:
        _asegurar_dependencias_python(forzar=args.instalar_deps)
        _comprobar_datos()
        _levantar_y_cargar_bd(env, omitir_carga=args.omitir_carga_bd)

        if not args.sin_rag:
            _indexar_rag(env, REPO_ROOT / "data" / "interim" / "vector_db", forzar=args.reindexar)
        else:
            print("\n==> 2/3 Indexación RAG omitida (--sin-rag).")

        _levantar_stack_docker(env, build=args.build)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        return 1

    api_url = "http://127.0.0.1:8001"
    print(f"Esperando a {api_url}/health...", flush=True)
    salud = None
    for _ in range(90):
        salud = _consultar_salud(api_url)
        if salud is not None and salud.get("datos_cargados"):
            break
        time.sleep(2)

    if salud is None:
        print(
            "\nAviso: La API en Docker aún no respondió en /health. "
            "Revisa los logs con: docker compose logs -f api",
            file=sys.stderr,
        )
        return 1

    print(
        f"API operativa -> origen={salud.get('origen')}, "
        f"datos_cargados={salud.get('datos_cargados')}, "
        f"municipios={salud.get('municipios')}, "
        f"fichero={salud.get('valores_fichero')}",
        flush=True,
    )

    print("\n" + "=" * 72)
    print("SiteWise listo en Docker:")
    print("  Frontend : http://127.0.0.1:5174")
    print("  API Docs : http://127.0.0.1:8001/docs")
    print("  API Salud: http://127.0.0.1:8001/health")
    print("  Logs     : docker compose logs -f")
    print("  Parar    : docker compose down")
    print("=" * 72 + "\n", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
