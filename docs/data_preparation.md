# Preparación de datos para EST-01

El mini ETL de `experiments/` aplica el mismo enmascarador local a las 60 notas ficticias. Las filas aprobadas se guardan por separado en [notas_desarrollo.csv](../data/03_processed/notas_desarrollo.csv) y [notas_evaluacion.csv](../data/03_processed/notas_evaluacion.csv). Los modelos reciben el texto protegido y el código de sexo biológico. La columna `registro_csv` permite localizar la fila del CSV original para auditar la evidencia en local.

| Resultado | Qué devuelve la preparación |
| --- | --- |
| Nota preparada | Texto con máscaras de igual longitud, código de sexo biológico cuando es válido y número de fragmentos cubiertos. Las reglas cubren correos, teléfonos, RUT con forma reconocible, códigos internos y nombres respaldados por un rótulo explícito. |
| Revisión local | Solo las categorías que motivaron el bloqueo. El operador consulta la nota original en el entorno local antes de cualquier extracción o envío. |

Las máscaras mantienen los índices por carácter del texto original. Para recuperar evidencia, `cita_literal` comprueba que el intervalo sea válido, que permanezca intacto y que coincida exactamente con el fragmento original. La pertinencia clínica de la cita se evaluará cuando se implemente la extracción.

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
