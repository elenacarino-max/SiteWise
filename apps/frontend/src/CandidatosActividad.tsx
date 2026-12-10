import { useId, useRef, useState } from 'react'
import type { Municipio } from './municipiosEjemplo'
import type { RespuestaRanking } from './RankingActividad'
import type { useApiSitewise } from './useApiSitewise'
import { estadosMinimos } from './useApiSitewise'
import type { EstadoMinimo } from './useApiSitewise'
import { DetalleApetito } from './ApetitoRiesgo'

const estados: Record<string, { nombre: string; significado: string }> = {
  compatible: { nombre: 'Compatible', significado: 'Cumple los mínimos y los criterios elegidos.' },
  compatible_con_cautelas: { nombre: 'Con cautelas', significado: 'Hay datos aproximados u otras limitaciones que conviene revisar.' },
  fuera_de_tolerancia: { nombre: 'Fuera de tolerancia', significado: 'Algún indicador queda fuera del umbral elegido.' },
  no_evaluable: { nombre: 'Sin datos suficientes', significado: 'Falta información para evaluar un criterio o requisito.' },
  no_cumple_minimos: { nombre: 'No cumple mínimos', significado: 'Incumple un requisito mínimo de la actividad.' },
}

function ExplicacionTolerancia({ codigo, nombre, consulta, minimos, atractivo }: {
  codigo: string; nombre: string; consulta: string; minimos: EstadoMinimo; atractivo: number | null
}) {
  const [abierto, setAbierto] = useState(false)
  const ventana = useRef<HTMLDialogElement>(null)
  const titulo = useId()
  return (
    <>
      <button type="button" className="explicacion-tolerancia" aria-haspopup="dialog" onClick={() => {
        ventana.current?.showModal()
        setAbierto(true)
      }}>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></svg>
        ¿Por qué aparece este municipio?
      </button>
      <dialog ref={ventana} className="ventana-tolerancia-candidato" aria-labelledby={titulo} onClose={() => setAbierto(false)}>
        <header className="cabecera-tolerancia-candidato">
          <div><p>Comprobación de tolerancia al riesgo</p><h1 id={titulo}>{nombre}</h1></div>
          <form method="dialog"><button type="submit" autoFocus>Cerrar <span aria-hidden="true">×</span></button></form>
        </header>
        <div className="resumen-tolerancia-candidato">
          <span>Requisitos mínimos <strong>{estadosMinimos[minimos]}</strong></span>
          <span>Atractivo relativo <strong>{atractivo === null ? 'Sin nota' : `${atractivo.toLocaleString('es-ES', { maximumFractionDigits: 2 })} / 100`}</strong></span>
        </div>
        {abierto && <DetalleApetito codigo={codigo} consulta={consulta} compacto />}
      </dialog>
    </>
  )
}

export default function CandidatosActividad({ resultado, consultaRiesgo, codigoSeleccionado,
  onUbicar, onVerFicha, onComparar, estaGuardado, comparacionLlena }: {
  resultado: ReturnType<typeof useApiSitewise<RespuestaRanking>>
  consultaRiesgo: string
  codigoSeleccionado?: string
  onUbicar: (municipio: Municipio) => void
  onVerFicha: (municipio: Municipio) => void
  onComparar: (municipio: Municipio) => void
  estaGuardado: (municipio: Municipio) => boolean
  comparacionLlena: boolean
}) {
  const candidatos = resultado.datos?.filas ?? []
  const filtrado = Boolean(consultaRiesgo)
  const nombres: Record<string, string> = { hidrico: 'Hídrico', natural: 'Natural', logistico: 'Logístico', digital: 'Digital', socioeconomico: 'Socioeconómico' }
  const niveles = ['', 'Muy bajo', 'Bajo', 'Moderado', 'Alto', 'Muy alto']
  const criteriosActivos = [...new URLSearchParams(consultaRiesgo)].filter(([bloque, nivel]) => nombres[bloque] && Number(nivel) > 0)

  return (
    <section className="candidatos-actividad" aria-labelledby="titulo-candidatos">
      <h2 id="titulo-candidatos">Municipios para explorar</h2>
      <p className="nota-actividad">{filtrado ? 'Filtrados por tolerancia al riesgo y ordenados por atractivo relativo' : 'Ordenados por atractivo relativo'}</p>
      {filtrado && <div className="criterios-activos-candidatos">
        <strong>Criterios activos</strong>
        <ul>{criteriosActivos.map(([bloque, nivel]) => <li key={bloque}>{nombres[bloque]}: {niveles[Number(nivel)]}</li>)}</ul>
        <p className="nota-actividad">Al cambiar los filtros cambia la selección, no las puntuaciones.</p>
      </div>}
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
                {filtrado && <ExplicacionTolerancia key={consultaRiesgo} codigo={item.cod_ine} nombre={item.nombre} consulta={consultaRiesgo}
                  minimos={fila.cumple_minimos} atractivo={fila.atractivo_nota} />}
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
