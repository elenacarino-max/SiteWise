import type { Municipio } from './municipiosEjemplo'
import type { RespuestaRanking } from './RankingActividad'
import type { useApiSitewise } from './useApiSitewise'

const estados: Record<string, { nombre: string; significado: string }> = {
  compatible: { nombre: 'Compatible', significado: 'Cumple los mínimos y los criterios elegidos.' },
  compatible_con_cautelas: { nombre: 'Con cautelas', significado: 'Hay datos aproximados u otras limitaciones que conviene revisar.' },
  fuera_de_tolerancia: { nombre: 'Fuera de tolerancia', significado: 'Algún indicador queda fuera del umbral elegido.' },
  no_evaluable: { nombre: 'Sin datos suficientes', significado: 'Falta información para evaluar un criterio o requisito.' },
  no_cumple_minimos: { nombre: 'No cumple mínimos', significado: 'Incumple un requisito mínimo de la actividad.' },
}

export default function CandidatosActividad({ resultado, filtrado, codigoSeleccionado,
  onUbicar, onVerFicha, onComparar, estaGuardado, comparacionLlena }: {
  resultado: ReturnType<typeof useApiSitewise<RespuestaRanking>>
  filtrado: boolean
  codigoSeleccionado?: string
  onUbicar: (municipio: Municipio) => void
  onVerFicha: (municipio: Municipio) => void
  onComparar: (municipio: Municipio) => void
  estaGuardado: (municipio: Municipio) => boolean
  comparacionLlena: boolean
}) {
  const candidatos = resultado.datos?.filas ?? []

  return (
    <section className="candidatos-actividad" aria-labelledby="titulo-candidatos">
      <h2 id="titulo-candidatos">Municipios para explorar</h2>
      <p className="nota-actividad">{filtrado ? 'Resultados con la tolerancia elegida' : 'Ordenados por atractivo relativo'}</p>
      {filtrado && (
        <details className="leyenda-candidatos">
          <summary>¿Qué significan los colores?</summary>
          <ul>
            {Object.entries(estados).map(([id, estado]) => (
              <li key={id}><strong className="candidato-estado" data-estado={id}>{estado.nombre}</strong>{estado.significado}</li>
            ))}
          </ul>
        </details>
      )}
      {resultado.estado === 'cargando' && <p role="status">Cargando municipios…</p>}
      {resultado.estado === 'error' && <p role="alert">No se pudo cargar la lista.</p>}
      {resultado.estado === 'listo' && candidatos.length === 0 && <p role="status">No hay municipios en esta vista.</p>}
      {candidatos.length > 0 && (
        <ol role="list">
          {candidatos.map((fila) => {
            const item = { ...fila, provincia: fila.provincia ?? '' }
            const estado = fila.cumple_minimos === 'no_cumple' ? 'no_cumple_minimos' :
              fila.apetito_estado === 'fuera_de_tolerancia' ? 'fuera_de_tolerancia' :
              fila.cumple_minimos === 'no_evaluable' ? 'no_evaluable' : fila.apetito_estado
            const guardado = estaGuardado(item)
            return (
              <li key={item.cod_ine} data-seleccionado={item.cod_ine === codigoSeleccionado}>
                <button className="candidato-ubicar" type="button" onClick={() => onUbicar(item)}
                  aria-label={`Ubicar ${item.nombre} en el mapa`}>
                  <span className="numero-candidato" aria-hidden="true">{fila.posicion}</span>
                  <span><strong>{item.nombre}</strong>{item.provincia && <><br />{item.provincia}</>}</span>
                </button>
                {(filtrado || fila.cumple_minimos !== 'cumple') && estado && estados[estado] && (
                  <span className="candidato-estado nota-actividad" data-estado={estado}>{estados[estado].nombre}</span>
                )}
                {!!fila.criticos_sin_datos?.length && <span className="nota-actividad">Evidencia crítica pendiente: {fila.criticos_sin_datos.join(', ')}</span>}
                <div className="acciones-municipio">
                  <button type="button" onClick={() => onVerFicha(item)} aria-label={`Ver ficha de ${item.nombre}`}>Ver ficha</button>
                  <button type="button" onClick={() => onComparar(item)} disabled={guardado || comparacionLlena}>
                    {guardado ? 'En la comparación' : comparacionLlena ? 'Comparación completa' : 'Añadir a comparar'}
                  </button>
                </div>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
