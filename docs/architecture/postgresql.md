# PostgreSQL como origen de datos (opcional)

La API puede leer los datos de PostgreSQL en vez de los CSV. Si no se configura una conexión,
selecciona los CSV de la última entrega completa habilitada según el [arranque de la API](../../apps/api/README.md).

## Cómo se usa

1. Instalar el soporte: `python -m pip install -e ".[db]"`
2. Arrancar la base de datos: `docker compose up -d db` (usa las variables `POSTGRES_*` de `.env`).
3. Cargar el dataset. El cargador sustituye las tablas del esquema indicado en una transacción.
   Por defecto selecciona la misma entrega que la API en modo CSV: `SITEWISE_DATA_DIR` si se ha definido,
   o la entrega completa más reciente habilitada. Usa `valores_app.csv` cuando está disponible.

   ```
   python -m sitewise.db.cargador
   ```

   Usa `--datos RUTA` para cargar explícitamente otra entrega.

4. Arrancar la API apuntando a la base (Git Bash):

   ```
   export SITEWISE_DATABASE_URL='postgresql://USUARIO:CLAVE@127.0.0.1:5432/sitewise'
   python -m apps.api.sitewise_api.main
   ```

   En PowerShell: `$env:SITEWISE_DATABASE_URL = 'postgresql://USUARIO:CLAVE@127.0.0.1:5432/sitewise'`.

   `GET /health` muestra `"origen": "postgresql"` (o `"csv"`).

Variables: `SITEWISE_DATABASE_URL` (activa PostgreSQL) y `SITEWISE_DB_SCHEMA` (esquema, por defecto `public`).
El cargador, si no se le da `--url`, usa `SITEWISE_DATABASE_URL` o monta la dirección con `POSTGRES_*`.

## Qué hay en la base

Las tres tablas del diccionario del dataset: `municipios`, `indicadores` y `valores` (formato largo),
más una columna `orden` que conserva la posición de cada fila en el CSV. `valor` es NULL cuando falta el
dato (nunca 0) y `estado` explica por qué. `valores` tiene claves foráneas a municipios e indicadores.

- La carga es una sola transacción: si algo falla, la base se queda como estaba.
- La base tiene que ser UTF8 (la imagen oficial de PostgreSQL ya lo es); si no, el cargador se detiene.
- Si la base tiene PostGIS, se añade a `municipios` una columna `geom` con índice espacial. Si no, se
  sigue con `lat` y `lon`, que se guardan siempre. El resto del backend solo usa `lat` y `lon`.

### Perfiles de municipios (clustering de Helen)

Si en `data/reference/` están los CSV de perfiles (`--perfiles OTRA_CARPETA` para cambiarla), el cargador añade
dos tablas más en la misma transacción: `perfiles_definicion` (una fila por perfil: nombre, descripción y
medianas) y `perfiles_municipios` (una por municipio, con `cod_ine` como clave y clave foránea a `municipios`).
Los perfiles son opcionales: si no están los CSV, la carga sigue y la API devuelve `perfil: null`. Si Helen
saca una versión nueva (v02), se vuelve a ejecutar el cargador (se usa la versión más alta). Si los perfiles
incluyen un municipio que no está en el dataset, la carga se detiene con un error claro.

Del mismo modo, si está `municipios_cercanos_vNN.csv` (los 5 municipios más próximos de cada uno, de Helen) se crea la
tabla opcional `municipios_cercanos` (`cod_ine`, `cod_ine_cercano`, `posicion`, `distancia_km`; las dos claves van a `municipios`).
Es independiente de los perfiles: se carga o no por separado.

Si la base se cargó con una versión anterior del cargador, faltan columnas (las de las estimaciones del
notebook 09): la API lo avisa con un error claro y basta con volver a ejecutar el cargador.

## Cómo lee la API

`RepositorioPostgres` hereda de `RepositorioCSV`: lee las tres tablas una vez al arrancar y consulta en
memoria, igual que con los CSV. El motor y los endpoints no notan la diferencia (hay una prueba que
compara las respuestas de ambos orígenes).

## Pruebas

Las pruebas de PostgreSQL se omiten si no se define `SITEWISE_TEST_DATABASE_URL`. Cada prueba trabaja en
su propio esquema y lo borra al terminar:

```
SITEWISE_TEST_DATABASE_URL=postgresql://USUARIO:CLAVE@127.0.0.1:5432/sitewise python -m pytest -q
```

## PostGIS

Probado el 29 de noviembre de 2026 con la imagen `postgis/postgis:16-3.4` del `docker-compose.yml`
(Windows, puerto 5433): los 28 tests de `tests/data/test_postgres.py` pasan, incluido
`test_postgis_si_la_base_lo_tiene`, que comprueba que la carga activa PostGIS. Con una base sin PostGIS
ese test se omite y la carga sigue funcionando sin la columna `geom`.
