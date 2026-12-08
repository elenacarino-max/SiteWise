import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import ConfiguracionInversion from './ConfiguracionInversion'
import { ConfiguracionApetito, DetalleApetito } from './ApetitoRiesgo'
import { consultaApetito } from './apetito'
import type { NivelesApetito, VistaApetito } from './apetito'
import EvaluacionMunicipal, { AvisoRevisionHumana } from './EvaluacionMunicipal'
import { avisoReglas, estadosMinimos, preguntarAsistente, useApiSitewise, useFichaMunicipal } from './useApiSitewise'
import type { ActividadesApi, ComparacionApi, EvaluacionApi, MapaActividadApi, RespuestaAsistente } from './useApiSitewise'
import { adaptarFicha, formatearIndicador, nombreIndicadorCnih, useIndicadores } from './useIndicadores'
import type { DatosIndicadores } from './useIndicadores'
import gruposIndicadores from './gruposIndicadores.json'
import { capasMapa, notaDeMapa, tonosMapa } from './capasMapa'
import MapaMunicipios from './MapaMunicipios'
import RankingActividad from './RankingActividad'
import type { RespuestaRanking } from './RankingActividad'
import CandidatosActividad from './CandidatosActividad'
import type { Municipio } from './municipiosEjemplo'
import { useMunicipios } from './useMunicipios'
import './App.css'

type MensajeAsistente = {
  id: string
  rol: 'usuario' | 'asistente'
  contenido: string
  revision?: Pick<RespuestaAsistente, 'aprobada' | 'revisiones' | 'aviso'>
}

const idMensaje = () => globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`

const iconos = {
  descargar: <path d="M12 3v12m-5-5 5 5 5-5M4 16v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" />,
  volver: <path d="M19 12H5m7-7-7 7 7 7" />,
  confirmado: <path d="m5 12 4 4L19 6" />,
  ranking: <path d="M4 20h16M7 16v-4m5 4V8m5 8V4" />,
  desplegar: <path d="m6 9 6 6 6-6" />,
  inversion: <><path d="M4 6h16M4 12h16M4 18h16" /><path d="M8 4v4m8 2v4m-6 2v4" /></>,
  capas: <><path d="m12 2 10 5-10 5L2 7l10-5Z" /><path d="m2 12 10 5 10-5M2 17l10 5 10-5" /></>,
  pin: <><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" /><circle cx="12" cy="10" r="2.5" /></>,
  ficha: <><rect x="5" y="3" width="14" height="18" rx="2" /><path d="M9 8h6M9 12h6M9 16h4" /></>,
  comparar: <><rect x="3" y="8" width="13" height="13" rx="2" /><path d="M8 8V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-3" /></>,
  buscar: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></>,
  restablecer: <><path d="M3 11a9 9 0 1 1 2.5 7M3 4v7h7" /></>,
  asistente: <path d="M21 15a2 2 0 0 1-2 2H9l-5 4v-4a2 2 0 0 1-1-2V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z" />,
}

const pestanas = [
  { nombre: 'Explorar', icono: 'pin' },
  { nombre: 'Detalle', icono: 'ficha' },
  { nombre: 'Comparar', icono: 'comparar' },
  { nombre: 'Ranking', icono: 'ranking' },
] as const

const indicadoresResumen = [
  ['suelo_industrial_cartografiado_ha', 'Suelo cartografiado'],
  ['dist_recta_eje_autovia_km', 'Distancia en línea recta al eje de autovía'],
  ['dist_recta_ttm_km', 'Distancia en línea recta a terminal de mercancías'],
]

const dimensionesPerfil = [
  { titulo: 'Logística', icono: '🚚' },
  { titulo: 'Presión hídrica', icono: '💧' },
  { titulo: 'Conectividad', icono: '📶' },
] as const

// Etiquetas del catálogo de perfiles v02, en el orden de dimensionesPerfil.
const resumenPerfilesV02: Record<number, readonly [string, string, string]> = {
  0: ['Buen acceso logístico', 'Moderada', 'Buena cobertura de fibra y 5G'],
  1: ['Acceso medio-bueno', 'La más alta entre los grupos', 'Cobertura digital alta'],
  2: ['Autovías y terminales más alejadas', 'Inferior al grupo de mayor presión', 'Menos hogares con cobertura de fibra y 5G'],
  3: ['Autovías y terminales más alejadas', 'Inferior al grupo de mayor presión', 'Buena cobertura de fibra y 5G'],
}

const titulosPerfilesV02: Partial<Record<number, string>> = {
  0: 'Buen acceso logístico y buena cobertura digital',
  2: 'Accesos logísticos más alejados y cobertura digital más limitada',
  3: 'Accesos logísticos más alejados y buena cobertura digital',
}

function ResumenPerfilTerritorial({ perfil }: { perfil: { cluster: number; version_modelo?: string | null; nombre: string; descripcion: string | null } }) {
  const resumen = perfil.version_modelo === 'v02' ? resumenPerfilesV02[perfil.cluster] : undefined
  const nombre = (resumen && titulosPerfilesV02[perfil.cluster]) ?? perfil.nombre
  return (
    <>
      <p className="perfil-territorial-nombre"><strong>{nombre}</strong></p>
      {resumen && (
        <>
          <dl className="perfil-territorial-dimensiones">
            {dimensionesPerfil.map(({ titulo, icono }, indice) => (
              <div key={titulo}>
                <dt><span aria-hidden="true">{icono}</span> {titulo}</dt>
                <dd>{resumen[indice]}</dd>
              </div>
            ))}
          </dl>
          <p className="nota-actividad">Estas características describen al grupo al que pertenece el municipio.</p>
        </>
      )}
      {perfil.descripcion && (
        <details className="perfil-territorial-explicacion">
          <summary>Cómo se define este perfil</summary>
          <p className="nota-actividad">{perfil.descripcion}</p>
        </details>
      )}
    </>
  )
}

const diferencias: Record<string, { sentido: number; texto: string }> = {
  dist_recta_eje_autovia_km: { sentido: -1, texto: 'Más cerca de autovía' },
  dist_recta_ttm_km: { sentido: -1, texto: 'Más cerca de terminal' },
  cobertura_ftth_pct: { sentido: 1, texto: 'Mayor cobertura de fibra' },
  cobertura_5g_pct: { sentido: 1, texto: 'Mayor cobertura 5G' },
}

function Icono({ nombre }: { nombre: keyof typeof iconos }) {
  return (
    <svg className="icono" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {iconos[nombre]}
    </svg>
  )
}

function normalizar(texto: string) {
  return texto.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('es').trim()
}

function nombreParaBusqueda(nombre: string) {
  return normalizar(nombre).replace(/^(.+), (el|la|los|las|els|les|es|sa|a|o|as|os)$/, '$2 $1')
}
function municipiosEnPregunta(pregunta: string, municipios: Municipio[]) {
  const frase = (texto: string) => ' ' + texto.toLocaleLowerCase('es')
    .normalize('NFD').replace(/[\u0300-\u0302\u0304-\u036f]/g, '').normalize('NFC')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim() + ' '
  const texto = frase(pregunta)
  const coincidencias = municipios.flatMap((municipio) => {
    const nombres = [frase(municipio.nombre)]
    if (municipio.cod_ine === '11014') nombres.push(' conil ')
    return nombres.flatMap((nombre) => {
      if (nombre.length < 5) return []
      const posiciones: { municipio: Municipio; inicio: number; fin: number }[] = []
      for (let inicio = texto.indexOf(nombre); inicio >= 0; inicio = texto.indexOf(nombre, inicio + 1)) {
        posiciones.push({ municipio, inicio, fin: inicio + nombre.length })
      }
      return posiciones
    })
  })
  const identificados = coincidencias.filter(({ municipio, inicio, fin }) =>
    !coincidencias.some((otra) =>
      otra.inicio <= inicio && otra.fin >= fin &&
      (otra.inicio < inicio || otra.fin > fin || otra.municipio.cod_ine !== municipio.cod_ine),
    ),
  )
  return [...new Map(identificados.map(({ municipio }) => [municipio.cod_ine, municipio])).values()]
}

function ValorIndicador({ datos, codigo, id }: { datos: DatosIndicadores; codigo: string; id: string }) {
  const { texto, nota } = formatearIndicador(datos, codigo, id)
  return (
    <span className="valor-indicador">
      <strong>{texto}</strong>
      {nota && <span className="nota-indicador">{nota}</span>}
    </span>
  )
}

function IlustracionInicio({ tipo }: { tipo: 'ficha' | 'comparar' | 'ranking' }) {
  return (
    <svg className="ilustracion-inicio" viewBox="0 0 360 240" fill="none" aria-hidden="true">
      <rect x="12" y="12" width="336" height="216" rx="24" fill="#dceafa" />
      <circle cx="300" cy="42" r="58" fill="#c4dbf4" />
      <path d="M20 194 108 112 205 194M79 224 220 92 340 207M17 86 103 20M145 228 345 38" stroke="#b6cce3" strokeWidth="1.5" strokeDasharray="5 8" />
      {tipo === 'ficha' ? (
        <>
          <rect x="94" y="35" width="172" height="172" rx="13" fill="white" stroke="#8eafd2" strokeWidth="2" />
          <rect x="111" y="52" width="138" height="47" rx="6" fill="#e5effb" />
          <path d="M133 60c-8 0-14 6-14 14 0 10 14 20 14 20s14-10 14-20c0-8-6-14-14-14Z" fill="#235fa6" />
          <circle cx="133" cy="74" r="5" fill="white" />
          <path d="M156 69h72m-72 12h48M113 119h134M113 146h134M113 173h134" stroke="#b5c8de" strokeWidth="4" strokeLinecap="round" />
          <path d="M115 113h35m-35 27h55m-55 27h45" stroke="#235fa6" strokeWidth="5" strokeLinecap="round" />
          <circle cx="253" cy="187" r="21" fill="#176b66" stroke="white" strokeWidth="3" />
          <path d="m243 187 7 7 13-15" stroke="white" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        </>
      ) : tipo === 'comparar' ? (
        <>
          {[0, 1, 2].map((i) => (
            <g key={i} transform={`translate(${48 + i * 92} ${48 + (i === 1 ? -10 : 10)})`}>
              <rect width="82" height="142" rx="10" fill="white" stroke="#8eafd2" strokeWidth="2" />
              <circle cx="41" cy="29" r="16" fill={['#235fa6', '#176b66', '#826334'][i]} />
              <path d="M35 29h12m-6-6v12" stroke="white" strokeWidth="2" strokeLinecap="round" />
              <path d="M14 57h54M14 84h54M14 111h54" stroke="#c2d1e1" strokeWidth="4" strokeLinecap="round" />
              <path d={`M14 57h${[37, 24, 43][i]}M14 84h${[28, 45, 32][i]}M14 111h${[44, 32, 23][i]}`} stroke={['#235fa6', '#176b66', '#826334'][i]} strokeWidth="5" strokeLinecap="round" />
            </g>
          ))}
        </>
      ) : (
        <>
          <rect x="61" y="38" width="238" height="164" rx="12" fill="white" stroke="#8eafd2" strokeWidth="2" />
          {[0, 1, 2, 3].map((i) => (
            <g key={i} transform={`translate(0 ${i * 34})`}>
              <circle cx="83" cy="65" r="10" fill={i === 0 ? '#235fa6' : '#e5effb'} />
              <text x="83" y="69" textAnchor="middle" fontSize="11" fontWeight="700" fill={i === 0 ? 'white' : '#235fa6'}>{i + 1}</text>
              <rect x="103" y="59" width={160 - i * 30} height="12" rx="6" fill={i === 0 ? '#235fa6' : '#91b5df'} />
            </g>
          ))}
        </>
      )}
    </svg>
  )
}

function BuscadorMunicipalDirecto({ municipios, disponible, error, modo, onElegir, onComparar }: {
  municipios: Municipio[]
  disponible: boolean
  error: boolean
  modo: 'detalle' | 'comparar'
  onElegir: (item: Municipio) => void
  onComparar?: (item: Municipio) => void
}) {
  const id = useId()
  const campo = useRef<HTMLInputElement>(null)
  const [busqueda, setBusqueda] = useState('')
  const consulta = nombreParaBusqueda(busqueda)
  const coincidencias = useMemo(() => {
    if (consulta.length < 2) return []
    return municipios.map((item) => ({ item, nombre: nombreParaBusqueda(item.nombre) }))
      .filter(({ nombre }) => nombre.includes(consulta))
      .sort((a, b) => Number(b.nombre === consulta) - Number(a.nombre === consulta)
        || Number(b.nombre.startsWith(consulta)) - Number(a.nombre.startsWith(consulta))
        || a.nombre.localeCompare(b.nombre, 'es'))
      .slice(0, 8)
      .map(({ item }) => item)
  }, [consulta, municipios])

  function elegir(item: Municipio) {
    setBusqueda('')
    if (modo === 'comparar') campo.current?.focus()
    onElegir(item)
  }

  return (
    <search className="buscador-municipal-directo" aria-labelledby={id + '-etiqueta'}>
      <label id={id + '-etiqueta'} htmlFor={id}>{modo === 'comparar' ? 'Buscar municipio para comparar' : 'Buscar municipio'}</label>
      <div className="campo-busqueda">
        <Icono nombre="buscar" />
        <input ref={campo} id={id} name="municipio" type="search" value={busqueda}
          onChange={(event) => setBusqueda(event.target.value)} placeholder="Escribe el nombre del municipio…"
          autoCorrect="off" autoCapitalize="none" spellCheck={false} autoComplete="off" />
      </div>
      <div role="status" className="nota-actividad">
        {error ? 'No se pudo cargar el catálogo de municipios.' : !disponible ? 'Cargando municipios…' :
          consulta.length === 1 ? 'Escribe al menos dos letras.' : consulta.length >= 2 && !coincidencias.length ? 'No hay coincidencias disponibles.' : ''}
      </div>
      {coincidencias.length > 0 && (
        <ul className="resultados" aria-label="Municipios encontrados">
          {coincidencias.map((item) => (
            <li key={item.cod_ine}>
              <button type="button" onClick={() => elegir(item)}>
                <strong>{item.nombre}</strong><span>{item.provincia}</span>
              </button>
              {onComparar && <button className="busqueda-accion-comparar" type="button"
                aria-label={`Añadir a comparar: ${item.nombre}`} onClick={() => {
                  setBusqueda('')
                  campo.current?.focus()
                  onComparar(item)
                }}>+ Comparar</button>}
            </li>
          ))}
        </ul>
      )}
    </search>
  )
}

function PantallaSinMunicipios({ icono, titulo, descripcion, children }: {
  icono: 'ficha' | 'comparar' | 'ranking'
  titulo: string
  descripcion: string
  children?: ReactNode
}) {
  const contenidos = {
    ficha: ['Perfil territorial e indicadores', 'Evaluación según la actividad', 'Fuentes y periodo de cada dato'],
    comparar: ['Hasta tres municipios', 'Riesgo y atractivo por actividad', 'Indicadores e informe comparativo'],
    ranking: ['Ordena por atractivo o riesgo', 'Aplica tu tolerancia', 'Selecciona municipios para comparar'],
  }
  return (
    <section className={`estado-vacio estado-vacio-${icono}`} aria-labelledby="titulo-estado-vacio">
      <div className="estado-vacio-contenido">
        <span className="estado-vacio-etiqueta"><Icono nombre={icono} />{icono === 'ficha' ? 'Detalle municipal' : icono === 'comparar' ? 'Comparación territorial' : 'Ranking por actividad'}</span>
        <h2 id="titulo-estado-vacio">{titulo}</h2>
        <p>{descripcion}</p>
        <ul>{contenidos[icono].map((texto) => <li key={texto}>{texto}</li>)}</ul>
        {children}
      </div>
      <IlustracionInicio tipo={icono} />
    </section>
  )
}

function App() {
  const { datos, municipios, error } = useMunicipios()
  const [seccion, setSeccion] = useState('Explorar')
  const [provinciaBusqueda, setProvinciaBusqueda] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const [preguntaAsistente, setPreguntaAsistente] = useState('')
  const [enviandoAsistente, setEnviandoAsistente] = useState(false)
  const [conversacionId, setConversacionId] = useState<string>()
  const [mensajesAsistente, setMensajesAsistente] = useState<MensajeAsistente[]>([])
  const [errorAsistente, setErrorAsistente] = useState('')
  const [generandoPdf, setGenerandoPdf] = useState(false)
  const [errorPdf, setErrorPdf] = useState('')
  const campoPreguntaAsistente = useRef<HTMLTextAreaElement>(null)
  const historialAsistente = useRef<HTMLElement>(null)
  const tieneRespuestaAsistente = mensajesAsistente.some((mensaje) => mensaje.rol === 'asistente')
  const cabeceraSiteWise = useRef<HTMLElement>(null)
  const panelAsistente = useRef<HTMLDialogElement>(null)
  const [municipio, setMunicipio] = useState<Municipio | null>(null)
  const [municipiosDelChat, setMunicipiosDelChat] = useState<string[]>([])
  const [comparados, setComparados] = useState<Municipio[]>([])
  const [aviso, setAviso] = useState('')
  const [capaId, setCapaId] = useState('base')
  const [reiniciosMapa, setReiniciosMapa] = useState(0)
  const [sector, setSector] = useState('')
  const [actividadSeleccionada, setActividadSeleccionada] = useState('')
  const [nivelesApetito, setNivelesApetito] = useState<NivelesApetito>({})
  async function enviarPregunta(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    const pregunta = preguntaAsistente.trim()
    if (!pregunta || enviandoAsistente) return
    const mencionados = municipiosEnPregunta(pregunta, municipios)
    const municipioConsultado = mencionados.length === 1 ? mencionados[0] : undefined
    const codigosMencionados = mencionados.map(({ cod_ine }) => cod_ine)
    if (codigosMencionados.length) setMunicipiosDelChat(codigosMencionados)
    if (municipioConsultado) setMunicipio(municipioConsultado)
    const idPregunta = idMensaje()
    setEnviandoAsistente(true)
    setPreguntaAsistente('')
    setMensajesAsistente((actuales) => [...actuales, {
      id: idPregunta, rol: 'usuario', contenido: pregunta,
    }])
    setErrorAsistente('')
    try {
      const resultado = await preguntarAsistente({
        conversacion_id: conversacionId,
        pregunta,
        municipio: mencionados.length > 1 ? undefined : (municipioConsultado ?? municipio)?.cod_ine,
        municipios_mencionados: codigosMencionados,
        comparados: comparados.map((item) => item.cod_ine),
        actividad: actividad || undefined,
        apetito: nivelesApetito,
      })
      setConversacionId(resultado.conversacion_id)
      setMensajesAsistente((actuales) => [...actuales, {
        id: idMensaje(), rol: 'asistente', contenido: resultado.respuesta,
        revision: resultado,
      }])
    } catch (error) {
      setPreguntaAsistente(pregunta)
      setMensajesAsistente((actuales) => actuales.filter((mensaje) => mensaje.id !== idPregunta))
      setErrorAsistente(error instanceof Error && error.name !== 'TimeoutError' && !(error instanceof TypeError)
        ? error.message : 'El asistente no respondió a tiempo o no está disponible. Inténtalo de nuevo.')
    } finally {
      setEnviandoAsistente(false)
    }
  }
  function nuevaConversacion() {
    setMunicipiosDelChat([])
    setConversacionId(undefined)
    setMensajesAsistente([])
    setPreguntaAsistente('')
    setErrorAsistente('')
    campoPreguntaAsistente.current?.focus()
  }
  useEffect(() => {
    const cabecera = cabeceraSiteWise.current
    const panel = panelAsistente.current
    if (!cabecera || !panel) return

    function alinearPanel() {
      if (!cabecera || !panel) return
      const bordeCabecera = cabecera.getBoundingClientRect().bottom + window.scrollY
      panel.style.setProperty('--borde-cabecera', bordeCabecera + 'px')
    }

    alinearPanel()
    const observador = new ResizeObserver(alinearPanel)
    observador.observe(cabecera)
    return () => observador.disconnect()
  }, [])

  useEffect(() => {
    const historial = historialAsistente.current
    if (!historial) return
    const ultimo = mensajesAsistente[mensajesAsistente.length - 1]
    const respuesta = ultimo?.rol === 'asistente' && !enviandoAsistente
      ? historial.querySelector<HTMLElement>('.mensaje-asistente:last-of-type')
      : null
    const top = respuesta
      ? historial.scrollTop + respuesta.getBoundingClientRect().top - historial.getBoundingClientRect().top - 10
      : historial.scrollHeight
    historial.scrollTo({ top, behavior: 'instant' })
  }, [mensajesAsistente, enviandoAsistente])
  const [vistaApetito, setVistaApetito] = useState<VistaApetito>('compatibles')
  const consultaRiesgo = consultaApetito(nivelesApetito, vistaApetito)
  const actividadesApi = useApiSitewise<ActividadesApi>('/actividades')
  const actividad = actividadesApi.datos?.actividades.some(({ actividad }) => actividad === actividadSeleccionada)
    ? actividadSeleccionada : ''
  const fichaApi = useFichaMunicipal(seccion !== 'Comparar' ? municipio?.cod_ine : undefined)
  const similaresApi = useApiSitewise<{ similares: (Municipio & { distancia_km: number | null })[] }>(
    seccion === 'Detalle' && municipio && fichaApi.datos?.perfil
      ? `/municipios/${municipio.cod_ine}/similares?limite=5`
      : null,
  )
  const seleccionComparada = seccion === 'Comparar' ? comparados : []
  const primeraFicha = useFichaMunicipal(seleccionComparada[0]?.cod_ine)
  const segundaFicha = useFichaMunicipal(seleccionComparada[1]?.cod_ine)
  const terceraFicha = useFichaMunicipal(seleccionComparada[2]?.cod_ine)
  const evaluacionApi = useApiSitewise<EvaluacionApi>(
    seccion === 'Detalle' && municipio && actividad
      ? `/municipios/${municipio.cod_ine}/evaluacion/${encodeURIComponent(actividad)}`
      : null,
  )
  const comparacionApi = useApiSitewise<ComparacionApi>(
    seccion === 'Comparar' && comparados.length >= 2 && actividad
      ? '/comparar?' + new URLSearchParams({
        municipios: comparados.map((item) => item.cod_ine).join(','),
        actividad,
      })
      : null,
  )
  const capaMapa = capasMapa.find((capa) => capa.id === capaId) ?? capasMapa[0]
  const mapaActividadApi = useApiSitewise<MapaActividadApi>(
    seccion === 'Explorar' && capaMapa.dimension && actividad
      ? `/actividades/${encodeURIComponent(actividad)}/mapa` : null,
  )
  const rutaCandidatos = seccion === 'Explorar' && actividad
    ? `/actividades/${encodeURIComponent(actividad)}/ranking?ordenar_por=atractivo&limite=3${consultaRiesgo ? '&' + consultaRiesgo : ''}`
    : null
  const candidatosApi = useApiSitewise<RespuestaRanking>(rutaCandidatos)
  const filasMapa = mapaActividadApi.datos?.filas
  const puntuacionesMapa = useMemo(() => new Map(filasMapa?.map((fila) => [fila.cod_ine, fila])), [filasMapa])
  const { datos: tablaIndicadores, error: errorIndicadores } = useIndicadores(
    Boolean(municipio || comparados.length || capaMapa.cortes),
  )
  const datosFicha = fichaApi.datos ? adaptarFicha(fichaApi.datos) :
    fichaApi.estado === 'error' ? tablaIndicadores : null
  const fichasComparadas = [primeraFicha, segundaFicha, terceraFicha].slice(0, seleccionComparada.length)
  const datosComparados: DatosIndicadores = { indicadores: { ...tablaIndicadores?.indicadores }, municipios: {} }
  const respaldoComparado = fichasComparadas.some((ficha) => ficha.estado === 'error')
  const comparacionHomogenea = fichasComparadas.every((ficha) => ficha.estado === 'listo') ||
    fichasComparadas.every((ficha) => ficha.estado === 'error')
  fichasComparadas.forEach((ficha, indice) => {
    const codigo = seleccionComparada[indice].cod_ine
    const datos = ficha.datos ? adaptarFicha(ficha.datos) : ficha.estado === 'error' ? tablaIndicadores : null
    if (!datos) return
    Object.assign(datosComparados.indicadores, datos.indicadores)
    datosComparados.municipios[codigo] = datos.municipios[codigo] ?? {}
  })
  const filaMunicipioMapa = municipio ? puntuacionesMapa.get(municipio.cod_ine) : undefined
  const notaMunicipioMapa = notaDeMapa(filaMunicipioMapa, capaMapa.dimension)
  const resumen = useRef<HTMLElementTagNameMap['article']>(null)
  const contenido = useRef<HTMLElementTagNameMap['section']>(null)
  const campoBusqueda = useRef<HTMLInputElement>(null)

  function estaGuardado(item: Municipio) {
    return comparados.some((guardado) =>
      guardado.cod_ine === item.cod_ine,
    )
  }

  function agregar(item: Municipio) {
    if (estaGuardado(item)) {
      setAviso(item.nombre + ' ya está en la comparación.')
      return
    }
    if (comparados.length >= 3) {
      setAviso('Ya tienes tres municipios. Quita uno en Comparar para añadir otro.')
      return
    }
    setComparados((actuales) => [...actuales, item])
    setAviso(item.nombre + ' añadido a la comparación.')
  }

  function quitar(item: Municipio) {
    setComparados((actuales) => actuales.filter((guardado) =>
      guardado.cod_ine !== item.cod_ine,
    ))
    setAviso(item.nombre + ' eliminado de la comparación.')
    contenido.current?.focus()
  }

  const provincias = useMemo(() =>
    [...new Set(municipios.map(({ provincia }) => provincia).filter(Boolean))]
      .sort((a, b) => a.localeCompare(b, 'es')),
  [municipios])
  const textoBusqueda = nombreParaBusqueda(busqueda)
  const hayBusqueda = provinciaBusqueda !== '' || textoBusqueda.length >= 2
  const resultados = useMemo(() => {
    if (!hayBusqueda) return []
    return municipios
      .filter(({ provincia }) => !provinciaBusqueda || provincia === provinciaBusqueda)
      .map((item) => ({ item, nombre: nombreParaBusqueda(item.nombre) }))
      .filter(({ nombre }) => nombre.includes(textoBusqueda))
      .sort((a, b) => Number(b.nombre === textoBusqueda) - Number(a.nombre === textoBusqueda)
        || a.nombre.localeCompare(b.nombre, 'es'))
      .map(({ item }) => item)
  }, [hayBusqueda, municipios, provinciaBusqueda, textoBusqueda])

  function cambiarSeccion(nombre: string) {
    setSeccion(nombre)
    if (nombre === 'Explorar') setAviso('')
    contenido.current?.focus()
  }

  function previsualizar(item: Municipio, desdeBusqueda = false) {
    setMunicipio(item)
    setBusqueda('')
    if (desdeBusqueda) requestAnimationFrame(() => resumen.current?.focus())
  }

  function seleccionar(item: Municipio) {
    setMunicipio(item)
    setSeccion('Detalle')
    contenido.current?.focus()
  }

  function restablecerMapa() {
    setProvinciaBusqueda('')
    setMunicipiosDelChat([])
    setSector('')
    cambiarActividad('')
    setBusqueda('')
    setCapaId('base')
    setMunicipio(null)
    setReiniciosMapa((anterior) => anterior + 1)
  }

  function cambiarActividad(codigo: string) {
    setActividadSeleccionada(codigo)
    setNivelesApetito({})
    setVistaApetito('compatibles')
  }

  function selectorActividad(id: string, compacta = false) {
    return (
      <ConfiguracionInversion id={id} actividades={actividadesApi.datos?.actividades ?? []}
        sector={sector} actividad={actividadSeleccionada} estado={actividadesApi.estado}
        onCambiarSector={(nuevoSector) => {
          setSector(nuevoSector)
          cambiarActividad('')
        }}
        onCambiarActividad={cambiarActividad}
        aviso={actividadesApi.datos?.aviso} compacta={compacta} />
    )
  }

  return (
    <>
      <header className="cabecera-sitewise" ref={cabeceraSiteWise}>
        <div className="marca-sitewise">
          <Icono nombre="capas" />
          <h1>SiteWise</h1>
        </div>
        <div className="navegacion" role="group" aria-label="Seleccionar sección">
          {pestanas.map(({ nombre, icono }) => {
            const sinContenido =
              (nombre === 'Detalle' && !municipio) ||
              (nombre === 'Comparar' && comparados.length === 0)

            return (
              <button
                key={nombre}
                className={sinContenido ? 'pestana-atenuada' : undefined}
                type="button"
                aria-pressed={seccion === nombre}
                onClick={() => cambiarSeccion(nombre)}
              >
                <Icono nombre={icono} />
                <span>{nombre}{nombre === 'Comparar' && comparados.length > 0 ? ' (' + comparados.length + ')' : ''}</span>
              </button>
            )
          })}
        </div>
      </header>

      <main>
        <section ref={contenido} tabIndex={-1}>
          <p className="estado-accion" role="status">{aviso}</p>

          <section className="panel-inversion" aria-labelledby="titulo-inversion-explorar" hidden={seccion !== 'Explorar'}>
            <h2 className="titulo-inversion-explorar" id="titulo-inversion-explorar"><Icono nombre="inversion" /> Configuración de inversión</h2>
            {selectorActividad('actividad-explorar')}
            {actividad ? (
              <ConfiguracionApetito key={actividad} id="apetito-explorar" actividad={actividad}
                niveles={nivelesApetito} vista={vistaApetito} onNiveles={setNivelesApetito} onVista={setVistaApetito} />
            ) : (
              <div className="tolerancia-ubicacion tolerancia-opcional">
                <button type="button" disabled>Configurar tolerancia al riesgo</button>
              </div>
            )}
          </section>

          {seccion === 'Explorar' && (
            <div className="explorar-contenido">

              <div className="explorar-mapa">
                <div className="controles-mapa">
                  <div className="selector-capa">
                    <label htmlFor="capa-mapa"><Icono nombre="capas" /> ¿Qué quieres visualizar?</label>
                    <select id="capa-mapa" aria-describedby="ayuda-capa-mapa" value={capaId} onChange={(evento) => setCapaId(evento.target.value)}>
                      {capasMapa.map((capa) => <option key={capa.id} value={capa.id}>{capa.nombre}</option>)}
                    </select>
                    <button className="boton-restablecer-mapa" type="button" onClick={restablecerMapa}><Icono nombre="restablecer" /> Restablecer mapa</button>
                  </div>
                  <p id="ayuda-capa-mapa" className="ayuda-capa-mapa" role="status">{capaMapa.descripcion}</p>
                  {capaMapa.tramos && (
                    <div className="leyenda-mapa" aria-live="polite">
                      {(capaMapa.dimension ? mapaActividadApi.datos : tablaIndicadores) ? (
                        <ul aria-label={'Leyenda: ' + capaMapa.nombre}>
                          {capaMapa.tramos.map((tramo, indice) => (
                            <li key={tramo}><span aria-hidden="true" style={{ backgroundColor: `var(${tonosMapa[indice]})` }} />{tramo}</li>
                          ))}
                          <li><span aria-hidden="true" />{capaMapa.dimension ? 'Sin nota' : 'Sin dato'}</li>
                          {capaMapa.dimension && <li><span className="borde-nota-parcial" aria-hidden="true" />Nota parcial</li>}
                        </ul>
                      ) : (
                        <p>{capaMapa.dimension && !actividad ? 'Selecciona una actividad evaluable para ver las notas.' :
                          (capaMapa.dimension ? mapaActividadApi.estado === 'error' : errorIndicadores)
                            ? 'No se pudo cargar esta capa.' : 'Cargando datos de la capa…'}</p>
                      )}
                      {capaMapa.dimension && mapaActividadApi.datos && (
                        <>
                          <p className="criterios-capa-mapa">
                            <strong>{capaMapa.dimension === 'riesgo' ? 'Riesgo relativo' : 'Atractivo relativo'}:</strong>{' '}
                            {capaMapa.dimension === 'riesgo'
                              ? 'Una nota más alta indica mayor riesgo.'
                              : 'Una nota más alta indica mayor atractivo para la actividad.'}
                            {Boolean(mapaActividadApi.datos.criterios?.[capaMapa.dimension]?.length) && (
                              <> <strong>Indicadores:</strong> {mapaActividadApi.datos.criterios?.[capaMapa.dimension]
                                ?.map((etiqueta) => /\bCNIH\b|^eventos_cnih_2000_2023_n$/i.test(etiqueta) ? nombreIndicadorCnih : etiqueta)
                                .join(' · ')}.</>
                            )}
                          </p>
                          <p>Escala relativa de 0 a 100. {avisoReglas(mapaActividadApi.datos.tipo_aprobacion, mapaActividadApi.datos.reglas_provisionales)}</p>
                        </>
                      )}
                      {capaMapa.dimension && mapaActividadApi.datos && (
                        <details className="explicacion-evaluacion">
                          <summary>Cómo interpretar esta capa</summary>
                          <p>{mapaActividadApi.datos.aviso_alcance}</p>
                        </details>
                      )}
                    </div>
                  )}
                </div>
                <MapaMunicipios key={reiniciosMapa} datos={datos} error={error} codigoSeleccionado={municipio?.cod_ine}
                  codigosDelChat={municipiosDelChat} capa={capaMapa} indicadores={tablaIndicadores} puntuaciones={puntuacionesMapa}
                  candidatos={candidatosApi.datos?.filas}
                  onSeleccionar={previsualizar} />
              </div>

              <div className="explorar-lateral">
                {actividad && (
                  <CandidatosActividad resultado={candidatosApi} consultaRiesgo={consultaRiesgo}
                    codigoSeleccionado={municipio?.cod_ine} onUbicar={previsualizar}
                    onVerFicha={seleccionar} onComparar={agregar} estaGuardado={estaGuardado}
                    comparacionLlena={comparados.length >= 3} />
                )}
                <search className="buscador" aria-labelledby="titulo-buscador-explorar">
                  <h2 className="titulo-buscador-explorar" id="titulo-buscador-explorar"><Icono nombre="pin" /> Buscar ubicación</h2>
                  <label htmlFor="provincia-busqueda">Provincia</label>
                  <select id="provincia-busqueda" value={provinciaBusqueda}
                    onChange={(event) => setProvinciaBusqueda(event.target.value)}>
                    <option value="">Todas las provincias</option>
                    {provincias.map((provincia) => <option key={provincia}>{provincia}</option>)}
                  </select>
                  <label htmlFor="municipio">Buscar municipio</label>
                  <div className="campo-busqueda">
                    <Icono nombre="buscar" />
                    <input id="municipio" name="municipio" type="search" value={busqueda} ref={campoBusqueda}
                      onChange={(event) => setBusqueda(event.target.value)}
                      autoCorrect="off" autoCapitalize="none" spellCheck={false}
                      placeholder="Escribe el nombre del municipio…" />
                  </div>

                  {hayBusqueda && (
                    <section className="zona-resultados" aria-live="polite">
                      <h2>Resultados de búsqueda ({resultados.length})</h2>
                      {resultados.length > 0 ? (
                        <ul className="resultados" role="list">
                          {resultados.map((item) => (
                            <li key={item.cod_ine}>
                              <button type="button" onClick={() => previsualizar(item, true)}>
                                <strong>{item.nombre}</strong>
                                <span>Provincia: {item.provincia}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p>{error
                          ? 'El buscador no está disponible porque ha fallado la carga.'
                          : !datos
                            ? 'Cargando municipios…'
                            : 'No hay coincidencias. Prueba con otro nombre o provincia.'}</p>
                      )}
                    </section>
                  )}

                  {busqueda.trim().length === 1 && (
                    <p className="ayuda-resultados">Añade otra letra para empezar la búsqueda.</p>
                  )}
                </search>
                {municipio && (
                  <article className="resumen-municipal" ref={resumen} tabIndex={-1} aria-labelledby="municipio-seleccionado">
                    <div className="cabecera-municipio" aria-live="polite">
                      <span className="marca-municipio"><Icono nombre="pin" /></span>
                      <div>
                        <h2 id="municipio-seleccionado">{municipio.nombre}</h2>
                        <p className="provincia-resumen">Provincia: {municipio.provincia}</p>
                      </div>
                    </div>
                    {datosFicha ? (
                      <dl className="indicadores-resumen">
                        {indicadoresResumen.map(([id, nombre]) => (
                          <div key={id}><dt>{nombre}</dt><dd><ValorIndicador datos={datosFicha} codigo={municipio.cod_ine} id={id} /></dd></div>
                        ))}
                        {capaMapa.cortes && !capaMapa.dimension && !indicadoresResumen.some(([id]) => id === capaId) && (
                          <div><dt>{capaMapa.nombre}</dt><dd><ValorIndicador datos={datosFicha} codigo={municipio.cod_ine} id={capaId} /></dd></div>
                        )}
                        {capaMapa.dimension && mapaActividadApi.datos && (
                          <div>
                            <dt>{capaMapa.nombre}</dt>
                            <dd>{notaMunicipioMapa ? `${notaMunicipioMapa.valor.toLocaleString('es-ES')} / 100` : 'Sin nota'}
                              {notaMunicipioMapa?.parcial && (
                                <span className="nota-indicador">Nota parcial · Cobertura: {notaMunicipioMapa.confianza.toLocaleString('es-ES', {
                                  style: 'percent', maximumFractionDigits: 0,
                                })}</span>
                              )}
                              {filaMunicipioMapa?.cumple_minimos && (
                                <span className="nota-indicador">Mínimos del modelo · {estadosMinimos[filaMunicipioMapa.cumple_minimos]}</span>
                              )}
                              {!!filaMunicipioMapa?.criticos_sin_datos?.length && (
                                <span className="nota-indicador">Evidencia crítica pendiente: {filaMunicipioMapa.criticos_sin_datos.join(', ')}</span>
                              )}
                            </dd>
                          </div>
                        )}
                      </dl>
                    ) : (
                      <p role="status">{fichaApi.estado === 'error' && errorIndicadores ?
                        'No se pudieron cargar los indicadores.' : 'Cargando indicadores…'}</p>
                    )}
                    {fichaApi.estado === 'error' && datosFicha && <p className="nota-pequena">Indicadores de la copia local.</p>}
                    <div className="acciones-resumen">
                      <button className="boton-principal" type="button" onClick={() => seleccionar(municipio)}>
                        Ver ficha
                      </button>
                      <button type="button" className="boton-comparar"
                        aria-disabled={estaGuardado(municipio) || comparados.length >= 3}
                        onClick={() => agregar(municipio)}>
                        {estaGuardado(municipio) ? 'En la comparación' :
                          comparados.length >= 3 ? 'Comparación completa' : 'Añadir a comparar'}
                      </button>
                    </div>
                  </article>
                )}


              </div>
            </div>
          )}

          {seccion === 'Detalle' && (
            municipio ? (
              <article className="detalle-municipal">
                <div className="cabecera-informe">
                  <div className="identidad-municipio">
                    <span className="marca-municipio"><Icono nombre="pin" /></span>
                    <div>
                      <h2>{municipio.nombre}</h2>
                      <p>Provincia de {municipio.provincia}</p>
                    </div>
                  </div>
                  <div className="acciones-ficha">
                    <button className="accion-volver-ficha" type="button" onClick={() => cambiarSeccion('Explorar')}>
                      <Icono nombre="volver" /> Volver a Explorar
                    </button>
                    {comparados.length > 0 && (
                      <button className={estaGuardado(municipio) || comparados.length >= 3 ? 'boton-principal' : 'accion-ver-comparacion'}
                        type="button" onClick={() => cambiarSeccion('Comparar')}>
                        <Icono nombre="comparar" /> Ver comparación
                        <span className="contador-comparacion-ficha">{comparados.length}/3</span>
                      </button>
                    )}
                    {estaGuardado(municipio) ? (
                      <span className="estado-comparacion-ficha"><Icono nombre="confirmado" /> Ya está en la comparación</span>
                    ) : (
                      <button className="boton-principal" type="button" aria-disabled={comparados.length >= 3}
                        aria-describedby="limite-comparacion" onClick={() => agregar(municipio)}>
                        <Icono nombre="comparar" /> Añadir a comparar
                      </button>
                    )}
                  </div>
                </div>
                <details className="busqueda-desplegable-ficha">
                  <summary>Buscar otro municipio</summary>
                  <BuscadorMunicipalDirecto municipios={municipios} disponible={Boolean(datos)} error={Boolean(error)}
                    modo="detalle" onElegir={seleccionar} onComparar={comparados.length < 3 ? agregar : undefined} />
                </details>
                <p id="limite-comparacion" className={comparados.length >= 3 && !estaGuardado(municipio) ? 'nota-pequena' : 'solo-lectura'}>
                  Puedes guardar hasta tres municipios. Para cambiar uno, quítalo en Comparar.
                </p>
                {fichaApi.estado === 'cargando' && <p role="status">Cargando ficha municipal…</p>}
                {fichaApi.estado === 'error' && (
                  datosFicha
                    ? <p role="status" className="nota-pequena">API no disponible. Se muestran los datos municipales de la copia local.</p>
                    : errorIndicadores
                      ? <p role="alert">No se pudieron cargar los indicadores municipales.</p>
                      : <p role="status">Cargando la copia local de los indicadores…</p>
                )}
                {fichaApi.datos && (
                  <section className="panel-actividad" aria-labelledby="titulo-perfil-territorial">
                    <h3 id="titulo-perfil-territorial">Perfil territorial</h3>
                    {fichaApi.datos.perfil ? <ResumenPerfilTerritorial perfil={fichaApi.datos.perfil} /> : <p>Sin perfil disponible</p>}
                    {fichaApi.datos.perfil && (
                      <section className="seccion-municipios-similares" aria-labelledby="titulo-municipios-parecidos">
                        <h4 id="titulo-municipios-parecidos"><Icono nombre="pin" /> Municipios parecidos</h4>
                        <p className="nota-actividad">Comparten el mismo perfil territorial y se muestran por proximidad en línea recta.</p>
                        {similaresApi.estado === 'cargando' && <p role="status">Buscando municipios parecidos…</p>}
                        {similaresApi.estado === 'error' && <p role="status">No se pudieron cargar los municipios parecidos.</p>}
                        {similaresApi.datos?.similares.length === 0 && <p>No se encontraron otros municipios con este perfil.</p>}
                        {similaresApi.datos && similaresApi.datos.similares.length > 0 && (
                          <ul className="municipios-similares" role="list">
                            {similaresApi.datos.similares.map((item) => {
                              const guardado = estaGuardado(item)
                              const listaLlena = comparados.length >= 3
                              const accion = guardado ? 'En la comparación' : listaLlena
                                ? 'Comparación completa'
                                : 'Añadir a comparar'
                              return (
                                <li key={item.cod_ine} className="tarjeta-municipio-similar" data-guardado={guardado}>
                                  <div className="distancia-municipio-similar">
                                    <Icono nombre="pin" /> <strong>{item.distancia_km === null ? 'Sin distancia' : `${item.distancia_km.toLocaleString('es-ES', { maximumFractionDigits: 1 })} km`}</strong>
                                  </div>
                                  <strong className="nombre-municipio-similar">{item.nombre}</strong>
                                  <span className="provincia-municipio-similar">{item.provincia}</span>
                                  <button type="button" disabled={guardado || listaLlena}
                                    onClick={() => agregar(item)} aria-label={`${accion}: ${item.nombre}`}>
                                    <Icono nombre="comparar" /> {accion}
                                  </button>
                                </li>
                              )
                            })}
                          </ul>
                        )}
                      </section>
                    )}
                  </section>
                )}
                {datosFicha && (
                  <dl className="cifras-municipio">
                    {indicadoresResumen.map(([id, nombre]) => (
                      <div key={id}>
                        <dt>{nombre}</dt>
                        <dd><ValorIndicador datos={datosFicha} codigo={municipio.cod_ine} id={id} /></dd>
                      </div>
                    ))}
                  </dl>
                )}
                <section className="panel-actividad evaluacion-detalle" aria-labelledby="titulo-evaluacion">
                  <h3 id="titulo-evaluacion">Evaluación por actividad</h3>
                  {selectorActividad('actividad-detalle', true)}
                  {actividad && (
                    <div className="acciones-informe-pdf">
                      <button
                        type="button"
                        className="boton-principal"
                        disabled={generandoPdf}
                        onClick={async () => {
                          if (!municipio || !actividad || generandoPdf) return
                          setGenerandoPdf(true)
                          setErrorPdf('')
                          try {
                            const nivelesActivos = Object.fromEntries(
                              Object.entries(nivelesApetito).filter(([, v]) => typeof v === 'number' && v > 0),
                            )
                            const cuerpo: Record<string, unknown> = {
                              municipio: municipio.cod_ine,
                              actividad,
                            }
                            if (Object.keys(nivelesActivos).length > 0) {
                              cuerpo.apetito = nivelesActivos
                            }
                            const respuesta = await fetch('/api/asistente/informe-pdf', {
                              method: 'POST',
                              headers: { 'Content-Type': 'application/json' },
                              body: JSON.stringify(cuerpo),
                            })
                            if (!respuesta.ok) {
                              const detalle = await respuesta.json().catch(() => null)
                              throw new Error(detalle?.mensaje || `Error ${respuesta.status} al generar el PDF.`)
                            }
                            const blob = await respuesta.blob()
                            const url = URL.createObjectURL(blob)
                            const enlace = document.createElement('a')
                            enlace.href = url
                            enlace.download = `informe_${municipio.cod_ine}_${actividad}.pdf`
                            document.body.appendChild(enlace)
                            enlace.click()
                            enlace.remove()
                            URL.revokeObjectURL(url)
                          } catch (err) {
                            setErrorPdf(err instanceof Error ? err.message : 'No se pudo generar el informe PDF.')
                          } finally {
                            setGenerandoPdf(false)
                          }
                        }}
                      >
                        {generandoPdf ? 'Generando informe PDF…' : 'Generar informe PDF'}
                      </button>
                      {errorPdf && <p role="alert">{errorPdf}</p>}
                    </div>
                  )}
                  {evaluacionApi.estado === 'cargando' && <p role="status">Calculando evaluación…</p>}
                  {evaluacionApi.estado === 'error' && <p role="alert">No se pudo obtener la evaluación de este municipio.</p>}
                  {evaluacionApi.datos && (
                    <>
                      <EvaluacionMunicipal evaluacion={evaluacionApi.datos.evaluacion} datos={datosFicha} />
                      <p className="nota-actividad">{evaluacionApi.datos.aviso_alcance}</p>
                      <AvisoRevisionHumana />
                    </>
                  )}
                </section>
                <DetalleApetito codigo={municipio.cod_ine} consulta={consultaRiesgo} />
                {datosFicha && (
                  <>
                    <div className="panel-indicadores">
                      <table className="tabla-indicadores" role="table" aria-label="Indicadores municipales">
                        <thead role="rowgroup">
                          <tr role="row">
                            <th scope="col" role="columnheader">Indicador</th>
                            <th scope="col" role="columnheader">Valor</th>
                            <th scope="col" role="columnheader">Fuente y periodo</th>
                          </tr>
                        </thead>
                        {gruposIndicadores.map((grupo) => (
                          <tbody key={grupo.nombre} role="rowgroup">
                            <tr className="grupo-indicadores" role="row">
                              <th scope="rowgroup" role="rowheader" colSpan={3}>{grupo.nombre}</th>
                            </tr>
                              {grupo.indicadores.map((id) => {
                                const fuente = datosFicha.indicadores[id]
                                const dato = datosFicha.municipios[municipio.cod_ine]?.[id]
                                if (!fuente) return null
                                const url = dato?.url ?? fuente.url
                                const fecha = dato?.fecha_dato ?? fuente.fecha_dato
                                return (
                                  <tr key={id} role="row">
                                    <th scope="row" role="rowheader">{fuente.nombre}</th>
                                    <td role="cell"><ValorIndicador datos={datosFicha} codigo={municipio.cod_ine} id={id} /></td>
                                    <td className="fuente-indicador" role="cell">
                                      {/^https?:\/\//i.test(url) && !url.includes('{') ? <a href={url}>{fuente.fuente}</a> : fuente.fuente}
                                      {fecha && <> · {fecha.replace('consulta_', 'Consulta ')}</>}
                                      {dato?.metodo && <span className="metodo-indicador">{dato.metodo}</span>}
                                    </td>
                                  </tr>
                                )
                              })}
                          </tbody>
                        ))}
                      </table>
                    </div>
                    <p className="nota-pequena">Las distancias son en línea recta. El suelo cartografiado es superficie municipal registrada y no acredita parcelas disponibles, continuas o aptas.</p>
                  </>
                )}
              </article>
            ) : (
              <PantallaSinMunicipios icono="ficha" titulo="Consulta una ficha municipal"
                descripcion="Selecciona un municipio para ver sus indicadores, las fuentes y el periodo de cada dato.">
                <BuscadorMunicipalDirecto municipios={municipios} disponible={Boolean(datos)} error={Boolean(error)}
                  modo="detalle" onElegir={seleccionar} />
              </PantallaSinMunicipios>
            )
          )}

          {seccion === 'Comparar' && (comparados.length === 0 ? (
            <PantallaSinMunicipios icono="comparar" titulo="Compara municipios"
              descripcion="Busca hasta tres municipios para comparar sus indicadores en una misma tabla.">
              <BuscadorMunicipalDirecto municipios={municipios} disponible={Boolean(datos)} error={Boolean(error)}
                modo="comparar" onElegir={(item) => { agregar(item); contenido.current?.focus() }} />
            </PantallaSinMunicipios>
          ) : (
            <section className="informe-comparacion" aria-labelledby="titulo-comparar">
              <div className="cabecera-informe">
                <div>
                  <h2 id="titulo-comparar">Comparar municipios</h2>
                  <p>{comparados.length} de 3 municipios seleccionados</p>
                </div>
                <div className="acciones-comparar">
                  {comparados.length >= 2 && actividad && (
                    <button
                      type="button"
                      className="boton-principal boton-descargar-comparativa"
                      disabled={generandoPdf}
                      onClick={async () => {
                        if (comparados.length < 2 || !actividad || generandoPdf) return
                        setGenerandoPdf(true)
                        setErrorPdf('')
                        try {
                          const nivelesActivos = Object.fromEntries(
                            Object.entries(nivelesApetito).filter(([, v]) => typeof v === 'number' && v > 0),
                          )
                          const codigos = comparados.map((m) => m.cod_ine)
                          const cuerpo: Record<string, unknown> = {
                            municipios: codigos,
                            actividad,
                          }
                          if (Object.keys(nivelesActivos).length > 0) {
                            cuerpo.apetito = nivelesActivos
                          }
                          const respuesta = await fetch('/api/asistente/comparar-pdf', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify(cuerpo),
                          })
                          if (!respuesta.ok) {
                            const detalle = await respuesta.json().catch(() => null)
                            throw new Error(detalle?.mensaje || `Error ${respuesta.status} al generar el PDF.`)
                          }
                          const blob = await respuesta.blob()
                          const url = URL.createObjectURL(blob)
                          const enlace = document.createElement('a')
                          enlace.href = url
                          enlace.download = `comparativa_${codigos.join('_')}_${actividad}.pdf`
                          document.body.appendChild(enlace)
                          enlace.click()
                          enlace.remove()
                          URL.revokeObjectURL(url)
                        } catch (err) {
                          setErrorPdf(err instanceof Error ? err.message : 'No se pudo generar el informe PDF.')
                        } finally {
                          setGenerandoPdf(false)
                        }
                      }}
                    >
                      <Icono nombre="descargar" />
                      {generandoPdf ? 'Preparando PDF…' : 'Descargar PDF'}
                    </button>
                  )}
                </div>
                {errorPdf && <p role="alert">{errorPdf}</p>}
              </div>

              {comparados.length < 3 && (
                <BuscadorMunicipalDirecto municipios={municipios.filter((item) => !estaGuardado(item))}
                  disponible={Boolean(datos)} error={Boolean(error)} modo="comparar"
                  onElegir={(item) => { agregar(item); if (comparados.length === 2) contenido.current?.focus() }} />
              )}

              {respaldoComparado && (
                <p role="status" className="nota-pequena">
                  {tablaIndicadores ? 'Se usa la copia local para los municipios cuya ficha no pudo cargarse desde la API.' :
                    errorIndicadores ? 'No se pudieron obtener los indicadores de algunos municipios.' : 'Cargando la copia local de los indicadores…'}
                </p>
              )}
              <ul className="municipios-comparados seleccion-comparacion" aria-label="Municipios seleccionados">
                {comparados.map((item) => (
                  <li key={item.cod_ine}>
                    <div className="identidad-tarjeta-comparar">
                      <span className="marca-municipio"><Icono nombre="pin" /></span>
                      <div><strong>{item.nombre}</strong><span>{item.provincia}</span></div>
                    </div>
                    <div className="acciones-municipio">
                      <button className="accion-ficha-comparar" type="button" onClick={() => seleccionar(item)} aria-label={'Ver ficha de ' + item.nombre}><Icono nombre="ficha" /> Ver ficha</button>
                      <button className="accion-quitar-comparar" type="button" onClick={() => quitar(item)} aria-label={'Quitar ' + item.nombre + ' de la comparación'}><span aria-hidden="true">×</span> Quitar</button>
                    </div>
                  </li>
                ))}
              </ul>
              <section className="panel-actividad" aria-labelledby="titulo-evaluacion-comparar">
                <h3 id="titulo-evaluacion-comparar">Evaluación por actividad</h3>
                {selectorActividad('actividad-comparar')}
                {comparados.length === 1 && <p className="nota-actividad">Añade otro municipio para comparar las evaluaciones.</p>}
                {comparacionApi.estado === 'cargando' && <p role="status">Calculando comparación…</p>}
                {comparacionApi.estado === 'error' && <p role="alert">No se pudo obtener la comparación por actividad.</p>}
                {comparacionApi.datos && (
                  <>
                    <p className="aviso-reglas">{avisoReglas(comparacionApi.datos.tipo_aprobacion, comparacionApi.datos.reglas_provisionales)}</p>
                    <div className="evaluaciones-comparadas">
                      {comparacionApi.datos.evaluaciones.map(({ municipio: item, evaluacion }) => (
                        <section key={item.cod_ine}>
                          <h4>{item.nombre}</h4>
                          <EvaluacionMunicipal evaluacion={evaluacion} datos={datosComparados} compacta />
                        </section>
                      ))}
                    </div>
                    <p className="nota-actividad"><strong>Antes de decidir.</strong> {comparacionApi.datos.evaluaciones
                      .find(({ evaluacion }) => evaluacion.verificaciones_pendientes)?.evaluacion.verificaciones_pendientes
                      || 'Verifica las condiciones de la parcela y los accesos reales.'}</p>
                    <details className="explicacion-evaluacion">
                      <summary>Cómo interpretar la comparación</summary>
                      <p className="nota-actividad">{comparacionApi.datos.aviso_comparacion} {comparacionApi.datos.aviso_alcance}</p>
                      <AvisoRevisionHumana />
                    </details>
                  </>
                )}
              </section>
              {comparados.length > 1 && (
                <p className="nota-pequena aviso-tabla-movil" id="ayuda-tabla-comparacion">Desplaza la tabla para ver todos los municipios.</p>
              )}
              <div className="tabla-comparacion" role="region" aria-labelledby="titulo-tabla"
                aria-describedby={comparados.length > 1 ? 'ayuda-tabla-comparacion' : undefined} tabIndex={0}>
                <table>
                  <caption id="titulo-tabla" className="solo-lectura">Comparación de indicadores municipales</caption>
                  <thead>
                    <tr>
                      <th scope="col">Indicador</th>
                      {comparados.map((item, indice) => (
                        <th scope="col" key={item.cod_ine}>
                          {item.nombre}
                          {fichasComparadas[indice].estado === 'error' && tablaIndicadores?.municipios[item.cod_ine] && (
                            <span className="origen-indicador nota-indicador">Copia local</span>
                          )}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <th scope="row">Perfil territorial</th>
                      {comparados.map((item, indice) => {
                        const ficha = fichasComparadas[indice]
                        return (
                          <td key={item.cod_ine}>
                            {ficha.estado === 'cargando' ? 'Cargando…' :
                              ficha.datos?.perfil?.nombre ?? 'Sin perfil disponible'}
                          </td>
                        )
                      })}
                    </tr>
                  </tbody>
                  {gruposIndicadores.map((grupo) => (
                    <tbody key={grupo.nombre}>
                      <tr className="grupo-comparacion"><th scope="rowgroup" colSpan={comparados.length + 1}>{grupo.nombre}</th></tr>
                      {grupo.indicadores.map((id) => {
                        const indicador = datosComparados.indicadores[id]
                        if (!indicador) return null
                        const diferencia = diferencias[id]
                        const valores = comparados.map((item) => datosComparados.municipios[item.cod_ine]?.[id])
                        const orden = diferencia && comparacionHomogenea ? valores.map((dato) =>
                          dato?.estado === 'real' ? dato.valor * diferencia.sentido : NaN,
                        ) : []
                        const mejor = orden.length > 1 ? Math.max(...orden) : NaN
                        const unico = orden.filter((valor) => valor === mejor).length === 1
                        return (
                          <tr key={id}>
                            <th scope="row">{indicador.nombre}</th>
                            {comparados.map((item, indice) => (
                              <td key={item.cod_ine}>
                                {fichasComparadas[indice].estado === 'cargando' ? 'Cargando…' :
                                  <ValorIndicador datos={datosComparados} codigo={item.cod_ine} id={id} />}
                                {unico && orden[indice] === mejor && <strong className="diferencia-comparacion">{diferencia.texto}</strong>}
                              </td>
                            ))}
                          </tr>
                        )
                      })}
                    </tbody>
                  ))}
                </table>
              </div>
              <p className="nota-pequena">La selección se conserva mientras navegas y se borra al recargar la página.</p>
              {consultaRiesgo && comparados.map((item) => (
                <div key={item.cod_ine}>
                  <h3>{item.nombre}</h3>
                  <DetalleApetito codigo={item.cod_ine} consulta={consultaRiesgo} />
                </div>
              ))}
            </section>
          ))}
          {seccion === 'Ranking' && (
            <section className="informe-comparacion" aria-labelledby="titulo-ranking">
              <div className="cabecera-ranking-configuracion">
                <header className="cabecera-ranking-titulo">
                  <span className="cabecera-ranking-icono"><Icono nombre="ranking" /></span>
                  <div>
                    <h2 id="titulo-ranking">Ranking por actividad</h2>
                    <p>Encuentra municipios según las necesidades de tu inversión.</p>
                  </div>
                </header>
                <div className="cabecera-ranking-filtros">
                  <h3><Icono nombre="inversion" /> Configuración de búsqueda</h3>
                  {selectorActividad('actividad-ranking')}
                  {actividad && <ConfiguracionApetito key={actividad} id="apetito-ranking" actividad={actividad}
                    niveles={nivelesApetito} vista={vistaApetito} onNiveles={setNivelesApetito} onVista={setVistaApetito} />}
                </div>
              </div>
              {actividad ? (
                <RankingActividad key={actividad + consultaRiesgo} actividad={actividad} consultaRiesgo={consultaRiesgo} onVerFicha={seleccionar}
                  onComparar={agregar} estaGuardado={estaGuardado} comparacionLlena={comparados.length >= 3} />
              ) : (
                <PantallaSinMunicipios icono="ranking" titulo="Descubre ubicaciones candidatas"
                  descripcion="Selecciona un sector y una actividad arriba para ordenar los municipios según tus criterios de inversión." />
              )}
            </section>
          )}
        </section>
      </main>
      <button type="button" className="lanzador-asistente" popoverTarget="panel-asistente">
        <img src="/avatar-sitewise.jpg" alt="" width={40} height={40} />
        Asistente SiteWise
      </button>
      <dialog id="panel-asistente" ref={panelAsistente} className="chatbot-sitewise" popover="manual"
        data-con-respuesta={tieneRespuestaAsistente}
        aria-labelledby="titulo-panel-asistente"
        onKeyDown={(evento) => {
          if (evento.key === 'Escape') evento.currentTarget.hidePopover()
        }}>
        <header className="titulo-panel-asistente">
          <img src="/avatar-sitewise.jpg" alt="" width={40} height={40} />
          <h2 id="titulo-panel-asistente">Asistente SiteWise</h2>
          <button type="button" popoverTarget="panel-asistente" popoverTargetAction="hide"
            aria-label="Minimizar asistente" autoFocus>−</button>
        </header>
      <form className="campo-asistente" onSubmit={enviarPregunta}>
        <div className="cabecera-chat">
          <p>{municipio ? `Municipio seleccionado: ${municipio.nombre}` : 'Sin municipio seleccionado'}</p>
          <button type="button" className="boton-nueva-conversacion" onClick={nuevaConversacion}
            disabled={enviandoAsistente || mensajesAsistente.length === 0}>
            Nueva conversación
          </button>
        </div>
        {mensajesAsistente.length > 0 && (
          <section ref={historialAsistente} className="historial-asistente" aria-label="Historial de conversación" aria-live="polite">
            {mensajesAsistente.map((mensaje) => (
              <article key={mensaje.id} className={`mensaje-chat mensaje-${mensaje.rol}`}>
                <strong>{mensaje.rol === 'usuario' ? 'Tú' : 'SiteWise'}</strong>
                {mensaje.rol === 'asistente' ? (
                  <div className="contenido-respuesta-asistente">
                    <Markdown remarkPlugins={[remarkGfm]} skipHtml disallowedElements={['img']}
                      components={{
                        table: ({ children }) => (
                          <div className="tabla-respuesta-asistente" role="region"
                            aria-label="Tabla de la respuesta" tabIndex={0}>
                            <table>{children}</table>
                          </div>
                        ),
                        th: ({ children }) => <th scope="col">{children}</th>,
                      }}>
                      {mensaje.contenido}
                    </Markdown>
                  </div>
                ) : <p>{mensaje.contenido}</p>}
                {mensaje.rol === 'asistente' && <AvisoRevisionHumana />}
                {mensaje.revision && (
                  <small>{mensaje.revision.aviso ?? (mensaje.revision.aprobada
                    ? 'Revisión factual completada.'
                    : 'Respuesta con observaciones pendientes de revisión.')}</small>
                )}
              </article>
            ))}
            {enviandoAsistente && (
              <p className="mensaje-cargando" role="status">SiteWise está preparando la respuesta…</p>
            )}
          </section>
        )}
        <div className="compositor-asistente">
          <label htmlFor="pregunta-asistente">Tu pregunta</label>
          <textarea id="pregunta-asistente" name="pregunta" rows={tieneRespuestaAsistente ? 2 : 3} required maxLength={2000}
            ref={campoPreguntaAsistente}
            disabled={enviandoAsistente}
            value={preguntaAsistente} onChange={(evento) => setPreguntaAsistente(evento.target.value)}
            aria-describedby="estado-envio-asistente" />
          <p id="estado-envio-asistente">Al enviar la consulta y el contexto recuperado se procesan en Groq.</p>
          <button type="submit" disabled={!preguntaAsistente.trim() || enviandoAsistente}>Enviar</button>
        </div>
        {enviandoAsistente && mensajesAsistente.length === 0 && <p role="status">Preparando la respuesta…</p>}
        {errorAsistente && <p role="alert">{errorAsistente}</p>}
      </form>
      <details className="ejemplos-asistente" open={!tieneRespuestaAsistente}>
        <summary>Preguntas de ejemplo</summary>
        <ul className="preguntas-asistente" role="list" aria-label="Preguntas de ejemplo">
        {[
          municipio
            ? `Si mi empresa necesita bastante agua, ¿qué tendría que comprobar antes de instalarme en ${municipio.nombre}?`
            : '¿Qué significa que un municipio no tenga suelo industrial en el catálogo?',
          comparados.length >= 2
            ? 'Entre los municipios que he añadido a Comparar, ¿qué diferencias deberían pesar más para mi actividad?'
            : !municipio && '¿Cómo puedo comparar dos municipios para mi actividad?',
          municipio
            ? `¿Qué municipios tienen un perfil territorial parecido al de ${municipio.nombre}?`
            : '¿Qué me dice el perfil territorial de un municipio?',
        ].filter((pregunta) => pregunta !== false).map((pregunta) => (
          <li key={pregunta}>
            <button type="button" disabled={enviandoAsistente} onClick={() => {
              setPreguntaAsistente(pregunta)
              campoPreguntaAsistente.current?.focus()
            }}>
              {pregunta}
            </button>
          </li>
        ))}
        </ul>
      </details>
      </dialog>
    </>
  )
}

export default App
