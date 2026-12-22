# AGENTS.md — Asistente para identificar candidatos a estudios clínicos

## Contexto y fuentes de verdad

Asistente desarrollado como prueba de concepto de evaluación de elegibilidad clínica, con énfasis en parsimonia, privacidad, supervisión humana y rigor experimental. El lenguaje es Python 3.12 y el gestor de entorno y dependencias es uv.

Antes de modificar el proyecto, consultar:

- `README.md`: visión, metodología y arquitectura.
- `docs/scopes.md`: alcance, supuestos, requisitos, restricciones y prioridades.
- `docs/privacy.md`: resguardos de información y fundamento normativo.
- `docs/evaluation.md`: diseño experimental y métricas.
- `data/01_raw/criterios_EST-01.md`: especificación original local del protocolo ficticio, cuando esté disponible.
- `data/reference/`: catálogos y documentación de referencia.

En caso de contradicción, preservar la especificación del protocolo y los requisitos de aceptación, y documentar o consultar las decisiones ambiguas antes de cambiar su interpretación.

## Principios de ingeniería

- Priorizar una solución determinista y parsimoniosa; incorporar complejidad únicamente cuando haya evidencia de su valor.
- Mantener la lógica clínica, privacidad, extracción, avisos y decisión desacoplada de FastAPI en `experiments/` (`_*.py`) para los experimentos auditados y en su versión autocontenida de despliegue en `api/dominio/` (para aislar el paquete de FastAPI Cloud mediante `.fastapicloudignore` sin alterar las huellas de auditoría históricas).
- Mantener los experimentos secuenciales en `experiments/` y la API en `api/` (`main.py`, `contratos.py`, `servicio.py` y `dominio/`), manteniendo coherentes las reglas de dominio entre ambos.
- Mantener una separación básica de rutas, contratos, coordinación y persistencia en la API. Evitar microservicios, colas, orquestadores, almacenes vectoriales y dependencias innecesarias.
- Añadir dependencias con uv únicamente cuando sean requeridas. Mantener `pyproject.toml` y `uv.lock` coherentes.
- Usar nombres claros, anotaciones de tipos, convenciones PEP 8, Ruff y docstrings NumPy (Parameters/Returns cuando corresponda).
- Realizar cambios pequeños y verificables, con pruebas automatizadas proporcionales a los riesgos.

## Experimentación

- Utilizar archivos `.py` con bloques `# %%`, no notebooks `.ipynb`.
- Mantener trazabilidad de configuraciones, versiones, semillas cuando apliquen, conjuntos de datos, decisiones y resultados.
- Implementar progresivamente M0 (baseline), M1 (NLP determinista), M2 (LLM local) y M3 (híbrido selectivo).
- Mantener el motor de elegibilidad y la verificación de evidencias independientes del método de extracción.
- Aplicar en M0–M3 los criterios y la fecha de referencia formalizados en preparación. Los extractores entregan evidencia mediante el contrato Pydantic `Hallazgos`.
- Vincular cada método a la versión auditada de `config/business_rules.json`, con R1–R8 y CA1–CA7 del Problema 3.
- No utilizar etiquetas de evaluación en inferencia, prompts, reglas ajustadas durante el test o selección retrospectiva sin declarar el sesgo.
- Registrar por separado desarrollo, primera evaluación congelada, regresión y evaluación nueva reservada. No presentar resultados de regresión como generalización independiente.
- No inventar métricas, experimentos ejecutados, pruebas aprobadas o características implementadas.
- Publicar en `reports/` exclusivamente tablas, figuras y métricas revisadas para evitar información individual identificatoria, incluso si los datos de origen son ficticios.

## Privacidad y seguridad

- Procesar únicamente datos ficticios durante esta PoC.
- Conservar los archivos de origen sin modificaciones. Se versiona intencionalmente `data/01_raw/`, `data/02_interim/` y `data/03_processed/` pero deberia excluido en ambiente productivo.
- Proteger los datos personales antes de cualquier extracción o inferencia. No enviar notas originales, identificadores, etiquetas ni datos residuales a proveedores externos.
- No utilizar notas completas en logs, excepciones, prompts no protegidos, ejemplos públicos o resultados versionados.
- Validar que la evidencia sea literal, pertinente y esté libre de datos personales identificados. No inventar citas.
- No equiparar dato ausente con negación; ante incertidumbre, utilizar revisión humana cuando no exista una causa de exclusión confirmada.
- No confundir el enmascaramiento con anonimización irreversible ni declarar conformidad normativa sin validación.
- Minimizar los datos persistidos y la exposición de resultados. La decisión clínica es humana.

## Entrega y despliegue

- Implementar primero privacidad, métodos y evaluación. La API se incorpora al final.
- Mantener Docker para evaluación local y GitHub Actions/FastAPI Cloud como ruta de despliegue independiente.
- No habilitar despliegues, publicar artefactos ni incorporar credenciales sin autorización.
- Los archivos reservados en esta etapa no constituyen funcionalidades implementadas.
