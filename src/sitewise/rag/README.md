# src/sitewise/rag

Preparación documental, fragmentación, indexación y recuperación con fuentes. Responsable: Persona 3; apoyo: Persona 2.

El cargador de documentación omite `docs/archivo/` y sus subcarpetas.

El cargador sigue la misma selección de entrega CSV que la API en modo CSV, incluido
`SITEWISE_DATA_DIR`. Usa el extracto municipal de esa carpeta (`dataset_municipal.csv`
o `dataset_municipal_app.csv` si la API usa `valores_app.csv`). En v04 incorpora los
indicadores de incendios e inundación y conserva la distinción entre ausencia y dato aproximado.

Las fichas se cruzan por código INE con los mismos CSV de perfiles territoriales que usa la API
en modo CSV (`data/reference/` o `SITEWISE_PERFILES_DIR`). Chroma permite filtrar por el número
del clúster o por el nombre del perfil. Reconstruye el índice al regenerar los perfiles.

Desde la raíz del repositorio, instala el extra `agent` y vuelve a construir el índice tras
regenerar los datos:

```powershell
python -m pip install -e ".[agent]"
python -m sitewise.rag.indexer
```

La indexación descarga el modelo multilingüe de embeddings si no está en caché. El comando
reemplaza el índice generado en `data/interim/vector_db`. Cierra los procesos que lo estén usando antes de ejecutarlo.
