# Datos de EST-01

La prueba de concepto usa exclusivamente datos ficticios. El paquete incluye identificadores inventados para comprobar su enmascaramiento.

| Directorio | Contenido |
| --- | --- |
| `01_raw/` | 60 notas ficticias, etiquetas de evaluación para 30 notas, el protocolo, los ejemplos de aceptación y el archivo `LEEME.txt` del paquete. |
| `02_interim/` | Reservado para transformaciones intermedias locales. |
| `03_processed/` | Reservado para resultados estructurados locales. |
| `reference/` | Documentación y catálogos de referencia N.º 231 para sexo biológico y tipo de identificador. |

Conservar los archivos de `01_raw/` tal como se distribuyeron. Los directorios `01_raw/`, `02_interim/` y `03_processed/` se versionan intencionalmente y deben quedar fuera del despliegue a producción.

Usar `etiquetas.csv` para la evaluación. Mantener las etiquetas fuera de la inferencia. Proteger los datos personales ficticios antes de la extracción o inferencia.
