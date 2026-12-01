# Metodología de la v04 candidata

Este documento explica cómo se construyeron los 7 indicadores de riesgos naturales que añade la v04 y qué límites tienen. Es el equivalente, para la v04, de la [metodología de la v03](../sitewise_v03/METODOLOGIA.md).

**Estado:** v04 candidata, 43 indicadores (los 36 de la v03 más 7 naturales), 8.132 municipios y 349.676 observaciones (8.132 × 43). Se genera con los notebooks 01A y 03A (ver [reproducción](../REPRODUCCION.md)); el 03B construye a partir de ella dimensiones temáticas experimentales. Los ficheros de `data/processed/sitewise_v04_candidata/` no están en Git. El README de esa carpeta todavía dice «No sustituye v03»; está pendiente de que Elena lo actualice. Como versión candidata, no es apta para evaluar parcelas.

## Qué añade

| Indicador | Fuente | Cobertura | Cómo se calcula |
|---|---|---|---|
| `incendios_ge1ha_registrados_2002_2021_n` | Civio / EGIF | 5.984 municipios | Recuento de incendios de al menos 1 ha por código INE de origen |
| `incendios_ge1ha_100km2_anio` | Civio / EGIF | 5.984 | Recuento ÷ superficie GISCO × 100 ÷ 20 años |
| `superficie_incendios_origen_2002_2021_ha` | Civio / EGIF | 5.984 | Suma de la superficie de los incendios que se originaron en el municipio |
| `jrc_t10_area_positiva_pct` | JRC / Copernicus | 4.975 | % de píxeles con profundidad positiva, escenario T10 |
| `jrc_t100_area_positiva_pct` | JRC / Copernicus | 5.004 | Igual, escenario T100 |
| `jrc_t100_profundidad_positiva_media_m` | JRC / Copernicus | 5.004 | Profundidad media de los píxeles positivos, T100 |
| `miteco_t100_area_pct` | MITECO / SNCZI | 4.086 | % del municipio que cae dentro de zonas inundables T100 |

T10 y T100 son los periodos de retorno de 10 y 100 años. Los tres indicadores de incendios son datos observados históricos de la fuente. Los de JRC son un modelo agregado, y el de MITECO es cartografía oficial agregada. Todos tienen sentido «menor es mejor».

## Principios que se aplican

- **Sin dato no es cero.** Si un municipio no tiene registro de incendios, o no tiene píxeles válidos, el valor queda vacío. No se imputa, ni con cero ni con vecinos.
- **JRC y MITECO no se mezclan.** Son dos fuentes distintas con definiciones distintas. Se guardan en columnas separadas y se tratan como alternativas.
- **Evidencia no es cobertura.** Que un municipio tenga zona inundable cartografiada indica que hay evidencia, no que el resto esté libre de peligro.
- **Nada es una probabilidad.** Ningún indicador natural mide riesgo futuro ni riesgo de parcela.

## Incendios (Civio / EGIF)

- **Periodo:** 2002-2021, 20 años completos según la documentación de la fuente. Solo incendios de al menos 1 ha; no incluye conatos.
- **Unidad:** el municipio de **origen** del incendio. La superficie se atribuye a ese municipio aunque el fuego se extendiera a otros, por lo que puede superar la superficie del propio municipio.
- **Fusiones municipales:** se reconcilian los códigos de Cerdedo-Cotobade y Oza-Cesuras con las equivalencias confirmadas en INE y BOE.
- **Registros no asignables:** se exportan para auditoría. No se reasignan por proximidad.
- **Frecuencia:** `incendios_ge1ha_100km2_anio` divide el recuento entre la superficie municipal (campo `AREA_KM2` de GISCO), la multiplica por 100 y la divide entre 20.
- **Huecos:** 2.148 municipios quedan como `sin_registros_asignados`. Sin registro no equivale a cero.

## Inundación modelada (JRC / Copernicus)

- **Entrada:** dos rásteres de profundidad, T10 (272 MB) y T100 (323 MB). Se leen por ventanas, sin cargarlos enteros en memoria.
- **Cálculo:** se cuentan los píxeles cuyo centro cae en el municipio. `area_positiva_pct` es la proporción de píxeles positivos sobre todos los píxeles del municipio, ponderada por latitud. La profundidad media usa solo los píxeles positivos.
- **NoData no es cero.** Sin píxeles válidos, el porcentaje queda ausente y el estado lo explica.
- **Límites del modelo:** solo cubre cuencas de más de 150 km², no recoge todos los mecanismos de inundación y no es cartografía oficial. Hay que revisar anomalías y masas de agua permanentes en la profundidad media.

Estados que quedan registrados por municipio:

| Estado | T10 | T100 |
|---|---|---|
| `con_profundidad_positiva` | 4.975 | 5.004 |
| `sin_pixeles_validos` | 3.151 | 3.122 |
| `sin_pixeles_validos__extension_parcial` | 5 | 5 |
| `fuera_extension_raster` | 1 | 1 |

En ningún municipio la superficie T10 supera a la T100, lo que es coherente con el modelo.

## Zonas inundables (MITECO / SNCZI)

- **Capas:** T100 de Península y Baleares (shapefile de 1,8 GB, 6.222 geometrías) y de Canarias (34 geometrías). Se unen territorialmente: 4.059 municipios con intersección en la Península y Baleares y 27 en Canarias, 4.086 en total. El campo `miteco_t100_fuente` indica cuál se usó.
- **Geometrías inválidas:** 513 de 6.222 en Península y Baleares (8,2 %) y 9 de 34 en Canarias. Se reparan y se registran en `calidad_geometrias_miteco.csv`; no se descartan municipios.
- **Cálculo:** proyección a EPSG:6933, índice espacial por municipio y unión de las intersecciones para no contar dos veces una misma superficie. Es la parte lenta: unos 52 minutos en Península y Baleares.
- **Límites:** no todos los cauces están cartografiados. Un municipio sin intersección queda sin dato y no se presupone que sus cauces se hayan estudiado.

## Cuando JRC y MITECO no coinciden

`discrepancias_jrc_miteco.csv` clasifica cada municipio según qué fuente muestra evidencia de inundación T100:

| Evidencia | Municipios |
|---|---|
| Ambas fuentes | 3.256 |
| Solo JRC | 1.748 |
| Solo MITECO | 830 |
| Ninguna | 2.298 |

Las discrepancias se contabilizan y se conservan para revisarlas, nunca se corrigen automáticamente. `discrepancias_por_provincia.csv` las resume por provincia.

## Cobertura y qué implica para el ML

La cobertura de cada indicador natural es baja frente a los demás. Referencia: otros bloques superan el 90 % de municipios completos.

| Combinación | Municipios completos | Disponibilidad |
|---|---|---|
| Incendios solamente | 5.984 | 73,6 % |
| Inundación JRC solamente | 5.004 | 61,5 % |
| Inundación MITECO solamente | 4.086 | 50,2 % |
| Incendios + JRC | 4.026 | 49,5 % |
| Incendios + MITECO | 3.214 | 39,5 % |

`evaluacion_necesidad_proxy.csv` marca todas estas alternativas como `revisar_proxy_o_alcance`, porque ninguna llega a la referencia del 98 % de disponibilidad. Por eso no se introduce ningún proxy sin validar. Si se propone uno, debe validarse por bloques geográficos, por territorio y con error absoluto, no solo con correlación.

Además, `agrupacion_variables.csv` asigna cada uno de los 43 indicadores a un grupo temático y un rol propuesto, y `cobertura_matrices_candidatas.csv` indica cuántos municipios quedan completos en cada matriz de ML sin imputar. Los cinco grupos están pendientes de selección conjunta entre Data y ML.

## Ficheros que documentan esta versión

Todos están en `data/processed/sitewise_v04_candidata/` (fuera de Git; se obtienen ejecutando los notebooks, ver [reproducción](../REPRODUCCION.md)).

| Fichero | Qué contiene |
|---|---|
| `indicadores.csv` | Catálogo de los 43 indicadores, con método y limitaciones |
| `trazabilidad_riesgos_01A.csv` | Una fila por municipio con recuentos de píxeles, estados y evidencia de cada fuente |
| `calidad_geometrias_miteco.csv` | Geometrías originales, inválidas y municipios con intersección |
| `discrepancias_jrc_miteco.csv` | Comparación JRC y MITECO por municipio |
| `discrepancias_por_provincia.csv` | Resumen de la comparación por provincia |
| `cobertura_matrices_candidatas.csv` | Municipios completos por matriz candidata |
| `agrupacion_variables.csv` | Grupo temático y rol propuesto de cada indicador |
| `evaluacion_necesidad_proxy.csv` | Disponibilidad de cada alternativa y decisión |
| `inventario_fuentes_01A.csv` y `manifest_entradas.csv` | Archivos de entrada con tamaño y SHA-256 |

## Condiciones de uso de las fuentes

Ver [FUENTES_Y_LICENCIAS.md](../FUENTES_Y_LICENCIAS.md). Dos fuentes de la v04 tienen puntos pendientes: la licencia del conjunto de Civio y el DOI del JRC.
