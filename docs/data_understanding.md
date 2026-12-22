# Comprensión de los datos de EST-01

El planteamiento del problema y los resultados clave del README documentan la comprensión del negocio. En esta segunda fase de CRISP-DM se describen las fuentes, se comprueba su calidad y se acuerda qué debe preservar la preparación. [Planteamiento del problema](../README.md#problema) · [Guía de CRISP-DM de IBM](https://www.ibm.com/docs/en/spss-modeler/19.0.0?topic=understanding-data-overview)

## Fuentes y unidad de análisis

| Fuente | Contenido y uso |
| --- | --- |
| [Notas clínicas](../data/01_raw/notas_clinicas.csv) | 60 notas ficticias en español. Cada fila contiene `nota_id`, `paciente_id`, `medico_id`, dos códigos de referencia y el texto libre. La unidad que evalúa el asistente es una nota. |
| [Etiquetas](../data/01_raw/etiquetas.csv) | 30 filas unidas por `nota_id`. El perfil usa esa clave para separar los grupos. El resultado y las etiquetas por criterio se reservan para la evaluación. |
| [Protocolo EST-01](../data/01_raw/criterios_EST-01.md) y [ejemplos de aceptación](../data/01_raw/ejemplos_aceptacion.json) | Reglas del estudio ficticio, fecha de referencia del 16 de diciembre de 2026 y dos casos de comportamiento esperado que ya divulga el desafío. |
| [Catálogos N.º 231](../data/reference/CODIGOS_N231.md) | Validan el tipo de identificador y el sexo biológico. Se leen como CSV con punto y coma. Los archivos de notas y etiquetas usan comas. |

## Perfil observado

| Comprobación | Resultado | Consecuencia |
| --- | --- | --- |
| Volumen y completitud | 60 notas de 60 pacientes y 6 médicos. Los 6 campos de entrada tienen 0 valores vacíos. | La nota trae texto, pero un criterio clínico todavía puede quedar sin información. |
| Claves y catálogos | 0 claves de nota duplicadas. Las 30 claves de evaluación son únicas y tienen nota. Los códigos de las 60 notas existen en los catálogos. | Se puede identificar cada nota y comprobar su pertenencia al conjunto reservado. |
| Separación | 30 notas para desarrollo y 30 reservadas. Comparten 0 pacientes y 0 textos idénticos después de unificar espacios y mayúsculas para la comparación. | Se conserva la partición del paquete. El recuento de igualdad de texto deja abierta la posibilidad de similitudes entre plantillas. |
| Longitud por espacios | En el conjunto completo, 80 a 103 palabras, con mediana de 88. En desarrollo, 84 a 102, con mediana de 88. | El conjunto cubre notas breves. Las notas más largas y las variantes de redacción requieren casos adicionales. |
| Fecha y cobertura | Las notas carecen de una columna de fecha de consulta. La distribución de referencia declarada en el paquete es 10 candidatos, 14 no candidatos y 6 casos para revisión. | La antigüedad del diagnóstico y la ventana de participación se interpretarán con la fecha del protocolo. La distribución documentada corresponde al conjunto ficticio. |

El proveedor incluyó 10 notas con identificadores inventados para comprobar el enmascaramiento. Este perfil mide estructura e integridad. La detección y la ausencia de fugas se comprobarán con el proceso de preparación y los casos de aceptación. Los recuentos tampoco establecen el rendimiento clínico o el beneficio sobre el tiempo del médico.

## Decisiones para la preparación

1. Explorar y ajustar la preparación con las 30 notas sin etiqueta. Aplicar el mismo enmascarador fijado a las 60 notas y conservar la reserva de las 30 etiquetadas para la evaluación. Declarar por separado los dos casos cuyo resultado ya divulga el desafío.
2. Mantener la nota original en el entorno local para comprobar las citas. Enmascarar nombres, teléfonos, correos y RUT antes de extraer antecedentes, incluso si el RUT tiene un dígito verificador inválido. Verificar que los fragmentos de evidencia sean literales, pertinentes y libres de identificadores antes de incorporarlos a una salida.
3. Entregar al extractor el texto protegido y los metadatos clínicos que requiera el protocolo. Los IDs de nota, paciente y médico quedan fuera de esa entrada. La aplicación podrá usar las claves por separado para enlazar la evaluación o construir el aviso con el código del paciente.
4. Preservar unidades, decimales, fechas, negaciones y distinciones temporales. La preparación conservará la evidencia necesaria para distinguir un dato faltante, como una HbA1c ausente, de una exclusión confirmada, como el uso actual de insulina.
5. Mantener el texto en memoria durante la preparación. Exportar las notas aprobadas a un CSV protegido por partición y registrar ambas huellas en la auditoría. [Salida de preparación](data_preparation.md)
6. Si queda un posible identificador sin resolver, detener el procesamiento de esa nota y enviarla a revisión local antes de cualquier extracción o envío.

## Reproducir el perfil

Desde la raíz del repositorio, ejecutar con Python 3.12.4 y uv.

```powershell
uv run --locked python experiments/01_comprension_datos.py
```

Para ejecutarlo por celdas `# %%` en VS Code, selecciona el intérprete de `.venv` y ejecuta las celdas en orden. La última llama a `main()` e imprime el perfil. La sesión puede partir desde la raíz o desde `experiments/`.

El script informa conteos y huellas de las fuentes. Devuelve un código distinto de cero si falla el esquema, la integridad o la separación de los conjuntos. Matplotlib pertenece al grupo de dependencias de experimentación, fijado en `uv.lock` para uv y Docker. [Uso de uv en Docker](https://docs.astral.sh/uv/guides/integration/docker/)

Cada corrida guarda el perfil agregado y el estado de integridad en un JSON nuevo en `data/02_interim/auditoria/`. El PNG se actualiza con la corrida más reciente. El panel derecho agrupa la longitud de las notas de desarrollo en intervalos de cinco palabras.

![Reparto de las notas y distribución de longitud en desarrollo](../reports/01_comprension_datos.png)

### Docker

Los datos fuente se montan en solo lectura. La auditoría y las figuras se escriben en sus carpetas de salida. En PowerShell, ejecutar desde la raíz.

```powershell
docker build -t est01-datos:local .
New-Item -ItemType Directory -Force data/02_interim/auditoria,reports | Out-Null
$fuentes = "type=bind,source=$((Get-Location).Path)/data,target=/app/data,readonly"
$auditoria = "type=bind,source=$((Get-Location).Path)/data/02_interim/auditoria,target=/app/data/02_interim/auditoria"
$figuras = "type=bind,source=$((Get-Location).Path)/reports,target=/app/reports"
docker run --rm --network none --mount $fuentes --mount $auditoria --mount $figuras est01-datos:local
```

La ejecución de referencia con uv 0.13.5 y la del contenedor devolvieron el mismo perfil agregado, incluidas las cuatro huellas de las fuentes.
