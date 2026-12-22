# Diseño de evaluación

## Objetivo

Comparar M0, M1, M2 y M3 para identificar el nivel mínimo de complejidad que permita obtener evaluaciones seguras, verificables, reproducibles y eficientes.

## Metodología prevista

- Caracterizar las notas y sus patrones lingüísticos mediante exploración.
- Usar las 30 notas sin etiqueta para desarrollo. Reservar las 30 etiquetadas para la primera evaluación congelada y acceder a sus etiquetas tras fijar cada método. Identificar los dos casos cuyo resultado esperado ya divulga el paquete al comunicar el resultado sobre las 30 notas.
- Registrar previamente la configuración y versión de cada método.
- Evaluar los cuatro enfoques sobre las mismas entradas, criterios y controles de privacidad, sin usar etiquetas durante la predicción.
- Tras la primera evaluación, distinguir pruebas de regresión de nuevos conjuntos reservados. No presentar los resultados ajustados como si fueran independientes.
- Añadir casos sintéticos de robustez que contemplen negaciones, abreviaturas, temporalidad, contradicciones e información faltante. Documentar cómo se construyeron y anotaron.
- Documentar al menos tres errores explicados y las decisiones de mejora o abstención. Incorporar al README final la comparación cuantitativa con la regla simple de palabras clave y los tres errores explicados.

## Métricas previstas

| Dimensión | Métricas |
|---|---|
| Seguridad | Candidatos descartados incorrectamente, tasa de no descarte. |
| Clasificación | Accuracy, F1, precisión y sensibilidad, matriz de confusión. |
| Abstención | Tasa de revisión humana y cobertura de decisiones. |
| Criterios | Acuerdo por criterio y estado, conteos de errores. |
| Evidencia | Literalidad, pertinencia y cobertura; revisar semántica además de subcadenas. |
| Privacidad | Identificadores detectados, ocultados, omitidos y falsos positivos; fugas residuales. |
| Eficiencia | Latencia p50/p95, memoria, recursos y costo por evaluación. |

Con muestras pequeñas, informar los conteos junto a los porcentajes e intervalos de incertidumbre apropiados. No comparar mejoras en conjuntos de evaluación diferentes como si fueran equivalentes. La tasa de revisión es un contrapeso al no descarte: enviar todo a revisión no constituye una solución útil.

## Productos

Scripts reproducibles en `experiments/`, lógica reutilizable en `src/criterio/`, pruebas en `tests/` y artefactos agregados revisados en `reports/`.
