import type { Actividad } from './useApiSitewise'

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
    industria_agua: 'Fábrica de papel',
    fabrica_ceramica: 'Fábrica de cerámica',
  },
  Tecnología: { centro_datos: 'Centro de datos' },
}

export default function ConfiguracionInversion({ id, actividades, sector, actividad, onCambiarSector,
  onCambiarActividad, estado, aviso }: {
  id: string
  actividades: Actividad[]
  sector: string
  actividad: string
  onCambiarSector: (sector: string) => void
  onCambiarActividad: (actividad: string) => void
  estado: 'inactivo' | 'cargando' | 'listo' | 'error'
  aviso?: string
}) {
  const codigosCatalogo = new Set(Object.values(catalogo).flatMap(Object.keys))
  const otras = actividades.filter(({ actividad: codigo }) => !codigosCatalogo.has(codigo))
  const sectores = otras.length ? [...Object.keys(catalogo), 'Otros'] : Object.keys(catalogo)
  const opciones = sector === 'Otros'
    ? otras.map(({ actividad: codigo }) => [codigo, codigo.replaceAll('_', ' ')])
    : Object.entries(catalogo[sector] ?? {})
  const evaluables = new Set(actividades.map(({ actividad: codigo }) => codigo))

  return (
    <div className="selector-actividad">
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
      <p id={id + '-estado'} role="status">
        {estado === 'cargando' ? 'Comprobando las actividades evaluables…' :
          estado === 'error' ? 'No se pudo conectar con la API de evaluación. Los datos municipales siguen disponibles.' :
          actividad && !evaluables.has(actividad) ? 'Evaluación aún no disponible para esta actividad.' :
          actividad === 'industria_agua' ? 'Evaluación municipal preliminar con criterios de suelo, logística y agua.' :
          actividades.length === 0 && aviso ? aviso : 'Las notas dependen de la actividad elegida.'}
      </p>
    </div>
  )
}
