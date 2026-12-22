# Preparación de datos para EST-01

El mini ETL vive en `experiments/`. Lee los CSV locales, aplica el enmascaramiento a las notas de desarrollo y guarda las filas aprobadas en [notas_desarrollo.csv](../data/03_processed/notas_desarrollo.csv). Los modelos reciben el texto protegido y el código de sexo biológico. La columna `registro_csv` vincula el resultado con la fila del CSV original para auditar la evidencia en local.

| Resultado | Qué devuelve la preparación |
| --- | --- |
| Nota preparada | Texto con máscaras de igual longitud, código de sexo biológico cuando es válido y número de fragmentos cubiertos. Las reglas cubren correos, teléfonos, RUT con forma reconocible, códigos internos y nombres respaldados por un rótulo explícito. |
| Revisión local | Solo las categorías que motivaron el bloqueo. El operador consulta la nota original en el entorno local antes de cualquier extracción o envío. |

Las máscaras mantienen los índices por carácter del texto original. Para recuperar evidencia, `cita_literal` comprueba que el intervalo sea válido, que permanezca intacto y que coincida exactamente con el fragmento original. La pertinencia clínica de la cita se evaluará cuando se implemente la extracción.

## Comprobación con las notas de desarrollo

De las 30 notas de desarrollo, 30 quedaron preparadas, 5 requirieron enmascaramiento y 0 quedaron bloqueadas. Las pruebas sintéticas cubren los bloqueos por datos dudosos, el RUT con dígito verificador inválido y el rechazo de citas que atraviesan una máscara. El detector se limita a las señales implementadas. La comprobación de fugas en las 10 notas del desafío corresponde a la evaluación reservada.

![Resultado de la preparación y cantidad de fragmentos cubiertos por nota](../reports/02_preparacion_datos.png)

El primer panel abarca las 30 notas de desarrollo. El segundo toma únicamente las que recibieron máscaras. En esta corrida se cubrieron dos fragmentos en cada una de las cinco notas enmascaradas. El PNG muestra la corrida más reciente y los conteos históricos quedan en la auditoría.

## Ejecución local

```powershell
uv run --locked python -m experiments.02_preparacion_datos
uv run --locked python -m unittest discover -s tests
```

En VS Code, selecciona el intérprete de `.venv` y ejecuta las celdas `# %%` en orden. La última imprime el resultado agregado.

El experimento imprime el resumen y guarda un JSON nuevo por corrida en `data/02_interim/auditoria/`. Cada registro de la traza indica su posición en el CSV, contando desde 1 después del encabezado, y su estado. En las notas preparadas incluye los intervalos enmascarados, con índices de carácter desde 0 y extremo final exclusivo. En las notas bloqueadas incluye los motivos de revisión. Las huellas SHA-256 permiten comprobar qué CSV, configuración y enmascarador produjeron el resultado.

El JSON guarda la huella del CSV de salida. Los casos derivados a revisión aparecen en la traza con sus motivos. Las claves de `etiquetas.csv` permiten excluir las notas reservadas. El CSV procesado contiene datos ficticios de desarrollo y se versiona junto a su auditoría.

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
