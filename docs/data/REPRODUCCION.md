# Reproducción de los datos

Cómo obtener los datos de SiteWise desde cero, cargarlos y comprobar que están bien. Para saber qué contiene cada versión, consulta [README.md](README.md) de esta carpeta.

## 1. Preparar el entorno

Requiere Python 3.11 o posterior. Desde la raíz del repositorio:

```bash
python -m venv .venv
# Git Bash en Windows: source .venv/Scripts/activate
# Linux o macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e ".[api,db]"
```

Los notebooks se ejecutan con el kernel del entorno virtual `.venv`.

## 2. Conseguir los datos de partida

- El notebook 01 descarga parte de las fuentes públicas (la lista está en [fuentes.csv](sitewise_v01/fuentes.csv), de la v01).
- Otros originales no se descargan solos y se reparten mediante Google Drive: la carpeta de riesgos naturales va en `data/raw/riesgos_naturales/` y, en la v03, 5 de los 6 ficheros de `data/raw/sitewise_v03/` los aportó Elena (el sexto es un WFS público de MITECO).
- Las fuentes, las fechas de recuperación y los SHA-256 de v03 están en [manifest_fuentes.csv](sitewise_v03/manifest_fuentes.csv).
- Nada de `data/raw/` ni de `data/processed/` se sube a Git.

## 3. Ejecutar los notebooks en orden

El orden completo, con lo que lee y guarda cada notebook, está en [notebooks/README.md](../../notebooks/README.md). Resumen:

| Orden     | Notebook                                                                        | Produce                                                                                                               |
| --------- | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 01        | `01_dataset_municipal`                                                          | Dataset municipal base                                                                                                |
| 01A       | `01A_revision_riesgos_naturales`                                                | Incendios e inundaciones (los 7 indicadores nuevos de v04). Tarda bastante por el tamaño de las fuentes geoespaciales |
| 02        | `02_ampliacion_solar_agua_logistica_suelo`                                      | Ampliación de indicadores territoriales (v02)                                                                         |
| 03        | `03_dataset_consolidado_empleo_viento_agua`                                     | Dataset consolidado v03, en `data/processed/sitewise_v03/`                                                            |
| 03A y 03B | `03A_validacion_agrupacion_variables`, `03B_construccion_dimensiones_tematicas` | Dataset v04 candidato (43 indicadores) en `data/processed/sitewise_v04_candidata/` y las dimensiones temáticas        |
| 04 a 07   | Variables del perfil, K-Means, MLflow y perfiles                                | Perfiles v02 en `data/reference/` (ya están en Git)                                                                   |
| 08 y 09   | Agua estimada con vecinos y preparación para la app                             | `valores_app.csv`, con el agua estimada (ver [decision-valores-app.md](../architecture/decision-valores-app.md))      |
| 10        | `10_municipios_cercanos`                                                        | `data/reference/municipios_cercanos_v01.csv`                                                                          |

De 04 a 10 el orden es estricto: cada notebook comprueba que el anterior se ha ejecutado y, si no, se detiene diciendo cuál falta. Los intermedios van a `data/processed/sitewise_ml/`.

## 4. Cargar los datos en PostgreSQL (opcional)

Por defecto la API lee los CSV de la entrega más reciente que haya en `data/processed/`, que es la v04 candidata si existe; PostgreSQL es opcional ([postgresql.md](../architecture/postgresql.md)).

1. Copiar `.env.example` a `.env` y completar `POSTGRES_PASSWORD`. No se sube a Git.
2. Con Docker abierto: `docker compose up -d db`.
3. **El cargador no lee el archivo `.env`, solo las variables de la terminal.** Hay que cargarlo en cada terminal nueva, o da el error "No sé a qué base de datos conectarme":

```bash
set -a; source .env; set +a
python -m sitewise.db.cargador
```

Sin `--datos`, el cargador usa la misma entrega que la API: `SITEWISE_DATA_DIR` si está definida o, si no, la más reciente (la v04 candidata). Para cargar otra carpeta, añade `--datos RUTA`. Si la carpeta no tiene `valores_app.csv`, el cargador usa `valores.csv`.

La primera carga crea las tablas en una sola transacción. Si el esquema ya contiene una entrega,
volver a ejecutar el cargador conserva los datos y perfiles existentes. Consulta la
[guía de identificación y actualización de PostgreSQL](../architecture/postgresql.md#identificar-y-actualizar-una-entrega)
antes de incorporar otra versión.

4. Arrancar la API con la base. La API usa `SITEWISE_DATABASE_URL`, no las variables `POSTGRES_*`:

```bash
set -a; source .env; set +a
export SITEWISE_DATABASE_URL="postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@127.0.0.1:${POSTGRES_PORT:-5432}/${POSTGRES_DB:-sitewise}"
python -m apps.api.sitewise_api.main
```

La API escucha en el puerto 8001 y no recarga sola: tras cambiar datos, párala y vuelve a lanzarla. Si el puerto está ocupado, usa `python -m uvicorn --app-dir apps/api sitewise_api.main:app --port 8002`.

Para fijar la carpeta de datos con CSV (por ejemplo, la v04 candidata, para que no dependa de qué carpetas tengas), define `SITEWISE_DATA_DIR=data/processed/sitewise_v04_candidata`.

## 5. Comprobar que está bien

Abre `http://127.0.0.1:8001/health` (la dirección raíz `/` no tiene ruta y responde `Not Found`; es normal).

| Versión de datos       | `municipios` | `indicadores` | `observaciones` | `perfiles_version` |
| ---------------------- | ------------ | ------------- | --------------- | ------------------ |
| v04 candidata          | 8.132        | 43            | 349.676         | v02                |
| v03 (solo si la fijas) | 8.132        | 36            | 292.752         | v02                |

Debe indicar `datos_cargados: true` y el origen (`csv` o `postgresql`). Con origen `csv`, `valores_fichero` indica qué fichero de valores usa la API: con la v04 debe ser `valores_app.csv` (es el que lleva el agua estimada) y las cifras de la tabla son las de ese fichero. Si pone `valores.csv`, faltan los ficheros `_app`: genéralos con `python -m scripts.preparar_agua_app` y reinicia la API. Las pruebas automáticas: `python -m pytest -q`.

## Pendiente de confirmar por Elena antes de fusionar

- Canal y enlace del paquete de datos ya procesado, para quien no quiera ejecutar los notebooks.
- Qué cifras debe mostrar `/health` con el `valores_app.csv` de la v04 (aquí solo está el recuento de su `valores.csv`).
- Confirmar que la v04 candidata es la versión de la demo, actualizar la frase de su README ("No sustituye v03").
- Tiempos de ejecución de los notebooks 01, 02 y 03.
- Qué ficheros de `data/raw/` hay que pedir por Drive en cada versión (hoy solo se sabe de riesgos naturales y de v03).
