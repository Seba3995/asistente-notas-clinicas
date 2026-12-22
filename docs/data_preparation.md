# Preparación de datos para EST-01

El mini ETL de `experiments/` aplica el mismo enmascarador local a las 60 notas ficticias. Las filas aprobadas se guardan por separado en [notas_desarrollo.csv](../data/03_processed/notas_desarrollo.csv) y [notas_evaluacion.csv](../data/03_processed/notas_evaluacion.csv). Los modelos reciben el texto protegido y el código de sexo biológico. La columna `registro_csv` permite localizar la fila del CSV original para auditar la evidencia en local.

| Resultado | Qué devuelve la preparación |
| --- | --- |
| Nota preparada | Texto con máscaras de igual longitud, código de sexo biológico cuando es válido y número de fragmentos cubiertos. Las reglas cubren correos, teléfonos, RUT con forma reconocible, códigos internos y nombres respaldados por un rótulo explícito. |
| Revisión local | Solo las categorías que motivaron el bloqueo. El operador consulta la nota original en el entorno local antes de cualquier extracción o envío. |

Las máscaras mantienen los índices por carácter del texto original. Para recuperar evidencia, `cita_literal` comprueba que el intervalo sea válido, que permanezca intacto y que coincida exactamente con el fragmento original. La pertinencia clínica de la cita se evaluará cuando se implemente la extracción.

## Formalización de los criterios

El protocolo original de EST-01 es la fuente de verdad. Sus criterios, umbrales y fecha de referencia se formalizan manualmente en una configuración versionada y validada con Pydantic. Así M0–M3 se comparan con las mismas reglas y se puede reproducir cada corrida. [Protocolo original](../data/01_raw/criterios_EST-01.md) · [Configuración estructurada](../config/protocol.json)

| Regla temporal | Fecha aplicable en EST-01 |
| --- | --- |
| Referencia del estudio | 16 de diciembre de 2026 |
| Diagnóstico de diabetes tipo 2 con al menos un año de antigüedad | Diagnóstico del 16 de diciembre de 2025 o anterior |
| Participación en otro estudio durante los últimos seis meses | Ventana del 16 de junio al 16 de diciembre de 2026, inclusive |

El ETL verifica la huella del protocolo original y registra la versión, las huellas de ambos archivos y las fechas de corte. Si cambia el documento fuente, se revisa y versiona la formalización antes de preparar otra corrida. La incorporación semiautomática de nuevos protocolos queda para una extensión futura.

## Reglas de negocio compartidas

[business_rules.json](../config/business_rules.json) registra las ocho reglas del Problema 3 y vincula cada criterio de aceptación, de CA1 a CA7, con las reglas que comprueba. Pydantic valida el catálogo y su vínculo con la versión de EST-01. La preparación guarda su versión y huella en la auditoría. M0 comprueba esa huella antes de procesar notas y el mismo contrato se aplica a M1–M3.

| Regla | Qué fija | Componente que la aplica |
| --- | --- | --- |
| R1 | Protocolo versionado con tres inclusiones, cuatro exclusiones y fecha de referencia. | Preparación y motor de elegibilidad |
| R2–R3 | Estado por criterio, evidencia cuando existe y cotejo literal con la nota original. | Extractor, motor de elegibilidad y verificación local |
| R4–R5 | Clasificación global, revisión ante datos insuficientes y cero descartes de candidatos etiquetados. | Motor de elegibilidad y evaluación reservada |
| R6 | Enmascarar nombres, teléfonos, correos y RUT antes de extraer. Proteger las salidas y los envíos externos. Derivar identificadores dudosos a revisión local. | Preparación, salidas y evaluación de privacidad |
| R7 | Aviso al tratante de hasta 60 palabras, identificación solo mediante `PAC-###` y criterios cumplidos y pendientes. Registrar si el médico vio, aceptó evaluar o descartó el aviso. El equipo científico confirma la elegibilidad. | Generación del aviso y registro de acciones |
| R8 | Evaluación de las 30 notas etiquetadas frente a M0 con F1 macro. Informar el costo por nota si se usa un servicio pagado. | Evaluación final y README |

Cada extractor entrega un objeto Pydantic `Hallazgos`. Para cada criterio puede entregar varios hallazgos, cada uno con `valor` e `intervalo` de evidencia. Una lista vacía indica que no se encontró evidencia. El motor compartido aplica los umbrales de `protocol.json` a esos valores.

| Tipo | Campo en `Hallazgos` | Valor extraído | Regla del protocolo |
| --- | --- | --- | --- |
| Inclusión | `edad` | Edad entera en años | De 40 a 75 años, inclusive. |
| Inclusión | `diagnostico` | `DiagnosticoClinico` con código CIE-10 (`E11`, `E10` u `otro`) y antigüedad en años o rango de fechas | Diabetes tipo 2 (`E11`) con al menos un año de antigüedad a la fecha de referencia; otro diagnóstico como diabetes tipo 1 (`E10`) incumple el criterio. |
| Inclusión | `hba1c` | Porcentaje numérico | De 7,5 % a 10,0 %, inclusive. |
| Exclusión | `embarazo` | Booleano a partir de evidencia explícita | Embarazo confirmado. El criterio no aplica con sexo biológico código `1` o edad mayor de 50 años. |
| Exclusión | `renal` | VFG numérica en mL/min | VFG menor a 30 mL/min. |
| Exclusión | `insulina` | Booleano a partir de evidencia explícita | Uso actual de insulina. |
| Exclusión | `otro_estudio` | Participación actual, previa, finalizada o negada, con meses, rango de fechas o marca de convención canónica del protocolo | Participación en los últimos seis meses desde la fecha de referencia. Por convención de EST-01, «No participa en otros estudios clínicos» se interpreta como `no_cumple` si no hay evidencia reciente o contradicción. |

La preparación valida la estructura del catálogo. El cumplimiento de CA1–CA7 se comprueba al ejecutar las pruebas de aceptación, incluidas las del aviso y la evaluación reservada.

## Resultado de la preparación

| Partición | Notas de origen | Preparadas sin máscaras | Preparadas con máscaras | Revisión local |
| --- | ---: | ---: | ---: | ---: |
| Desarrollo | 30 | 25 | 5 | 0 |
| Evaluación reservada | 30 | 25 | 5 | 0 |

![Resultado del enmascaramiento por partición](../reports/02_preparacion_datos.png)

El enmascarador cubrió dos fragmentos en cada una de las diez notas con máscaras. Las pruebas sintéticas cubren los bloqueos por identificadores dudosos, el RUT con dígito verificador inválido y el rechazo de citas que atraviesan una máscara. La verificación de fugas de extremo a extremo en las diez notas del desafío forma parte de la evaluación de aceptación.

## Ejecución local

```powershell
uv run --locked python -m experiments.02_preparacion_datos
uv run --locked python -m unittest discover -s tests
```

En VS Code, selecciona el intérprete de `.venv` y ejecuta las celdas `# %%` en orden. La última imprime el resultado agregado.

El experimento imprime el resumen y guarda un JSON por corrida en `data/02_interim/auditoria/`. Para cada partición registra su CSV y su huella, los conteos y la traza de cada nota. `registro_csv` cuenta las filas de origen desde 1 después del encabezado. Los intervalos enmascarados usan posiciones de carácter desde 0 y extremo final exclusivo. Las notas bloqueadas quedan en la traza con el motivo de revisión y sin una fila de texto en el CSV. Las huellas SHA-256 vinculan las salidas con sus fuentes, configuración y enmascarador.

El ETL usa las claves de `etiquetas.csv` para separar los lotes. M0 en desarrollo usa exclusivamente `notas_desarrollo.csv`. El CSV de evaluación queda reservado para comparar métodos con sus reglas fijadas.

### Docker

```powershell
docker build -t est01-datos:local .
New-Item -ItemType Directory -Force data/02_interim/auditoria,data/03_processed,reports | Out-Null
$fuentes = "type=bind,source=$((Get-Location).Path)/data,target=/app/data,readonly"
$auditoria = "type=bind,source=$((Get-Location).Path)/data/02_interim/auditoria,target=/app/data/02_interim/auditoria"
$procesados = "type=bind,source=$((Get-Location).Path)/data/03_processed,target=/app/data/03_processed"
$figuras = "type=bind,source=$((Get-Location).Path)/reports,target=/app/reports"
docker run --rm --network none --mount $fuentes --mount $auditoria --mount $procesados --mount $figuras est01-datos:local .venv/bin/python -m experiments.02_preparacion_datos
```
