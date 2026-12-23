# Privacidad y protección de datos

## Fundamento

Consultar la Norma Técnica N.º 241 de anonimización de datos abiertos del Ministerio de Salud de Chile:

https://repositoriodeis.minsal.cl/ContenidoSitioWeb2020/EstandaresNormativa/Norma%20t%C3%A9cnica%20241%20de%20anonimizaci%C3%B3n%20datos%20abiertos.pdf

Su alcance corresponde a datos estructurados para publicación abierta y no cubre notas clínicas en texto libre. Se empleará como referencia metodológica de enmascaramiento, minimización, documentación y verificación del riesgo, sin afirmar anonimización irreversible ni conformidad certificada.

## Controles previstos

- Identificar y enmascarar nombres, teléfonos, correos, RUT y otros identificadores directos pertinentes.
- Proteger antes de extraer información clínica; no confiar únicamente en la validez formal del identificador.
- Procesar localmente siempre que sea posible.
- Preservar la evidencia clínica relevante sin exponer datos personales. Una cita no debe inventarse ni modificarse para aparentar literalidad.
- Verificar posibles identificadores residuales en salidas, avisos y cualquier entrada a un modelo.
- Minimizar la persistencia. Los datos ficticios de `data/01_raw/`, `data/02_interim/` y `data/03_processed/` se versionan intencionalmente para la prueba de concepto. Estos directorios deben quedar fuera del despliegue a producción.
- Evitar notas y datos personales en logs, excepciones y metadatos.
- Revisar privacidad de figuras, tablas y métricas antes de incluirlas en el repositorio.

## Validación prevista

Medir detección y enmascaramiento por tipo de identificador, falsos positivos de redacción, preservación de evidencia útil y posibles fugas residuales. Las pruebas deben contemplar formatos variados, información faltante y casos ambiguos.

## Estado y limitaciones

El módulo de preparación aplica el mismo enmascaramiento local a las 60 notas antes de la extracción. Las notas con señales de identificación sin resolver pasan a revisión local. Los CSV protegidos conservan por separado los lotes de desarrollo y de evaluación reservada. La comprobación de fugas de extremo a extremo (CA3) quedó verificada en las 10 notas con datos personales inventados: 0 fugas en entrada protegida, citas y avisos para M0, M1 y M2, con resguardo automatizado en las pruebas. [Preparación de datos](data_preparation.md) · [Evaluación](evaluation.md#verificación-de-criterios-de-aceptación-ca1ca6)
