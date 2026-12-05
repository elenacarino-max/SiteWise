import { Fragment, useEffect, useMemo, useRef } from 'react'
import { CircleMarker, GeoJSON, MapContainer, Marker, ZoomControl, useMap, useMapEvents } from 'react-leaflet'
import { divIcon, Path } from 'leaflet'
import type { LatLngBoundsExpression, Map as MapaLeaflet } from 'leaflet'
import type { Feature, FeatureCollection, LineString, Position } from 'geojson'
import type { Municipio } from './municipiosEjemplo'
import type { Contornos, DatosMunicipio } from './useMunicipios'
import { notaDeMapa, tonosMapa, tramoMapa } from './capasMapa'
import type { capasMapa } from './capasMapa'
import type { FilaMapaApi } from './useApiSitewise'
import type { DatosIndicadores } from './useIndicadores'
import 'leaflet/dist/leaflet.css'

type Props = {
  datos: Contornos | null
  error: boolean
  codigoSeleccionado?: string
  codigosDelChat: string[]
  capa: typeof capasMapa[number]
  indicadores: DatosIndicadores | null
  puntuaciones: ReadonlyMap<string, FilaMapaApi>
  candidatos?: (Omit<Municipio, 'provincia'> & { provincia: string | null; posicion: number })[]
  onSeleccionar: (municipio: Municipio) => void
}

type PropiedadesLimiteProvincia = {
  cod_provincias: string[]
}

type LimitesProvincia = FeatureCollection<LineString, PropiedadesLimiteProvincia>

const encuadrePrincipal: LatLngBoundsExpression = [[35.6, -9.5], [44, 4.5]]

const encuadreCanarias: LatLngBoundsExpression = [[27.5, -18.3], [29.5, -13.3]]

function ZoomConCtrlYRueda() {
  const mapa = useMap()

  useEffect(() => {
    const contenedor = mapa.getContainer()
    let ultimoZoom = -Infinity

    function acercarOAlejar(evento: WheelEvent) {
      if (!evento.ctrlKey || evento.deltaY === 0) return
      evento.preventDefault()
      if (evento.timeStamp - ultimoZoom < 90) return
      ultimoZoom = evento.timeStamp
      const zoom = mapa.getZoom() + (evento.deltaY < 0 ? 1 : -1)
      mapa.setZoomAround(mapa.mouseEventToContainerPoint(evento), zoom, { animate: false })
    }

    contenedor.addEventListener('wheel', acercarOAlejar, { passive: false })
    return () => contenedor.removeEventListener('wheel', acercarOAlejar)
  }, [mapa])

  return null
}

function ReencuadrarMapaPrincipal() {
  const mapa = useMapEvents({
    resize() {
      mapa.fitBounds(encuadrePrincipal, { animate: false })
    },
  })

  return null
}

function crearLimitesProvincia(datos: Contornos | null): LimitesProvincia | null {
  if (!datos) return null

  const tramos = new Map<
    string,
    { coordenadas: [Position, Position]; provincias: Set<string> }
  >()

  for (const municipio of datos.features) {
    const geometria = municipio.geometry
    if (!geometria) continue

    const anillos: Position[][] = geometria.type === 'Polygon'
      ? geometria.coordinates
      : geometria.type === 'MultiPolygon'
        ? geometria.coordinates.flat()
        : []
    const provincia = String(municipio.properties.cod_provincia).padStart(2, '0')

    for (const anillo of anillos) {
      for (let indice = 0; indice < anillo.length - 1; indice += 1) {
        const inicio = anillo[indice]
        const fin = anillo[indice + 1]
        const claveInicio = `${inicio[0].toFixed(8)},${inicio[1].toFixed(8)}`
        const claveFin = `${fin[0].toFixed(8)},${fin[1].toFixed(8)}`
        const clave = claveInicio < claveFin
          ? `${claveInicio}|${claveFin}`
          : `${claveFin}|${claveInicio}`
        const tramo = tramos.get(clave)

        if (tramo) {
          tramo.provincias.add(provincia)
        } else {
          tramos.set(clave, {
            coordenadas: [inicio, fin],
            provincias: new Set([provincia]),
          })
        }
      }
    }
  }

  const features: Feature<LineString, PropiedadesLimiteProvincia>[] = []
  for (const tramo of tramos.values()) {
    if (tramo.provincias.size < 2) continue

    features.push({
      type: 'Feature',
      properties: { cod_provincias: [...tramo.provincias] },
      geometry: { type: 'LineString', coordinates: tramo.coordenadas },
    })
  }

  return { type: 'FeatureCollection', features }
}

export default function MapaMunicipios({ datos, error, codigoSeleccionado, codigosDelChat, capa, indicadores, puntuaciones, candidatos, onSeleccionar }: Props) {
  const mapaPrincipal = useRef<MapaLeaflet>(null)
  const mapaCanarias = useRef<MapaLeaflet>(null)

  function volverAVistaGeneral() {
    mapaPrincipal.current?.fitBounds(encuadrePrincipal, { animate: false })
    mapaCanarias.current?.fitBounds(encuadreCanarias, { animate: false })
  }

  const limitesProvincia = useMemo(() => crearLimitesProvincia(datos), [datos])
  const estilos = useMemo(() => {
    const css = getComputedStyle(document.documentElement)
    const color = (variable: string) => css.getPropertyValue(variable).trim()
    const base = { color: color('--map-line'), weight: 0.3, fillColor: color('--map-fill'), fillOpacity: 1, dashArray: '' }
    const tonos = tonosMapa.map(color)
    const cortes = capa.cortes
    const contornoParcial = color('--text')
    return {
      acento: color('--accent'),
      halo: color('--surface'),
      provincia: color('--province-border'),
      municipio: (feature?: Feature) => {
        if (!feature?.properties) return base
        const codigo = String(feature.properties.cod_ine).padStart(5, '0')
        const fila = puntuaciones.get(codigo)
        if (!cortes) return base
        const nota = notaDeMapa(fila, capa.dimension)
        const valor = capa.dimension ? nota?.valor : indicadores?.municipios[codigo]?.[capa.id]?.valor
        if (valor === undefined) return base
        const relleno = { ...base, fillColor: tonos[tramoMapa(valor, cortes)] }
        return nota?.parcial ? { ...relleno, dashArray: '3 2', color: contornoParcial, weight: 1 } : relleno
      },
    }
  }, [capa, indicadores, puntuaciones])

  const seleccionados = useMemo(() => {
    const codigos = new Set([codigoSeleccionado, ...codigosDelChat])
    return datos?.features.filter((item) =>
      codigos.has(String(item.properties.cod_ine).padStart(5, '0')),
    ) ?? []
  }, [datos, codigoSeleccionado, codigosDelChat])

  if (error) {
    return <p role="alert">No se pudieron cargar los municipios. Recarga la página para volver a intentarlo.</p>
  }

  if (!datos) return <p role="status">Cargando municipios de España.</p>

  const features = datos.features
  function dibujar(canarias: boolean) {
    const zona: Contornos = {
      type: 'FeatureCollection',
      features: features.filter((municipio) => {
        const provincia = String(municipio.properties.cod_provincia)
        const esCanarias = provincia === '35' || provincia === '38'
        return esCanarias === canarias
      }),
    }

    return (
      <GeoJSON
        data={zona}
        style={estilos.municipio}
        onEachFeature={(feature, capa) => {
          const municipio = feature.properties as DatosMunicipio
          const etiqueta = document.createElement('span')
          etiqueta.textContent = `${municipio.nombre} · ${municipio.provincia}`
          capa.bindTooltip(etiqueta, { sticky: true })

          capa.on('mouseover', () => {
            if (capa instanceof Path) {
              capa.setStyle({ fillOpacity: estilos.municipio(feature).fillOpacity * 0.7 })
            }
          })

          capa.on('mouseout', () => {
            if (capa instanceof Path) capa.setStyle({ fillOpacity: estilos.municipio(feature).fillOpacity })
          })

          capa.on('click', () => {
            onSeleccionar({
              cod_ine: String(municipio.cod_ine).padStart(5, '0'),
              nombre: municipio.nombre,
              provincia: municipio.provincia,
              lat: Number(municipio.lat),
              lon: Number(municipio.lon),
            })
          })
        }}
      />
    )
  }

  function dibujarCandidatos(canarias: boolean) {
    return candidatos?.map(({ posicion, provincia, ...item }) => {
      const esCanarias = ['35', '38'].includes(item.cod_ine.slice(0, 2))
      if (esCanarias !== canarias || item.lat === null || item.lon === null) return null
      return (
        <Marker key={item.cod_ine} position={[item.lat, item.lon]}
          title={item.nombre} alt={item.nombre}
          icon={divIcon({
            className: 'pin-candidato' + (item.cod_ine === codigoSeleccionado ? ' pin-candidato-activo' : ''),
            html: String(Number(posicion)), iconSize: [27, 27], iconAnchor: [13, 13],
          })}
          eventHandlers={{ click: () => onSeleccionar({ ...item, provincia: provincia ?? '' }) }}
        />
      )
    })
  }

  function dibujarSeleccion(canarias: boolean) {
    return seleccionados.map((seleccionado) => {
      const { cod_ine, cod_provincia, lat, lon } = seleccionado.properties
      if (['35', '38'].includes(String(cod_provincia)) !== canarias) return null
      const codigo = String(cod_ine).padStart(5, '0')
      return (
        <Fragment key={codigo}>
          <GeoJSON data={seleccionado}
            style={{ color: estilos.halo, fill: false, weight: 6, opacity: capa.cortes ? 1 : 0 }}
            interactive={false} />
          <GeoJSON data={seleccionado}
            style={{ color: estilos.acento, fillColor: estilos.acento, fillOpacity: capa.cortes ? 0 : 0.65, weight: 3 }}
            interactive={false} />
          {codigosDelChat.includes(codigo) && lat != null && lon != null && (
            <CircleMarker center={[Number(lat), Number(lon)]} radius={6}
              pathOptions={{ color: estilos.halo, fillColor: estilos.acento, fillOpacity: 1, weight: 2 }}
              interactive={false} />
          )}
        </Fragment>
      )
    })
  }

  function dibujarLimitesProvincia(canarias: boolean) {
    if (!limitesProvincia) return null

    const codigosCanarias = new Set(['35', '38'])
    const limites = limitesProvincia.features.filter((limite) =>
      limite.properties.cod_provincias.some((codigo) => codigosCanarias.has(codigo)) === canarias,
    )

    if (limites.length === 0) return null

    const zona: LimitesProvincia = { type: 'FeatureCollection', features: limites }
    return (
      <>
        <GeoJSON
          data={zona}
          style={{ color: estilos.halo, weight: 3.6, fill: false }}
          interactive={false}
        />
        <GeoJSON
          data={zona}
          style={{ color: estilos.provincia, weight: 1.5, fill: false }}
          interactive={false}
        />
      </>
    )
  }

  return (
    <div>
      <div className="mapa-marco">
        <MapContainer
          ref={mapaPrincipal}
          bounds={encuadrePrincipal}
          zoomSnap={0.1}
          className="mapa-municipios mapa-principal"
          scrollWheelZoom={false}
          maxZoom={13}
          zoomControl={false}
          attributionControl={false}
          preferCanvas
        >
          <ReencuadrarMapaPrincipal />
          <ZoomConCtrlYRueda />
          <ZoomControl position="topright" zoomInTitle="Acercar mapa" zoomOutTitle="Alejar mapa" />
          {dibujar(false)}
          {dibujarLimitesProvincia(false)}
          {dibujarSeleccion(false)}
          {dibujarCandidatos(false)}
        </MapContainer>

        <button type="button" className="mapa-vista-general" onClick={volverAVistaGeneral}>
          <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5" />
            <circle cx="12" cy="12" r="3" />
          </svg>
          Vista general
        </button>

        <p className="mapa-ayuda-zoom">Usa Ctrl + rueda para acercar o alejar.</p>

        <div className="mapa-canarias">
          <MapContainer
            ref={mapaCanarias}
            bounds={encuadreCanarias}
            zoomSnap={0.1}
            className="mapa-municipios mapa-islas"
            scrollWheelZoom={false}
            maxZoom={13}
            zoomControl={false}
            attributionControl={false}
            preferCanvas
          >
            <ZoomConCtrlYRueda />
            <ZoomControl position="topright" zoomInTitle="Acercar mapa" zoomOutTitle="Alejar mapa" />
            {dibujar(true)}
            {dibujarLimitesProvincia(true)}
            {dibujarSeleccion(true)}
            {dibujarCandidatos(true)}
          </MapContainer>
        </div>
      </div>

    </div>
  )
}
