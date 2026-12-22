# Diseño de evaluación

## Objetivo

Comparar M0, M1, M2 y M3 para identificar el nivel mínimo de complejidad que permita obtener evaluaciones seguras, verificables, reproducibles y eficientes.

## Metodología prevista

- Caracterizar las notas y sus patrones lingüísticos mediante exploración.
- Usar las 30 notas sin etiqueta para desarrollo. Reservar las 30 etiquetadas para la primera evaluación congelada y acceder a sus etiquetas tras fijar cada método. Identificar los dos casos cuyo resultado esperado ya divulga el paquete al comunicar el resultado sobre las 30 notas.
- Registrar previamente la configuración y versión de cada método.
- Aplicar a M0–M3 la misma versión de los criterios, las reglas de decisión y la fecha de referencia de EST-01 registrada en la preparación. [Formalización de criterios](data_preparation.md#formalización-de-los-criterios)
- Usar la versión auditada de `config/business_rules.json` para conservar R1–R8 y comprobar CA1–CA7. [Reglas de negocio compartidas](data_preparation.md#reglas-de-negocio-compartidas)
- Evaluar los cuatro enfoques sobre el CSV protegido de evaluación con los mismos criterios y controles de privacidad. Cruzar las predicciones con las etiquetas al calcular las métricas. Contabilizar los casos derivados a revisión local en el total reservado.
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

## M0 en desarrollo

M0 usa expresiones regulares para extraer valores y posiciones de evidencia en el modelo Pydantic `Hallazgos`. Ese contrato es común a M0–M3 y puede exportarse como JSON Schema con `Hallazgos.model_json_schema()` para una futura salida estructurada de un LLM. El motor compartido comprueba las citas y aplica las reglas fijadas en preparación. Los datos faltantes, las evidencias contradictorias y las fechas que podrían caer a ambos lados de un umbral dejan el criterio como `sin_info`. Una causa confirmada de descarte prevalece sobre los datos faltantes.

Como convención específica de EST-01 compartida por M0–M3, la negación canónica ejemplificada en el protocolo («No participa en otros estudios clínicos») se interpreta como `no_cumple` cuando no existe una participación reciente ni una contradicción en el mismo período. Las demás negaciones sin plazo explícito o con una ventana menor de seis meses siguen quedando como `sin_info`. Una mención previa a la ventana requiere una fecha de fin para descartar el solapamiento; un estudio finalizado dentro de los seis meses prevalece sobre una negación en presente, y las afirmaciones y negaciones incompatibles en el mismo período dejan el criterio en revisión. Para insulina, M0 reconoce declaraciones de uso actual y dosis en listas de medicamentos. Las indicaciones condicionales y las listas sin una mención explícita de insulina dejan el criterio como `sin_info`.

| Resultado de M0 | Notas de desarrollo |
| --- | ---: |
| Posible candidato | 10 |
| No candidato | 13 |
| Revisar por información clínica | 7 |
| Revisión local por privacidad | 0 |

Estos conteos describen las salidas sobre las 30 notas sin etiqueta. La cobertura de decisiones de posible candidato o no candidato fue de 23 de 30 notas. Con la convención del protocolo, el criterio de otro estudio quedó sin información en 1 nota. Para medir aciertos y descartes incorrectos se requiere la evaluación reservada.

![Decisiones de M0 en las 30 notas de desarrollo](../reports/03_modelado_m0.png)

Desde la raíz del repositorio, con el CSV ofuscado y su auditoría de preparación disponibles, ejecuta lo siguiente.

```powershell
uv run --locked python -m experiments.03_modelado_m0
uv run --locked python -m unittest discover -s tests
```

El script comprueba en la auditoría de preparación la huella del CSV, la traza de desarrollo y las versiones del protocolo y del catálogo de reglas de negocio. Si cambia la configuración, se debe volver a ejecutar la preparación. La entrada del extractor es el texto protegido de `data/03_processed/notas_desarrollo.csv`. Las claves de `etiquetas.csv` permiten comprobar el reparto. Las citas se cotejan contra el original en local y se guardan como intervalos de caracteres, con inicio desde 0 y extremo final exclusivo. Las notas bloqueadas por privacidad se contabilizan sin pasar al extractor.

Cada ejecución guarda en `data/02_interim/auditoria/modelado-m0-*.json` los estados, los intervalos verificados y las huellas de los insumos y el código. La consola y la figura muestran resultados agregados. Para ejecutar en Docker, reconstruye la imagen y usa los montajes `$fuentes`, `$auditoria` y `$figuras` de la preparación de datos. [Montajes de Docker](data_preparation.md#docker)

```powershell
docker run --rm --network none --mount $fuentes --mount $auditoria --mount $figuras est01-datos:local .venv/bin/python -m experiments.03_modelado_m0
```

## M1 en desarrollo

M1 reemplaza las expresiones literales de M0 por un pipeline NLP clínico determinista sobre spaCy (`es_core_news_sm`, fijado en `pyproject.toml` y `uv.lock`) que entrega el mismo contrato `Hallazgos` al motor compartido. Incorpora segmentación por oraciones y conciencia de sección (`Antecedentes`, `Medicamentos` frente a `Plan`/`Indicaciones`), filtro de preguntas e incertidumbre por cláusula, alcance de negación estilo NegEx en español, abreviaturas y sinónimos clínicos (`DM2`/`DM1`, `A1c`, `TFG`/`eGFR`, familia amplia de insulinas), formatos temporales ampliados y codificación diagnóstica CIE-10 (`E11` para diabetes tipo 2 y `E10` para diabetes tipo 1).

| Resultado de M1 | Notas de desarrollo |
| --- | ---: |
| Posible candidato | 10 |
| No candidato | 14 |
| Revisar por información clínica | 6 |
| Revisión local por privacidad | 0 |

En las 30 notas de desarrollo, M1 alcanzó una cobertura de decisión de 24 de 30 notas y codificó los 30 diagnósticos en CIE-10 (`E11`: 29, `E10`: 1), clasificando el caso de diabetes tipo 1 como `no_cumple` (`no_candidato`). La comparación formal entre métodos queda reservada para el cierre tras implementar M2 y M3.

![Decisiones de M1 en las 30 notas de desarrollo](../reports/04_modelado_m1.png)

```powershell
uv run --locked python -m experiments.04_modelado_m1
uv run --locked python -m unittest discover -s tests
```

Cada ejecución guarda en `data/02_interim/auditoria/modelado-m1-*.json` la versión de spaCy y del modelo `es_core_news_sm`, los estados, los códigos CIE-10, los intervalos verificados y las huellas de los insumos y el código.
