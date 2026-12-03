# apps/api

API REST con FastAPI: rutas y validación de peticiones y respuestas. Responsable: Persona 2; apoyo: Persona 3.
La lógica de cálculo pertenece a `src/sitewise/scoring`; la lectura de datos, a `src/sitewise/db`.

## Arranque

Desde la raíz del repo, con el entorno activado:

```bash
python -m pip install -e ".[api]"
python -m apps.api.sitewise_api.main
```

Documentación interactiva: <http://127.0.0.1:8001/docs>

En modo CSV, la API selecciona la versión completa más reciente en `data/processed/sitewise_vNN/`
(a partir de v03). También acepta `sitewise_v04_candidata`, que es la entrega que genera el notebook 03A.
La carpeta `sitewise_v04` tiene prioridad si existe y está completa. Cada versión necesita
`municipios.csv`, `indicadores.csv` y `valores_app.csv` o `valores.csv` de esa misma carpeta.
Se puede elegir otra ruta con `SITEWISE_DATA_DIR`. Reinicia la API después de incorporar o seleccionar otra versión.
Sin datos, `/health` responde
`datos_cargados: false` y el resto de rutas devuelven un 503 con `error: datos_no_disponibles`.

## Endpoints

| Método y ruta | Qué devuelve |
|---|---|
| `GET /health` | Estado de la API y si hay datos cargados |
| `GET /municipios` | Búsqueda paginada (`q`, `provincia`, `ccaa`, `limite`, `desplazamiento`) |
| `GET /municipios/{cod_ine}` | Datos del municipio |
| `GET /municipios/{cod_ine}/ficha` | Indicadores con valor, estado, fecha, fuente y limitaciones |
| `GET /perfiles` | Los perfiles de municipios (clustering de Helen): descripción y medianas |
| `GET /municipios/{cod_ine}/cercanos` | Los 5 municipios geográficamente más próximos (posición y distancia en km). No depende del perfil |
| `GET /municipios/{cod_ine}/similares` | Municipios con el mismo perfil, del más cercano al más lejano (`provincia`, `ccaa`, `limite`, `desplazamiento`) |
| `GET /actividades` | Actividades con reglas cargadas y tipo de aprobación del modelo |
| `GET /apetito/configuracion` | Bloques, umbrales provisionales y perfiles orientativos |
| `GET /apetito/cobertura/natural` | Municipios con datos utilizables para cada indicador natural y para ambos |
| `POST /asistente` | Pregunta al agente con contexto de la selección actual y devuelve la respuesta y su estado de revisión |
| `GET /municipios/{cod_ine}/apetito` | Estado y motivos por indicador para los niveles solicitados |
| `GET /municipios/{cod_ine}/evaluacion/{actividad}` | Riesgo y atractivo (separados), requisitos mínimos y cómo se ha calculado cada nota |
| `GET /comparar?municipios=A,B[,C]&actividad=X` | Compara 2 o 3 municipios: tabla resumen, indicadores lado a lado y evaluación de cada uno |
| `GET /actividades/{actividad}/ranking` | Municipios ordenados por UNA dimensión (`ordenar_por=atractivo\|riesgo`), con `provincia`, `ccaa`, `cumple_minimos`, `limite`, `desplazamiento` |
| `GET /actividades/{actividad}/mapa` | Todos los municipios con coordenadas y notas, sin paginar, con los mismos filtros |

Las evaluaciones detalladas incluyen `tipo_aprobacion`, `indicadores_criticos` y `verificaciones_pendientes`. La comparación, ranking y mapa incluyen `criticos_sin_datos` por municipio. Los campos históricos se conservan. Una nota parcial puede seguir siendo válida cuando falta un indicador crítico. Los mínimos del modelo y la evidencia del emplazamiento se interpretan por separado. [Evaluación municipal de actividades industriales](../../docs/architecture/actividades-industriales.md)

La primera llamada de ranking o mapa a una actividad tarda unos segundos (evalúa los 8.132 municipios); después
responde al instante porque guarda el resultado. En el ranking, atractivo se ordena de mayor a menor y riesgo de menor
a mayor; los municipios sin nota en esa dimensión no se ordenan y se cuentan en `sin_nota`.

Al comparar, riesgo y atractivo se muestran por separado: no hay nota única ni un municipio "ganador".

Para usar el asistente, instala `.[api,agent]`, configura `GROQ_API_KEY` en el `.env` local y
genera el [índice RAG](../../src/sitewise/rag/README.md). El cliente envía `pregunta` y puede incluir
`municipio`, `comparados`, `actividad` y `apetito`. El agente envía la consulta y el contexto
recuperado a Groq. La primera respuesta devuelve `conversacion_id`; los siguientes turnos deben
reenviarlo. Para iniciar otra conversación se omite el ID.

La memoria conversacional es local al proceso y efímera: conserva por defecto 12 mensajes durante
2 horas, con un máximo de 200 sesiones. Se configura mediante `SITEWISE_CHAT_MENSAJES`,
`SITEWISE_CHAT_TTL_SEGUNDOS` y `SITEWISE_CHAT_MAX_SESIONES`. Un reinicio elimina las sesiones.

Los límites del asistente web son globales y configurables con `SITEWISE_ASISTENTE_POR_MINUTO` (15)
y `SITEWISE_ASISTENTE_POR_DIA` (50 por día UTC). Las consultas reservan cuota incluso
si el proveedor falla. El registro SQLite se guarda en `SITEWISE_ASISTENTE_DB`. En despliegue,
monta esa ruta en un volumen persistente. Varios procesos en el mismo servidor pueden usar ese mismo
archivo. Si se despliega en varios servidores, usa un almacén de cuotas compartido antes de escalar.
Cada ronda del analista admite hasta tres pasos de herramientas y, si hay evidencia, una llamada
de redacción final. Con hasta dos rondas de supervisión, una consulta admite hasta diez llamadas
ordinarias al proveedor. Si Groq devuelve 429 con una espera de hasta 20 segundos, el analista
puede reintentar la misma llamada. Cada ronda admite hasta dos reintentos y 24 segundos de espera
acumulada. Cuando la revisión llega al límite, la API devuelve 429 con `Retry-After` si Groq
proporcionó ese valor. Los datos no aprobados no se muestran.

El analista recibe como máximo cuatro mensajes anteriores. Las resoluciones inequívocas de municipio
y las consultas de scoring se reutilizan por conversación durante cinco minutos. La ausencia de
reglas sectoriales se comunica como un resultado de cobertura e incluye indicadores municipales
verificados cuando están disponibles.

### Diagnóstico de Structured Outputs

Se comprobó el cuerpo serializado por el SDK del contenedor con un transporte simulado. El
supervisor enviaba `openai/gpt-oss-20b`, `type=json_schema`, `strict=true`, seis campos
obligatorios, temperatura 0, razonamiento bajo, 1.024 tokens de salida y sin streaming ni herramientas.
En esa versión se observaron HTTP 400 `json_validate_failed`. El esquema actual envía solo tipos
primitivos, campos requeridos y `additionalProperties=false`. La puntuación 1–5 se comprueba en
la aplicación. El registro del fallo incluye el código y el estado, sin contenido de la generación.

Si el 400 persiste, ejecutar una vez desde la raíz con el entorno local ya configurado. La prueba
hace **una llamada real a Groq** con datos sintéticos, sin invocar herramientas ni leer bases de datos.

```powershell
@'
from sitewise.agent.supervisor import SiteWiseSupervisor

supervisor = SiteWiseSupervisor(model_name="openai/gpt-oss-20b")
supervisor.client = supervisor.client.with_options(timeout=15, max_retries=0)
resultado = supervisor.supervisar(
    "¿Hay evaluación sectorial para una papelera?",
    "El municipio ficticio no tiene evaluación sectorial para esta actividad.",
    ['{"municipio":"Municipio ficticio","estado":"sin_scoring_sectorial"}'],
)
print({"modelo": supervisor.model, "aprobada": resultado.aprobado,
       "fallo_tecnico": resultado.fallo_tecnico, "codigo": resultado.codigo_fallo})
'@ | .\.venv\Scripts\python.exe -
```

Si falla con `json_validate_failed`, queda aislado el contrato de generación del proveedor frente
al flujo de herramientas. Si funciona, aún queda repetir con la consulta original para evaluar
si el fallo depende del contexto o es intermitente.
La concurrencia del asistente se limita con `SITEWISE_ASISTENTE_CONCURRENCIA` (2 por defecto); al
superarla devuelve 429 sin bloquear indefinidamente.
El supervisor se configura por separado mediante `GROQ_SUPERVISOR_MODEL`. La plantilla propone
`qwen/qwen3.8-27b`. Si la variable está vacía o ausente, se usa `openai/gpt-oss-20b`. Un modelo
explícito incompatible devuelve `503 modelo_supervisor_incompatible` antes de llamar a Groq.
El analista conserva su propia selección en `GROQ_MODEL`. Consulta la
[lista de modelos compatibles con modo estricto](https://console.groq.com/docs/structured-outputs#supported-models).

Para aplicar a la entrega activa las estimaciones del notebook 08, ejecuta desde la raíz
`python -m scripts.preparar_agua_app` y reinicia la API. El script genera `valores_app.csv` y
`dataset_municipal_app.csv`; después, reconstruye el índice si usas el asistente.

El filtro de apetito se activa en mapa y ranking pasando niveles del 1 al 5 en
`hidrico`, `natural`, `logistico`, `digital` o `socioeconomico`. Un nivel 0 desactiva el bloque.
Por ejemplo, `?hidrico=3&digital=2` devuelve candidatos que cumplen los mínimos de la actividad y
resultan compatibles, incluidas las cautelas por datos aproximados. `vista_apetito` permite consultar
por separado `no_evaluable`, `fuera_de_tolerancia`, `no_cumple_minimos` o `todos`.
Estas vistas requieren al menos un nivel activo. Si se piden con todos los niveles a 0, la API devuelve 422.
Con el filtro activo, el ranking incluye al final los municipios de la vista seleccionada que carecen de nota.

Los cortes P20 a P80 se calculan sobre datos utilizables de todo el dataset activo antes de aplicar
filtros territoriales. Si falta un indicador exigido, el apetito queda sin evaluar aunque otro
indicador rebase su umbral. La interfaz muestra la cobertura conjunta de JRC T100 y Civio antes de
aplicar los mínimos o los filtros de actividad.
En el nivel 5 se conserva la advertencia sobre cobertura o aproximación sin excluir por ese indicador.
Los umbrales y los niveles orientativos por tipo de actividad (`configs/riesgos/apetito_riesgo_v01.csv` y `configs/riesgos/perfiles_apetito_v01.csv`) son la versión v01. El equipo aún no los ha validado.

Las reglas (pesos, sentidos y mínimos de cada actividad) se leen de `configs/actividades/reglas_actividad.csv`.
Para usar otro fichero, define `SITEWISE_REGLAS`. Se cargan al arrancar: si cambias el CSV, reinicia la API.
Sin reglas, `/actividades` devuelve una lista vacía con un aviso. Si el CSV tiene un error, la API responde
`reglas_invalidas` indicando la línea. Una actividad sin reglas da `actividad_no_encontrada` (404).

## Reglas de la API

- Los errores tienen siempre la forma `{"error": "<codigo>", "mensaje": "<texto>"}`.
- `cod_ine` es un texto de 5 dígitos con ceros iniciales (`01001`, no `1001`).
- Un dato ausente es `null`, nunca `0`. `utilizable` y `motivo_no_utilizable` explican cuándo un dato no sirve.
- Un dato aproximado se marca con `aproximado: true`.
- La valoración es municipal: no garantiza la aptitud de una parcela.

## Pruebas

```bash
python -m pytest tests/api -q
```

## Origen de los datos: CSV o PostgreSQL

Por defecto leo los CSV. Si defino `SITEWISE_DATABASE_URL`, leo de PostgreSQL (`SITEWISE_DB_SCHEMA` cambia el
esquema). `/health` indica el origen en uso. Cómo cargar la base y probarla: `docs/architecture/postgresql.md`.

Los valores se leen de `valores_app.csv` (notebook 09, con las estimaciones de agua) si existe, y si no de
`valores.csv`. `/health` muestra cuál se usa en `valores_fichero`. Detalle en
`docs/architecture/decision-valores-app.md`.

## Perfiles de municipios

`/ficha` y `/evaluacion` incluyen `perfil` (cluster, nombre y descripción). Es descriptivo: **no es una nota**.
Con CSV, los perfiles se leen de `data/reference/` (`perfiles_municipios_vNN.csv` y `perfiles_definicion_vNN.csv`,
los genera Helen; se usa la versión más alta). Para otra carpeta, define `SITEWISE_PERFILES_DIR`.
Con PostgreSQL salen de las tablas `perfiles_municipios` y `perfiles_definicion`, que carga el cargador.
Si no hay perfiles, la API funciona igual y `perfil` es `null`.
