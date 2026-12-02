import re
import subprocess
import sys
import tempfile
from pathlib import Path

START_FROM = None #"01A_revision_riesgos_naturales.ipynb"
TIMEOUT_SECONDS = 1800


def natural_sort_key(path: Path):
    parts = re.split(r"(\d+)", path.stem.lower())
    return [int(p) if p.isdigit() else p for p in parts]


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    notebooks_dir = repo_root / "notebooks"

    notebooks = sorted(notebooks_dir.glob("*.ipynb"), key=natural_sort_key)
    if not notebooks:
        print(f"No se encontraron notebooks en {notebooks_dir}")
        return 1

    if START_FROM:
        names = [nb.name for nb in notebooks]
        if START_FROM in names:
            notebooks = notebooks[names.index(START_FROM) :]
        else:
            print(f"Aviso: no se encontró '{START_FROM}', se ejecutarán todos.")

    print(f"Se van a ejecutar {len(notebooks)} notebooks en orden (sin tocar los originales):\n")
    for nb in notebooks:
        print(f"  - {nb.name}")
    print()

    with tempfile.TemporaryDirectory() as tmp_dir:
        for idx, nb in enumerate(notebooks, start=1):
            print(f"[{idx}/{len(notebooks)}] Ejecutando {nb.name}...")
            cmd = [
                sys.executable,
                "-m",
                "jupyter",
                "nbconvert",
                "--to",
                "notebook",
                "--execute",
                "--output-dir",
                tmp_dir,
                f"--ExecutePreprocessor.timeout={TIMEOUT_SECONDS}",
                nb.name,
            ]
            result = subprocess.run(cmd, cwd=notebooks_dir)
            if result.returncode != 0:
                print(f"\nError al ejecutar {nb.name} (código {result.returncode}). Deteniendo.")
                return result.returncode

    print("\nTodos los notebooks se ejecutaron correctamente sin modificar los archivos originales.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())