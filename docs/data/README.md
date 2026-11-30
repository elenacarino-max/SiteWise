# docs/data

Documentación de los datos de SiteWise: qué versiones hay, dónde está cada documento, cómo obtener los datos, cómo reproducirlos y qué límites tienen.

## Versiones de datos

| Versión | Indicadores | Estado | Dónde se documenta |
|---|---|---|---|
| v01 | Primera entrega | Histórica | [fuentes](sitewise_v01/fuentes.csv) y [calidad por indicador](sitewise_v01/calidad_indicadores.csv) |
| v02 | 25 series | Ampliación de solar, agua, logística y suelo (notebook 02) | Carpeta [sitewise_v02](sitewise_v02/): `validacion.json`, `comprobaciones_entrega.json`, `manifest_entrega.json` |
| v03 | 36 | Dataset oficial, generado el 14 de noviembre de 2026 y vuelto a ejecutar el 30 de noviembre tras corregir las distancias logísticas de cuatro municipios. 8.132 municipios y 292.752 observaciones | [Diccionario](DICCIONARIO_DATASET.md) y [metodología](sitewise_v03/METODOLOGIA.md) |
| v04 candidata | 43 (los 36 de v03 y 7 de riesgos naturales) | Versión de datos de la demo y del modelo de perfiles. Generada el 26 de noviembre de 2026; el 30 de noviembre se volvieron a ejecutar los notebooks | [Sección 8 del diccionario](DICCIONARIO_DATASET.md#8-dataset-v04-candidata-43-indicadores) |

Los 7 indicadores nuevos de v04 son: `incendios_ge1ha_100km2_anio`, `incendios_ge1ha_registrados_2002_2021_n`, `superficie_incendios_origen_2002_2021_ha`, `jrc_t10_area_positiva_pct`, `jrc_t100_area_positiva_pct`, `jrc_t100_profundidad_positiva_media_m` y `miteco_t100_area_pct`. Fuentes: [JRC](https://doi.org/10.2905/JRC.WPE5YRR), [MITECO](https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html) y [Civio](https://datos.civio.es/dataset/todos-los-incendios-forestales/). JRC y MITECO se mantienen separados y los valores NoData no se imputan.

## Dónde está cada cosa

| Necesito | Documento |
|---|---|
| Campos, tipos y estados de cada fichero (v03) | [DICCIONARIO_DATASET.md](DICCIONARIO_DATASET.md) |
| Decisiones de integración de v03 (SEPE, viento, agua) | [sitewise_v03/METODOLOGIA.md](sitewise_v03/METODOLOGIA.md) |
| Fuentes y fecha de descarga | [manifest_fuentes.csv](sitewise_v03/manifest_fuentes.csv) (v03) y [fuentes.csv](sitewise_v01/fuentes.csv) (v01) |
| Lista de ficheros del paquete con su SHA-256 | [manifest_paquete.json](sitewise_v03/manifest_paquete.json) |
| Controles de calidad | [03_dataset_consolidado_v03.html](sitewise_v03/03_dataset_consolidado_v03.html) (comprobaciones de v03), [validacion.json](sitewise_v02/validacion.json) (v02) y [calidad_indicadores.csv](sitewise_v01/calidad_indicadores.csv) (v01) |
| Qué falta y qué no se puede afirmar | [pendientes_y_proxies.csv](sitewise_v03/pendientes_y_proxies.csv) |
| Cómo reproducir los datos | [REPRODUCCION.md](REPRODUCCION.md) |
| Cómo se eligieron las variables del perfil y cómo se interpretan | [seleccion_variables_ml.md](../methodology/seleccion_variables_ml.md), [informe_clustering.md](../methodology/informe_clustering.md) y [model_card_clustering.md](../methodology/model_card_clustering.md) |
| Cargar los datos en PostgreSQL | [postgresql.md](../architecture/postgresql.md) |
| Qué ficheros de valores lee la app | [decision-valores-app.md](../architecture/decision-valores-app.md) |
| Estructura y reglas de calidad del dataset (el contrato) | [contrato_dataset.md](contrato_dataset.md) |

## Cómo obtener los datos

Los datos no están en Git (`data/processed/` y `data/raw/` están excluidos). Según [notebooks/README.md](../../notebooks/README.md):

- Los datos originales se distribuyen mediante Google Drive. La carpeta de riesgos naturales debe colocarse en `data/raw/riesgos_naturales/`.
- Los datos procesados se generan localmente ejecutando los notebooks en orden (ver [REPRODUCCION.md](REPRODUCCION.md)).
- Los perfiles de municipios (`perfiles_*_v02.csv`) y los municipios cercanos sí están en Git, en `data/reference/`.

## Límites y ausencias

- Un campo vacío es información no disponible o no publicable. **No se convierte en cero.** El motivo está en `estado` (o en `estado__<id_indicador>`).
- SEPE: un dato menor que 5 queda ausente con estado `ocultado_menor5`; no se estima.
- Viento: si la cobertura del polígono no llega al 95 %, el valor queda ausente; no se rellena con valores provinciales.
- Las distancias a autovías y terminales son en línea recta, no rutas reales. El suelo industrial es el cartografiado, no el disponible: un cero no significa que no haya oferta.
- No se afirma servicio ferroviario activo, tiempo de acceso ni compatibilidad urbanística (ver [pendientes_y_proxies.csv](sitewise_v03/pendientes_y_proxies.csv)).
- Una parte de las estimaciones de agua se hace con municipios vecinos y se marca como aproximada.
- 157 municipios no tienen perfil (Baleares, Canarias, Ceuta y Melilla): no hay distancia a terminal de mercancías por tierra.
- La valoración es municipal: no garantiza la aptitud de una parcela.
