# Dataverse Migration Tools

Este repositorio recopila los scripts para la migración de datos para la integración de los catálogos del Instituto en una instancia de Dataverse 6.10.

## Estructura del repositorio
El repositorio se estructura de la siguiente manera:
- **Ingesta:** Scripts necesarios para la conexión a los catálogos originales y la lectura e importación de sus datos.
- **Formateo:** Scripts para la recepción de los datos en sus formatos originales, simplificación de estructuras y su transformación a diccionarios de python.
- **Mapeo:**  Scripts para mapear los metadatos originales de cada catálogo a los metadatos establecidos para la instancia de de dataverse 6.10.1.
- **Operaciones:** Scripts de creación de los datasets, carga de sus metadatos en formato JSON, archivos y configuraciones.
- **Utilitarios:** Funciones y módulos auxiliares reutilizables.
- **Logs:** Directorio para el almacenamiento de logs.

## Pre-requisitos

### Ambiente virtual
Para correr los scripts de este repositorio es necesario generar un ambiente virtual de python:
```sh
python3 -m venv .venv
```

> Nota: Es posible cambiar el nombre del ambiente si se prefiere. En caso de que lo haga, ubique el ambiente fuera de la carpeta del repositorio o agregue el nombre del ambiente al archivo .gitignore para evitar versionarlo por error.

Actívelo con:
```sh
# En Linux
. .venv/bin/activate

# En Windows
.\.venv\Scripts\Activate.ps1
```

Instale las librerías necesarias con:
```sh
pip install -r requirements.txt
```

### Archivo de configuración
Se tiene un archivo de variables de ambiente [env.example](/env.example):
```sh
    # Biocultural
    BIOCULTURAL_ORIGIN_URL="http://dataverse.localhost" # URL de la instancia de BioCultural de origen (de donde se descargarán los datos - sin slash al final)
    BIOCULTURAL_ORIGIN_API_TOKEN="" # Token de usuario administrador de la instancia de BioCultural de origen
    BIOCULTURAL_DATA_DIR="data/biocultural" # Ruta relativa donde se almacenarán los datos ingestados de Biocultural
    BIOCULTURAL_VOCABULARIES_PATH="/ruta/a/MigracionBiocultural.xlsx" # Ruta absoluta al libro de equivalencias de vocabularios de BioCultural (necesario para el mapeo)

    # Ceiba
    CEIBA_ORIGIN_PATH="/ruta/a/carpeta/resources" # Ruta absoluta a la carpeta con los recursos (datadir/resources)
    CEIBA_DATA_DIR="data/ceiba" # Ruta relativa donde se almacenarán los datos ingestados de Ceiba
    
    # Geonetwork
    GN_URL=https://geonetwork.humboldt.org.co/geonetwork/srv
    GN_USER= # Nombre de usuario administrador
    GN_PASSWORD= # Contraseña de usuario administrador
    GN_DATA_DIR="" # Ruta relativa donde se almacenarán los datos ingestados de Geonetwork

    # General
    METADATA_DIR="raw" # Nombre de la carpeta padre donde se almacenarán los metadatos ingestados de los catálogos
    FILES_DIR="files"  # Nombre de la carpeta padre donde se almacenarán los archivos ingestados de los catálogos

    INVENTORY_PATH="/ruta/inventario/i2d" # Ruta absoluta al inventario I2D (INVENTARIO_RECURSOS_I2D.xlsx)
    TSV_FILES_PATH="/ruta/a/metadata_dataverse" # Ruta a la carpeta que contiene a los TSV de los bloques de metadatos institucionales.

    # Target - Dataverse 6.10.1 Instance
    DV_TARGET_URL= "http://dataverse.localhost" # URL de la instancia final de Dataverse
    DV_TARGET_API_TOKEN="" # Token de usuario administrador de instancia final de Dataverse
    PREFIX_DOI="doi:10.21068" # Prefijo institucional
    DV_SOCIOECOLOGICO_ALIAS="biocultural" # Alias del dataverso de datos socioecológicos
    DV_BIOLOGICO_ALIAS="biologico" # Alias del dataverso de datos biológicos
    DV_GEOGRAFICO_ALIAS="geog" # Alias del dataverso de datos geográficos
```

> Nota: Los archivos `INVENTARIO_RECURSOS_I2D.xlsx` Y `MigracionBiocultural.xlsx` contienen datos sensibles por lo que **no son publicados en este repositorio** y deberá solicitarlos directamente. Los archivos tsv institucionales actualizados (`TSV_FILES_PATH`) pueden ser encontrados en [este repositorio.](https://github.com/PEM-Humboldt/integracion-metadatos/tree/master/dataverse_implementation/metadatablocks)

Genere su archivo `.env` copiando el `env.example`:
```sh
cp env.example .env
```

## 1. Ingesta de datos

Para los tres catálogos, se realiza un proceso de ingesta y formateo de los metadatos, lo que implica transformarlos de sus formatos originales a diccionarios de python.

### Biocultural
Para ingestar los metadatos y archivos de todos los recursos de BioCultural, ejecute el script [biocultural_ingest.py](/src/ingest/biocultural_ingest.py):
```sh
python3 -m src.ingest.biocultural_ingest
```

Los metadatos se almacenarán en la ruta establecida en el atributo `BIOCULTURAL_DATA_DIR/METADATA_DIR` del [.env](env.example).
Los archivos se almacenarán en la ruta establecida en el atributo `BIOCULTURAL_DATA_DIR/FILES_DIR` del [.env](env.example).

La estructura final se verá así:
- Carpeta `collections`: Almacena un json para cada uno de los dataversos existentes, con información de sus datasets y dataversos hijos.
- Carpeta `files`: Almacena los archivos de cada versión de cada dataset en subcarpetas nombradas como `[IDENTIFICADOR_DOI] / [IDENTIFICADOR_DOI]-[VERSIÓN]`
- Carpeta `metadatablocks`: Almacena un json por cada bloque de metadatos existente en la instancia de origen.
- Carpeta `raw`: Almacena los metadatos de cada versión de cada dataset en jsons nombrados como `[IDENTIFICADOR_DOI]-[VERSIÓN].json`
- Archivo `inventory.csv`: Genera un inventario de todos los datasets presentes en la instancia.
- Archivo `version.json`: Almacena un resumen de la versión de la instancia de BioCultural.

### Ceiba
Para ingestar todos los metadatos y archivos de todos los recursos de Ceiba ejecute el script [ceiba_ingest.py](/src/ingest/ceiba_ingest.py):
```sh
python3 -m src.ingest.ceiba_ingest
```

Los metadatos se almacenarán en la ruta establecida en el atributo `CEIBA_DATA_DIR/METADATA_DIR` del [.env](env.example).
Los archivos se almacenarán en la ruta establecida en el atributo `CEIBA_DATA_DIR/FILES_DIR` del [.env](env.example).

En la ruta donde se almacenen los metadatos (`CEIBA_DATA_DIR/METADATA_DIR`) se creará una carpeta para cada recurso. Dentro de cada directorio, se almacenará:
- `files.json` para la ruta absoluta de los archivos del recurso.
- `resource_metadata.json` que contiene la data del `eml.xml` de la última versión disponible, unido con la data registrada en `resources.xml`.

### GeoNetwork
Para obtener todos los metadatos y las referencias de los archivos adjuntos a cada uno de los recursos de GeoNetwork, ejecute el script [geonetwork_ingest.py](/src/ingest/geonetwork_ingest.py):
```sh
python3 -m src.ingest.geonetwork_ingest
```

> Nota: Tenga presente que GeoNetwork maneja más de 6000 recursos. La ejecución completa del script puede tomar varios minutos. Si desea hacer una prueba controlada, puede descomentar la línea 207 del script `geonetwork_ingest.py`

Los metadatos se almacenarán en la ruta establecida en el atributo `GN_DATA_DIR` del [.env](env.example).

La estructura final tras la ingesta se verá así:
- Carpeta `attachements`: Almacena un JSON para cada recurso en donde se referencian los archivos adjuntos a cada recurso con su url, tamaño y tipo de adjunto. Usa el ID del recurso como nombre de archivo (`[ID].json`) 
- Carpeta `inventory`: Contiene un inventario de metadatos generales para cada uno de los recursos ingestados (`inventory.csv`). Adicionalmente, escribe múltiples JSONs con el resumen de los archivos, generando un nuevo JSON cada 100 registros.
- Carpeta `sharing`: Almacena un JSON por cada recurso, usando su ID como nombre de archivo (`[ID].json`). Dentro se referencian los privilegios de cada recurso.
- Carpeta `xml`: Almacena un JSON por cada recurso, usando su ID como nombre de archivo (`[ID].json`). Dentro se almacenan los metadatos completos de cada recurso.
- `groups.json`: Grupos de GeoNetwork
- `site.json`: Información de la instancia de GeoNetwork

## 2. Mapeo de datos

Para ejecutar el mapeo de los datos es necesario agregar la siguiente variable de ambiente (en caso de no tenerla):
```
TSV_FILES_PATH= # Ruta absoluta a los archivos TSV de los bloques de metadatos institucionales. Puede encontrarlos en 
```

El proceso de mapeo transforma los metadatos originales ingestados a registros de versión de Dataverse 6.10.1.

### BioCultural

Para ejecutar el mapeo de los recursos de BioCultural, agregue la siguiente variable de ambiente:
```
VOCABULARIES_PATH= # Ruta absoluta al archivo excel de migración, donde esté la hoja "vocabularies" con el mapeo de vocabularios (`MigracionBiocultural.xlsx`)
```
> Nota: El excel `MigracionBiocultural.xlsx` contiene datos de nombres de personas y convenios. Por eso **no se publica en este repositorio** y debe ser solicitado.

Una vez haya finalizado de ejecutar la ingesta, ejecute el script de mapeo con:
```sh
python3 -m src.mapeo.biocultural_mapping
```

El script lee la ingesta de `BIOCULTURAL_DATA_DIR/METADATA_DIR` y el inventario de la I2D (`INVENTORY_PATH`, hoja `socioecologico`, hoja `proyectos_macro`, hoja `vocabularies`), así como los archivos `.tsv` almacenados en `TSV_PATH` para cruzar y generar el mapeo de los datos. 

Los datos finales se podrán encontrar en la ruta `BIOCULTURAL_DATA_DIR/final_mapped`. Se generará un directorio para cada recurso nombrado como `[DOI]` y dentro, un json para cada versión de nombre `[DOI]-<version>.json`. Adicionalmente, se genera un archivo `curation.csv` con los valores que el mapeo deja fuera o completa con un valor de respaldo, uno por fila (`campo`, `error`), para la fase de curación después de la carga. 

Los archivos no sufren ninguna modificación.

### Ceiba

Para convertir la ingesta de Ceiba en registros de Dataverse ejecute el script [ceiba_metadata_mapping.py](/src/mapeo/ceiba_metadata_mapping.py) después de la ingesta:
```sh
python3 -m src.mapeo.ceiba_metadata_mapping
```

El script lee la ingesta (`CEIBA_DATA_DIR`: `resource_metadata.json` de cada recurso e `inventory.csv`) y el inventario de la I2D (`INVENTORY_PATH`, hoja `Proyectos Macro`), aplica la tabla de correspondencia de Ceiba y comprueba cada registro frente a las definiciones de los bloques de metadatos (`TSV_FILES_PATH`, leídas por `load_dv_schemas()`). Solo se migra la última versión publicada de cada recurso como versión 1.0; los recursos nunca publicados no se migran. Las funciones están en [src/mapeo/ceiba/](/src/mapeo/ceiba): lectura de la ingesta (`ceiba_source.py`), personas y organizaciones (`ceiba_people.py`), campos de los cinco bloques (`ceiba_fields.py`) y archivos de datos (`ceiba_files.py`). La comprobación frente a los bloques y la construcción de los registros de versión usan los módulos de GeoNetwork (`src/mapeo/geonetwork/dataverse_check.py`, `dataverse_payload.py`).

Con la opción `--with-files`, el script copia también los archivos de datos del Darwin Core Archive de la última versión, como archivos de texto `.tsv` o `.csv`, en `CEIBA_DATA_DIR/FILES_DIR/<recurso>-1.0/`:
```sh
python3 -m src.mapeo.ceiba_metadata_mapping --with-files
```

Los resultados se almacenarán en la ruta `CEIBA_DATA_DIR`:
- Carpeta `final_mapped` (`METADATA_DIR`): un JSON por recurso migrado, nombrado como `[recurso]-1.0.json`, con la forma `{"metadataLanguage", "datasetVersion", "inventory_data"}`; con `--with-files`, `datasetVersion.files` describe los archivos de datos.
- `load_plan.csv`: una fila por registro: versión del IPT migrada, archivo de versión, si se publica después de la carga (`release` = `no` para los recursos privados del IPT, que se cargan como borradores), tipo de acceso y licencia; con `--with-files`, número de archivos, archivos restringidos y carpeta de los archivos.
- `version_dates.csv`: las fechas originales de la versión 1.0 de cada conjunto de datos (creación, primera publicación y última edición en Ceiba), para restituirlas después de la carga; columnas informativas para comparar (versión migrada, `pubDate`, año de la cita) y una fecha sugerida cuando el historial del IPT no tiene la primera versión. Las filas de los borradores (`draft` = `True`) no se aplican.
- `curation.csv`: los valores que el mapeo deja fuera o completa con un valor de respaldo, uno por fila (`resource`, `kind`, `field`, `value`, `note`), para la fase de curación después de la carga.
- `mapping_problems.json`: los registros que no pasan la comprobación frente a los bloques; no reciben registro de versión.

Las tablas que usa el mapeo (roles de personas, equivalencias de vocabularios, razones de restricción, autores de las citas) son tablas revisadas a mano que contienen datos de los recursos: nombres de personas y de convenios. Por eso **no se publican en este repositorio**: cada persona que ejecuta el mapeo las copia en [src/mapeo/ceiba/tablas](/src/mapeo/ceiba/tablas), donde git las ignora (regla `*.csv`). Su contenido, sus columnas y de dónde obtenerlas se describen en [tablas/README.md](/src/mapeo/ceiba/tablas/README.md). El script se detiene si falta alguna. Los autores se leen de `citation_authors.csv`: si se añaden recursos a Ceiba antes de la migración final, hay que añadir sus filas a esa tabla.

### GeoNetwork
Para convertir la cosecha de GeoNetwork en registros de versión de Dataverse ejecute el script [geonetwork_mapping.py](/src/mapeo/geonetwork_mapping.py) después de la ingesta:
```sh
python3 -m src.mapeo.geonetwork_mapping
```

El script lee la cosecha (`GN_DATA_DIR`) y el inventario de la I2D (`INVENTORY_PATH`, hoja `Geográfico`, unida por el «ID GeoNetwork»), aplica la tabla de correspondencia y comprueba cada registro frente a las definiciones de los bloques de metadatos (`TSV_FILES_PATH`, leídas por `load_dv_schemas()`). Solo se migran los registros de datos: no los servicios web (`hierarchyLevel` = `service`), cuyos puntos de acceso pasan a los conjuntos de datos que sirven, ni los registros de `tablas/excluded_records.csv`.

En la primera versión de la migración solo se transfieren los metadatos. Con la opción `--with-files`, el script prepara también los archivos de datos (adjuntos de GeoNetwork):
```sh
python3 -m src.mapeo.geonetwork_mapping --with-files
```

Los resultados se almacenarán en la ruta `GN_DATA_DIR`:
- Carpeta `raw` (`METADATA_DIR`): un JSON por registro migrado, nombrado como [UUID]-1.0.json, con la forma `{"metadataLanguage", "datasetVersion", "inventory_data"}`. Los registros de GeoNetwork no tienen DOI: cada uno será un conjunto de datos nuevo con una sola versión.
- `load_plan.csv`: una fila por registro: archivo de versión, si se publica después de la carga (`release` = `no` para los borradores), tipo de acceso y licencia; con `--with-files`, número de archivos, archivos restringidos y carpeta de los archivos.
- `version_dates.csv`: las fechas originales de cada versión (`createDate` y `changeDate` de GeoNetwork), para restituirlas después de la carga. Las filas de los borradores (`draft` = `True`) no se aplican.
- `mapping_problems.json`: los registros que no pasan la comprobación frente a los bloques; no reciben registro de versión.
- `files_to_download.csv` (solo con `--with-files`): los adjuntos por descargar, con su URL, tamaño y carpeta de destino.

Las tablas que usa el mapeo (correspondencia, variables de GeoNetwork, roles, organizaciones, personas, equivalencias, créditos, registros excluidos) son tablas revisadas a mano que contienen datos de los registros: nombres de personas, títulos, registros privados. Por eso **no se publican en este repositorio**: cada persona que ejecuta el mapeo las copia en [src/mapeo/geonetwork/tablas](/src/mapeo/geonetwork/tablas), donde git las ignora (regla `*.csv`). Su contenido, sus columnas y de dónde obtenerlas se describen en [tablas/README.md](/src/mapeo/geonetwork/tablas/README.md). El script se detiene si falta alguna. Un cambio de regla se hace en ellas o en las funciones de `src/mapeo/geonetwork/`.

## 3. Carga de datos

Antes de iniciar con la carga de los recursos, asegúrese tener acceso a la instancia target final de DV 6.10.1 (`DV_TARGET_URL`) y contar con un token de administrador (`DV_TARGET_API_TOKEN`). Si desea o necesita levantar una instancia local, siga las indicaciones del repositorio interno.

### Datos Socioecológicos

Para ejecutar la carga de datos socioecológicos (`BIOCULTURAL_DATA_DIR/final_mapped`) a la instancia de Dataverse 6.10.1, ejecute el siguiente comando:
```
python3 -m src.operaciones.carga.biocultural_migration
```

El proceso se realizará para cada dataset y para cada versión, cargando los archivos adjuntos para cada una directamente a un bucket S3. Tenga presente que, al tener que realizar múltiples publicaciones por dataset, el proceso total de carga puede tardar aproximadamente 4 horas (para 90 recursos).

#### Actualización de fechas

Luego de que la carga de archivos se haya realizado, algunas fechas asociadas a los datasets tendrán como valor la misma fecha en la que se hizo la migración.

**Ajustar fechas de versiones**

```sh
# Actualizar fechas de versiones de los datasets
python3 -m src.operaciones.carga.biocultural_update_dates
```

**Ajustar fechas de archivos**

```sh
# Guardar datos de archivos en dataverse
docker exec -it postgres psql -U dvnapp -d dvndb -qAtX -c "SELECT json_agg(t) FROM (SELECT id, createdate, modificationtime, publicationdate FROM dvobject WHERE dtype='DataFile') t;" -o /tmp/datafile_dates.json
docker cp postgres:/tmp/datafile_dates.json data/biocultural/
docker exec -it postgres rm /tmp/datafile_dates.json
# Actualizar fechas de los archivos adjuntos
python3 -m src.operaciones.carga.biocultural_update_file_dates
# Reindexar Solr
docker exec dataverse curl -X DELETE http://localhost:8080/api/admin/index/timestamps
docker exec dataverse curl http://localhost:8080/api/admin/index/continue
```

### Datos Biológicos

Para ejecutar la carga de datos biológicos (`CEIBA_DATA_DIR/final_mapped`) a la instancia de Dataverse 6.10.1, ejecute el siguiente comando:
```
python3 -m src.operaciones.carga.ceiba_migration
```

El proceso se realizará para cada recurso cargando y publicando únicamente su última versión pero marcándola como `1.0`. Los archivos adjuntos de cada recurso serán cargados directamente a un bucket S3.

### Datos Geográficos

Para ejecutar la carga de datos geográficos (`GN_DATA_DIR/METADATA_DIR`) a la instancia de Dataverse 6.10.1, ejecute el siguiente comando:
```
python3 -m src.operaciones.carga.geonetwork_migration
```

El proceso se realizará para cada recurso cargando y publicando únicamente su última versión pero marcándola como `1.0`. Los archivos adjuntos de cada recurso serán cargados directamente a un bucket S3 y a diferencia de los archivos de Ceiba y BioCultural, estos se transfieren directamente desde las URLs de GeoNetwork hacia el bucket, evitando usar el almacenamiento local de la máquina.

## Logs
Podrá encontrar los archivos de logs en la carpeta [logs](/src/logs/).
