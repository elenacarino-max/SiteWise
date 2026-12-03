# PostgreSQL como origen de datos (opcional)

La API puede leer los datos de PostgreSQL en vez de los CSV. Si no se configura una conexión,
selecciona los CSV de la última entrega completa habilitada según el [arranque de la API](../../apps/api/README.md).

## Cómo se usa

1. Instalar el soporte: `python -m pip install -e ".[db]"`
2. Arrancar la base de datos: `docker compose up -d db` (usa las variables `POSTGRES_*` de `.env`).
3. Hacer la primera carga del dataset en un esquema sin tablas de SiteWise.
   Por defecto selecciona la misma entrega que la API en modo CSV: `SITEWISE_DATA_DIR` si se ha definido,
   o la entrega completa más reciente habilitada. Usa `valores_app.csv` cuando está disponible.

   ```
   python -m sitewise.db.cargador
   ```

   Usa `--datos RUTA` para elegir la entrega de esa primera carga. `--esquema NOMBRE` permite
   cargar en un esquema distinto. Si ya hay tablas de SiteWise, consulta el comportamiento descrito más abajo.

4. Arrancar la API apuntando a la base (Git Bash):

   ```
   export SITEWISE_DATABASE_URL='postgresql://USUARIO:CLAVE@127.0.0.1:5432/sitewise'
   python -m apps.api.sitewise_api.main
   ```

   En PowerShell: `$env:SITEWISE_DATABASE_URL = 'postgresql://USUARIO:CLAVE@127.0.0.1:5432/sitewise'`.

   `GET /health` muestra `"origen": "postgresql"` (o `"csv"`).

Variables: `SITEWISE_DATABASE_URL` (activa PostgreSQL) y `SITEWISE_DB_SCHEMA` (esquema, por defecto `public`).
El cargador, si no se le da `--url`, usa `SITEWISE_DATABASE_URL` o monta la dirección con `POSTGRES_*`.

## Identificar y actualizar una entrega

### Comportamiento implementado

- En un esquema sin tablas de SiteWise, el cargador crea y carga las tablas en una transacción.
- Si existen las tablas principales y el conjunto de tablas de perfiles es coherente, el cargador
  devuelve `omitido: true` con los recuentos existentes. Conserva los datos y tampoco añade tablas
  opcionales que falten. Pasar otro `--datos` o `--perfiles` no sustituye la entrega.
- Si falta alguna tabla principal o existe solo una de las dos tablas de perfiles, el cargador se
  detiene con un error y conserva lo que hay. La comprobación de tablas no certifica que las
  columnas o los datos del esquema correspondan a una entrega nueva.

### Cómo comprobar qué está cargado

1. Identifica la conexión y el esquema que utiliza el proceso de la API. Revisa
   `SITEWISE_DATABASE_URL` y `SITEWISE_DB_SCHEMA` (por defecto, `public`) en su configuración.
2. Usa `/health` para confirmar el origen y comparar los recuentos de municipios, indicadores y
   observaciones con el registro de la carga. `perfiles_version` identifica el modelo de
   perfiles. `valores_fichero` se informa en modo CSV. Ninguno identifica la entrega de PostgreSQL.
3. Para identificar una entrega con certeza, busca el registro de la primera carga satisfactoria
   para esa base y esquema. Debe indicar qué carpeta y ficheros se cargaron. Si falta ese registro,
   compara en solo lectura el contenido del esquema con las entregas candidatas, incluidos los
   valores y los campos de procedencia. Los recuentos y las fechas por sí solos permiten acotar
   candidatos, pero no confirmar una versión.

### Propuesta de actualización segura, pendiente de aprobación

El cargador admite una primera carga en otro esquema. SiteWise no automatiza la promoción de
entregas, el respaldo ni la reversión. Para una futura actualización, el equipo debe aprobar este
procedimiento antes de aplicarlo:

1. Registrar el origen y el esquema activos, preparar una copia de seguridad y verificar que se
   puede restaurar. Identificar la nueva entrega y dejar constancia de las huellas SHA-256 de los
   CSV y de los complementos que se van a cargar.
2. Cargar en un esquema nuevo, con nombre de versión, mediante la opción existente `--esquema` y
   la ruta explícita `--datos`. Mantener intacto el esquema activo.
3. Validar en un entorno de prueba los recuentos y los resultados de fichas, perfiles, municipios
   cercanos y scoring. Solo tras la aprobación, configurar el proceso de la API para leer el
   esquema validado y reiniciarlo para que vuelva a cargar los datos en memoria.
4. Conservar el esquema anterior y la copia de seguridad durante el periodo acordado. La vuelta
   al esquema anterior requiere restaurar la configuración de lectura y reiniciar la API.

Quedan pendientes un identificador persistente de la entrega cargada y un procedimiento aprobado
de cambio de esquema por entorno. Los pasos anteriores no constituyen una migración automática.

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
Los perfiles son opcionales: si no están los CSV en la primera carga, la API devuelve
`perfil: null`. El cargador selecciona la mayor versión disponible al crear las tablas. Para
incorporar perfiles nuevos a una base existente hace falta validar y promover otra entrega.
Si los perfiles incluyen un municipio que no está en el dataset, la primera carga se detiene.

Del mismo modo, si está `municipios_cercanos_vNN.csv` (los 5 municipios más próximos de cada uno, de Helen) se crea la
tabla opcional `municipios_cercanos` (`cod_ine`, `cod_ine_cercano`, `posicion`, `distancia_km`; las dos claves van a `municipios`).
Es independiente de los perfiles: se carga o no por separado.

Una base creada con una versión antigua puede carecer de columnas de estimaciones del notebook 09.
Ejecutar otra vez el cargador sobre el mismo esquema no las añade. Se requiere preparar una
entrega en un esquema nuevo o una migración explícita que el equipo apruebe.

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
