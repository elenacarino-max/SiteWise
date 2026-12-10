import type { Actividad } from './useApiSitewise'
import { avisoReglas } from './useApiSitewise'

const catalogo: Record<string, Record<string, string>> = {
  Agroalimentación: {
    planta_procesado_alimentos: 'Planta de procesado de alimentos',
    almacen_frigorifico: 'Almacén frigorífico',
  },
  Energía: {
    planta_solar_fotovoltaica: 'Planta solar fotovoltaica',
    parque_eolico: 'Parque eólico',
  },
  Logística: {
    centro_logistico: 'Centro logístico',
    centro_distribucion: 'Centro de distribución',
    plataforma_intermodal: 'Plataforma intermodal',
  },
  Manufactura: {
    industria_agua: 'Industria intensiva en agua',
    industria_papelera: 'Fábrica de papel',
    fabrica_ceramica: 'Fábrica de cerámica',
    automocion: 'Fábrica de automoción',
    industria_quimica: 'Industria química',
  },
  Tecnología: {
    centro_datos: 'Centro de datos',
    empresa_tecnologica: 'Empresa tecnológica',
  },
}

const limitesSinEvaluacion: Record<string, string> = {
  planta_solar_fotovoltaica: 'Sin evaluación sectorial. Faltan datos de suelo apto y capacidad de conexión a la red.',
  parque_eolico: 'Sin evaluación sectorial. Faltan datos de suelo apto, restricciones de emplazamiento y conexión a la red.',
  centro_datos: 'Sin evaluación sectorial. Faltan datos locales de potencia, refrigeración y redundancia eléctrica y de red.',
}

export default function ConfiguracionInversion({ id, actividades, sector, actividad, onCambiarSector,
  onCambiarActividad, estado, aviso, compacta = false }: {
  id: string
  actividades: Actividad[]
  sector: string
  actividad: string
  onCambiarSector: (sector: string) => void
  onCambiarActividad: (actividad: string) => void
  estado: 'inactivo' | 'cargando' | 'listo' | 'error'
  aviso?: string
  compacta?: boolean
}) {
  const codigosCatalogo = new Set(Object.values(catalogo).flatMap(Object.keys))
  const otras = actividades.filter(({ actividad: codigo }) => !codigosCatalogo.has(codigo))
  const sectores = otras.length ? [...Object.keys(catalogo), 'Otros'] : Object.keys(catalogo)
  const opciones = sector === 'Otros'
    ? otras.map(({ actividad: codigo }) => [codigo, codigo.replaceAll('_', ' ')])
    : Object.entries(catalogo[sector] ?? {})
  const evaluables = new Map(actividades.map((entrada) => [entrada.actividad, entrada]))
  const reglasSeleccionadas = evaluables.get(actividad)
  const avisoAprobacion = avisoReglas(reglasSeleccionadas?.tipo_aprobacion, reglasSeleccionadas?.estado_reglas === 'provisionales')

  const campos = (
      <div className="campos-inversion">
        <div>
          <label htmlFor={id + '-sector'}>Sector</label>
          <select id={id + '-sector'} value={sector} onChange={(evento) => onCambiarSector(evento.target.value)}>
            <option value="">Selecciona un sector</option>
            {sectores.map((nombre) => <option key={nombre}>{nombre}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor={id}>Industria o actividad</label>
          <select id={id} value={actividad} onChange={(evento) => onCambiarActividad(evento.target.value)}
            disabled={!sector} aria-describedby={id + '-estado'}>
            <option value="">{sector ? 'Selecciona una actividad' : 'Elige primero un sector'}</option>
            {opciones.map(([codigo, nombre]) => (
              <option key={codigo} value={codigo}>
                {nombre}{estado === 'listo' && !evaluables.has(codigo) ? ' · Sin evaluación' : ''}
              </option>
            ))}
          </select>
        </div>
      </div>
  )

  return (
    <div className="selector-actividad">
      {compacta && sector && actividad ? <>
        <div className="resumen-actividad-evaluacion"><span>{sector}</span><strong>{catalogo[sector]?.[actividad] ?? actividad.replaceAll('_', ' ')}</strong></div>
        <details className="cambiar-actividad-evaluacion"><summary>Cambiar actividad</summary>{campos}</details>
      </> : campos}
      <p id={id + '-estado'} role="status">
        {estado === 'cargando' ? 'Comprobando las actividades evaluables…' :
          estado === 'error' ? 'No se pudo conectar con la API de evaluación. Los datos municipales siguen disponibles.' :
          actividad && estado === 'listo' && !reglasSeleccionadas
            ? limitesSinEvaluacion[actividad] ?? 'Evaluación aún no disponible para esta actividad.' :
          avisoAprobacion || (actividades.length === 0 && aviso ? aviso : 'Las notas dependen de la actividad elegida.')}
      </p>
    </div>
  )
}
