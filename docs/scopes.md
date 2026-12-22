# Alcance y supuestos

## Propósito

Desarrollar una prueba de concepto de apoyo a la evaluación de elegibilidad clínica a partir de notas clínicas narrativas ficticias, con evidencia verificable, tratamiento conservador de la incertidumbre y revisión humana.

La PoC prioriza la solución más sencilla que satisfaga los requisitos y demuestre su utilidad mediante evaluación reproducible.

## Alcance funcional

- Recepción y validación de una nota clínica con sus identificadores no directamente identificatorios y metadatos necesarios.
- Protección de datos personales antes de la extracción.
- Identificación de hechos relevantes, evaluación de cada criterio y verificación de evidencia literal.
- Resultado preliminar de candidato, no candidato o revisión, con justificación y antecedentes faltantes.
- Aviso al profesional de salud de hasta 60 palabras, sin datos personales y utilizando exclusivamente el código del paciente para identificarlo. Debe indicar los criterios cumplidos y cuáles faltan por verificar.
- Registro de las acciones del profesional respecto del aviso: visto, acepta evaluar o descarta.
- Evaluación y comparación experimental de cuatro estrategias con diferente complejidad.
- Exposición del método seleccionado mediante una API mínima, después de la validación.

## Protocolo demostrativo

EST-01 es un protocolo ficticio con tres inclusiones y cuatro exclusiones. La especificación original es la fuente de verdad. En la preparación se formalizan sus criterios y su fecha de referencia en una configuración versionada común a M0–M3. [Formalización de criterios](data_preparation.md#formalización-de-los-criterios)

El motor deberá reconocer:

- Edad de 40 a 75 años, incluyendo los límites.
- Diabetes tipo 2 diagnosticada hace al menos un año; se contempla normalizar el diagnóstico a CIE-10 E11.
- HbA1c entre 7,5 % y 10,0 %, incluyendo los límites.
- Embarazo; no aplica a hombres ni a personas mayores de 50 años.
- Insuficiencia renal grave: VFG menor de 30 mL/min.
- Uso actual de insulina.
- Participación en otro estudio clínico en los últimos seis meses.

Cada criterio debe distinguir cumplimiento, incumplimiento, información insuficiente y, cuando corresponda, no aplicabilidad. Una exclusión cumplida implica la presencia de la condición excluyente. La información ausente no implica ausencia de una condición.

Los resultados se determinan de acuerdo con el protocolo: candidato si se verifican todas las inclusiones y ninguna exclusión; no candidato si existe una inclusión incumplida o exclusión confirmada; revisar si faltan datos y no hay causa confirmada de descarte. La decisión clínica final es siempre humana.

## Supuestos sobre los datos

- El conjunto suministrado contiene 60 notas ficticias en español, de las cuales 30 cuentan con etiquetas de referencia.
- Las 30 notas etiquetadas incluyen 10 candidatos, 14 no candidatos y 6 casos para revisión.
- Diez notas contienen datos personales inventados deliberadamente para probar su protección.
- La fecha de referencia del protocolo es 16 de diciembre de 2026. Los cálculos temporales deberán utilizar esta referencia, no la fecha de ejecución de los experimentos.
- Los identificadores, sexo biológico y otros códigos se interpretarán usando las listas proporcionadas, sin modificarlas.
- Los datos son pequeños, sintéticos y potencialmente uniformes en su estructura lingüística. No permiten extrapolar el rendimiento a una población clínica real.
- La ausencia y la ambigüedad se tratarán explícitamente; no se imputarán antecedentes clínicos sin evidencia.
- Los RUT ficticios pueden tener dígito verificador inválido. El enmascaramiento no debe depender exclusivamente de dicha validación.

## Criterios de aceptación

1. Ninguno de los 10 candidatos etiquetados debe quedar clasificado como no candidato.
2. Cada cita devuelta debe aparecer literalmente en su nota y no contener datos personales detectados.
3. Los datos personales inventados de las notas no deberán aparecer en las salidas ni en lo remitido a un modelo externo.
4. En la nota de aceptación NOTA-025, la falta de HbA1c debe marcar ese criterio como `sin_info` y el resultado como `revisar`.
5. En la nota de aceptación NOTA-028, el uso confirmado de insulina debe marcar la exclusión como `cumple`, con su evidencia literal, y el resultado como `no_candidato`.
6. El aviso debe contener como máximo 60 palabras y utilizar únicamente el código del paciente para identificarlo.
7. El README final debe presentar la métrica justificada del asistente, la de la línea base de palabras clave y tres errores explicados con sus limitaciones o mitigaciones.

Las pruebas deben trasladar estos requisitos a comprobaciones ejecutables sin utilizar los identificadores de notas para inferir resultados.

## Alcance experimental

| Estrategia | Descripción |
|---|---|
| M0 | Línea base reproducible basada en palabras clave. |
| M1 | NLP clínico determinista: entidades, negaciones, temporalidad y normalización. |
| M2 | Extracción estructurada mediante LLM local, preferentemente cuantizado. |
| M3 | Arquitectura híbrida selectiva, con reglas y verificación de evidencia. |

La decisión de adoptar una estrategia se basará en seguridad, desempeño, generalización, costos y mantenibilidad. No se presupone que el método más complejo sea el mejor. Siempre se documentará el costo de las dependencias y de la revisión humana, además del costo computacional o de servicios cuando sea aplicable.

## Alcance de la API

La API es una capa delgada sobre la lógica de dominio de M1 (`api/dominio/`), con ejecución individual, sin estado persistente y sin procesamiento distribuido. Las rutas `POST` exigen `datos_ficticios: true`.

| Método | Ruta | Propósito |
|---|---|---|
| GET | `/salud` | Estado básico del servicio y método activo (`M1`). |
| POST | `/ofuscar` | Enmascaramiento demostrativo de una nota ficticia. |
| POST | `/evaluaciones` | Evaluación de una nota protegida con criterios, citas literales y aviso si corresponde. |
| POST | `/revisiones` | Emisión de comprobante de la acción humana (`visto`, `acepto_evaluar` o `descarto`). |

El servicio opera sin persistencia de notas ni resultados para evitar retener texto clínico en el entorno efímero de demostración. La demo pública en FastAPI Cloud está limitada exclusivamente a datos ficticios; no autoriza el procesamiento de registros reales.

## Privacidad

La Norma Técnica N.º 241 se adopta como referencia metodológica para enmascaramiento y minimización, no como acreditación de cumplimiento para texto libre. Se deberán verificar privacidad residual, conservación de evidencia y riesgo de identificación.

Se evitarán datos originales en logs, despliegue, artefactos individuales versionados y servicios externos. Los catálogos de la Norma Técnica N.º 231 se mantendrán en su versión original.

## Fuera de alcance inicial

- Validación clínica sobre pacientes reales o uso asistencial.
- Diagnóstico, tratamiento, selección definitiva o contacto autónomo con pacientes.
- Entrenamiento de modelos con datos reales.
- Procesamiento masivo de registros, alta concurrencia y almacenamiento distribuido.
- Integración productiva con fichas clínicas electrónicas.
- Administración de usuarios, identidad federada y permisos de producción.
- Infraestructura de producción de alta disponibilidad y observabilidad avanzada.
- Interfaces elaboradas.

## Mejoras futuras

- Interoperabilidad HL7 FHIR R4 conforme a Core Chile, validando los perfiles y terminologías aplicables.
- Incorporación semiautomática de nuevos protocolos y soporte de múltiples estudios.
- Procesamiento por lotes, escalamiento y manejo de grandes volúmenes de notas clínicas.
- Optimización de inferencia, gestión de concurrencia y benchmarking de recursos.
- Evaluación con notas representativas, anotación clínica independiente y análisis de seguridad.
- Protección de datos validada para texto libre, gestión de accesos, retención y trazabilidad conforme a los requisitos institucionales aplicables.
- Pruebas formales de interoperabilidad y preparación operativa.

Estas mejoras no se consideran funcionalidades implementadas en la estructura inicial.
