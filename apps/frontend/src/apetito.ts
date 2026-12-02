export const bloques = ['hidrico', 'natural', 'logistico', 'digital', 'socioeconomico'] as const
export type NivelesApetito = Partial<Record<typeof bloques[number], number>>
export type VistaApetito = 'compatibles' | 'no_evaluable' | 'fuera_de_tolerancia' | 'no_cumple_minimos' | 'todos'

export const nombresEstadoApetito: Record<string, string> = {
  compatible: 'Compatible',
  compatible_con_cautelas: 'Compatible con cautelas',
  fuera_de_tolerancia: 'Fuera de tolerancia',
  no_evaluable: 'No evaluable',
  no_cumple_minimos: 'No cumple mínimos',
}

export function consultaApetito(niveles: NivelesApetito, vista?: VistaApetito) {
  const params = new URLSearchParams()
  for (const bloque of bloques) {
    if (niveles[bloque]) params.set(bloque, String(niveles[bloque]))
  }
  if (params.size && vista) params.set('vista_apetito', vista)
  return params.toString()
}

export function nombreEstadoApetito(estado: string) {
  return nombresEstadoApetito[estado] ?? estado
}

export function nivelesRecomendados(actividad: string, nivel: number): NivelesApetito {
  return actividad === 'industria_agua' ? { hidrico: nivel, logistico: nivel } : { logistico: nivel }
}
