# 📋 Contrato del dataset

> [!NOTE]
> Este contrato define las tablas del dataset y sus reglas de calidad. Los campos y los valores concretos están en [DICCIONARIO_DATASET.md](DICCIONARIO_DATASET.md); el índice de la documentación, en [README.md](README.md).

Se escribió como propuesta antes de tener todas las fuentes y se concretó después en el diccionario.

## 🗂️ Tablas previstas

| Tabla            | Qué contiene                                                                                                                                        |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| **municipios**   | Una fila por municipio: `cod_ine` como texto de cinco dígitos, nombre, provincia, comunidad, superficie, centro y geometría cuando esté disponible. |
| **indicadores**  | Definición, unidad, sentido, fuente, periodo y método.                                                                                              |
| **valores**      | Municipio, indicador, valor, estado (real, aproximado, pendiente), nivel de origen y periodo o procedencia por observación cuando varíen.           |
| **Matriz ancha** | Exportación con una fila por municipio y columnas numéricas para exploración y ML.                                                                  |
| _Después_ | `pesos_actividad` y `puntuaciones`: hoy son plantillas en `docs/data/sitewise_v03/`, y las reglas de cada actividad están en `configs/actividades/reglas_actividad.csv` (provisionales). |

## 🎯 Objetivo inicial (17 de noviembre): cumplido

- Tres o cuatro indicadores reales con cobertura suficiente.
- Informe de calidad.
- Proceso reproducible.
- Declarar el ámbito territorial y los periodos; no presuponer cobertura nacional completa.

Resultado: la v03 tiene 36 indicadores y la v04 candidata, 43.

## ✅ Reglas de validación

**Qué comprobar**

- [x] Claves.
- [x] Duplicados.
- [x] Cobertura.
- [x] Ausencias.
- [x] Cruces fallidos.

**Qué respetar**

- 🔢 Conservar los ceros iniciales.
- 🕒 Documentar la clave de observación incluyendo el periodo cuando haya varios.
- 🚫 No convertir automáticamente la ausencia de registro en riesgo cero.
- ↔️ Separar los valores observados de los imputados.
- 🏷️ Los proxies provinciales se marcan como aproximados.
- ❔ Un mínimo sin dato es no evaluable.
