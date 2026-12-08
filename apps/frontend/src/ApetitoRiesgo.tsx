import { useId, useRef, useState } from 'react'
import { bloques, nivelesRecomendados, nombreEstadoApetito, nombresEstadoApetito } from './apetito'
import type { NivelesApetito, VistaApetito } from './apetito'
import { useApiSitewise } from './useApiSitewise'

const opcionesTolerancia = [
  { valor: 2, nombre: 'Baja' },
  { valor: 3, nombre: 'Media' },
  { valor: 4, nombre: 'Alta' },
] as const

const nivelesNombre = ['No aplicar filtro', 'Muy bajo', 'Bajo', 'Moderado', 'Alto', 'Muy alto']

const iconosCriterio: Record<typeof bloques[number], string> = {
  hidrico: 'M12 2C8 8 5 11 5 15a7 7 0 0 0 14 0c0-4-3-7-7-13Z M8 16a4 4 0 0 0 4 4',
  natural: 'M2 20 9 7l4 7 3-5 6 11H2Z M6 13l3 2 3-2',
  logistico: 'M2 5h13v13H2z M15 9h4l3 4v5h-7 M5 18a2 2 0 1 0 4 0 M17 18a2 2 0 1 0 4 0',
  digital: 'M3 9a15 15 0 0 1 18 0 M6 13a10 10 0 0 1 12 0 M9 17a5 5 0 0 1 6 0 M12 21h.01',
  socioeconomico: 'M3 21v-3a4 4 0 0 1 4-4h3a4 4 0 0 1 4 4v3 M12 14h4a5 5 0 0 1 5 5v2 M12 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z M15 4a4 4 0 0 1 0 8',
}

const explicacionesCriterio: Record<typeof bloques[number], { significado: string; limite: string }> = {
  hidrico: { significado: 'Ayuda a identificar territorios donde existe presión sobre los recursos de agua y problemas en las aguas subterráneas.', limite: 'No acredita el suministro de agua, el caudal disponible ni las concesiones para una empresa.' },
  natural: { significado: 'Ayuda a valorar la exposición del territorio a inundaciones y los antecedentes de incendios forestales.', limite: 'No predice un desastre futuro ni determina el riesgo de una parcela concreta.' },
  logistico: { significado: 'Ayuda a encontrar municipios bien conectados con la red de carreteras y terminales de mercancías.', limite: 'Se utilizan distancias en línea recta, no tiempos de viaje ni rutas reales.' },
  digital: { significado: 'Ayuda a localizar municipios con buena cobertura de fibra óptica y redes móviles 5G.', limite: 'Los datos se refieren a cobertura en hogares, no garantizan la conexión de una instalación empresarial.' },
  socioeconomico: { significado: 'Ayuda a conocer la evolución de la población del municipio, como referencia del contexto socioeconómico.', limite: 'No mide la disponibilidad real de trabajadores ni las condiciones del mercado laboral.' },
}

function AyudaCriterio({ bloque, nombre, indicadores }: { bloque: typeof bloques[number]; nombre: string; indicadores: string[] }) {
  const ventana = useRef<HTMLDialogElement>(null)
  const titulo = useId()
  const explicacion = explicacionesCriterio[bloque]
  return <>
    <button className="ayuda-criterio-tolerancia" type="button" aria-haspopup="dialog" aria-label={`Qué significa ${nombre}`} onClick={() => ventana.current?.showModal()}>
      <span className="icono-criterio-tolerancia" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={iconosCriterio[bloque]} /></svg></span>
      <span>{nombre}</span>
      <svg className="icono-info-criterio" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></svg>
    </button>
    <dialog ref={ventana} className="ventana-ayuda-criterio" aria-labelledby={titulo}>
      <header className="cabecera-tolerancia-candidato">
        <div><p>Entiende tus criterios de búsqueda</p><h1 id={titulo}>{nombre}</h1></div>
        <form method="dialog"><button type="submit" autoFocus>Cerrar <span aria-hidden="true">×</span></button></form>
      </header>
      <p className="explicacion-criterio-texto">{explicacion.significado}</p>
      <div className="indicadores-ayuda-criterio"><strong>¿Qué indicadores se utilizan?</strong><ul>{indicadores.map((indicador) => <li key={indicador}>{indicador}</li>)}</ul></div>
      <p className="nota-actividad"><strong>Ten en cuenta:</strong> {explicacion.limite}</p>
      <p className="nota-actividad">Una tolerancia muy baja exige condiciones más estrictas. Si no aplicas el filtro, este criterio no descarta municipios.</p>
    </dialog>
  </>
}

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
  const filtroActivo = bloques.some((b) => aplicados[b])
  const { datos, estado } = useApiSitewise<Configuracion>(configurando || filtroActivo ? '/apetito/configuracion' : null)
  const idPerfil = actividad === 'planta_procesado_alimentos' ? 'industria_alimentaria' : actividad
  const perfilActividad = datos?.perfiles.find((p) => p.id === idPerfil)
  const seleccionado = perfilActividad && opcionesTolerancia.find(({ valor }) => {
    const recomendados = nivelesRecomendados(perfilActividad.niveles, valor)
    return bloques.every((b) => (aplicados[b] ?? 0) === (recomendados[b] ?? 0))
  })
  const descripcionTolerancia = perfilActividad
    ? seleccionado?.valor === 2 ? 'Baja: aplica condiciones más exigentes para tu actividad.'
      : seleccionado?.valor === 3 ? 'Media: aplica las condiciones de referencia para tu actividad.'
        : seleccionado?.valor === 4 ? 'Alta: permite condiciones más flexibles y puede ampliar las opciones de ubicación.'
          : filtroActivo ? 'Criterios personalizados: la búsqueda se adapta a las condiciones que has elegido.' : ''
    : estado === 'cargando' ? 'Cargando perfiles de tolerancia…'
      : estado === 'error' ? 'No se pudo cargar la matriz. Intenta de nuevo.'
        : 'No hay perfil orientativo para esta actividad. Ajusta los criterios manualmente.'

  function quitarFiltro() {
    aplicarNiveles({})
    aplicarVista('compatibles')
    setConfigurando(false)
    setAbierto(false)
  }

  function elegirNivel(nivel: number, cerrarAjustes = true) {
    if (!perfilActividad) return
    const recomendados = nivelesRecomendados(perfilActividad.niveles, nivel)
    aplicarNiveles(recomendados)
    aplicarVista('compatibles')
    onNiveles(recomendados)
    onVista('compatibles')
    setCopia('')
    if (cerrarAjustes) setAbierto(false)
  }
  const { datos: cobertura } = useApiSitewise<Cobertura>(abierto ? '/apetito/cobertura/natural' : null)
  const hayNiveles = bloques.some((bloque) => (niveles[bloque] ?? 0) > 0)
  const coberturaNatural = cobertura && cobertura.municipios > 0
    ? `${cobertura.con_datos_completos.toLocaleString('es-ES')} de ${cobertura.municipios.toLocaleString('es-ES')} municipios (${(cobertura.con_datos_completos / cobertura.municipios).toLocaleString('es-ES', { style: 'percent', maximumFractionDigits: 1 })}) tienen datos para ambos indicadores.`
    : null

  if (!filtroActivo && !configurando) {
    return (
      <div className="tolerancia-ubicacion tolerancia-opcional">
        <button className="accion-configurar-tolerancia" type="button" onClick={() => setConfigurando(true)}>Configurar tolerancia al riesgo</button>
        <button className="accion-personalizar-tolerancia" type="button" onClick={() => {
          onNiveles({})
          onVista('compatibles')
          setConfigurando(true)
          setAbierto(true)
          setCopia('')
        }}>Personalizar criterios</button>
        <span className="nota-actividad">Sin filtro de tolerancia al riesgo</span>
      </div>
    )
  }

  return (
    <div className="tolerancia-ubicacion tolerancia-activa">
      <fieldset className="niveles-tolerancia">
        <legend>Tolerancia al riesgo</legend>
        <div className="opciones-tolerancia">
          {opcionesTolerancia.map(({ valor, nombre }) => (
            <button key={valor} type="button" aria-pressed={seleccionado?.valor === valor} disabled={!perfilActividad}
              onClick={() => elegirNivel(valor)}>
              {nombre}
            </button>
          ))}
        </div>
      </fieldset>
      {descripcionTolerancia && <p className="nota-actividad descripcion-tolerancia" role="status">{descripcionTolerancia}</p>}
      <details className="ajustes-tolerancia" open={abierto} onToggle={(e) => {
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
          <div className="panel-criterios-tolerancia">
            <p className="aviso-reglas">{datos.aviso}</p>
            <p className="aviso-reglas">Perfil orientativo: {perfilActividad?.nombre ?? 'No definido para esta actividad'}</p>
            <div className="rejilla-criterios-tolerancia">
            {bloques.map((bloque) => {
              const nivel = niveles[bloque] ?? 0
              const control = id + '-' + bloque
              return (
                <article className="tarjeta-criterio-tolerancia" data-bloque={bloque} key={bloque}>
                  <AyudaCriterio bloque={bloque} nombre={datos.bloques[bloque]}
                    indicadores={datos.reglas.filter((r) => r.bloque === bloque).map((r) => r.nombre)} />
                  <label className="solo-lectura" htmlFor={control}>{datos.bloques[bloque]}</label>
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
                </article>
              )
            })}
            </div>
            <div className="pie-criterios-tolerancia">
            <div className="selector-actividad">
            <label htmlFor={id + '-vista'}>Municipios que se muestran</label>
            <select id={id + '-vista'} value={hayNiveles ? vista : 'compatibles'} disabled={!hayNiveles}
              onChange={(e) => onVista(e.target.value as VistaApetito)}>
              <option value="compatibles">Compatibles que cumplen mínimos</option>
              <option value="no_evaluable">No evaluables</option>
              <option value="fuera_de_tolerancia">Fuera de tolerancia</option>
              <option value="no_cumple_minimos">No cumplen mínimos</option>
              <option value="todos">Todos</option>
            </select>
            </div>
            <div className="acciones-criterios-tolerancia">
              <button type="button" className="accion-quitar-criterios" onClick={() => { onNiveles({}); onVista('compatibles'); setCopia('') }}>
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 5h16l-6 7v5l-4 2v-7L4 5Z M3 3l18 18" /></svg>
                Desactivar filtros
              </button>
              {perfilActividad && <button type="button" className="accion-restablecer-criterios" onClick={() => elegirNivel(3, false)}>
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 11a9 9 0 1 1 2.5 6.3 M3 4v7h7" /></svg>
                Restablecer tolerancia media
              </button>}
              <button type="button" className="boton-principal accion-aplicar-criterios" onClick={(evento) => {
                aplicarNiveles(niveles)
                aplicarVista(hayNiveles ? vista : 'compatibles')
                setCopia('Ajustes aplicados.')
                evento.currentTarget.closest('details')?.querySelector('summary')?.focus()
                setAbierto(false)
              }}>
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round"><path d="m5 12 4 4L19 6" /></svg>
                Aplicar ajustes
              </button>
            </div>
            </div>
          </div>
        )}
      </details>
      {copia && <p className="nota-actividad" role="status">{copia}</p>}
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

export function DetalleApetito({ codigo, consulta, compacto = false }: { codigo: string; consulta: string; compacto?: boolean }) {
  const { datos, estado } = useApiSitewise<Resultado>(
    consulta ? `/municipios/${codigo}/apetito?${consulta}` : null,
  )
  if (!consulta) return null
  const formato = (valor: number) => valor.toLocaleString('es-ES', { maximumFractionDigits: 4 })
  if (compacto) return (
    <div className="detalle-tolerancia-candidato">
      {estado === 'cargando' && <p role="status">Comprobando tolerancia…</p>}
      {estado === 'error' && <p role="alert">No se pudo consultar la evaluación de tolerancia.</p>}
      {datos && <>
        <p className="nota-actividad">Solo se comprueban los criterios activos.</p>
        <div className="criterios-candidato-tabla" role="region" aria-label="Comprobación de los indicadores" tabIndex={0}>
        <table>
          <thead><tr><th scope="col">Indicador</th><th scope="col">Valor municipal</th><th scope="col">Límite elegido</th><th scope="col">Resultado</th></tr></thead>
          <tbody>
          {datos.indicadores.map((i) => (
            <tr key={i.id_indicador}>
              <th scope="row">{i.nombre}</th>
              <td>{i.valor === null ? 'No disponible' : `${formato(i.valor)} ${i.unidad}`}</td>
              <td>{i.umbral !== null ? `${i.operador === '>=' ? '≥' : '≤'} ${formato(i.umbral)} ${i.unidad}`
                : i.percentil !== null ? 'No disponible' : 'Sin límite'}{i.percentil !== null && ` (P${i.percentil})`}</td>
              <td><span className="resultado-criterio-candidato" data-estado={i.estado}>{nombreEstadoApetito(i.estado)}</span>
                {i.estado !== 'compatible' && <small>{i.motivo}</small>}</td>
            </tr>
          ))}
          </tbody>
        </table>
        </div>
        <p className="nota-actividad">{datos.aviso}</p>
      </>}
    </div>
  )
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
