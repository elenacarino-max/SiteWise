# Informe ético y de gobernanza de SiteWise

| | |
|---|---|
| **Versión** | Borrador 2 · 6 de diciembre de 2026 |
| **Rama revisada** | `dev-demo` (commit `fe9f756`, v04 candidata) |
| **Estado** | Pendiente de revisión por el equipo |
| **Ubicación** | `docs/governance/informe_etico.md` |

Este informe explica qué hace SiteWise, qué datos usa, dónde puede equivocarse, quién decide y qué hacemos para que nadie se lleve una impresión falsa de certeza. Lo que está pendiente o abierto se dice como tal. Es un documento de trabajo del equipo, no asesoramiento jurídico.

> **Cómo leerlo.** Los identificadores `H1`–`H17` remiten a los hallazgos de [QA-01](../qa/QA-01-resultados.md), cuyo estado es el del 4 de diciembre de 2026. Esta revisión distingue ese histórico de los cambios posteriores comprobados en `dev-demo`. No da por cerrados los hallazgos que requieren una nueva validación de la aplicación desplegada.

---

## 1. Qué es SiteWise y qué no es

SiteWise compara municipios españoles para un **primer cribado** de dónde instalar una actividad empresarial. La v04 candidata cubre 8.132 municipios, 43 indicadores y 349.676 observaciones. Riesgo y atractivo se calculan por separado: no hay nota única ni un municipio «ganador».

**No es** un estudio de parcela, ni una recomendación de inversión, ni una predicción. El riesgo es una nota de 0 a 100 construida con percentiles, **no una probabilidad** de que ocurra nada.

## 2. Principios

1. **El dato conserva su origen y su grado de certeza** hasta que llega a la persona usuaria.
2. **Cada herramienta hace una sola cosa**: las reglas puntúan, el modelo de agrupación describe, la IA generativa explica. **Decide una persona.**
3. **Si falta evidencia, se dice.** Un dato ausente no se interpreta como cero ni como ausencia de riesgo. En los mínimos sin dato utilizable se indica «no evaluable»; en las notas se informa de la cobertura disponible. Un cero cartografiado puede representar ausencia de registros en un catálogo, no ausencia real del fenómeno.
4. **Privacidad mínima.** SiteWise no necesita datos personales y no los pide.

## 3. Datos

### 3.1 Fuentes y licencias

Hay 17 fuentes registradas en [FUENTES_Y_LICENCIAS.md](../data/FUENTES_Y_LICENCIAS.md) (comprobación del 30 de noviembre de 2026):

- **6 con condiciones comprobadas** (por ejemplo INE, con CC BY 4.0).
- **11 pendientes de confirmar** (por ejemplo SEPE, sin página de condiciones localizada, o ADIF y HERMES, sin consultar).
- **Una presenta una restricción de uso comercial en sus condiciones generales**: los límites administrativos de GISCO («solo con fines no comerciales»). Sostienen toda la base de datos. Las condiciones específicas del conjunto LAU utilizado no se han confirmado, por lo que su ficha sigue pendiente.

Hoy el uso es **académico**, aunque la aplicación ya está desplegada y accesible públicamente. La publicación no implica que estén autorizados todos los usos o la reutilización de todos los datos. Hay que revisar las condiciones aplicables a esa publicación y, antes de cualquier uso comercial, cerrar las licencias pendientes y releer las condiciones originales. Varias fuentes exigen atribución (INE, MITECO, EuroGeographics, Copernicus): la aplicación y la memoria deben llevar su nota de fuentes. La presencia y el texto de todas las atribuciones obligatorias deben comprobarse en el despliegue.

### 3.2 Datos personales

Las fuentes del dataset municipal final son estadísticas públicas agregadas por municipio, provincia o datos ráster (viento, irradiación, inundación). En la revisión no se ha identificado ningún dato personal en ese dataset. El texto libre que alguien escriba en el asistente podría contener datos personales o información confidencial. En el despliegue público también deben revisarse los registros de acceso e infraestructura (por ejemplo, direcciones IP y otros metadatos), cuyo contenido y conservación no se han verificado (ver §6).

### 3.3 Linaje y calidad

- Cada observación guarda **valor, estado original, nivel de origen, fuente y periodo o procedencia**. El fichero de la aplicación conserva 18 estados originales y añade `estado_app`, que los resume en tres categorías: `real`, `aproximado` y `pendiente`. El motor utiliza el estado original para decidir si el dato es utilizable, salvo las estimaciones incorporadas y marcadas expresamente como aproximadas (decisión [D10](../architecture/decision-valores-app.md)).
- Los valores observados se separan de los imputados; los proxies provinciales se marcan como aproximados; un mínimo sin dato es «no evaluable».
- La matriz tiene todas las combinaciones esperadas (8.132 × 43 = 349.676) y cero pares municipio-indicador duplicados, comprobado en `valores_app.csv` de la v04 candidata. Esto no significa cobertura completa de valores utilizables: las categorías de presentación incluyen 140.974 observaciones reales, 131.755 aproximadas y 76.947 pendientes.
- **Agua estimada.** El fichero `valores_app.csv` incorpora 722 estimaciones del mal estado cuantitativo de aguas subterráneas para municipios sin masa catalogada, calculadas con la media de los 5 municipios cercanos con dato y marcadas como aproximadas. El modelo de perfiles también completa 24 valores ausentes de estrés hídrico; estas 24 estimaciones forman parte del tratamiento para el clustering y no se incorporan como estimaciones de estrés hídrico en `valores_app.csv`. La validación del método para aguas subterráneas, ocultando municipios con dato y estimándolos con vecinos de otras provincias, obtuvo un error medio de **12,8 puntos**, frente a 16,5 si se rellena con 0 y 26,1 si se rellena con la media. La correlación con el valor real es 0,67. Esa comprobación no garantiza el error de cada municipio ni acredita suministro: cercano no significa misma cuenca, y el agua química no está incluida en el índice hídrico del modelo.
- **Cobertura del perfil territorial.** 7.975 de 8.132 municipios (98,1 %). Quedan fuera 157: Baleares, Canarias, Ceuta y Melilla, que no tienen distancia por tierra a una terminal de mercancías. Los riesgos naturales se dejaron fuera del perfil porque exigirlos lo habría limitado al 49,5 % de los municipios.

## 4. Sesgos y límites de las puntuaciones

- **Recuento de eventos CNIH.** Los municipios grandes registran más eventos y eso sube su riesgo. Se mantiene con peso moderado y se documenta (decisión D7, [decisiones-backend](../architecture/decisiones-backend.md)).
- **Distancias en línea recta.** Las distancias a autovía y a terminal son aproximadas. Con el bloque Logístico activo casi todos los candidatos salen «Con cautelas» (`H15`).
- **Suelo industrial cartografiado no es suelo libre ni disponible.** Así consta en las reglas de actividad.
- **Estrés hídrico.** Relaciona extracciones con recurso renovable y puede superar el 100 %; no es un porcentaje de consumo (`H4`).
- **Notas parciales.** Una nota con el 14 % de los datos (Llívia, Cádiz) se marca «Nota parcial» pero se muestra del mismo tamaño que una completa. Decisión pendiente (`H9`).
- **Indicadores inversos.** Un percentil bajo de distancia a autovía es bueno y la pantalla aún no lo explica (`H5`).
- **Reglas de actividad.** De las 11 actividades evaluables, 2 están «firmadas del piloto» y 9 «aprobadas internamente»; **ninguna ha sido validada por un experto sectorial externo** (`H2`). Los umbrales del filtro de apetito de riesgo son provisionales.
- **Perfiles territoriales (K-Means).** Cortan un continuo en 4 grupos. Se compararon K=2–8 y se eligió K=4 por interpretabilidad en lugar de maximizar el silhouette: 0,290 frente a 0,307 con K=2; estabilidad ARI mínimo 0,995 entre semillas. No se ha medido su comportamiento con municipios nuevos. Es un modelo **exploratorio: no sirve para decidir inversiones ni para clasificar municipios como adecuados o no**.
- **Sin validación independiente** del perfil ni de las estimaciones, más allá de las pruebas del propio equipo.

## 5. Dónde usamos IA y dónde no

| Tarea | ¿Con IA? | Por qué |
|---|---|---|
| Calcular riesgo y atractivo | **No.** Reglas deterministas | Mismas entradas, misma nota: se puede auditar y reproducir |
| Agrupar municipios en perfiles | Aprendizaje automático (K-Means) | Describe el territorio; no puntúa |
| Completar un dato ausente de agua | Método simple (5 vecinos), medido | Más fiable que rellenar con 0 o con la media, y siempre marcado |
| Explicar resultados y consultar fuentes | **Sí.** IA generativa con RAG (búsqueda en documentos para citar fuentes) | Facilita la lectura; puede equivocarse |
| Generar informes PDF individual y comparativo | **No por defecto en `dev-demo`.** Redacción determinista y exportación con ReportLab | Utiliza los resultados del motor y evita depender de la cuota, la longitud de salida o los juicios del modelo. Existe un modo opcional con IA, que requiere validación propia |
| **Elegir parcela o decidir la inversión** | **No.** Persona experta | SiteWise es un cribado municipal |

## 6. IA generativa: asistente e informes

### 6.1 Salvaguardas

- Las respuestas de análisis deben incluir **fuentes y cautelas**. Cuando el flujo exige revisión factual, el supervisor debe rechazar, entre otros casos: datos atribuidos a otro municipio, cifras que no coinciden con la ficha, hectáreas cartografiadas presentadas como suelo libre o disponible, y series que mezclan fuentes (EGIF 2006–2015 y Civio 2002–2021). No todas las respuestas requieren supervisión factual: la API informa cuando no la hay. Si la revisión es obligatoria y no aprueba el análisis, la API bloquea la publicación de las conclusiones; esto no garantiza que toda respuesta aprobada esté libre de errores.
- **Cuotas** generales del asistente por defecto de 15 consultas por minuto y 50 al día, configurables y persistentes; se contabilizan antes de consultar al proveedor. No se aplican al PDF determinista, que no llama a Groq.
- **Memoria acotada y efímera**: 12 mensajes durante 2 horas, máximo 200 sesiones; un reinicio la borra.
- Las claves van en `.env`, excluido de Git.

### 6.2 Fallos conocidos

El supervisor reduce los errores, **no los elimina**, y la misma pregunta puede recibir respuestas distintas.

- `H8` (abierto): respuestas con juicios que no están en los datos, indicadores provinciales presentados como municipales y «Revisión factual completada» pese a errores.
- `H12` (mitigación implementada en `dev-demo`, pendiente de cierre): el problema se detectó en informes redactados por el LLM. Desde el commit `11ea567`, los informes individual y comparativo se generan por defecto con los datos del motor, sin Groq ni supervisor, y existen pruebas automatizadas específicas. El modo opcional con IA (`SITEWISE_PDF_CON_IA=1`) conserva el flujo generativo y sus limitaciones. Falta repetir la validación del contenido y de la descarga en la versión que se utilizará en la gala.
- **Tolerancia en el PDF** (nueva observación): la interfaz envía los niveles de tolerancia al pedir el informe, pero el flujo determinista no los utiliza. Las notas corresponden a la evaluación base de la actividad. No debe interpretarse el informe como una evaluación de compatibilidad con los criterios personalizados hasta que se incorpore esa información o se indique explícitamente su ausencia. Pendiente de decisión y validación del equipo.
- `H14` (en investigación): el chat dijo no tener datos que sí están en el índice.
- `H7` (corregido): cifras leídas ×1000; requiere reindexar el RAG.
- `H10`: el supervisor depende del modelo configurado en `.env`.

### 6.3 Privacidad

- **La pregunta y el contexto recuperado se envían a Groq**, un proveedor externo. La pantalla del asistente lo avisa; el texto final del aviso está pendiente (`H17`).
- Existe una función para guardar prompts y respuestas en `logs/prompts_trace.jsonl` (carpeta fuera de Git). **En la rama revisada no se invoca** desde la API ni el agente. Si se activara, habría que tratar ese archivo como posible dato personal.
- Regla de uso: **no escribir datos personales ni información confidencial de un cliente** en el chat.
- **Despliegue público:** la dirección facilitada para la demo utiliza HTTP. Se recomienda configurar HTTPS antes de utilizar el servicio con usuarios externos y mantener el aviso de privacidad visible. No se han verificado las políticas de conservación de registros del servidor ni las condiciones de tratamiento, retención y uso de las consultas por parte de Groq para la configuración efectiva del proyecto; deben revisarse y documentarse. No se declara cumplimiento normativo ni se garantiza que la memoria local efímera implique eliminación de datos en el proveedor externo.

## 7. Usos previstos, no previstos y mal uso

**Previsto:** cribado inicial de municipios, comparación de dos o tres opciones, lectura de ficha con fuentes, y explicación asistida con revisión humana.

**No previsto o desaconsejado:**

- Comprar o descartar una parcela por su nota.
- Leer el riesgo como una probabilidad.
- Etiquetar un municipio como «adecuado» o «no adecuado».
- Presentar la respuesta del asistente como un dictamen.
- Usar los datos con fines comerciales sin revisar licencias.
- Pegar datos personales o confidenciales en el chat.

## 8. Impacto social

Los indicadores logísticos y de infraestructura favorecen a municipios ya bien conectados. Es razonable pensar que una herramienta así podría **reforzar la concentración de inversión** y dejar en segundo plano a municipios pequeños o de interior. **No lo hemos medido**: es una hipótesis, no un resultado.

Medidas actuales: no hay ranking único ni «ganador»; riesgo y atractivo van separados; una nota baja significa «encaja menos con esta actividad», no «municipio peor»; los perfiles describen y no puntúan.

## 9. Registro de riesgos

| Riesgo | Mitigación | Estado |
|---|---|---|
| Un dato ausente se lee como «sin riesgo» | «No evaluable», cobertura visible, nota parcial | Hecho; presentación de la nota parcial pendiente (`H9`) |
| Estimaciones confundidas con datos observados | Estado «aproximado» y método a la vista | Hecho |
| Sesgo del recuento de eventos | Peso moderado y limitación documentada | Parcial (D7) |
| Reglas sin validar por un experto | Declarado en pantalla y presentación | Abierto (`H2`) |
| La IA inventa o atribuye mal un dato | RAG, supervisor, fuentes y cautelas; informe determinista por defecto | Parcial (`H8`, `H12`, `H14`); nueva QA del PDF pendiente |
| El PDF no refleja la tolerancia configurada | No presentarlo como evaluación de compatibilidad personalizada | Abierto; decidir si se incorpora la tolerancia o se informa de la ausencia |
| Datos personales enviados a un tercero | Aviso en pantalla y regla de uso | Parcial (`H17`); revisar condiciones de Groq y registros del servidor |
| Comunicación con la aplicación pública mediante HTTP | Configurar HTTPS y verificar su funcionamiento | Pendiente |
| Uso comercial o reutilización con licencias sin cerrar | Uso académico declarado; revisión de condiciones y atribuciones | Abierto (11 fuentes pendientes) |
| Decisión de inversión basada solo en la nota | «Cribado, no estudio de parcela» y decisión humana | Hecho (mensaje); no controlable por el sistema |
| Efecto sobre municipios pequeños | Sin ranking único; lectura matizada | Sin medir |

## 10. Decisiones abiertas

Propuestas para decidir en equipo, **no son compromisos ya adoptados**:

1. Pedir validación de las reglas de actividad a una persona experta externa.
2. Cerrar las 11 licencias pendientes, verificar las atribuciones y condiciones aplicables a la publicación y declarar el uso académico en la aplicación.
3. Redactar el aviso final de privacidad, configurar HTTPS, revisar las condiciones de Groq y los registros del servidor, y decidir si se activa o se elimina el registro de prompts.
4. Resolver `H8` y `H14`, volver a validar `H12` en el modo determinista y decidir cómo informar o incorporar la tolerancia en el PDF. No presentar «Revisión factual completada» como garantía.
5. Decidir cómo se muestra una nota parcial (`H9`) y explicar los indicadores inversos (`H5`).
6. Plantear una validación independiente del perfil y de las estimaciones de agua.

### Propuesta de seguimiento y responsabilidades

Los responsables se indican por ámbito de trabajo, para que el equipo acuerde su asignación. Las evidencias son criterios de cierre propuestos, no validaciones ya realizadas.

| Prioridad propuesta | Ámbito responsable | Evidencia para dar el asunto por resuelto |
|---|---|---|
| Antes de la gala | Agente, RAG y API | Repetir las consultas de H8 y H14; confirmar que coinciden con la ficha y las fuentes, y que una revisión obligatoria fallida no publica conclusiones. |
| Antes de la gala | API, informes y frontend | Generar los dos tipos de PDF con datos reales de la demo, contrastarlos con la ficha y resolver o advertir expresamente la ausencia de tolerancia. |
| Antes de la gala | Frontend y scoring | Revisar H5 y H9: indicador inverso comprensible y diferencia clara entre nota completa y parcial. |
| Antes de ampliar el acceso público | Despliegue y privacidad | Verificar HTTPS, aviso de privacidad y condiciones de Groq; documentar qué registros existen, su acceso y conservación. |
| Antes de reutilizar o comercializar | Datos y gobernanza | Revisar las 11 fuentes pendientes y las condiciones específicas de los conjuntos; comprobar las atribuciones visibles. |
| Antes de utilizar SiteWise en una decisión de inversión real | Scoring, datos y ML; colaboración experta externa | Validación de reglas y umbrales, evaluación independiente del modelo y las estimaciones; estudiar el sesgo y las diferencias de cobertura entre territorios. |

### Evidencias prioritarias para la defensa

- **Trazabilidad:** mostrar un indicador real con fuente, fecha, estado y, si procede, método de estimación.
- **Calidad y sesgos:** explicar un mínimo no evaluable y una estimación hídrica, con sus límites y cobertura.
- **IA responsable:** justificar por qué el scoring y el informe por defecto usan datos y reglas reproducibles, mientras el asistente utiliza IA generativa para explicar.
- **Gobernanza:** reconocer las licencias y validaciones pendientes, la privacidad del chat, la supervisión y la decisión final humana. Estas evidencias se alinean con C10 de la rúbrica de la gala, sin dar por alcanzado el nivel hasta que se defienda ante el jurado.

## 11. Dónde está la evidencia

| Tema | Documento |
|---|---|
| Pruebas y hallazgos | [`docs/qa/QA-01-resultados.md`](../qa/QA-01-resultados.md) |
| Modelo de perfiles, calidad y límites | [`docs/methodology/model_card_clustering.md`](../methodology/model_card_clustering.md) |
| Fuentes y licencias | [`docs/data/FUENTES_Y_LICENCIAS.md`](../data/FUENTES_Y_LICENCIAS.md) |
| Contrato del dataset (estados del dato) | [`docs/data/contrato_dataset.md`](../data/contrato_dataset.md) |
| Decisiones de diseño (sesgo CNIH) | [`docs/architecture/decisiones-backend.md`](../architecture/decisiones-backend.md) |
| Reglas de actividad | `configs/actividades/reglas_actividad.csv` |
| Memoria y cuotas del asistente | `apps/api/sitewise_api/` y [`apps/api/README.md`](../../apps/api/README.md) |
| Estados originales y estimaciones de aplicación | [Decisión D10](../architecture/decision-valores-app.md), `data/processed/sitewise_v04_candidata/valores_app.csv` |
| Publicación y revisión del asistente, generación del PDF | [`apps/api/sitewise_api/asistente.py`](../../apps/api/sitewise_api/asistente.py) y [`tests/api/test_api_informe_pdf.py`](../../tests/api/test_api_informe_pdf.py) |
