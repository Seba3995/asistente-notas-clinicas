# Datos de EST-01

La prueba de concepto usa exclusivamente datos ficticios. El paquete incluye identificadores inventados para comprobar su enmascaramiento.

| Directorio | Contenido |
| --- | --- |
| `01_raw/` | 60 notas ficticias, etiquetas de evaluación para 30 notas, el protocolo, los ejemplos de aceptación y el archivo `LEEME.txt` del paquete. |
| `02_interim/` | Trazas de auditoría con conteos, posiciones y huellas de las fuentes. |
| `03_processed/` | `notas_desarrollo.csv` y `notas_evaluacion.csv` (filas aprobadas por el enmascarador), más `notas_robustez_est01.csv` (30 notas sintéticas de estrés basadas en CWLC, Dunstan et al., Zenodo 7555181). |
| `reference/` | Documentación y catálogos de referencia N.º 231 para sexo biológico y tipo de identificador. |

Conservar los archivos de `01_raw/` tal como se distribuyeron. Los directorios `01_raw/`, `02_interim/` y `03_processed/` se versionan intencionalmente y deben quedar fuera del despliegue a producción.

El ETL usa las claves de `etiquetas.csv` para separar los lotes. Las clases de referencia se usan para calcular métricas después de generar las predicciones. Los experimentos de desarrollo de M0, M1 y M2 consumen el CSV protegido de desarrollo.
