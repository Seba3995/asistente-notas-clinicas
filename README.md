# Asistente para identificar candidatos a estudios clínicos

## Descripción

Esta prueba de concepto propone un asistente que revisa notas clínicas ficticias y avisa al médico cuando un paciente podría participar en un estudio. Para cada criterio, muestra el fragmento de la nota que respalda la evaluación o indica qué información falta.

> El sistema no realiza diagnósticos ni toma decisiones clínicas autónomas.

## Problema

Durante la consulta, el médico dispone de poco tiempo para contrastar los antecedentes de cada paciente con los criterios del estudio. Si un dato clave pasa inadvertido, puede perderse la oportunidad de conversar con el paciente sobre su participación. La revisión también debe proteger sus datos personales.

## Objetivo

Desarrollar un asistente que **avise al médico tratante durante la consulta** cuando la nota clínica indique que su paciente podría participar en un estudio ficticio sobre diabetes tipo 2 (EST-01). El médico podrá comprobar qué antecedentes respaldan el aviso y decidir si conversa con el paciente. El equipo científico confirmará la elegibilidad.

Tras enmascarar los datos personales, el asistente generará un aviso si se cumplen los tres criterios de inclusión y ninguno de los cuatro criterios de exclusión se cumple. Para cada criterio, mostrará la evidencia de la nota o señalará qué dato falta. Si la información es insuficiente y no hay un motivo confirmado de descarte, dejará el caso en revisión.

### Resultados clave al cierre de la prueba de concepto - OKR

| Resultado clave | Cómo se comprobará |
| --- | --- |
| Evitar descartes incorrectos | De los 10 candidatos de referencia, **ninguno** debe quedar clasificado como «no candidato». Se informará cuántos generaron un aviso y cuántos quedaron en revisión. |
| Respaldar cada evaluación | El **100 % de las citas** debe aparecer literalmente en la nota de origen y respaldar el criterio correspondiente. |
| Distinguir un dato ausente de una exclusión | En el caso de prueba sin valor de HbA1c, el criterio debe quedar «sin información» y el caso en revisión. Si la nota confirma el uso actual de insulina, el resultado debe ser «no candidato», con la cita que lo justifica. |
| Proteger los datos personales | En las **10 notas con identificadores ficticios**, ningún nombre, teléfono, correo o RUT debe aparecer en las salidas ni enviarse a servicios externos. |
| Dar al médico un aviso breve y útil | Cada aviso debe tener **60 palabras o menos**, identificar al paciente solo por su código y resumir los criterios cumplidos y pendientes. El asistente registrará si el médico vio el aviso, aceptó evaluar el caso o lo descartó. |

De las 60 notas ficticias, 30 tienen una clasificación de referencia. Sobre esas mismas 30 notas se comparará el asistente con una regla de palabras clave mediante el **F1 macro**, que da igual peso a *posible candidato*, *no candidato* y *revisar*. Este README incluirá los resultados de ambos métodos y el análisis de tres errores observados.

## Estado del proyecto

La comprensión de datos, la preparación/enmascaramiento de las 60 notas, la implementación de **M0–M2**, el generador de avisos al médico (R7/CA6) y la **primera evaluación comparativa congelada sobre las 30 notas etiquetadas** están completos. **M1 (NLP clínico con spaCy + CIE-10)** fue seleccionado como método de la PoC con **F1 macro = 1,0000** (30/30 aciertos, 0 candidatos descartados, 16,2 ms p50 y 0,00 USD/nota); por parsimonia se decidió no implementar M3 en esta etapa. [Comprensión](docs/data_understanding.md) · [Preparación](docs/data_preparation.md) · [Evaluación](docs/evaluation.md#primera-evaluación-comparativa-congelada-30-notas-reservadas)

## Metodología

El trabajo sigue CRISP-DM. La preparación de datos precede a la comparación de estrategias y a la evaluación reservada. La API usa M1, el método seleccionado para la PoC.

### Abstracción del flujo general de la solución

![Flujo general de la solución. Las notas ofuscadas y las reglas del estudio alimentan los métodos M0 a M3. La evaluación comparativa orienta la selección del método para la API y las siguientes iteraciones.](docs/flujo_general.png)

La retroalimentación del diagrama corresponde a corridas de desarrollo y análisis posteriores a la evaluación. La primera comparación reservada se ejecuta con las reglas de cada método ya fijadas.

| Método | Enfoque |
|---|---|
| M0 | Línea base basada en palabras clave y patrones simples. |
| M1 | NLP clínico: extracción de entidades, negaciones, temporalidad y reglas contextuales. |
| M2 | Extracción estructurada mediante un modelo de lenguaje local, preferentemente cuantizado. |
| M3 | Arquitectura híbrida con inferencia selectiva ante información ambigua o insuficiente. |

En la preparación, los criterios de EST-01 se formalizan manualmente en una configuración versionada con la fecha de referencia del estudio. M0–M3 comparten esa configuración, los controles de privacidad y las reglas de decisión. Así se puede comparar qué evidencia extrae cada método bajo las mismas condiciones. La incorporación semiautomática de nuevos protocolos queda para una extensión futura. [Formalización de criterios](docs/data_preparation.md#formalización-de-los-criterios)

## Datos y experimentación

Los archivos de origen se mantienen en `data/01_raw/`. Los catálogos de referencia se conservan en `data/reference/`. Los directorios `02_interim/` y `03_processed/` están reservados para transformaciones intermedias y resultados estructurados cuando sea necesario persistirlos.

Los experimentos se desarrollan mediante scripts de Python organizados secuencialmente en `experiments/`, con celdas interactivas `# %%` compatibles con Visual Studio Code. Los módulos reutilizables de dominio (`_*.py`) viven en ese mismo directorio, independientes de FastAPI, para preservar las huellas de auditoría y evitar duplicar lógica entre experimentación y servicio.

La evaluación considerará:

- Accuracy, F1, precisión y sensibilidad de candidatos.
- Candidatos descartados incorrectamente y carga de revisión humana.
- Rendimiento por criterio y calidad de la evidencia textual.
- Protección de datos personales y conservación de información clínicamente relevante.
- Robustez ante variaciones lingüísticas.
- Latencia, consumo de recursos y costo computacional.

Las figuras muestran el reparto y longitud de desarrollo, el enmascaramiento por partición, la evaluación congelada oficial y la prueba de robustez clínica chilena. [Comprensión](reports/01_comprension_datos.png) · [Preparación](reports/02_preparacion_datos.png) · [Comparativa global](reports/06_evaluacion_comparativa.png) · [Acuerdo por criterio](reports/07_evaluacion_por_criterio.png) · [Calidad vs. latencia](reports/08_evaluacion_eficiencia_tradeoff.png) · [Robustez chilena](reports/09_evaluacion_robustez.png)

### Resultados de la evaluación congelada (30 notas etiquetadas)

Se eligió **F1 macro** como métrica principal (R8) porque pondera por igual las tres clases del problema (*candidato*, *no_candidato* y *revisar*), evitando que una alta frecuencia de descartes o de derivaciones a revisión oculte fallos en la detección de candidatos. Todos los métodos corrieron localmente sin servicios pagados (**0,00 USD/nota**) y cumplieron los criterios de aceptación **CA1–CA6**.

| Método | F1 macro (30 notas) | Accuracy (IC 95 % Wilson) | F1 macro (28 no divulg.) | Candidatos (aviso / rev / desc) | Tasa revisión | Latencia p50 | Costo / nota |
| --- | ---: | --- | ---: | --- | ---: | ---: | ---: |
| **M0** (regla simple de palabras clave) | 0,9620 | 29/30 (96,7 %) [83,3 %, 99,4 %] | 0,9564 | 10 / 0 / **0** | 23,3 % (7/30) | 0,3 ms | 0,00 USD |
| **M1** (asistente seleccionado: spaCy + CIE-10) | **1,0000** | **30/30 (100,0 %) [88,7 %, 100,0 %]** | **1,0000** | **10 / 0 / 0** | **20,0 % (6/30)** | **16,2 ms** | **0,00 USD** |
| **M2** (LLM local `Qwen3-4B-Instruct-2507` `Q4_K_M`) | 0,7908 | 25/30 (83,3 %) [66,4 %, 92,7 %] | 0,7778 | 5 / 5 / **0** | 36,7 % (11/30) | 13.748 ms | 0,00 USD |

![Evaluación comparativa congelada de M0, M1 y M2](reports/06_evaluacion_comparativa.png)

![Acuerdo por criterio en las 30 notas etiquetadas](reports/07_evaluacion_por_criterio.png)

![Frontera calidad (F1 macro) vs. latencia mediana](reports/08_evaluacion_eficiencia_tradeoff.png)

### Prueba independiente de robustez clínica chilena (30 notas sintéticas)

Para comprobar límites fuera de la plantilla oficial sin reajustar los métodos, se evaluaron **M0, M1 y M2 congelados** sobre 30 notas sintéticas adicionales ([notas_robustez_est01.csv](data/03_processed/notas_robustez_est01.csv), 10/10/10) adaptadas de casos reales anonimizados del **Chilean Waiting List Corpus**  [4] con abreviaturas de APS (`Pcte`, `DM2 NIR`, `DM II IR`), faltas tipográficas, umbrales exactos, negaciones complejas, medicamentos suspendidos/planes futuros, antecedentes familiares, múltiples HbA1c históricos y contradicciones:

- **F1 macro en estrés**: **M0 = 0,2315** (11/30) · **M1 = 0,4171** (15/30) · **M2 = 0,4549** (15/30); los tres mantuvieron **0 de 10 candidatos descartados** y **100 % de citas literales**.
- M1 casi duplica a M0 y protege contradicciones (`2/3`), mientras M2 tolera mejor jerga/typos (`2/5`) y antecedentes familiares (`3/4`), pero falla `0/3` en contradicciones. Esto ratifica a **M1** para la PoC y demuestra empíricamente por qué la decisión clínica final siempre debe permanecer en personas. [Detalle de robustez](docs/evaluation.md#evaluación-de-robustez-lingüística-chilena-30-notas-sintéticas-independientes)

![Desempeño en estrés clínico chileno de M0, M1 y M2](reports/09_evaluacion_robustez.png)

- **Selección y decisión sobre M3**: **M1** obtuvo 30/30 decisiones exactas y 210/210 acuerdos por criterio, codificó 30/30 diagnósticos en CIE-10 (`E11`: 29, `E10`: 1), verificó 193/193 citas literales sin fugas de PII en las 10 notas con identificadores ficticios y generó 10/10 avisos válidos de hasta 30 palabras (`PAC-###`). Por parsimonia, **M3 no se implementa en esta PoC** porque un LLM en cascada no ofrece ganancia observable sobre M1 en este conjunto frente a su costo en latencia (849× más lento) y riesgo de citas no pertinentes.
- **Análisis por criterio**: M1 acertó 30/30 en los siete criterios; M0 falló 1/30 en `diagnostico`; M2 acertó 30/30 en seis criterios pero falló 15/30 en `insulina`. Detalle completo en [docs/evaluation.md](docs/evaluation.md#primera-evaluación-comparativa-congelada-30-notas-reservadas).

### Tres errores explicados (CA7)

1. **Diabetes tipo 1 no reconocida por la línea base (`NOTA-014`, M0)**: la nota indica *«Diabetes mellitus tipo 1 desde 2009»*. M0 solo busca patrones de diabetes tipo 2, por lo que dejó `diagnostico` en `sin_info` y clasificó al paciente en `revisar` en lugar de `no_candidato`. M1 resuelve este error al codificar explícitamente CIE-10 `E10` frente a `E11`.
2. **Omisión de negaciones de insulina por el LLM local (15 notas en evaluación con M2, p. ej. `NOTA-003` y `NOTA-006`)**: ante frases explícitas como *«Sin insulina»* o *«No usa insulina»*, `Qwen3-4B` devolvió una lista vacía (`sin_info`). La política conservadora impidió descartar candidatos (CA1 = 0), pero envió 5 de los 10 candidatos reales a `revisar` (sensibilidad de `candidato` = 0,50). M1 evita esta pérdida mediante detección determinista de negación contextual.
3. **Cita literal pero clínicamente no pertinente (registro 40 en desarrollo con M2) y límite de M1**: en una nota que no mencionaba insulina, M2 justificó `insulina = no_cumple` citando literalmente *«Paciente refiere buena adherencia al tratamiento»*. La cita aprueba un chequeo sintáctico de literalidad (CA2), pero no aporta evidencia clínica válida y produjo un falso candidato. Por su parte, M1 —pese a su 30/30 en notas sintéticas uniformes— dejaría en `sin_info` formulaciones clínicas libres o ambiguas fuera de sus reglas. Esto muestra por qué el asistente solo puede apoyar al médico mostrando la cita exacta y nunca sustituir la decisión humana.

## Arquitectura

### Flujo de evaluación y revisión

La evaluación recibe la versión protegida de la nota. El asistente emite un aviso al identificar un posible candidato. Swagger también permite probar la ofuscación con textos e identificadores inventados.

```mermaid
flowchart TB
    subgraph local["Procesamiento local"]
        direction LR
        nota["Nota clínica"] --> control["Enmascarar datos personales y verificar texto"]
    end

    subgraph nube["FastAPI Cloud"]
        direction LR
        api["API de evaluación"] --> analisis["Extraer antecedentes y verificar citas"]
        analisis --> motor["Aplicar reglas de EST-01"]
        motor --> resultado["Evaluación preliminar y evidencia"]
    end

    subgraph atencion["Revisión humana"]
        direction LR
        medico(["Médico tratante - Decide si conversa"]) -->|"Respuesta vía API"| revision["Comprobante de revisión (POST /revisiones)"]
    end

    privacidad(["Responsable de privacidad"])
    github["GitHub Actions"]
    equipo(["Equipo científico - Confirma elegibilidad"])

    privacidad -.->|"Supervisa"| control
    control -->|"Solo texto protegido"| api
    github -.->|"Despliega"| api
    equipo -.->|"Define criterios"| motor
    resultado -->|"Aviso de posible candidato"| medico

    classDef actor fill:#d6f5ec,stroke:#187464,color:#143c37
    class privacidad,equipo,medico actor
```

### Estructura del proyecto

| Directorio | Responsabilidad |
|---|---|
| `experiments/` | Módulos reutilizables de privacidad, extracción, evidencias, elegibilidad y avisos (`_*.py`), junto a los scripts secuenciales de exploración, modelado y evaluación (`01`–`06`). |
| `api/` | Rutas en `main.py`, contratos Pydantic en `contratos.py`, coordinación en `servicio.py` y lógica clínica de M1, privacidad y avisos en `dominio/`. |
| `config/` | Configuración del protocolo y parámetros experimentales. |
| `tests/` | Pruebas unitarias, de integración y de aceptación. |
| `data/` | Datos de origen, transformaciones y catálogos de referencia. |
| `reports/` | Resultados agregados y visualizaciones. |
| `docs/` | Alcances, supuestos, privacidad y evaluación. |

La API procesa cada solicitud en memoria. Devuelve la evaluación y el comprobante de revisión a quien llama el servicio. Los comprobantes quedan disponibles en la respuesta para que el cliente los conserve si los necesita.

## Privacidad

La protección de datos personales será la primera etapa del procesamiento. Como referencia metodológica se utiliza la Norma Técnica N.º 241 del Ministerio de Salud de Chile [1], particularmente sus orientaciones sobre enmascaramiento, minimización de datos y evaluación del riesgo de identificación.

La norma se refiere a datos estructurados destinados a su publicación como datos abiertos y excluye expresamente el texto clínico libre. Su utilización constituye una referencia metodológica, no una declaración de cumplimiento ni una garantía de anonimización irreversible.

El diseño prioriza el procesamiento local, el enmascaramiento previo a la inferencia, la verificación de posibles identificadores residuales y la minimización de la información persistida. Los directorios `data/01_raw/`, `data/02_interim/` y `data/03_processed/` se versionan intencionalmente para la prueba de concepto y deben excluirse del despliegue a producción.

Los registros utilizados son ficticios. Más detalles en [docs/privacy.md](docs/privacy.md).

## Estándares e interoperabilidad

Se contempla el uso de catálogos de la Norma Técnica N.º 231 del Ministerio de Salud [2] para interpretar códigos de información sanitaria. Como mejora futura se considera la interoperabilidad HL7 FHIR R4 mediante la guía Core Chile [3]. Esta integración no forma parte del alcance inicial.

## Stack tecnológico

- Python 3.12.
- Pydantic para validar el protocolo, los hallazgos y los contratos HTTP.
- FastAPI para la API de demostración con Swagger UI.
- uv para gestión de entorno y dependencias.
- pytest y Ruff para pruebas y calidad del código.
- Docker para ejecución local reproducible.
- GitHub Actions y FastAPI Cloud para despliegue.

Las dependencias se incorporarán a medida que se implementen los componentes.

## Ejecución y despliegue

El perfil de datos se ejecuta localmente con uv. El Dockerfile reproduce ese mismo entorno para los experimentos a partir de `uv.lock`. [Reproducir el perfil](docs/data_understanding.md#reproducir-el-perfil)

### API local y Swagger UI

```powershell
uv sync --locked
uv run --locked --no-sync fastapi dev
```

Abre [Swagger UI en FastAPI Cloud](https://asistente-notas-clinicas.fastapicloud.dev/docs) o usa `http://127.0.0.1:8000/docs` al ejecutar en local. Las solicitudes `POST` usan datos ficticios y requieren `datos_ficticios` con valor `true`.

| Ruta | Resultado |
| --- | --- |
| `GET /salud` | Estado del servicio y método M1. |
| `POST /ofuscar` | Texto ficticio protegido o motivos de revisión local. |
| `POST /evaluaciones` | Resultado de EST-01, siete criterios, citas literales y aviso cuando corresponde. Recibe `texto_protegido` y el código `PAC-###`. |
| `POST /revisiones` | Comprobante de la acción `visto`, `acepto_evaluar` o `descarto`. |

### GitHub Actions y FastAPI Cloud

El flujo [deploy.yml](.github/workflows/deploy.yml) ejecuta las pruebas en cada pull request y despliega desde `main` tras aprobarlas. El proyecto usa `api.main:app` como punto de entrada. El paquete de FastAPI Cloud excluye los datos, experimentos, pruebas y artefactos mediante `.fastapicloudignore`.

En la aplicación desplegada, Swagger UI queda visible en `/docs`. [Tokens de despliegue de FastAPI Cloud](https://fastapicloud.com/docs/advanced-features/deploy-tokens/)

## Alcances y limitaciones

La prueba de concepto se limita al procesamiento de notas ficticias y a la evaluación de un protocolo predefinido. No se considera clínicamente validada ni apta para el uso con pacientes reales.

Los alcances, supuestos, restricciones y mejoras futuras se documentan en [docs/scopes.md](docs/scopes.md).

## Referencias

[1] Ministerio de Salud de Chile, Departamento de Estadísticas e Información de Salud, «Norma Técnica N.º 241 de anonimización de datos abiertos». [En línea]. Disponible en: https://repositoriodeis.minsal.cl/ContenidoSitioWeb2020/EstandaresNormativa/Norma%20t%C3%A9cnica%20241%20de%20anonimizaci%C3%B3n%20datos%20abiertos.pdf

[2] Ministerio de Salud de Chile, Departamento de Estadísticas e Información de Salud, «Norma Técnica N.º 231: Estándares de Información en Salud». [En línea]. Disponible en: https://deis.minsal.cl/norma-tecnica-n231-estandares-de-informacion-en-salud/

[3] HL7 Chile, «Guía de implementación Core Chile, FHIR R4». [En línea]. Disponible en: https://hl7chile.cl/fhir/ig/clcore/

[4] P. Báez, F. Villena, M. Rojas, F. Bravo-Marquez, and J. Dunstan, “The Chilean Waiting List Corpus”. Zenodo, Nov. 23, 2020. doi: 10.5281/zenodo.7555181.
