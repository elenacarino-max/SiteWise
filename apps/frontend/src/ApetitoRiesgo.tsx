import { useState } from 'react'
import { bloques, nivelesRecomendados, nombreEstadoApetito, nombresEstadoApetito } from './apetito'
import type { NivelesApetito, VistaApetito } from './apetito'
import { useApiSitewise } from './useApiSitewise'

const opcionesTolerancia = [
  { valor: 2, nombre: 'Baja' },
  { valor: 3, nombre: 'Media' },
  { valor: 4, nombre: 'Alta' },
] as const

const nivelesNombre = ['No aplicar filtro', 'Muy bajo', 'Bajo', 'Moderado', 'Alto', 'Muy alto']

type Configuracion = {
  aviso: string
  bloques: Record<typeof bloques[number], string>
  perfiles: { id: string; nombre: string; niveles: NivelesApetito }[]
  reglas: {
    id_indicador: string
    bloque: typeof bloques[number]
    nombre: string
    niveles: (number | null)[]
    operador: string
    tipo: string
    unidad: string
  }[]
}

type Cobertura = { municipios: number; con_datos_completos: number }

export function ConfiguracionApetito({ id, actividad, niveles: aplicados, vista: vistaAplicada,
  onNiveles: aplicarNiveles, onVista: aplicarVista }: {
  id: string
  actividad: string
  niveles: NivelesApetito
  vista: VistaApetito
  onNiveles: (niveles: NivelesApetito) => void
  onVista: (vista: VistaApetito) => void
}) {
  const [configurando, setConfigurando] = useState(false)
  const [abierto, setAbierto] = useState(false)
  const [copia, setCopia] = useState('')
  const [niveles, onNiveles] = useState(aplicados)
  const [vista, onVista] = useState(vistaAplicada)
  const seleccionado = opcionesTolerancia.find(({ valor }) => {
    const recomendados = nivelesRecomendados(actividad, valor)
    return bloques.every((b) => (aplicados[b] ?? 0) === (recomendados[b] ?? 0))
  })

  const filtroActivo = bloques.some((b) => aplicados[b])

  function quitarFiltro() {
    aplicarNiveles({})
    aplicarVista('compatibles')
    setConfigurando(false)
    setAbierto(false)
  }

  function elegirNivel(nivel: number) {
    const recomendados = nivelesRecomendados(actividad, nivel)
    aplicarNiveles(recomendados)
    aplicarVista('compatibles')
    onNiveles(recomendados)
    onVista('compatibles')
    setCopia('')
  }
  const { datos, estado } = useApiSitewise<Configuracion>(abierto ? '/apetito/configuracion' : null)
  const { datos: cobertura } = useApiSitewise<Cobertura>(abierto ? '/apetito/cobertura/natural' : null)
  const perfil = datos?.perfiles.find((p) => bloques.every((b) => p.niveles[b] === niveles[b]))
  const hayNiveles = bloques.some((bloque) => (niveles[bloque] ?? 0) > 0)
  const coberturaNatural = cobertura && cobertura.municipios > 0
    ? `${cobertura.con_datos_completos.toLocaleString('es-ES')} de ${cobertura.municipios.toLocaleString('es-ES')} municipios (${(cobertura.con_datos_completos / cobertura.municipios).toLocaleString('es-ES', { style: 'percent', maximumFractionDigits: 1 })}) tienen datos para ambos indicadores.`
    : null

  if (!filtroActivo && !configurando) {
    return (
      <div className="tolerancia-ubicacion tolerancia-opcional">
        <button type="button" onClick={() => setConfigurando(true)}>Configurar tolerancia</button>
        <span className="nota-actividad">Sin filtro de tolerancia</span>
      </div>
    )
  }

  return (
    <div className="tolerancia-ubicacion tolerancia-activa">
      <fieldset className="niveles-tolerancia">
        <legend>Tolerancia</legend>
        <div className="opciones-tolerancia">
          {opcionesTolerancia.map(({ valor, nombre }) => (
            <label key={valor}>
              <input className="solo-lectura" type="radio" name={id + '-nivel'} checked={seleccionado?.valor === valor}
                onChange={() => elegirNivel(valor)} />
              {nombre}
            </label>
          ))}
        </div>
      </fieldset>
      {filtroActivo && !seleccionado && <p className="nota-actividad">Criterios personalizados.</p>}
      <details className="ajustes-tolerancia" onToggle={(e) => {
        const abiertoAhora = e.currentTarget.open
        setAbierto(abiertoAhora)
        if (abiertoAhora) {
          onNiveles(aplicados)
          onVista(vistaAplicada)
          setCopia('')
        }
      }}>
        <summary>Ajustar criterios</summary>
        {estado === 'cargando' && <p role="status">Cargando matriz…</p>}
        {estado === 'error' && <p role="alert">No se pudo cargar la matriz de apetito.</p>}
        {datos && (
          <div className="selector-actividad">
            <p className="aviso-reglas">{datos.aviso}</p>
            <label htmlFor={id + '-perfil'}>Perfil orientativo</label>
            <select id={id + '-perfil'} value={perfil?.id ?? ''} onChange={(e) => {
              const elegido = datos.perfiles.find((p) => p.id === e.target.value)
              onNiveles(elegido?.niveles ?? {})
              setCopia('')
            }}>
              <option value="">Personalizado o sin perfil</option>
              {datos.perfiles.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
            </select>
            {bloques.map((bloque) => {
              const nivel = niveles[bloque] ?? 0
              const control = id + '-' + bloque
              return (
                <div className="selector-actividad" key={bloque}>
                  <label htmlFor={control}>{datos.bloques[bloque]}</label>
                  <select id={control} value={nivel} onChange={(e) => {
                    onNiveles({ ...niveles, [bloque]: Number(e.target.value) })
                    setCopia('')
                  }}>
                    {nivelesNombre.map((nombre, i) => <option key={nombre} value={i}>{nombre}</option>)}
                  </select>
                  {bloque === 'natural' && (
                    <p className="nota-actividad" role="status">
                      {coberturaNatural && <>{coberturaNatural}{' '}</>}
                      Los niveles 1 a 4 requieren datos de inundación JRC T100 e incendios de Civio.
                      Si falta alguno, el bloque queda sin evaluar.
                    </p>
                  )}
                  {nivel > 0 && <ul className="nota-actividad">
                    {datos.reglas.filter((r) => r.bloque === bloque).map((r) => (
                      <li key={r.id_indicador}>{r.nombre}{' '}
                        {nivel === 5 ? (r.operador === '>=' ? 'sin mínimo' : 'sin límite') :
                          r.tipo === 'percentil' ? `≤ P${r.niveles[nivel - 1]}` :
                            `${r.operador === '>=' ? '≥' : '≤'} ${r.niveles[nivel - 1]} ${r.unidad}`}
                      </li>
                    ))}
                  </ul>}
                </div>
              )
            })}
            <label htmlFor={id + '-vista'}>Municipios que se muestran</label>
            <select id={id + '-vista'} value={hayNiveles ? vista : 'compatibles'} disabled={!hayNiveles}
              onChange={(e) => onVista(e.target.value as VistaApetito)}>
              <option value="compatibles">Compatibles que cumplen mínimos</option>
              <option value="no_evaluable">No evaluables</option>
              <option value="fuera_de_tolerancia">Fuera de tolerancia</option>
              <option value="no_cumple_minimos">No cumplen mínimos</option>
              <option value="todos">Todos</option>
            </select>
            <div className="acciones-municipio">
              <button type="button" onClick={() => { onNiveles({}); onVista('compatibles'); setCopia('') }}>
                Desactivar filtros
              </button>
              <button type="button" className="boton-principal" onClick={() => {
                aplicarNiveles(niveles)
                aplicarVista(hayNiveles ? vista : 'compatibles')
                setCopia('Ajustes aplicados.')
              }}>Aplicar ajustes</button>
              <button type="button" onClick={() => elegirNivel(3)}>Restablecer recomendados</button>
              <button type="button" onClick={async () => {
                try {
                  await navigator.clipboard.writeText(JSON.stringify({ niveles, vista: hayNiveles ? vista : 'compatibles' }))
                  setCopia('Configuración copiada.')
                } catch {
                  setCopia('No se pudo copiar la configuración.')
                }
              }}>Copiar configuración JSON</button>
            </div>
            {copia && <p role="status">{copia}</p>}
          </div>
        )}
      </details>
      <button type="button" className="quitar-tolerancia" onClick={quitarFiltro}>
        {filtroActivo ? 'Quitar filtro' : 'Cancelar'}
      </button>
    </div>
  )
}

export function ResumenApetito({ resumen }: { resumen?: Record<string, number> | null }) {
  return resumen && <div role="status">
    <ul className="resumen-semaforo" aria-label="Resultados del filtro de ubicación">
      {Object.entries(nombresEstadoApetito).map(([id, nombre]) => (
        <li key={id} data-estado={id}>
          {nombre} <strong>{(resumen[id] ?? 0).toLocaleString('es-ES')}</strong>
        </li>
      ))}
    </ul>
  </div>
}

type Resultado = {
  estado: string
  aviso: string
  indicadores: {
    id_indicador: string; nombre: string; unidad: string; estado: string; motivo: string
    valor: number | null; umbral: number | null; percentil: number | null; operador: string
  }[]
}

export function DetalleApetito({ codigo, consulta }: { codigo: string; consulta: string }) {
  const { datos, estado } = useApiSitewise<Resultado>(
    consulta ? `/municipios/${codigo}/apetito?${consulta}` : null,
  )
  if (!consulta) return null
  const formato = (valor: number) => valor.toLocaleString('es-ES', { maximumFractionDigits: 4 })
  return (
    <section className="panel-actividad" aria-label="Resultado de apetito de riesgo">
      <h4>Apetito de riesgo{datos && ` · ${nombreEstadoApetito(datos.estado)}`}</h4>
      {estado === 'cargando' && <p role="status">Comprobando tolerancia…</p>}
      {estado === 'error' && <p role="alert">No se pudo comprobar el apetito de riesgo.</p>}
      {datos && <>
        <ul>{datos.indicadores.map((i) => <li key={i.id_indicador}>
          <strong>{i.nombre}</strong>{i.valor !== null && ` · ${formato(i.valor)} ${i.unidad}`}
          {i.umbral !== null && ` · Umbral ${i.operador === '>=' ? '≥' : '≤'} ${formato(i.umbral)} ${i.unidad}`}
          {i.percentil !== null && ` (P${i.percentil})`}. {i.motivo}
        </li>)}</ul>
        <p className="nota-actividad">{datos.aviso}</p>
      </>}
    </section>
  )
}
