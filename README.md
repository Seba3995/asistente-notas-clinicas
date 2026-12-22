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

El problema y los criterios de aceptación están definidos. La comprensión de datos de EST-01 cuenta con un perfil reproducible y documenta qué se debe preservar durante la preparación. [Comprensión de los datos](docs/data_understanding.md)

La preparación local aplica el mismo enmascaramiento a las 60 notas y guarda dos CSV protegidos de 30 filas, uno por partición. Las señales de identificación sin resolver se derivan a revisión local. [Preparación de datos](docs/data_preparation.md)

M0, M1 y M2 ya se ejecutan sobre las 30 notas ofuscadas de desarrollo. Las corridas registran decisiones, códigos CIE-10, telemetría e intervalos verificados de evidencia. La evaluación con etiquetas sigue pendiente. [Línea base M0](docs/evaluation.md#m0-en-desarrollo) · [NLP clínico M1](docs/evaluation.md#m1-en-desarrollo) · [LLM local M2](docs/evaluation.md#m2-en-desarrollo)

## Metodología

El trabajo sigue CRISP-DM. La preparación de datos precede a la comparación de estrategias y a la evaluación reservada. La API se incorporará después de evaluar el método seleccionado.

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

Los experimentos se desarrollarán mediante scripts de Python organizados secuencialmente en `experiments/`, con celdas interactivas `# %%` compatibles con Visual Studio Code. El código reutilizable se ubicará en `src/criterio/`, evitando duplicar lógica entre experimentación y servicio.

La evaluación considerará:

- Accuracy, F1, precisión y sensibilidad de candidatos.
- Candidatos descartados incorrectamente y carga de revisión humana.
- Rendimiento por criterio y calidad de la evidencia textual.
- Protección de datos personales y conservación de información clínicamente relevante.
- Robustez ante variaciones lingüísticas.
- Latencia, consumo de recursos y costo computacional.

Las figuras muestran el reparto y la longitud de las notas de desarrollo, el resultado del enmascaramiento por partición y las decisiones de M0, M1 y M2 en desarrollo. [Comprensión](reports/01_comprension_datos.png) · [Preparación](reports/02_preparacion_datos.png) · [M0](reports/03_modelado_m0.png) · [M1](reports/04_modelado_m1.png) · [M2](reports/05_modelado_m2.png)

El README final incorporará la comparación cuantitativa con la línea base, tres errores explicados, las decisiones metodológicas y los costos observados. [Diseño de evaluación](docs/evaluation.md)

## Arquitectura

### Flujo propuesto de evaluación y revisión

La nota original permanecerá en el centro. Una vez enmascarados los datos personales y verificado el texto, la API recibirá la versión protegida. El asistente emitirá un aviso solo si identifica a un posible candidato.

```mermaid
flowchart TB
    subgraph local["Procesamiento local"]
        nota["Nota clínica"] --> control["Enmascarar datos personales<br/>y verificar el texto"]
    end
    privacidad(["Responsable de privacidad"]) -. Supervisa .-> control
    control -->|Solo texto protegido| api
    github["GitHub Actions"] -. Despliega .-> api

    subgraph nube["FastAPI Cloud"]
        api["API de evaluación y revisión"] --> analisis["Extraer antecedentes<br/>y verificar citas"]
        analisis --> motor["Aplicar las reglas de EST-01"]
        motor --> resultado["Evaluación preliminar<br/>Evidencia y datos faltantes"]
        resultado --> registro[("Registro de<br/>resultados/revisiones")]
    end

    equipo(["Equipo científico<br/>Confirma la elegibilidad"]) -. Define los criterios .-> motor
    resultado -->|Aviso de posible candidato| medico(["Médico tratante<br/>Decide si conversa<br/>con el paciente"])
    medico -->|Respuesta vía API| registro

    classDef actor fill:#d6f5ec,stroke:#187464,color:#143c37
    class privacidad,equipo,medico actor
```

### Estructura del proyecto

| Directorio | Responsabilidad |
|---|---|
| `src/criterio/` | Componentes reutilizables de privacidad, extracción, evidencias y elegibilidad. |
| `experiments/` | Exploración, comparación y evaluación de estrategias. |
| `api/` | Exposición de la solución mediante FastAPI, con separación de rutas, contratos, coordinación y almacenamiento. |
| `config/` | Configuración del protocolo y parámetros experimentales. |
| `tests/` | Pruebas unitarias, de integración y de aceptación. |
| `data/` | Datos de origen, transformaciones y catálogos de referencia. |
| `reports/` | Resultados agregados y visualizaciones. |
| `docs/` | Alcances, supuestos, privacidad y evaluación. |

La API se implementará después de desarrollar y evaluar el componente de procesamiento. Se prevén un endpoint de salud, uno de evaluación de notas, uno de consulta de resultados y uno de registro de la revisión humana.

## Privacidad

La protección de datos personales será la primera etapa del procesamiento. Como referencia metodológica se utiliza la Norma Técnica N.º 241 del Ministerio de Salud de Chile [1], particularmente sus orientaciones sobre enmascaramiento, minimización de datos y evaluación del riesgo de identificación.

La norma se refiere a datos estructurados destinados a su publicación como datos abiertos y excluye expresamente el texto clínico libre. Su utilización constituye una referencia metodológica, no una declaración de cumplimiento ni una garantía de anonimización irreversible.

El diseño prioriza el procesamiento local, el enmascaramiento previo a la inferencia, la verificación de posibles identificadores residuales y la minimización de la información persistida. Los directorios `data/01_raw/`, `data/02_interim/` y `data/03_processed/` se versionan intencionalmente para la prueba de concepto y deben excluirse del despliegue a producción.

Los registros utilizados son ficticios. Más detalles en [docs/privacy.md](docs/privacy.md).

## Estándares e interoperabilidad

Se contempla el uso de catálogos de la Norma Técnica N.º 231 del Ministerio de Salud [2] para interpretar códigos de información sanitaria. Como mejora futura se considera la interoperabilidad HL7 FHIR R4 mediante la guía Core Chile [3]. Esta integración no forma parte del alcance inicial.

## Stack tecnológico

- Python 3.12.
- Pydantic para validar el protocolo y los hallazgos de los experimentos.
- FastAPI para la futura API.
- uv para gestión de entorno y dependencias.
- pytest y Ruff para pruebas y calidad del código.
- Docker para ejecución local reproducible.
- GitHub Actions y FastAPI Cloud para despliegue.

Las dependencias se incorporarán a medida que se implementen los componentes.

## Ejecución y despliegue

El perfil de datos se ejecuta localmente con uv. El Dockerfile reproduce ese mismo entorno para los experimentos a partir de `uv.lock`. [Reproducir el perfil](docs/data_understanding.md#reproducir-el-perfil)

La API en `api/` se incorporará después de evaluar los experimentos. Su ruta de despliegue será GitHub Actions y FastAPI Cloud.

## Alcances y limitaciones

La prueba de concepto se limita al procesamiento de notas ficticias y a la evaluación de un protocolo predefinido. No se considera clínicamente validada ni apta para el uso con pacientes reales.

Los alcances, supuestos, restricciones y mejoras futuras se documentan en [docs/scopes.md](docs/scopes.md).

## Referencias

[1] Ministerio de Salud de Chile, Departamento de Estadísticas e Información de Salud, «Norma Técnica N.º 241 de anonimización de datos abiertos». [En línea]. Disponible en: https://repositoriodeis.minsal.cl/ContenidoSitioWeb2020/EstandaresNormativa/Norma%20t%C3%A9cnica%20241%20de%20anonimizaci%C3%B3n%20datos%20abiertos.pdf

[2] Ministerio de Salud de Chile, Departamento de Estadísticas e Información de Salud, «Norma Técnica N.º 231: Estándares de Información en Salud». [En línea]. Disponible en: https://deis.minsal.cl/norma-tecnica-n231-estandares-de-informacion-en-salud/

[3] HL7 Chile, «Guía de implementación Core Chile, FHIR R4». [En línea]. Disponible en: https://hl7chile.cl/fhir/ig/clcore/
