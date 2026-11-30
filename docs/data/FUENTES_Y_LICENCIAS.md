# Fuentes y condiciones de uso

Este documento recoge de dónde sale cada dato de SiteWise y bajo qué condiciones se puede reutilizar. Se comprobó el **30 de noviembre de 2026** en las páginas oficiales de cada organismo. Es un resumen de trabajo, no asesoramiento jurídico: si el proyecto pasa de un uso académico a uno comercial, hay que releer las condiciones originales (enlazadas abajo) antes de publicar.

Cada condición lleva uno de estos estados:

- **Comprobado**: la página oficial dice lo que se cita.
- **Pendiente**: no se pudo leer la página que lo confirma. No se da por bueno.

## Lo que hay que citar

Quien use la aplicación, la memoria o los datos debería incluir una nota de fuentes con, como mínimo:

| Organismo | Texto que piden o piden en esencia |
|---|---|
| INE | «Elaboración propia con datos extraídos del sitio web del INE: www.ine.es» (si los datos se muestran sin modificar: «Fuente: Sitio web del INE: www.ine.es») y la fecha de la última actualización |
| MITECO (zonas inundables) | «Fuente: «© Ministerio para la Transición Ecológica y el Reto Demográfico»» |
| MITECO (resto de datos) | Citar la fuente; conservar la fecha de actualización de los metadatos; no sugerir que el ministerio apoya el uso |
| Copernicus / JRC | «Contains modified Copernicus Emergency Management Service information 2026» (los datos se agregan, es decir, se modifican; ver nota sobre el año) |
| Eurostat / GISCO | «© EuroGeographics para los límites administrativos» |
| Global Wind Atlas | Licencia CC BY 4.0: citar al autor; el texto exacto de la cita no figura en la ficha consultada |
| EGIF (vía datos.gob.es) | Licencia CC BY 4.0: citar al autor |

## Fuentes por versión

| Versión | Fuente | Indicadores | Condiciones | Estado |
|---|---|---|---|---|
| v01 | INE (códigos de municipio, población) | población 2024 y 2025, variación, densidad | CC BY 4.0; solo para contenido cuya fuente original sea el INE; citar y mencionar la fecha | Comprobado |
| v01 | Ministerio para la Transformación Digital (cobertura de banda ancha) | cobertura de fibra y de 100 Mbps, entre otras | La nota legal de digital.gob.es no se pudo leer entera | Pendiente |
| v01 | MITECO / GECOS (TIEPI y NIEPI) | calidad del suministro eléctrico provincial | Se aloja en `energia.serviciosmin.gob.es`, no en miteco.gob.es. Es probable que valga el aviso general, pero no se comprobó | Pendiente |
| v01 | MITECO / EGIF (2006-2015) | siniestros y superficie forestal afectada | Catálogo datos.gob.es: CC BY 4.0. La página de MITECO no declara licencia propia y remite a su aviso legal | Comprobado |
| v01 | MITECO / DGA (CNIH) | eventos de inundación con daños | Aviso legal general de MITECO | Comprobado (aviso general) |
| v01 | Eurostat / GISCO (LAU 2024) | polígonos, área y punto interior | Reglas generales de descarga de GISCO: uso no comercial y aviso de EuroGeographics. La página de LAU remite a esas reglas y no se pudo confirmar si añade algo | Pendiente (ver nota) |
| v02 | Comisión Europea / JRC (irradiación) | irradiación GHI | No se consultó | Pendiente |
| v02 | WRI, Aqueduct 4.0 | estrés y agotamiento hídrico | La ficha dice «Creative Commons» sin indicar versión ni texto de cita | Pendiente (versión) |
| v02 | ADIF / PISERVI | distancia a terminales de mercancías | No se consultó | Pendiente |
| v02 | Ministerio de Transportes / HERMES | distancia a autovías y autopistas | No se consultó | Pendiente |
| v02 | IGN / CNIG (mapa de suelo industrial) | superficie industrial cartografiada | Orden FOM/2807/2015; licencia de uso «compatible con CC-BY 4.0». El texto exacto de la atribución está en el documento de licencia, que no se leyó | Pendiente (atribución) |
| v03 | SEPE (paro por municipio) | paro por sector, total y variación | No se encontró página con condiciones de reutilización | Pendiente |
| v03 | Global Wind Atlas | viento medio a 100 m | Ficha del catálogo de datos del Banco Mundial: CC BY 4.0 | Comprobado |
| v03 | MITECO (masas de agua subterránea) | masas en mal estado cuantitativo y químico | Aviso legal general de MITECO | Comprobado (aviso general) |
| v04 | Civio (todos los incendios forestales, 2002-2021) | incendios, frecuencia y superficie de origen | Los datos proceden de la EGIF. La página del conjunto no se pudo abrir; en el pie del sitio de Civio aparece «CC BY-SA 3.0» sin vincularla a este conjunto | Pendiente |
| v04 | JRC / Copernicus (peligrosidad fluvial T10 y T100) | superficie inundable y profundidad modeladas | Licencia «CEMS-FLOODS datasets licence (rev. 1)» de Copernicus, ver detalle. No se pudo confirmar que el DOI del conjunto usado esté bajo esa licencia | Pendiente (DOI) |
| v04 | MITECO / SNCZI (zonas inundables T100) | superficie intersectada | Uso libre y gratuito citando «© Ministerio para la Transición Ecológica y el Reto Demográfico» | Comprobado |

## Detalle por organismo

### INE

Licencia general CC BY 4.0, que autoriza obras derivadas y uso comercial citando al INE. Se aplica solo a lo que el INE ha producido; si una página incluye datos de otro origen, hay que mirar la fuente original. No se puede sugerir que el INE patrocina el uso. Quedan fuera el diseño del sitio, su código y los logotipos. La página muestra además una mención CC BY-SA 4.0 en el pie; el cuerpo del texto indica CC BY 4.0 y es lo que aquí se recoge.

Condiciones: [Aviso legal del INE](https://ine.es/dyngs/AYU/index.htm?cid=125).

### MITECO

El aviso legal del ministerio no nombra una licencia. Permite usar la información total o parcialmente sin autorización expresa, siempre que se cite la fuente. Excluye los contenidos sobre los que terceros tengan derechos de propiedad intelectual o industrial, pide conservar los metadatos con la fecha de actualización y prohíbe sugerir que el ministerio participa o apoya el uso. Se apoya en la Ley 37/2007 de reutilización de la información del sector público.

La página de zonas inundables añade condiciones propias para la capa T100: uso libre y gratuito mencionando al ministerio como autor y propietario, con la fórmula «Fuente: «© Ministerio para la Transición Ecológica y el Reto Demográfico»».

Condiciones: [Aviso legal de MITECO](https://www.miteco.gob.es/es/atencion-al-ciudadano/aviso-legal.html) y [zonas inundables](https://www.miteco.gob.es/en/cartografia-y-sig/ide/descargas/agua/zi-lamina.html).

**Fecha de los datos.** Esa página indica 01/06/2026 como fecha de actualización de las capas de Península y Baleares y de Canarias. Los archivos que usa el notebook 01A llevan en su nombre 20260727 (Península y Baleares) y 20231218 (Canarias). No coinciden, y el registro de indicadores recoge las fechas de los nombres de archivo. Conviene que quien descargó los datos confirme la versión.

### EGIF y Civio

La Estadística General de Incendios Forestales la elabora el ministerio con los partes de las comunidades autónomas. En datos.gob.es figura con licencia CC BY 4.0. La página de MITECO donde se descargan los datos no declara licencia y remite al aviso legal.

Civio publica una versión depurada, que usa la v04. Su página de metodología explica que parte de los datos de la EGIF, que Civio los obtiene mediante solicitudes de acceso a la información pública y que convierte coordenadas y tiempos. No se pudo leer la ficha del conjunto de datos y no consta cuál es su licencia. El pie del sitio de Civio muestra «CC BY-SA 3.0», pero no se puede afirmar que se refiera a este conjunto. Si fuera el caso, exige compartir las obras derivadas con la misma licencia.

Condiciones: [metodología de Civio](https://civio.es/en/environment/spain-in-flames-methodology/) y [ficha de la EGIF en datos.gob.es](https://datos.gob.es/catalogo/e05068001-estadistica-general-de-incendios-forestales).

### Copernicus / JRC (inundación fluvial)

La licencia comprobada es la **CEMS-FLOODS datasets licence (rev. 1)**. Permite reproducir, distribuir, comunicar, adaptar y combinar los datos, con estas condiciones: indicar la fuente («Generated using Copernicus Emergency Management Service information [año]») y, si se modifican, usar «Contains modified Copernicus Emergency Management Service information [año]». Los datos son solo informativos, no constituyen un aviso de inundación, se ofrecen sin garantías y pueden contener errores. La Unión Europea mantiene la propiedad intelectual.

El año de la nota no está definido en lo consultado. En el borrador se usa 2026, el de la copia aportada, hasta confirmarlo.

**Lo que no se pudo confirmar:** el notebook enlaza el DOI [10.2905/JRC.WPE5YRR](https://doi.org/10.2905/JRC.WPE5YRR) y los archivos se llaman `Europe_RP10_filled_depth.tif` y `Europe_RP100_filled_depth.tif`. La página del DOI y la ficha del JRC no se pudieron abrir, así que no está comprobado que ese conjunto esté bajo la licencia CEMS-FLOODS. Hasta entonces se trata como pendiente.

Condiciones: [CEMS-FLOODS licence](https://ewds.climate.copernicus.eu/licences/cems-floods).

### Eurostat / GISCO

Las reglas generales de descarga de GISCO conceden un derecho no exclusivo e intransferible de uso y tratamiento, **solo con fines no comerciales**, y exigen mostrar el aviso de EuroGeographics en publicaciones: «© EuroGeographics para los límites administrativos». Para uso comercial remiten a EuroGeographics. La página de las unidades administrativas locales (LAU) dice que hay reglas de descarga específicas y remite a otra página que no se pudo leer; no se ha podido confirmar que sean distintas de las generales.

**Por qué importa:** es la única fuente del paquete que, tal como se ha leído, limita el uso comercial. Los límites municipales sostienen toda la base de datos.

Condiciones: [GISCO, unidades administrativas](https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units).

### Global Wind Atlas

La ficha del catálogo de datos del Banco Mundial indica «Creative Commons Attribution 4.0». No da el texto exacto de la cita. No se comprobaron las condiciones de la propia web del Global Wind Atlas.

Ficha: [catálogo del Banco Mundial](https://datacatalog.worldbank.org/search/dataset/0038957).

### WRI Aqueduct 4.0

La ficha indica «Creative Commons» sin versión (por ejemplo, CC BY 4.0) ni texto de cita. Su nota técnica es «Aqueduct 4.0: Updated Decision-Relevant Global Water Risk Indicators» (<https://doi.org/10.46830/writn.23.00061>).

Ficha: [WRI Aqueduct 4.0](https://wri.org/data/aqueduct-global-maps-40-data).

### IGN / CNIG

El uso de los datos del IGN se rige por la Orden FOM/2807/2015, cuyas condiciones se concretan en una licencia «compatible con CC-BY 4.0». La atribución exacta figura en ese documento, que no se leyó.

Condiciones: [política de datos del IGN](https://www.ign.es/web/politica-datos).

## Pendientes de confirmar

1. Licencia del conjunto de Civio, en la ficha de datos.civio.es.
2. DOI JRC.WPE5YRR: que corresponde al conjunto de profundidades de inundación usado y que está bajo la licencia CEMS-FLOODS. Y el año de la nota de atribución.
3. Versión real de las capas de zonas inundables de MITECO (01/06/2026 en la web, 20260727 y 20231218 en los nombres de archivo).
4. Reglas de GISCO específicas para LAU y si el proyecto prevé uso comercial.
5. Fuentes no consultadas: JRC irradiación, ADIF/PISERVI, Ministerio de Transportes/HERMES, SEPE, Ministerio para la Transformación Digital.
6. Versión de la licencia de WRI Aqueduct y atribución exacta de IGN/CNIG.

Cuando se cierre un punto, se cambia su estado a **Comprobado** en la tabla y se quita de esta lista.
