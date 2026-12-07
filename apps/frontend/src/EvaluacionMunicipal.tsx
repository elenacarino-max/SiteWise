import type { DatosIndicadores } from './useIndicadores'
import { estadosMinimos } from './useApiSitewise'
import type { Evaluacion, Nota } from './useApiSitewise'

const puntos = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 2 })
const porcentaje = new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: 0 })

function NotaEvaluada({ titulo, nota }: { titulo: string; nota: Nota }) {
  return (
    <div>
      <dt>{titulo}</dt>
      <dd>
        <strong>{nota.nota === null ? (nota.estado === 'sin_reglas' ? 'Sin reglas' : 'No evaluable') : puntos.format(nota.nota) + ' / 100'}</strong>
        {nota.estado !== 'sin_reglas' && (
          <span>{nota.estado === 'calculada_parcial' && 'Nota parcial · '}Cobertura ponderada: {porcentaje.format(nota.confianza)}</span>
        )}
        {nota.motivo && <span>{nota.motivo}</span>}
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

export default function EvaluacionMunicipal({ evaluacion, datos }: {
  evaluacion: Evaluacion
  datos: DatosIndicadores | null
}) {
  const nombre = (id: string) => datos?.indicadores[id]?.nombre ?? id.replaceAll('_', ' ')
  const faltaEvidencia = evaluacion.indicadores_criticos?.filter(({ estado }) => estado !== 'utilizable') ?? []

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
      {faltaEvidencia.length > 0 && (
        <div className="aviso-reglas evaluacion-criticos">
          <strong>Valoración no concluyente en estos aspectos críticos</strong>
          <ul>{faltaEvidencia.map((dato) => (
            <li key={dato.id_indicador}>{dato.nombre} · {dato.motivo}</li>
          ))}</ul>
        </div>
      )}
      {evaluacion.verificaciones_pendientes && <p className="nota-actividad evaluacion-verificaciones">{evaluacion.verificaciones_pendientes}</p>}
      {evaluacion.minimos.length > 0 ? (
        <details className="explicacion-evaluacion evaluacion-requisitos">
          <summary>Cómo se han evaluado los requisitos</summary>
          <ul>
            {evaluacion.minimos.map((minimo, indice) => (
              <li key={minimo.id_indicador + '-' + indice}>
                <strong>{nombre(minimo.id_indicador)} · {estadosMinimos[minimo.estado]}</strong>
                {minimo.motivo && <div>{minimo.motivo}</div>}
                {minimo.aviso && <div>{minimo.aviso}</div>}
              </li>
            ))}
          </ul>
        </details>
      ) : evaluacion.motivo_minimos && <p className="nota-actividad evaluacion-requisitos">{evaluacion.motivo_minimos}</p>}
      {([evaluacion.riesgo, evaluacion.atractivo].some((nota) => nota.componentes.length > 0)) && (
        <details className="explicacion-evaluacion evaluacion-calculo">
          <summary>Cómo se calculan las notas</summary>
          {([['Riesgo', evaluacion.riesgo], ['Atractivo', evaluacion.atractivo]] as const).map(([titulo, nota]) =>
            nota.componentes.length > 0 && (
              <div key={titulo}>
                <p><strong>{titulo}</strong></p>
                <ul>
                  {nota.componentes.map((componente, indice) => (
                    <li key={componente.id_indicador + '-' + indice}>
                      <strong>{nombre(componente.id_indicador)}</strong>
                      {' · Peso '}{puntos.format(componente.peso)}
                      {componente.percentil !== null && ' · Percentil ' + puntos.format(componente.percentil)}
                      {componente.aproximado && ' · Aproximado'}
                      {!componente.usado && <div>{componente.motivo || 'Sin valor utilizable para esta nota'}</div>}
                    </li>
                  ))}
                </ul>
              </div>
            ),
          )}
        </details>
      )}
    </>
  )
}
