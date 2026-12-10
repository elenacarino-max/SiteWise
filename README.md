<h1 align="center">
  <img src="docs/assets/sitewise-logo.png" alt="SiteWise" width="360">
</h1>

Plataforma de análisis municipal en España para comparar ubicaciones empresariales mediante indicadores de riesgo y atractivo, clustering e IA generativa con fuentes verificables.

## Vista previa

![Vista Explorar de SiteWise: mapa de municipios de España, configuración de inversión y búsqueda de ubicación](docs/assets/frontend-explorar.png)

Vista «Explorar» del frontend: el mapa de municipios, la configuración de inversión por sector y actividad, y la búsqueda por provincia o municipio.

## Estado

El proyecto se llama **SiteWise**. En código, paquete Python, base de datos y carpetas de datos se escribe `sitewise`, en minúsculas.

Qué hay hoy:

- **API** (FastAPI, `apps/api`): municipios, fichas, perfiles, municipios cercanos y similares, evaluación por actividad, comparador, ranking y mapa. Ver [apps/api/README.md](apps/api/README.md).
- **Frontend** (React, TypeScript y Vite, `apps/frontend`): mapa, ficha, comparador y panel del asistente, con chat de varios turnos y generación de informes en PDF. Ver [apps/frontend/README.md](apps/frontend/README.md).
- **Datos**: la API y la demo usan la v04 candidata (43 indicadores, con riesgos naturales, 8.132 municipios); la v03 (36 indicadores) es la versión anterior. Los datos procesados no están en Git: se generan con los notebooks. Ver [docs/data/README.md](docs/data/README.md).
- **Perfiles de municipio** (ML): 4 perfiles con K-Means, registrados en MLflow. Ver [model card](docs/methodology/model_card_clustering.md).
- **Agente y RAG** (`src/sitewise/agent`, `src/sitewise/rag`): flujo con supervisor, ejecutable desde `scripts/run_sitewise.py`. Contrato en [docs/api/contrato-agente.md](docs/api/contrato-agente.md).
- **Ética, sesgos y gobernanza**: decisiones sobre uso responsable de IA, trazabilidad del dato, limitaciones, privacidad y riesgos en el [informe ético, de sesgos y gobernanza](docs/governance/informe_etico.md).

## Alcance inicial

Evaluación por actividad de principio a fin (11 actividades con reglas propias): seleccionar actividad, consultar municipios, comparar dos o tres opciones, mostrar perfiles similares y explicar resultados con fuentes. Riesgo y atractivo se calculan por separado. Si falta un dato imprescindible, el resultado es no evaluable. La valoración municipal no garantiza la aptitud de una parcela.

**Perfiles de municipio.** SiteWise agrupa los municipios españoles en 4 perfiles según su logística (suelo industrial, autovía y terminal de transporte de mercancías), su presión hídrica y su conectividad digital, mediante K-Means sobre tres índices de 0 a 100. Cada experimento se registra en MLflow. El código reutilizable está en `src/sitewise/ml/` (scikit-learn, con pruebas en `tests/ml/`). Los grupos son exploratorios y describen el territorio: no puntúan. Los valores estimados con municipios cercanos (agua) se muestran siempre como `aproximado`.

## Estructura

```text
sitewise/
├── apps/                 # Aplicaciones ejecutables
│   ├── frontend/         # Mapa, fichas, comparador y asistente
│   └── api/              # API REST y contratos
├── src/sitewise/         # Paquete Python reutilizable
│   ├── data/             # Ingesta, limpieza y cruces municipales
│   ├── scoring/          # Pesos, mínimos y puntuaciones
│   ├── ml/               # Entrenamiento, evaluación y perfiles
│   ├── rag/              # Documentos, índice y recuperación
│   ├── agent/            # Flujo y herramientas del agente
│   ├── db/               # Modelos, conexiones y cargas
│   └── common/           # Configuración y contratos compartidos
├── configs/              # Indicadores, actividades y parámetros
├── data/                 # Archivos de datos
│   ├── sample/           # Muestra pequeña publicable
│   ├── reference/        # Perfiles y municipios cercanos, en Git
│   ├── raw/              # Fuentes originales, fuera de Git
│   ├── interim/          # Intermedios, fuera de Git
│   └── processed/        # Dataset final y matriz, fuera de Git
├── notebooks/            # Exploración y experimentos
├── scripts/              # Construcción, entrenamiento y arranque
├── tests/                # Pruebas por área
│   ├── data/             # Calidad de datos
│   ├── scoring/          # Cálculos y mínimos
│   ├── api/              # Endpoints
│   ├── agent/            # Herramientas y fuentes
│   └── integration/      # Recorrido entre módulos
├── docs/                 # Documentación
│   ├── architecture/     # Diseño y contratos
│   ├── api/              # Contrato del agente
│   ├── archivo/          # Entregas antiguas (ya no son instrucciones vigentes)
│   ├── data/             # Diccionario, fuentes, licencias, reproducción y calidad
│   ├── methodology/      # Pesos, clustering y model card
│   ├── governance/       # Sesgos y límites
│   ├── planning/         # Reparto, hitos y acuerdos
│   └── qa/               # Pruebas de extremo a extremo del MVP
├── .github/workflows/    # Comprobaciones automáticas
├── .env.example          # Variables sin secretos
├── .gitignore            # Exclusiones
├── pyproject.toml        # Metadatos y dependencias Python
└── docker-compose.yml    # Base de datos, API y frontend
```

La API expone la lógica de scoring; el agente consulta sus resultados. Los notebooks no sustituyen al pipeline reproducible. Cada carpeta incluye un README para conservarla en Git y explicar su finalidad.

## Preparación local

Requiere Python 3.11 o posterior. Desde la raíz:

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[api]"
```

Las dependencias se instalan por módulo, con extras: `api`, `ml`, `agent` y `db` (ver `pyproject.toml`). Para los notebooks: `python -m pip install -r requirements.txt`.

### Obtener los datos

`data/processed/` y `data/raw/` no están en Git. Se obtienen ejecutando los notebooks en orden, con los originales de la carpeta compartida. Pasos y tiempos en [docs/data/REPRODUCCION.md](docs/data/REPRODUCCION.md).

### Arrancar la API

```bash
python -m pytest tests/api -q
python -m apps.api.sitewise_api.main
```

La API escucha en el puerto 8001. La documentación interactiva queda en <http://127.0.0.1:8001/docs>. La dirección raíz no tiene ruta y devuelve `Not Found`; es lo esperado. Para comprobar que funciona, abrir <http://127.0.0.1:8001/health>. La API lee `data/processed/sitewise_v04_candidata/`. Para fijarlo y que no dependa de las carpetas que tengas, define `SITEWISE_DATA_DIR=data/processed/sitewise_v04_candidata`. Este comando no recarga solo: tras cambiar código o datos, páralo (`Ctrl+C`) y vuelve a lanzarlo. Si el puerto 8001 está ocupado, usa otro con `python -m uvicorn --app-dir apps/api sitewise_api.main:app --port 8002` y arranca el frontend con `SITEWISE_API_TARGET=http://127.0.0.1:8002`.

### Arrancar el frontend

```bash
cd apps/frontend
npm ci
npm run dev
```

Abre <http://127.0.0.1:5174>. El puerto es fijo: si está ocupado, Vite no arranca. En ese caso usa otro con `npm run dev -- --port 5175`.

Para la base de datos se necesita Docker Compose. Copiar .env.example a .env, completar POSTGRES_PASSWORD y ejecutar:

```bash
docker compose up -d db
```

Este comando solo inicia PostgreSQL/PostGIS local; no inicia API ni frontend, aunque `docker-compose.yml` también define los servicios `api` y `frontend`. El puerto queda restringido a localhost. No publicar .env ni credenciales. Para cargar los datos y usar la API con PostgreSQL, ver [docs/architecture/postgresql.md](docs/architecture/postgresql.md).

## Equipo y entregas

| Persona | Rol | GitHub |
|---|---|---|
| Gema | Frontend y Product Owner | https://github.com/Gema-Villanueva |
| Adriana | Backend: API, base de datos y comparador | https://github.com/adrianaarang |
| Josema | Backend: agente y RAG | https://github.com/SiR0N |
| Elena | Ingeniería y preparación de datos | https://github.com/elenacarino-max |
| Helen | ML, evaluación y coordinación de calidad | https://github.com/HelenDiMo |

Consultar [plan de equipo](docs/planning/plan_equipo.md) y [contrato del dataset](docs/data/contrato_dataset.md). Cierre de la primera versión: 4 de diciembre de 2026. La defensa final del equipo es el 10 de diciembre de 2026.

## Colaboración

Trabajar en ramas por tarea y abrir pull requests con una explicación de los cambios y su validación. La persona de apoyo revisa el módulo. Mantener main utilizable e integrar pronto. No subir datos pesados ni documentos sin revisar su licencia.

## Licencia

Pendiente de decisión del equipo. La visibilidad pública no equivale a conceder una licencia de reutilización. Las fuentes de datos conservan sus propias condiciones, recogidas en [docs/data/FUENTES_Y_LICENCIAS.md](docs/data/FUENTES_Y_LICENCIAS.md). Algunas siguen pendientes de confirmar, y los límites administrativos de GISCO (uso no comercial) conviene revisarlos antes de cualquier uso comercial.
