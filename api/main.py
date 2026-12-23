"""Rutas públicas de la prueba de concepto EST-01."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api.contratos import (
    EJEMPLOS_EVALUACION,
    EJEMPLOS_OFUSCAR,
    EJEMPLOS_REVISION,
    ErrorEntrada,
    EvaluacionEntrada,
    EvaluacionSalida,
    OfuscacionEntrada,
    OfuscacionSalida,
    RevisionEntrada,
    Salud,
)
from api.dominio._avisos import RegistroRevision
from api.dominio._m1 import cargar_nlp
from api.servicio import evaluar, ofuscar, registrar_revision

DESCRIPCION_API = """
Prueba de concepto para identificar posibles candidatos al estudio clínico ficticio **EST-01**
mediante **M1** (NLP clínico determinista con spaCy y codificación CIE-10 `E11`/`E10`, sin
servicios externos pagados).

> **Aviso:** esta demo procesa **únicamente notas ficticias** (`datos_ficticios: true`), opera
> **sin persistencia** y **no toma decisiones clínicas autónomas**; el médico tratante revisa la
> evidencia y el equipo científico confirma la elegibilidad.

**Flujo sugerido de prueba:** `1. POST /ofuscar` → `2. POST /evaluaciones` → `3. POST /revisiones`.

[Repositorio y documentación técnica en GitHub](https://github.com/Seba3995/asistente-notas-clinicas)
""".strip()

TAGS_METADATA = [
    {
        "name": "Privacidad",
        "description": (
            "Enmascaramiento demostrativo de identificadores ficticios (nombres, correos, teléfonos "
            "y RUT) preservando las posiciones para auditar citas literales (R6)."
        ),
    },
    {
        "name": "Elegibilidad EST-01",
        "description": (
            "Evalúa tres inclusiones (edad 40–75, DM2 >= 1 año [CIE-10 E11], HbA1c 7,5–10,0 %) y "
            "cuatro exclusiones (embarazo, VFG < 30 mL/min, insulina actual, otro estudio en últimos "
            "6 meses) sobre la nota protegida, devolviendo citas literales y aviso <= 60 palabras."
        ),
    },
    {
        "name": "Revisión médica",
        "description": (
            "Emite el comprobante sin estado de la decisión del profesional sobre un aviso "
            "(`visto`, `acepto_evaluar` o `descarto`, R7)."
        ),
    },
    {
        "name": "Estado",
        "description": "Comprobación rápida de disponibilidad y método activo.",
    },
]

RESPUESTA_422 = {
    422: {
        "model": ErrorEntrada,
        "description": (
            "Error de validación. No refleja los valores recibidos para evitar fugas de datos."
        ),
    }
}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    cargar_nlp()
    yield


app = FastAPI(
    title="Asistente para estudios clínicos EST-01",
    summary="PoC de elegibilidad clínica con privacidad local, citas literales y método M1.",
    description=DESCRIPCION_API,
    version="0.1.0",
    openapi_tags=TAGS_METADATA,
    docs_url="/docs",
    redoc_url=None,
    swagger_ui_parameters={
        "displayRequestDuration": True,
        "docExpansion": "list",
        "defaultModelsExpandDepth": 0,
    },
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def error_de_entrada(_: Request, __: RequestValidationError) -> JSONResponse:
    """Responder con un error estable sin reflejar valores enviados."""
    return JSONResponse(ErrorEntrada().model_dump(), status_code=422)


@app.post(
    "/ofuscar",
    tags=["Privacidad"],
    summary="Enmascarar datos personales ficticios",
    response_model=OfuscacionSalida,
    responses=RESPUESTA_422,
)
def ofuscar_nota(
    entrada: Annotated[OfuscacionEntrada, Body(openapi_examples=EJEMPLOS_OFUSCAR)],
) -> OfuscacionSalida:
    """Ofuscar una nota de prueba. En un entorno clínico, esta etapa debe ejecutarse en local."""
    return ofuscar(entrada)


@app.post(
    "/evaluaciones",
    tags=["Elegibilidad EST-01"],
    summary="Evaluar elegibilidad y generar aviso al médico",
    response_model=EvaluacionSalida,
    responses=RESPUESTA_422,
)
def evaluar_nota(
    entrada: Annotated[EvaluacionEntrada, Body(openapi_examples=EJEMPLOS_EVALUACION)],
) -> EvaluacionSalida:
    """Aplicar el protocolo EST-01 a una nota protegida mediante M1 con citas literales."""
    return evaluar(entrada)


@app.post(
    "/revisiones",
    tags=["Revisión médica"],
    summary="Registrar acción del médico tratante",
    response_model=RegistroRevision,
    status_code=201,
    responses=RESPUESTA_422,
)
def registrar_accion_medica(
    entrada: Annotated[RevisionEntrada, Body(openapi_examples=EJEMPLOS_REVISION)],
) -> RegistroRevision:
    """Emitir un comprobante UTC sin persistencia para la acción sobre un aviso de demostración."""
    return registrar_revision(entrada)


@app.get("/", response_model=Salud, include_in_schema=False)
@app.get(
    "/salud",
    tags=["Estado"],
    summary="Verificar estado del servicio",
    response_model=Salud,
)
def salud() -> Salud:
    """Confirmar que la API está operativa y reportar el método de extracción activo."""
    return Salud()
