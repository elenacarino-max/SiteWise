import { useEffect, useState } from 'react'
import type { NivelesApetito } from './apetito'

export type TipoAprobacion = 'firmadas_piloto' | 'aprobadas_internamente' | 'pendientes'
export type Actividad = { actividad: string; estado_reglas: string; version_reglas: string; tipo_aprobacion?: TipoAprobacion | null }

export function avisoReglas(tipo?: TipoAprobacion | null, provisionales = false) {
  if (tipo === 'firmadas_piloto') return 'Evaluación orientativa con criterios específicos para esta actividad.'
  if (tipo === 'aprobadas_internamente') return 'Criterios preliminares aprobados por el equipo. Calibración sectorial externa pendiente.'
  if (provisionales || tipo === 'pendientes') return 'Evaluación orientativa con reglas pendientes de aprobación.'
  return ''
}
export type ActividadesApi = { actividades: Actividad[]; aviso: string }

export type FichaMunicipalApi = {
  municipio: { cod_ine: string }
  perfil?: { cluster: number; version_modelo?: string | null; nombre: string; descripcion: string | null } | null
  indicadores: {
    id_indicador: string
    nombre: string | null
    unidad: string | null
    valor: number | null
    estado: string | null
    aproximado: boolean
    utilizable: boolean
    metodo: string | null
    fuente_id: string | null
    fuente?: string | null
    url_fuente?: string | null
    fecha_dato: string | null
  }[]
}

export type EstadoMinimo = 'cumple' | 'no_cumple' | 'no_evaluable'

export const estadosMinimos: Record<EstadoMinimo, string> = {
  cumple: 'Cumple',
  no_cumple: 'No cumple',
  no_evaluable: 'No evaluable',
}

export type Nota = {
  nota: number | null
  estado: 'calculada' | 'calculada_parcial' | 'no_evaluable' | 'sin_reglas'
  confianza: number
  motivo: string
  componentes: {
    id_indicador: string
    peso: number
    sentido: string
    valor?: number | null
    percentil: number | null
    usado: boolean
    aproximado: boolean
    motivo: string
  }[]
}

export type Evaluacion = {
  cod_ine: string
  riesgo: Nota
  atractivo: Nota
  cumple_minimos: EstadoMinimo
  motivo_minimos: string
  reglas_provisionales: boolean
  tipo_aprobacion?: TipoAprobacion | null
  indicadores_criticos?: { id_indicador: string; nombre: string; estado: 'utilizable' | 'aproximado' | 'no_evaluable'; motivo: string }[]
  verificaciones_pendientes?: string
  minimos: { id_indicador: string; estado: EstadoMinimo; aviso: string; motivo: string }[]
}

export type EvaluacionApi = {
  municipio: { cod_ine: string; nombre: string }
  evaluacion: Evaluacion
  aviso_alcance: string
}

export type ComparacionApi = {
  evaluaciones: EvaluacionApi[]
  reglas_provisionales: boolean
  tipo_aprobacion?: TipoAprobacion | null
  aviso_alcance: string
  aviso_comparacion: string
}

export type FilaMapaApi = {
  cod_ine: string
  cumple_minimos?: EstadoMinimo
  apetito_estado?: string | null
  riesgo_nota: number | null
  riesgo_estado: Nota['estado']
  riesgo_confianza: number
  atractivo_nota: number | null
  atractivo_estado: Nota['estado']
  atractivo_confianza: number
  criticos_sin_datos?: string[]
}

export type MapaActividadApi = {
  filas: FilaMapaApi[]
  criterios?: { riesgo?: string[]; atractivo?: string[] }
  resumen_apetito?: Record<string, number> | null
  reglas_provisionales: boolean
  tipo_aprobacion?: TipoAprobacion | null
  aviso_alcance: string
}

const baseApi = (import.meta.env.VITE_SITEWISE_API_BASE_URL?.trim() || '/api').replace(/\/+$/, '')

export type RespuestaAsistente = {
  conversacion_id: string
  respuesta: string
  aprobada: boolean
  revisiones: number
  aviso?: string | null
}

export async function preguntarAsistente(peticion: {
  conversacion_id?: string
  pregunta: string
  municipio?: string
  municipios_mencionados: string[]
  comparados: string[]
  actividad?: string
  apetito: NivelesApetito
}): Promise<RespuestaAsistente> {
  const respuesta = await fetch(baseApi + '/asistente', {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(peticion),
    signal: AbortSignal.timeout(200_000),
  })
  const datos = await respuesta.json().catch(() => null)
  if (!respuesta.ok) {
    throw new Error(typeof datos?.mensaje === 'string' ? datos.mensaje : 'No se pudo consultar al asistente.')
  }
  if (typeof datos?.respuesta !== 'string') throw new Error('El asistente devolvió una respuesta inesperada.')
  return datos
}

type Resultado<T> =
  | { estado: 'inactivo' | 'cargando' | 'error'; datos?: never }
  | { estado: 'listo'; datos: T }

export function useApiSitewise<T>(ruta: string | null): Resultado<T> {
  const [resultado, setResultado] = useState<{ ruta: string; respuesta: Resultado<T> }>()

  useEffect(() => {
    if (!ruta) return
    const controlador = new AbortController()
    async function cargar(ruta: string) {
      try {
        const respuesta = await fetch(baseApi + ruta, {
          headers: { Accept: 'application/json' },
          signal: AbortSignal.any([controlador.signal, AbortSignal.timeout(30_000)]),
        })
        if (!respuesta.ok) throw new Error(String(respuesta.status))
        const datos: T = await respuesta.json()
        if (!controlador.signal.aborted) setResultado({ ruta, respuesta: { estado: 'listo', datos } })
      } catch {
        if (!controlador.signal.aborted) setResultado({ ruta, respuesta: { estado: 'error' } })
      }
    }
    void cargar(ruta)
    return () => controlador.abort()
  }, [ruta])

  if (!ruta) return { estado: 'inactivo' }
  return resultado?.ruta === ruta ? resultado.respuesta : { estado: 'cargando' }
}

export function useFichaMunicipal(codigo: string | undefined) {
  return useApiSitewise<FichaMunicipalApi>(codigo ? `/municipios/${codigo}/ficha` : null)
}
