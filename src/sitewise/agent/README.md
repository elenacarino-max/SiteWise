# src/sitewise/agent

Flujo del agente y herramientas que consultan la API. Responsable: Persona 3; apoyo: Persona 2. El agente no inventa ni recalcula las puntuaciones.

`consultar_scoring_sitewise` devuelve riesgo, atractivo y requisitos mínimos por municipio y
actividad. Usa la misma evaluación que `GET /municipios/{cod_ine}/evaluacion/{actividad}` y
conserva el estado de cada nota, la cobertura de datos y el aviso de reglas provisionales.
