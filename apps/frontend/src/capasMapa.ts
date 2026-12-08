import type { FilaMapaApi } from './useApiSitewise'

type Dimension = 'riesgo' | 'atractivo'

type CapaMapa = {
  id: string
  nombre: string
  descripcion: string
  cortes?: number[]
  tramos?: string[]
  dimension?: Dimension
}

const cortesNota = [33, 67]
const tramosNota = ['Menos de 33', 'De 33 a menos de 67', 'De 67 a 100']

export const capasMapa: CapaMapa[] = [
  { id: 'base', nombre: 'Municipios', descripcion: 'Selecciona un indicador para descubrir cómo varían las condiciones del territorio entre municipios.' },
  { id: 'suelo_industrial_cartografiado_ha', nombre: 'Suelo industrial cartografiado',
    descripcion: 'Explora la superficie industrial cartografiada de cada municipio; no equivale a suelo disponible.',
    cortes: [1, 10], tramos: ['Menos de 1 ha', 'De 1 a menos de 10 ha', '10 ha o más'] },
  { id: 'dist_recta_eje_autovia_km', nombre: 'Distancia en línea recta a autovía o autopista',
    descripcion: 'Localiza municipios próximos a las principales vías de transporte, según su distancia en línea recta.',
    cortes: [5, 20], tramos: ['Menos de 5 km', 'De 5 a menos de 20 km', '20 km o más'] },
  { id: 'cobertura_ftth_pct', nombre: 'Cobertura de fibra',
    descripcion: 'Compara la cobertura de internet por fibra óptica en los hogares de cada municipio.',
    cortes: [50, 90], tramos: ['Menos del 50 %', 'Del 50 a menos del 90 %', '90 % o más'] },
  { id: 'cobertura_5g_pct', nombre: 'Cobertura 5G',
    descripcion: 'Descubre qué municipios tienen mayor cobertura de redes móviles 5G en los hogares.',
    cortes: [50, 90], tramos: ['Menos del 50 %', 'Del 50 a menos del 90 %', '90 % o más'] },
  { id: 'estres_hidrico_pct', nombre: 'Estrés hídrico',
    descripcion: 'Identifica territorios donde el uso del agua supone una mayor presión sobre los recursos disponibles.',
    cortes: [40, 80], tramos: ['Menos del 40 %', 'Del 40 a menos del 80 %', '80 % o más'] },
  { id: 'riesgo', nombre: 'Riesgo relativo por actividad', descripcion: 'Compara qué municipios presentan mayor o menor riesgo relativo para la actividad elegida.', dimension: 'riesgo', cortes: cortesNota, tramos: tramosNota },
  { id: 'atractivo', nombre: 'Atractivo relativo por actividad', descripcion: 'Compara qué municipios ofrecen condiciones más atractivas para la actividad elegida.', dimension: 'atractivo', cortes: cortesNota, tramos: tramosNota },
]

export const tonosMapa = ['--mapa-tramo-1', '--mapa-tramo-2', '--mapa-tramo-3']

export function notaDeMapa(fila: FilaMapaApi | undefined, dimension: Dimension | undefined) {
  if (!fila || !dimension) return null
  const valor = fila[`${dimension}_nota`]
  return valor === null ? null : {
    valor,
    parcial: fila[`${dimension}_estado`] === 'calculada_parcial',
    confianza: fila[`${dimension}_confianza`],
  }
}

export function tramoMapa(valor: number, cortes: number[]) {
  const indice = cortes.findIndex((corte) => valor < corte)
  return indice === -1 ? cortes.length : indice
}
