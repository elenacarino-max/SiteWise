# QA-01 · Resultados de las pruebas del MVP (#28)

Resumen de la pasada de pruebas manuales del MVP de SiteWise. La probaron personas del equipo con la API en local y el frontend en el navegador, sobre la v04 candidata (43 indicadores, 8.132 municipios, 349.676 observaciones) con las 722 estimaciones de agua (`valores_app.csv`).

| Ronda | Fecha | Versión probada |
|---|---|---|
| 1 | 1 de diciembre de 2026 | `3afff2a` (main, merge del #73) |
| 2 | 3 de diciembre de 2026 | `488ec9b` |
| Selector de actividades | 3 de diciembre de 2026 | `2affb98` (con el #83): 11 actividades evaluables |
| Informes PDF | 4 de diciembre de 2026 | `3194e92` y `c24fac2` (main) |

Resultado general: la pantalla y la API **no se rompen** con datos que faltan, y no se ha visto ningún cero falso ni una nota sin avisar de que es parcial. Los fallos que quedan abiertos están en la segunda tabla.

## 1. Resultados por caso

| Caso | Qué se comprueba | Resultado |
|---|---|---|
| API `/health`, CSV | Datos cargados: v04, 8.132 municipios, 43 indicadores, 349.676 observaciones (8.132 × 43), perfiles v02 | OK (rondas 1 y 2) |
| Madrid · centro logístico | Perfil 0, 5 municipios cercanos con distancia, riesgo 77,14 y atractivo 98,41 separados, cumple mínimos | OK |
| Madrid · industria del agua | Riesgo 79,8 y atractivo 99,77, sin nota única | OK |
| Sevilla · centro logístico | Perfil 1, riesgo 89,03 (nota parcial, 75 % de los datos), atractivo 95,8 | OK |
| Sevilla · industria del agua | Riesgo 79,51 y atractivo 94,64 | OK |
| Hacinas · centro logístico | Perfil 2, riesgo 63,22 (50 %), atractivo 30,89, «No cumple» mínimos visible | OK |
| Hacinas · industria del agua | Riesgo 54,45 (86 %), atractivo 17,67, no cumple mínimos | OK |
| Llívia · centro logístico | Perfil 3; riesgo «No evaluable»; suelo «0 ha cartografiado · Sin polígonos en el catálogo», distinto de un cero real | OK |
| Llívia · industria del agua | Riesgo 38,81 con solo el 14 % de los datos; mínimos «No evaluable» (no «No cumple») | OK, con decisión abierta (H9) |
| Palma · centro logístico | Sin perfil: la app no falla; sin terminal de mercancías por ser isla (`sin_destino_catalogado_en_tierra`) | OK |
| Palma · industria del agua | Riesgo 94,6 y atractivo 90,54, sin perfil | OK |
| Cádiz · centro logístico | Riesgo «No evaluable» (se ve el hueco, no parece «sin riesgo»), atractivo 85,82 | OK |
| Cádiz · industria del agua | Riesgo 38,81 (14 %), atractivo 86,2 | OK |
| Cádiz · ficha con agua estimada | Valor `aproximado`, `estimado`, método visible, 5 vecinos | OK |
| Comparar Madrid, Sevilla y Hacinas | Tres municipios, riesgo y atractivo separados, sin ganador único | OK |
| Aviso «Evaluación orientativa» | Visible en todas las evaluaciones probadas | OK |
| API apagada | El front usa la copia local y lo indica; no se rompe | OK con reservas (H16) |
| Código mal escrito (`/municipios/1001/ficha`) | Error con forma `{"error","mensaje"}` | **FALLA** (422 con `{"detail": […]}`, H1) |
| Asistente (con clave e índice) | Responde y conserva el contexto de la conversación | OK con reservas (H7, H8) |
| Explorar y tolerancia (#74) | Panel «Municipios para explorar», niveles Baja/Media/Alta, leyenda con 5 estados | OK con observaciones (H15) |
| PostgreSQL con la v04 | `/health` con origen `postgresql` y los mismos recuentos; el cargador omite la carga sin borrar nada | OK. No se probó el RAG ni el asistente en Docker |
| Docker (`arrancar_todo --sin-rag`) | Detecta la v04; la API del contenedor queda Healthy | OK. El frontend falló la primera vez por tener el puerto 5174 ocupado |
| Informe PDF individual | Informe completo, con exponentes, títulos y «Sí»/«No» en lugar de ✓/✗ | OK (Conil antes del #83; Baña, INE 15007, el 4 de diciembre en `c24fac2` con el arreglo H11) |
| Informe PDF comparativo | Completo con 3000 tokens | Formato OK; contenido por revisar (H12) |

## 2. Hallazgos y estado

| Id | Área | Hallazgo | Estado |
|---|---|---|---|
| H1 | API | `/municipios/{cod}` con un código mal escrito devuelve 422 en el formato por defecto de FastAPI, no `{"error","mensaje"}` | Abierto |
| H2 | Reglas | Las reglas de actividad no las ha firmado ningún experto sectorial externo: 2 son «firmadas del piloto» y 9 «aprobadas internamente» por el equipo | Limitación conocida; se declara en pantalla y en la presentación |
| H3 | Front | El buscador no encontraba «Madrid» al escribir «Madrid» (20 resultados de la provincia, cortados con `.slice(0, 20)`) | Se trató en #84; por volver a comprobar |
| H4 | Datos | Estrés hídrico de Madrid 303,13 % sin nota. Es una relación entre extracciones y recurso renovable, no un porcentaje de consumo | Decisión del equipo: se queda así |
| H5 | Front | «Percentil 0,29» de la autovía parece malo pero es bueno (indicador inverso) y la pantalla no lo explica | Abierto |
| H6 | Front | En Comparar, Madrid y Sevilla salen con 100 % de cobertura 5G y Sevilla lleva «Mayor» por una diferencia de 0,00000002 | Abierto |
| H7 | Asistente | Cifras leídas ×1000 (`47.000` incendios cuando son 47; `454.220` ha cuando son 454,22) por formatear con 3 decimales | Corregido en #85. **Requiere reindexar el RAG** (`python -m sitewise.rag.indexer`) |
| H8 | Asistente | Respuestas con juicios que no están en los datos, TIEPI/NIEPI provinciales presentados como del municipio y «Revisión factual completada» a pesar de errores | Abierto |
| H9 | Reglas | Una nota con el 14 % de los datos (Llívia, Cádiz) se muestra con el mismo tamaño que una completa, aunque se marca «Nota parcial» | Decisión del equipo pendiente |
| H10 | Asistente | El supervisor depende del modelo: con `openai/gpt-oss-20b` da `json_validate_failed`. `git pull` no actualiza el `.env` | Poner `GROQ_SUPERVISOR_MODEL=qwen/qwen3.8-27b` |
| H11 | PDF | «La generación no terminó» al generar el informe: `analyzer.py` no leía `max_tokens_respuesta` y usaba el límite de 700 tokens tras la fusión del #81 | Corregido en la rama `fix-pdf-limite-tokens`; probado a mano el 4 de diciembre |
| H12 | PDF | Contenido del comparativo por revisar («riesgo hídrico bajo» en Conil mezcla inundación con estrés hídrico; San Fernando «sin scoring» con perfil de riesgo natural peor). Con el supervisor activo, el informe se rechazó por fidelidad en una prueba anterior | Abierto; revisión de Elena |
| H13 | PDF y asistente | Números sin redondear (`12.658250592970427 %`, `19.18717304679545 km`) y `84.0 incendios` en vez de `84`. Origen: `f"{valor} {unidad}"` sin formato en `analyzer.py` | Abierto |
| H14 | Asistente | El chat dijo no tener los incendios de Conil, que sí están en el índice | En investigación; falta el log de la API |
| H15 | Front | «Desactivar filtros» solo vacía el formulario y «Quitar filtro» cuesta ver. Con el bloque Logístico activo casi todos los candidatos salen «Con cautelas», porque las distancias en línea recta son aproximadas | Decisión del equipo: se queda así; el desglose por indicador lo explica |
| H16 | Front | Con la API apagada, la copia local difiere de la API en detalles (superficies con masa en mal estado, perfil y parecidos desaparecen sin avisar) | Pendiente decidir si se actualiza con la v04 |
| H17 | Privacidad | La consulta y el contexto se envían a Groq | Aviso visible desde el #83; texto final pendiente |

## 3. Límites de estas pruebas

- Todo se probó en local. No hay despliegue compartido.
- El frontend solo se probó a mano. Las pruebas automáticas (`python -m pytest -q`, 280 pasadas y 29 omitidas el 4 de diciembre) no cubren el frontend ni el informe PDF de extremo a extremo.
- El asistente depende de un modelo externo, y su respuesta puede cambiar entre dos preguntas iguales.
- No se ha probado la indexación del RAG ni el asistente dentro de Docker.
