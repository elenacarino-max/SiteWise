# Evaluación municipal de actividades industriales

SiteWise compara municipios dentro de cada actividad. Las notas de atractivo y riesgo expresan posiciones relativas. Una nota de riesgo mayor indica más riesgo dentro del modelo de esa actividad. Cada sector tiene ponderaciones distintas, por lo que las notas de sectores diferentes carecen de equivalencia directa. Los mínimos sirven para el cribado territorial. La aptitud urbanística, la disponibilidad de parcelas de la superficie cartografiada, la continuidad del suelo, el acceso efectivo a suministros y los permisos requieren comprobaciones del emplazamiento.

## Auditoría del catálogo

Antes de la ampliación, la interfaz ofrecía diez opciones. La API solo anunciaba las dos actividades firmadas. Los filtros de scoring, el mapa, el ranking y la comparación entre municipios utilizaban ese catálogo de la API. El asistente podía consultar esas dos reglas y ofrecer información municipal para las actividades sin cobertura, siempre que hubiera datos verificables.

| Actividad | Identificador | Antes | Ahora |
|---|---|---|---|
| Planta de procesado de alimentos | `planta_procesado_alimentos` | En el selector, sin reglas ni resultados sectoriales | Evaluación municipal preliminar en API, filtros, mapa, ranking, comparación y asistente |
| Almacén frigorífico | `almacen_frigorifico` | En el selector, sin reglas ni resultados sectoriales | Evaluación municipal preliminar en los mismos recorridos |
| Planta solar fotovoltaica | `planta_solar_fotovoltaica` | En el selector, sin reglas ni resultados sectoriales | Información municipal. Faltan suelo apto, restricciones y conexión efectiva |
| Parque eólico | `parque_eolico` | En el selector, sin reglas ni resultados sectoriales | Información municipal. Faltan suelo apto, restricciones y conexión efectiva |
| Centro logístico | `centro_logistico` | Evaluación firmada disponible en los recorridos de scoring | Evaluación firmada conservada |
| Centro de distribución | `centro_distribucion` | En el selector, sin reglas ni resultados sectoriales | Evaluación municipal preliminar en todos los recorridos |
| Plataforma intermodal | `plataforma_intermodal` | En el selector, sin reglas ni resultados sectoriales | Evaluación municipal preliminar en todos los recorridos |
| Industria intensiva en agua | `industria_agua` | Evaluación genérica firmada, rotulada «Fábrica de papel» en el selector | Evaluación firmada conservada con el nombre genérico correcto |
| Fábrica de papel | `industria_papelera` | Perfil de apetito. El selector ofrecía la evaluación genérica del agua y la API carecía de reglas propias | Selector y evaluación municipal preliminar propia en todos los recorridos |
| Fábrica de cerámica | `fabrica_ceramica` | En el selector, sin reglas ni resultados sectoriales | Evaluación municipal preliminar en todos los recorridos |
| Fábrica de automoción | `automocion` | Perfil de apetito, sin opción propia ni scoring | Selector y evaluación municipal preliminar en todos los recorridos |
| Industria química | `industria_quimica` | Perfil de apetito, sin opción propia ni scoring | Selector y evaluación municipal preliminar en todos los recorridos |
| Centro de datos | `centro_datos` | En el selector, sin reglas ni resultados sectoriales | Información municipal. Faltan potencia local, refrigeración y redundancia eléctrica y de red |
| Empresa tecnológica | `empresa_tecnologica` | Perfil de apetito, sin opción propia ni scoring | Selector y evaluación municipal preliminar en todos los recorridos |

Los perfiles de apetito representan tolerancia del usuario y siguen siendo independientes del scoring sectorial. En esa configuración `industria_alimentaria` se refiere al ámbito de la planta de procesado y `planta_fotovoltaica` al de la opción solar. Las consultas de scoring aceptan `industria_alimentaria`, `industria_papel`, `fabrica_de_papel` y `fabrica_papel` como alias. `/actividades` anuncia los 11 identificadores canónicos con configuración evaluable. Las tres opciones sin reglas conservan el perfil municipal y su evaluación sectorial devuelve `actividad_no_encontrada`.

## Variables, pesos y mínimos

El equipo aprobó el 3 de diciembre de 2026 los pesos y umbrales de las nueve actividades añadidas. La tabla conserva también las dos actividades firmadas del piloto del 1 de diciembre. Las nueve configuraciones son criterios preliminares aprobados internamente para el cribado. Su calibración sectorial externa queda pendiente. Los cortes de la tabla son criterios del modelo y carecen de carácter regulatorio. El [CSV de reglas](../../configs/actividades/reglas_actividad.csv) contiene identificadores, unidades, sentidos, justificaciones y aprobaciones.

| Actividad | Atractivo y peso | Riesgo y peso | Mínimos del modelo | Justificación y comprobación pendiente |
|---|---|---|---|---|
| Logística · firmada | Suelo 3, autovía 3, TTM 2, 1 Gbps 1 | CNIH 2, siniestros EGIF 1, estrés hídrico 1 | Suelo ≥10 ha y autovía ≤20 km | Prioriza superficie cartografiada y proximidad viaria |
| Intensiva en agua · firmada | Suelo 2, autovía 2 | Estrés 3, agotamiento 2, estado cuantitativo de acuíferos 1, CNIH 1 | Suelo ≥10 ha y autovía ≤30 km | Prioridad hídrica aprobada |
| Procesado de alimentos | Suelo 2, autovía 3, 1 Gbps 1 | Estrés 3, agotamiento 2, inundación JRC 2 | Suelo ≥10 ha y autovía ≤30 km | Acceso para materias primas y salida de producto. Verificar agua y saneamiento para la línea de producción |
| Almacén frigorífico | Suelo 2, autovía 3, 1 Gbps 1 | Continuidad provincial 3, inundación JRC 2, incendios 1 | Suelo ≥10 ha y autovía ≤20 km | Transporte y continuidad de cadena de frío. Verificar acometida, potencia y respaldo eléctrico |
| Distribución | Autovía 4, suelo 3, 1 Gbps 1 | Inundación JRC 2, incendios 1, estrés 1 | Suelo ≥10 ha y autovía ≤20 km | Mayor peso a los accesos por frecuencia de expediciones. Verificar rutas y espacio efectivo |
| Plataforma intermodal | TTM intermodal 4, suelo 3, autovía 2 | Inundación JRC 2, incendios 1, estrés 1 | TTM intermodal ≤30 km, suelo ≥10 ha y autovía ≤20 km | Prioriza el enlace modal. Verificar servicios, capacidad disponible y acceso real |
| Papelera | Suelo 2, autovía 2, TTM 1 | Estrés 3, agotamiento 2, estado cuantitativo 1 y químico 1 de acuíferos, inundación JRC 1 | Suelo ≥10 ha y autovía ≤30 km | Conserva la prioridad hídrica del piloto genérico e incluye presión química y transporte. Verificar caudal concedido, vertido y energía |
| Cerámica | Suelo 3, autovía 2, TTM 1 | Estrés 2, continuidad provincial 2, inundación JRC 2 | Suelo ≥10 ha y autovía ≤30 km | Superficie y acceso para cargas pesadas. Verificar combustible o potencia térmica y emisiones |
| Automoción | Suelo 3, autovía 3, TTM 2, 1 Gbps 1 | Inundación JRC 2, continuidad provincial 1, estrés 1 | Suelo ≥10 ha y autovía ≤20 km | Prioriza acceso y superficie para una cadena de suministro industrial. Verificar capacidad de parcela y proveedores |
| Empresa tecnológica | FTTH 3, cobertura 5G 2, autovía 1 | Continuidad provincial 2, inundación JRC 1, estrés 1 | Cobertura doméstica FTTH ≥85 % | La conectividad fija es la principal señal territorial. Verificar servicio empresarial, capacidad y redundancia |
| Química | Suelo 3, autovía 2, TTM 1 | Estrés 3, estado químico de acuíferos 2, inundación JRC 2 | Suelo ≥10 ha y autovía ≤30 km | Prioriza presión hídrica y exposición ambiental. Verificar agua, vertidos, seguridad y autorizaciones de la instalación |

Los pesos representan prioridades comparativas. Los valores de 10 ha y 20/30 km reutilizan referencias del piloto. Los 30 km para la TTM intermodal toman como referencia la banda logística para TTM general. El 85 % para FTTH coincide con una banda de apetito digital. En las dos actividades firmadas se conservan población de 2025 y paro industrial como contexto sin peso. La API mantiene `estado_reglas` y `reglas_provisionales`. El campo adicional `tipo_aprobacion` distingue `firmadas_piloto` de `aprobadas_internamente`.

## Evidencia crítica por actividad

`etiqueta_critica` identifica filas del scoring cuya calidad se revisa aparte. Las verificaciones de emplazamiento se recogen en `verificaciones_pendientes` aunque todos los datos municipales sean utilizables. Una cobertura del 100 % del peso tampoco garantiza información local de calidad cuando entre los componentes hay estimaciones o proxies.

| Actividad | Indicadores críticos evaluados | Verificación de emplazamiento |
|---|---|---|
| Centro logístico | Suelo cartografiado y distancia a autovía | Disponibilidad, uso urbanístico y acceso de vehículos pesados |
| Intensiva en agua | Suelo cartografiado, estrés, agotamiento y estado cuantitativo de aguas subterráneas | Concesiones, caudal, saneamiento, vertidos, energía, suelo y autorizaciones |
| Procesado de alimentos | Suelo cartografiado, distancia a autovía, estrés y agotamiento | Abastecimiento, saneamiento, vertidos y accesos |
| Almacén frigorífico | Suelo cartografiado, distancia a autovía y TIEPI provincial | Potencia, continuidad local, respaldo eléctrico y accesos |
| Centro de distribución | Suelo cartografiado y distancia a autovía | Superficie disponible, itinerarios, tiempos y maniobra |
| Plataforma intermodal | Suelo cartografiado, distancia a autovía y distancia a terminal intermodal | Operatividad, capacidad, servicios y accesos efectivos |
| Papelera | Suelo cartografiado, estrés, agotamiento y estados cuantitativo y químico de aguas subterráneas | Concesiones, caudal, saneamiento, vertidos, suministro de energía, suelo y autorizaciones |
| Cerámica | Suelo cartografiado, distancia a autovía y TIEPI provincial | Energía térmica, combustible o potencia, emisiones y acceso pesado |
| Automoción | Suelo cartografiado, distancia a autovía y TTM, TIEPI provincial | Superficie disponible, logística efectiva, potencia y proveedores |
| Empresa tecnológica | Coberturas domésticas FTTH y 5G, TIEPI provincial | Servicio empresarial, capacidad y redundancia de red y eléctrica |
| Química | Suelo cartografiado, estrés, estado químico de aguas subterráneas y huella JRC T100 | Agua y concesiones, condiciones ambientales y vertidos, seguridad industrial y autorizaciones |

## Calidad de datos y comprobación de resultados

- Cada dimensión utiliza la media ponderada de percentiles de indicadores utilizables. Las distancias invierten el percentil de atractivo. Los mínimos se comprueban por separado en unidades originales. Un indicador puede decidir un mínimo y ordenar los municipios que pasan ese corte.
- Las nuevas actividades requieren al menos el 60 % del peso utilizable por dimensión. Desde el 60 % y por debajo del 100 % la nota lleva marca de parcialidad. Por debajo del 60 % la nota es `null`. Los estados de los mínimos dependen de su propia evidencia. Los dos perfiles firmados conservan su política de cobertura anterior.
- La API clasifica la evidencia crítica como `utilizable`, `aproximado` o `no_evaluable`, con el motivo cuando procede. Una laguna crítica puede acompañar una nota válida y mínimos cumplidos. El cero válido conserva su valor; los números no finitos y los estados bloqueados quedan fuera de la normalización. La comparación, ranking y mapa transportan el aviso de datos críticos ausentes.
- El suelo es superficie industrial cartografiada y las distancias son geométricas. Una observación sin polígonos, sin cobertura suficiente o con un estado no utilizable se trata como ausente. El proxy de continuidad eléctrica es provincial y de 2021. Solo se usa como criterio ponderado y se marca aproximado. Las estimaciones habilitadas por el dataset se muestran como aproximadas.
- El porcentaje de huella inundable JRC T100 es un indicador modelizado. CNIH y EGIF recogen históricos. Las tres fuentes tienen alcances distintos. Las notas de riesgo no expresan probabilidades ni cuentan por sí solas la exposición de una parcela.
- Las fichas de resultados usan los endpoints `/municipios/{ine}/evaluacion/{actividad}`, `/actividades/{actividad}/ranking`, `/actividades/{actividad}/mapa` y `/comparar`. La comparación ordinaria ordena y contrasta municipios dentro de una actividad. El asistente puede plantear varias actividades usando una evaluación separada por municipio y actividad.
- El asistente genera bloques con evidencia de la API cuando hay varias evaluaciones, falta algún dato crítico o hay mínimos fallidos o no evaluables. Los bloques conservan la revisión del supervisor. En una consulta única con evidencia suficiente, incorpora de forma automática las verificaciones pendientes al texto que se revisa. La aplicación no tiene exportación PDF conectada a estas evaluaciones.

### Cobertura observada en la entrega v04 candidata

Lectura de los CSV locales a través de la API en memoria. Universo de 8.132 municipios por actividad. La columna «Dos notas» incluye notas parciales y municipios que incumplen algún mínimo. El estado de los mínimos se contabiliza de forma independiente.

| Actividad | Dos notas | Cumple mínimos | No cumple | Mínimos no evaluables |
|---|---:|---:|---:|---:|
| Procesado de alimentos | 8.058 | 1.971 | 2.437 | 3.724 |
| Almacén frigorífico | 6.933 | 1.821 | 3.353 | 2.958 |
| Centro logístico | 8.125 | 1.821 | 3.353 | 2.958 |
| Centro de distribución | 4.997 | 1.821 | 3.353 | 2.958 |
| Plataforma intermodal | 4.997 | 608 | 7.006 | 518 |
| Intensiva en agua | 8.112 | 1.971 | 2.437 | 3.724 |
| Papelera | 8.022 | 1.971 | 2.437 | 3.724 |
| Cerámica | 3.666 | 1.971 | 2.437 | 3.724 |
| Automoción | 5.002 | 1.821 | 3.353 | 2.958 |
| Química | 3.594 | 1.971 | 2.437 | 3.724 |
| Empresa tecnológica | 8.129 | 5.556 | 2.576 | 0 |

### Casos reproducibles

En una instancia local que lea la entrega v04 candidata, `GET /municipios/11014/evaluacion/industria_papelera` devuelve 75,23/100 de atractivo y 59,94/100 de riesgo, con los dos mínimos cumplidos y una cobertura ponderada del 100 % en ambas dimensiones. El alias `industria_papel` devuelve las mismas cifras. Suelo cartografiado, estrés y agotamiento se marcan aproximados. La evaluación incluye comprobaciones de agua, vertidos, energía, suelo y autorizaciones.

`GET /municipios/28065/evaluacion/centro_logistico` devuelve Getafe, 98,94/100 de atractivo y 85,69/100 de riesgo, con ambos mínimos cumplidos y cobertura del 100 %. La cifra de unas 693,88 ha es superficie cartografiada y los aproximadamente 0,0366 km son distancia al eje de autovía en línea recta. `GET /municipios/28030/evaluacion/centro_logistico` devuelve la ficha distinta que el catálogo rotula «Cabrera, La». El buscador admite ese nombre y «La Cabrera».

Las pruebas de `tests/api/test_actividades_industriales.py` ejercitan la API en memoria con tres estados de mínimos, notas parciales con evidencia crítica ausente, alias, filtros, ranking, mapa, comparación y preguntas a varias actividades con proveedor simulado. Las pruebas no acreditan el funcionamiento con Groq, PostgreSQL y ChromaDB reales. La aptitud de una parcela sigue requiriendo datos y comprobaciones del emplazamiento.

Fuentes internas para contrastar la propuesta con el proyecto: [reglas firmadas de la demo](actividades-demo.md), [diccionario del dataset](../data/DICCIONARIO_DATASET.md), [umbrales de apetito](../../configs/riesgos/apetito_riesgo_v01.csv) y [perfiles de apetito](../../configs/riesgos/perfiles_apetito_v01.csv).
