import { useId, useRef } from 'react'
import type { DatosIndicadores } from './useIndicadores'
import { estadosMinimos } from './useApiSitewise'
import type { Evaluacion, Nota } from './useApiSitewise'

const puntos = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 2 })
const porcentaje = new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: 0 })

function NotaEvaluada({ titulo, nota }: { titulo: string; nota: Nota }) {
  const ventana = useRef<HTMLDialogElement>(null)
  const id = useId()
  const riesgo = titulo === 'Riesgo relativo'
  return (
    <div className={riesgo ? 'nota-riesgo' : 'nota-atractivo'}>
      <dt className="titulo-nota-evaluada">{titulo}
        <button type="button" className="info-nota-evaluada" aria-label={`Qué significa ${titulo.toLowerCase()}`} aria-haspopup="dialog" onClick={() => ventana.current?.showModal()}>
          <span aria-hidden="true">i</span>
        </button>
      </dt>
      <dd>
        <strong>{nota.nota === null ? (nota.estado === 'sin_reglas' ? 'Sin reglas' : 'No evaluable') : puntos.format(nota.nota) + ' / 100'}</strong>
        {nota.estado === 'calculada_parcial' && <span>Nota provisional. Hay datos para el {porcentaje.format(nota.confianza)} de la evaluación.</span>}
        {nota.estado === 'calculada' && <span>Hay datos para todos los criterios de la nota.</span>}
        {nota.estado === 'no_evaluable' && <span>Faltan datos para calcular la nota.</span>}
        <dialog ref={ventana} className="ventana-ayuda-criterio" aria-labelledby={id}>
          <header className="cabecera-tolerancia-candidato">
            <div><p>Entiende las puntuaciones</p><h2 id={id}>{titulo}</h2></div>
            <form method="dialog"><button type="submit" autoFocus>Cerrar <span aria-hidden="true">×</span></button></form>
          </header>
          <p className="explicacion-criterio-texto">{riesgo ? 'Compara los factores de riesgo de este municipio con los de otros municipios para la misma actividad.' : 'Compara las condiciones favorables de este municipio para desarrollar la actividad elegida con las de otros municipios.'}</p>
          <div className="indicadores-ayuda-criterio"><strong>Cómo interpretar la nota (0–100)</strong><p>{riesgo ? 'Cuanto mayor sea la puntuación, mayor es el riesgo relativo según los indicadores y sus pesos.' : 'Cuanto mayor sea la puntuación, más favorables son las condiciones según los indicadores y sus pesos.'}</p></div>
          <p className="nota-actividad">{riesgo ? 'No es una probabilidad de sufrir daños ni una garantía de seguridad.' : 'No garantiza la disponibilidad de suelo ni la viabilidad de una inversión.'} Comprueba también la cobertura de datos y los requisitos mínimos.</p>
          {nota.estado === 'calculada_parcial' && <p className="nota-actividad">El porcentaje tiene en cuenta la importancia de cada criterio en la nota. Usa la nota provisional con cautela al comparar municipios.</p>}
          {nota.motivo && <p className="nota-actividad">{nota.motivo}</p>}
        </dialog>
      </dd>
    </div>
  )
}

export function AvisoRevisionHumana() {
  return (
    <p className="nota-actividad">
      La evaluación es orientativa y requiere revisión humana antes de tomar una decisión de inversión.
    </p>
  )
}

export default function EvaluacionMunicipal({ evaluacion, datos, compacta = false }: {
  evaluacion: Evaluacion
  datos: DatosIndicadores | null
  compacta?: boolean
}) {
  const nombre = (id: string) => datos?.indicadores[id]?.nombre ?? id.replaceAll('_', ' ')
  const faltaEvidencia = evaluacion.indicadores_criticos?.filter(({ estado }) => estado !== 'utilizable') ?? []
  const requisitos = evaluacion.minimos.length > 0 ? (
    <ul>{evaluacion.minimos.map((minimo, indice) => (
      <li key={minimo.id_indicador + '-' + indice}>
        <strong>{nombre(minimo.id_indicador)} · {estadosMinimos[minimo.estado]}</strong>
        {minimo.motivo && <div>{minimo.motivo}</div>}
        {minimo.aviso && <div>{minimo.aviso}</div>}
      </li>
    ))}</ul>
  ) : null
  const calculo = ([['Riesgo', evaluacion.riesgo], ['Atractivo', evaluacion.atractivo]] as const)
    .filter(([, nota]) => nota.componentes.length > 0)
    .map(([titulo, nota]) => (
      <div key={titulo}>
        <p><strong>{titulo}</strong></p>
        <ul>{nota.componentes.map((componente, indice) => (
          <li key={componente.id_indicador + '-' + indice}>
            <strong>{nombre(componente.id_indicador)}</strong>
            {' · Peso '}{puntos.format(componente.peso)}
            {componente.percentil !== null && ' · Percentil ' + puntos.format(componente.percentil)}
            {componente.aproximado && ' · Aproximado'}
            {!componente.usado && <div>{componente.motivo || 'Sin valor utilizable para esta nota'}</div>}
          </li>
        ))}</ul>
      </div>
    ))

  return (
    <>
      <dl className="notas-actividad">
        <NotaEvaluada titulo="Riesgo relativo" nota={evaluacion.riesgo} />
        <NotaEvaluada titulo="Atractivo relativo" nota={evaluacion.atractivo} />
        <div>
          <dt>Mínimos del modelo</dt>
          <dd><strong>{estadosMinimos[evaluacion.cumple_minimos]}</strong></dd>
        </div>
      </dl>
      {compacta ? <>
        {faltaEvidencia.length > 0 && (
          <ul className="evaluacion-criticos cautelas-comparar" aria-label="Datos que requieren revisión">
            {faltaEvidencia.map((dato) => (
              <li key={dato.id_indicador}>
                <strong>{dato.id_indicador === 'dist_recta_eje_autovia_km' ? 'Distancia a autovía' : dato.nombre}</strong>
                {dato.estado === 'aproximado' ? '. Dato aproximado.' : dato.motivo.includes('sin_poligonos_en_catalogo')
                  ? '. El catálogo no recoge polígonos para este municipio.' : '. Sin dato utilizable.'}
              </li>
            ))}
          </ul>
        )}
        {(requisitos || evaluacion.motivo_minimos || calculo.length > 0 || faltaEvidencia.length > 0) && (
          <details className="explicacion-evaluacion evaluacion-requisitos">
            <summary>Ver criterios y cálculo</summary>
            {requisitos || (evaluacion.motivo_minimos && <p>{evaluacion.motivo_minimos}</p>)}
            {calculo}
            {faltaEvidencia.length > 0 && <ul>{faltaEvidencia.map((dato) => (
              <li key={dato.id_indicador}>{dato.nombre} · {dato.motivo}</li>
            ))}</ul>}
          </details>
        )}
      </> : <>
        {faltaEvidencia.length > 0 && (
          <div className="aviso-reglas evaluacion-criticos">
            <strong>Valoración no concluyente en estos aspectos críticos</strong>
            <ul>{faltaEvidencia.map((dato) => (
              <li key={dato.id_indicador}>{dato.nombre} · {dato.motivo}</li>
            ))}</ul>
          </div>
        )}
        {evaluacion.verificaciones_pendientes && <p className="nota-actividad evaluacion-verificaciones">{evaluacion.verificaciones_pendientes}</p>}
        {requisitos ? (
          <details className="explicacion-evaluacion evaluacion-requisitos">
            <summary>Cómo se han evaluado los requisitos</summary>
            {requisitos}
          </details>
        ) : evaluacion.motivo_minimos && <p className="nota-actividad evaluacion-requisitos">{evaluacion.motivo_minimos}</p>}
        {calculo.length > 0 && (
          <details className="explicacion-evaluacion evaluacion-calculo">
            <summary>Cómo se calculan las notas</summary>
            {calculo}
          </details>
        )}
      </>}
    </>
  )
}
