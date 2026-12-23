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

Scripts reproducibles y módulos reutilizables de dominio en `experiments/`, pruebas en `tests/` y artefactos agregados revisados en `reports/`.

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

En las 30 notas de desarrollo, M1 alcanzó una cobertura de decisión de 24 de 30 notas y codificó los 30 diagnósticos en CIE-10 (`E11`: 29, `E10`: 1), clasificando el caso de diabetes tipo 1 como `no_cumple` (`no_candidato`). En esta etapa de desarrollo la comparación formal sobre el lote reservado se mantuvo cerrada hasta congelar M2.

![Decisiones de M1 en las 30 notas de desarrollo](../reports/04_modelado_m1.png)

```powershell
uv run --locked python -m experiments.04_modelado_m1
uv run --locked python -m unittest discover -s tests
```

Cada ejecución guarda en `data/02_interim/auditoria/modelado-m1-*.json` la versión de spaCy y del modelo `es_core_news_sm`, los estados, los códigos CIE-10, los intervalos verificados y las huellas de los insumos y el código.

## M2 en desarrollo

M2 extrae hechos estructurados mediante el modelo local cuantizado `Qwen3-4B-Instruct-2507` (`unsloth/Qwen3-4B-Instruct-2507-GGUF`, `Q4_K_M`, contexto de 4096 tokens, `temperature = 0.0`, `seed = 42`, sin entrenamiento adicional ni fine-tuning), fijado por revisión en [config/m2.json](../config/m2.json). `llama-server` impone el esquema Pydantic `HallazgosLLM` mediante gramática JSON Schema nativa con las siete claves obligatorias. Una capa determinista verifica que cada cita aparezca literalmente en el texto protegido sin tocar máscaras, convierte las fechas al contrato común `Hallazgos` y delega las decisiones al motor compartido. Ante un error de parseo o timeout realiza un reintento y, si persiste, degrada de forma conservadora a `revisar`.

| Resultado de M2 | Notas de desarrollo |
| --- | ---: |
| Posible candidato | 3 |
| No candidato | 14 |
| Revisar por información clínica | 13 |
| Revisión local por privacidad | 0 |

En las 30 notas de desarrollo ejecutadas localmente con `llama-server` sobre Vulkan (AMD Radeon RX 580), M2 registró **0 fallos de extracción**, **0 reintentos**, **0 citas rechazadas por literalidad**, costo de servicio externo de **0,00 USD**, mediana de latencia **p50 = 13,2 s/nota** (**p95 = 16,3 s/nota**, total **416,6 s**) y **7.003 tokens de salida** (233,4 por nota). Codificó los 30 diagnósticos en CIE-10 (`E11`: 29, `E10`: 1) y coincidió con M1 en seis de siete criterios (`edad`, `diagnostico`, `hba1c`, `embarazo`, `renal` y `otro_estudio`). En `insulina` dejó 20 notas como `sin_info` (reduciendo la cobertura de decisión a 17 de 30) y, en una nota sin mención de insulina (registro 40), devolvió una cita literal pero no pertinente (*«Paciente refiere buena adherencia al tratamiento»*) como respaldo de `no_cumple`. Ese hallazgo evidenció la diferencia entre literalidad y pertinencia clínica y orientó evaluar M0–M2 antes de decidir sobre M3.

![Decisiones de M2 en las 30 notas de desarrollo](../reports/05_modelado_m2.png)

Para reproducir la corrida localmente con `llama-server` (Vulkan o CPU) o mediante la configuración estándar en [docker-compose.yml](../docker-compose.yml):

```powershell
# Descargar el GGUF fijado en models/ (solo la primera vez)
uv run --locked python -c "from pathlib import Path; from experiments._m2 import asegurar_modelo_gguf, cargar_config_m2; cfg, _ = cargar_config_m2(Path('.'), Path('config/m2.json')); print(asegurar_modelo_gguf(Path('.'), cfg))"

# Opción A: servidor estándar reproducible en Docker (CPU, perfil opcional llm)
docker compose --profile llm up -d llama-server

# Opción B: servidor nativo local con aceleración Vulkan (mismo puerto 127.0.0.1:8080)
.\tools\llama-cpp\llama-server.exe --model models\Qwen3-4B-Instruct-2507-Q4_K_M.gguf --host 127.0.0.1 --port 8080 --ctx-size 4096 --jinja --parallel 1 -ngl 99

# Ejecutar M2 sobre desarrollo (en local con uv o dentro de Docker contra llama-server) y pruebas unitarias
uv run --locked python -m experiments.05_modelado_m2
docker compose --profile experimentos run --rm experimentos .venv/bin/python -m experiments.05_modelado_m2
uv run --locked python -m unittest discover -s tests
```

Cada ejecución guarda en `data/02_interim/auditoria/modelado-m2-*.json` las huellas de `config/m2.json`, del prompt del sistema y del GGUF, junto a los estados, códigos CIE-10, intervalos verificados, citas rechazadas, tokens y percentiles de latencia.

## Primera evaluación comparativa congelada (30 notas reservadas)

Los tres métodos (M0, M1 y M2) se evaluaron con sus reglas, prompts y configuraciones fijadas previamente sobre [notas_evaluacion.csv](../data/03_processed/notas_evaluacion.csv), cruzando las predicciones con [etiquetas.csv](../data/01_raw/etiquetas.csv) únicamente al calcular métricas. Los dos casos cuyo resultado ya divulgaba el paquete (`NOTA-025` en CA4 y `NOTA-028` en CA5) se reportan también por separado recalculando el F1 macro sobre las 28 notas restantes.

### Comparativa global y eficiencia

| Método | F1 macro (30) | Accuracy (IC 95 % Wilson) | F1 macro (28 no divulg.) | Candidatos (aviso / rev / desc) | Tasa revisión | Latencia p50 | Costo / nota |
| --- | ---: | --- | ---: | --- | ---: | ---: | ---: |
| **M0** (palabras clave) | 0,9620 | 29/30 · 96,7 % [83,3 %, 99,4 %] | 0,9564 | 10 / 0 / **0** | 23,3 % (7/30) | 0,3 ms | 0,00 USD |
| **M1** (NLP spaCy + CIE-10) | **1,0000** | **30/30 · 100,0 % [88,7 %, 100,0 %]** | **1,0000** | **10 / 0 / 0** | **20,0 % (6/30)** | **16,2 ms** | **0,00 USD** |
| **M2** (Qwen3-4B Q4_K_M local) | 0,7908 | 25/30 · 83,3 % [66,4 %, 92,7 %] | 0,7778 | 5 / 5 / **0** | 36,7 % (11/30) | 13.748 ms | 0,00 USD |

![Evaluación comparativa congelada de M0, M1 y M2 en las 30 notas reservadas](../reports/06_evaluacion_comparativa.png)

### Acuerdo por criterio (sobre 30 notas etiquetadas)

| Criterio | M0 | M1 | M2 | Error observado |
| --- | ---: | ---: | ---: | --- |
| `edad` | 30/30 (100 %) | 30/30 (100 %) | 30/30 (100 %) | — |
| `diagnostico` | 29/30 (96,7 %) | **30/30 (100 %)** | 30/30 (100 %) | M0: 1 `no_cumple → sin_info` (`NOTA-014`, DM1) |
| `hba1c` | 30/30 (100 %) | 30/30 (100 %) | 30/30 (100 %) | — |
| `embarazo` | 30/30 (100 %) | 30/30 (100 %) | 30/30 (100 %) | — |
| `renal` | 30/30 (100 %) | 30/30 (100 %) | 30/30 (100 %) | — |
| `insulina` | 30/30 (100 %) | **30/30 (100 %)** | 15/30 (50,0 %) | M2: 15 `no_cumple → sin_info` (omite negaciones explícitas) |
| `otro_estudio` | 30/30 (100 %) | 30/30 (100 %) | 30/30 (100 %) | — |

![Acuerdo por criterio en las 30 notas reservadas](../reports/07_evaluacion_por_criterio.png)

### Verificación de criterios de aceptación (CA1–CA6)

| Criterio | M0 | M1 | M2 | Evidencia medida |
| --- | :---: | :---: | :---: | --- |
| **CA1** (0 de 10 candidatos descartados) | Cumple | Cumple | Cumple | 0 descartados en los tres métodos |
| **CA2** (100 % de citas literales) | Cumple | Cumple | Cumple | M0: 191/191 · M1: 193/193 · M2: 178/178 |
| **CA3** (0 fugas PII en las 10 notas) | Cumple | Cumple | Cumple | 0 fugas en CSV protegidos, citas y avisos (5 dev + 5 eval) |
| **CA4** (`NOTA-025` sin HbA1c → `revisar`) | Cumple | Cumple | Cumple | `hba1c = sin_info`, `resultado = revisar` |
| **CA5** (`NOTA-028` insulina → `no_candidato`) | Cumple | Cumple | Cumple | `insulina = cumple` con cita literal, `resultado = no_candidato` |
| **CA6** (avisos ≤ 60 palabras, `PAC-###`, sin PII) | Cumple | Cumple | Cumple | Máximo 30 palabras por aviso (M1: 10/10 válidos) |

### Selección de método y decisión sobre M3 (parsimonia)

Se selecciona **M1 (NLP clínico determinista con spaCy + CIE-10)** como asistente de la prueba de concepto: alcanzó **F1 macro = 1,0000** (30/30 global y 210/210 por criterio), codificó los 30 diagnósticos (`E11`: 29, `E10`: 1), cumplió CA1–CA6, opera sin servicios pagados (**0,00 USD/nota**) y responde en **16,2 ms** de mediana frente a **13,7 s** de M2 (849× más rápido).

Bajo el principio de parsimonia definido en `docs/scopes.md`, **no se implementa M3 (arquitectura híbrida con LLM) en esta PoC**: no existe brecha de desempeño observable sobre M1 en las 30 notas reservadas que justifique incorporar ~2,5 GB de modelo cuantizado, latencia de segundos y el riesgo de citas literales no pertinentes observado en M2. M3 queda documentado como evolución futura para notas clínicas reales con prosa heterogénea no estructurada.

![Frontera de calidad (F1 macro) frente a latencia mediana por nota](../reports/08_evaluacion_eficiencia_tradeoff.png)

### Tres errores explicados y límites (CA7)

1. **M0 en evaluación (`NOTA-014`, criterio `diagnostico`)**: la nota registra *«Diabetes mellitus tipo 1 desde 2009»*. Al buscar solo patrones de diabetes tipo 2, M0 dejó el criterio en `sin_info` y derivó el caso a `revisar` en lugar de `no_candidato`. **Mitigación**: M1 normaliza diagnósticos a CIE-10 (`E10` vs. `E11`) y descarta correctamente `NOTA-014` con su cita literal.
2. **M2 en evaluación (15 notas en `insulina`, p. ej. `NOTA-003`, `NOTA-006`, `NOTA-010`, `NOTA-022` y `NOTA-051`)**: el LLM local 4B omitió negaciones explícitas (*«Sin insulina»* / *«No usa insulina»*) devolviendo lista vacía (`sin_info`). Gracias a la política conservadora no descartó candidatos (CA1 = 0), pero envió 5 de los 10 candidatos reales a `revisar`, bajando la sensibilidad de `candidato` a 0,50 y el F1 macro a 0,7908. **Mitigación**: M1 procesa la negación contextual de forma determinista con 30/30 en `insulina`.
3. **M2 en desarrollo (registro 40, cita literal pero no pertinente) y límite estructural de M1**: en una nota sin mención de insulina, M2 marcó `insulina = no_cumple` citando literalmente *«Paciente refiere buena adherencia al tratamiento»*; la cita satisface la verificación de subcadena (CA2), pero **no respalda clínicamente el criterio** y generó un falso candidato. Asimismo, aunque M1 acertó 30/30 en estas notas ficticias (muestra pequeña, IC 95 % `[88,7 %, 100 %]`), sus reglas deterministas dejarán en `sin_info` formulaciones libres no previstas (como parafraseos inusuales o notas mal puntuadas). Por ello la decisión clínica nunca debe delegarse al asistente: el médico debe inspeccionar la cita y el equipo científico confirmar la elegibilidad.

### Reproducir la evaluación comparativa

```powershell
uv run --locked python -m experiments.06_evaluacion_comparativa
# En Docker (con --reutilizar-m2 verifica huellas y reutiliza el bloque M2 auditado sin relanzar el LLM)
docker compose --profile experimentos run --rm experimentos .venv/bin/python -m experiments.06_evaluacion_comparativa --reutilizar-m2
uv run --locked python -m unittest discover -s tests
```

La corrida queda auditada en `data/02_interim/auditoria/evaluacion-comparativa-*.json` sin texto clínico completo ni datos personales.

## Evaluación de robustez lingüística chilena (30 notas sintéticas independientes)

Para medir generalización fuera de la plantilla uniforme del desafío sin contaminar la evaluación congelada ni ajustar reglas a posteriori, se construyó un conjunto independiente de **30 notas sintéticas pre-anotadas** ([notas_robustez_est01.csv](../data/03_processed/notas_robustez_est01.csv): 10 `candidato`, 10 `no_candidato`, 10 `revisar`). Cada nota adapta un texto base real y anonimizado del **Chilean Waiting List Corpus (CWLC)** de Jocelyn Dunstan et al. (Zenodo 7555181, trazado en la columna `cwlc_base_id`), conservando faltas tipográficas, mayúsculas sin tildes y siglas de APS en Chile (`Pcte`, `RCTE`, `DM2 NIR`, `DM II IR`, `INSULINO REQUERENTE`, `HGO`, `Op (-)`), para someter a **M0, M1 y M2 congelados** a siete categorías de estrés:

1. Abreviaturas chilenas no previstas (5 notas).
2. Valores exactamente en los umbrales (5 notas).
3. Negaciones complejas y preguntas abiertas (4 notas).
4. Medicamentos suspendidos e indicaciones condicionales futuras (5 notas).
5. Antecedentes familiares (4 notas).
6. Múltiples valores históricos de HbA1c (4 notas).
7. Contradicciones entre antecedentes (3 notas).

| Método (congelado) | Oficial EST-01 (30) F1 macro | Estrés CWLC (30) F1 macro | Estrés Accuracy | Estrés cand. descartados | Citas literales | Latencia p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **M0** (palabras clave) | 0,9620 | 0,2315 | 11/30 (36,7 %) | **0/10** | 65/65 (100 %) | 0,2 ms |
| **M1** (spaCy + CIE-10) | **1,0000** | 0,4171 | 15/30 (50,0 %) | **0/10** | 127/127 (100 %) | 10,5 ms |
| **M2** (`Qwen3-4B` local) | 0,7908 | **0,4549** | 15/30 (50,0 %) | **0/10** | 171/171 (100 %) | 14.058 ms |

![Desempeño de M0, M1 y M2 congelados en las 30 notas sintéticas chilenas de robustez](../reports/09_evaluacion_robustez.png)

### Hallazgos del estrés clínico chileno

- **Protección conservadora sostenida**: incluso fuera de distribución, los tres métodos mantuvieron **0 de 10 candidatos descartados** y **100 % de citas literales verificadas**.
- **Brecha real frente a la línea base**: M1 casi duplica el F1 macro de M0 (`0,417` vs. `0,232`), confirmando que las reglas simples colapsan ante jerga APS (`0/5` en abreviaturas chilenas, `1/5` en umbrales).
- **Complementariedad y límites reales**: M2 superó levemente a M1 en estrés (`0,455` vs. `0,417`) porque toleró mejor typos/siglas CWLC (`2/5`, p. ej. `DM2 INSULINO REQUERENTE`, `PCTE`/`RCTE`) y separó mejor **antecedentes familiares** (`3/4`, acertando `ROB-019` donde padre tenía VFG 14 y hermana embarazo de 20 semanas). En contraste, **M2 falló `0/3` en contradicciones** (eligió uno de los dos hechos y descartó en lugar de derivar a `revisar`), mientras M1 acertó `2/3`. Ambos cayeron en **múltiples HbA1c fechados (`1/4`)** y en textos en mayúsculas sin tildes (`CLINICOS`).
- **Implicación para la PoC y mejoras futuras**: **M1** se mantiene como método seleccionado para la PoC de EST-01 por su rendimiento perfecto en el conjunto oficial (1,000), seguridad en contradicciones, 16 ms y 0 USD. Al mismo tiempo, esta prueba demuestra por qué **un 1,000 en notas sintéticas uniformes no equivale a validación clínica** y define mejoras concretas antes de enfrentar fichas reales: normalización sin tildes, léxico CWLC (`NIR`/`IR`/`Pcte`), detección de sección de antecedentes familiares y resolución cronológica de múltiples HbA1c.

```powershell
uv run --locked python -m experiments.07_evaluacion_robustez
docker compose --profile experimentos run --rm experimentos .venv/bin/python -m experiments.07_evaluacion_robustez --reutilizar-m2
```
