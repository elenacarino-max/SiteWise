import { useState } from 'react'
import { AvisoRevisionHumana } from './EvaluacionMunicipal'
import { avisoReglas, estadosMinimos, useApiSitewise } from './useApiSitewise'
import type { EstadoMinimo, FilaMapaApi, TipoAprobacion } from './useApiSitewise'
import type { Municipio } from './municipiosEjemplo'
import { ResumenApetito } from './ApetitoRiesgo'
import { nombreEstadoApetito } from './apetito'

type Dimension = 'atractivo' | 'riesgo'
type FilaRanking = FilaMapaApi & Omit<Municipio, 'provincia'> & {
  provincia: string | null
  posicion: number
  cumple_minimos: EstadoMinimo
}
export type RespuestaRanking = {
  total: number
  sin_nota: number
  filas: FilaRanking[]
  reglas_provisionales: boolean
  tipo_aprobacion?: TipoAprobacion | null
  aviso_alcance: string
  resumen_apetito?: Record<string, number> | null
}

const porPagina = 20
const opcionesOrden = [
  { valor: 'atractivo', nombre: 'Atractivo relativo', sentido: 'De mayor a menor' },
  { valor: 'riesgo', nombre: 'Riesgo relativo', sentido: 'De menor a mayor' },
] as const

export default function RankingActividad({ actividad, consultaRiesgo, onVerFicha, onComparar, estaGuardado, comparacionLlena }: {
  actividad: string
  consultaRiesgo: string
  onVerFicha: (municipio: Municipio) => void
  onComparar: (municipio: Municipio) => void
  estaGuardado: (municipio: Municipio) => boolean
  comparacionLlena: boolean
}) {
  const [dimension, setDimension] = useState<Dimension>('atractivo')
  const [{ pagina, totalConocido }, setPaginacion] = useState({ pagina: 0, totalConocido: 0 })
  const params = new URLSearchParams({
    ordenar_por: dimension,
    limite: String(porPagina),
    desplazamiento: String(pagina * porPagina),
  })
  for (const [clave, valor] of new URLSearchParams(consultaRiesgo)) params.set(clave, valor)
  const resultado = useApiSitewise<RespuestaRanking>(`/actividades/${encodeURIComponent(actividad)}/ranking?${params}`)
  const ranking = resultado.datos
  const total = ranking?.total ?? totalConocido
  const totalPaginas = Math.ceil(total / porPagina)
  const paginaActual = pagina + 1
  const inicioPaginas = Math.max(1, Math.min(paginaActual - 2, totalPaginas - 4))
  const paginas = Array.from({ length: Math.min(totalPaginas, 5) }, (_, indice) => inicioPaginas + indice)
  if (inicioPaginas > 1) paginas.unshift(1)
  if (paginas.length && paginas[paginas.length - 1] < totalPaginas) paginas.push(totalPaginas)
  const estadoReglas = avisoReglas(ranking?.tipo_aprobacion, ranking?.reglas_provisionales)
  const nombreDimension = dimension === 'atractivo' ? 'Atractivo relativo' : 'Riesgo relativo'

  return (
    <div className="ranking-actividad">
      <fieldset className="orden-ranking">
        <legend>Ordenar por</legend>
        <div className="opciones-orden-ranking">
          {opcionesOrden.map(({ valor, nombre, sentido }) => (
            <label key={valor} className="opcion-orden-ranking">
              <input type="radio" name="dimension-ranking" checked={dimension === valor} onChange={() => {
                setDimension(valor)
                setPaginacion({ pagina: 0, totalConocido: 0 })
              }} />
              <span><strong>{nombre}</strong><small>{sentido}</small></span>
            </label>
          ))}
        </div>
      </fieldset>
      {resultado.estado === 'error' && <p role="alert">No se pudo cargar el ranking de esta actividad.</p>}
      {estadoReglas && <p className="aviso-reglas">{estadoReglas}</p>}
      <ResumenApetito resumen={ranking?.resumen_apetito} />
      <p role="status" className="nota-actividad">
        {resultado.estado === 'cargando' && 'Cargando ranking…'}
        {ranking && (ranking.total > 0
          ? `Municipios ${pagina * porPagina + 1}–${pagina * porPagina + ranking.filas.length} de ${ranking.total.toLocaleString('es-ES')}${consultaRiesgo ? '.' : ' con nota.'}`
          : consultaRiesgo ? 'No hay municipios en este grupo.' : 'No hay municipios con nota en esta dimensión.')}
        {ranking && ranking.sin_nota > 0 && ` Sin nota: ${ranking.sin_nota.toLocaleString('es-ES')}.`}
      </p>
      {ranking && ranking.filas.length > 0 && (
        <div className="tabla-comparacion tabla-ranking" role="region" aria-labelledby="titulo-tabla-ranking" tabIndex={0}>
          <table>
            <caption id="titulo-tabla-ranking" className="solo-lectura">Ranking por {nombreDimension.toLowerCase()}</caption>
            <thead>
              <tr>
                <th scope="col">Municipio</th>
                <th scope="col" aria-sort={dimension === 'riesgo' ? 'ascending' : 'descending'}>{nombreDimension}</th>
                <th scope="col">Mínimos del modelo</th>
                {consultaRiesgo && <th scope="col">Apetito de riesgo</th>}
                <th scope="col">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {ranking.filas.map((fila) => {
                const municipio = { ...fila, provincia: fila.provincia ?? 'Provincia sin dato' }
                const guardado = estaGuardado(municipio)
                const nota = fila[`${dimension}_nota`]
                return (
                  <tr key={fila.cod_ine}>
                    <th scope="row">
                      <span className="nota-indicador">#{fila.posicion}</span> {fila.nombre}
                      <span className="provincia-ranking">{municipio.provincia}</span>
                    </th>
                    <td>
                      <strong>{nota === null ? 'Sin nota' : `${nota.toLocaleString('es-ES')} / 100`}</strong>
                      {fila[`${dimension}_estado`] === 'calculada_parcial' && (
                        <span className="provincia-ranking">Nota parcial · Cobertura: {fila[`${dimension}_confianza`]
                          .toLocaleString('es-ES', { style: 'percent', maximumFractionDigits: 0 })}</span>
                      )}
                    </td>
                    <td>{estadosMinimos[fila.cumple_minimos]}
                      {!!fila.criticos_sin_datos?.length && (
                        <span className="provincia-ranking">Evidencia crítica pendiente: {fila.criticos_sin_datos.join(', ')}</span>
                      )}
                    </td>
                    {consultaRiesgo && <td>{fila.apetito_estado && nombreEstadoApetito(fila.apetito_estado)}</td>}
                    <td><div className="acciones-municipio">
                      <button className="accion-ficha-ranking" type="button" aria-label={`Ver ficha de ${fila.nombre}`} onClick={() => onVerFicha(municipio)}>Ver ficha <span aria-hidden="true">↗</span></button>
                      {guardado ? (
                        <span className="estado-comparacion-ficha"><span aria-hidden="true">✓</span> En la comparación</span>
                      ) : (
                        <button className="accion-comparar-ranking" type="button" aria-label={`Añadir a comparar: ${fila.nombre}`}
                          disabled={comparacionLlena} onClick={() => onComparar(municipio)}>
                          <span aria-hidden="true">+</span> Añadir a comparar
                        </button>
                      )}
                    </div></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {totalPaginas > 1 && (
        <nav className="paginacion-ranking" aria-label="Páginas del ranking">
          {paginas.map((numero, indice) => (
            <span className="pagina-ranking" key={numero}>
              {indice > 0 && numero - paginas[indice - 1] > 1 && <span aria-hidden="true">…</span>}
              <button type="button" aria-label={`Página ${numero}`} aria-current={numero === paginaActual ? 'page' : undefined}
                onClick={() => {
                  if (numero !== paginaActual) setPaginacion({ pagina: numero - 1, totalConocido: total })
                }}>{numero}</button>
            </span>
          ))}
        </nav>
      )}
      {comparacionLlena && <p className="nota-actividad">Ya hay tres municipios en Comparar. Quita uno para añadir otro.</p>}
      {ranking && <p className="nota-actividad">{ranking.aviso_alcance}</p>}
      {ranking && <AvisoRevisionHumana />}
    </div>
  )
}
