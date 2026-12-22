"""Rutas públicas de la prueba de concepto EST-01."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api.contratos import (
    ErrorEntrada,
    EvaluacionEntrada,
    EvaluacionSalida,
    OfuscacionEntrada,
    OfuscacionSalida,
    RevisionEntrada,
    Salud,
)
from api.servicio import evaluar, ofuscar, registrar_revision
from api.dominio._avisos import RegistroRevision
from api.dominio._m1 import cargar_nlp


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    cargar_nlp()
    yield


app = FastAPI(
    title="Asistente para estudios clínicos EST-01",
    description="Demostración con M1. Usa únicamente notas ficticias.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def error_de_entrada(_: Request, __: RequestValidationError) -> JSONResponse:
    """Responder con un error estable sin reflejar valores enviados."""
    return JSONResponse(ErrorEntrada().model_dump(), status_code=422)


@app.get("/", response_model=Salud, include_in_schema=False)
@app.get("/salud", response_model=Salud)
def salud() -> Salud:
    return Salud()


@app.post("/ofuscar", response_model=OfuscacionSalida, responses={422: {"model": ErrorEntrada}})
def ofuscar_nota(entrada: OfuscacionEntrada) -> OfuscacionSalida:
    """Ofuscar una nota de prueba. En un entorno clínico, esta etapa debe hacerse en local."""
    return ofuscar(entrada)


@app.post("/evaluaciones", response_model=EvaluacionSalida, responses={422: {"model": ErrorEntrada}})
def evaluar_nota(entrada: EvaluacionEntrada) -> EvaluacionSalida:
    """Aplicar EST-01 a una nota protegida mediante M1."""
    return evaluar(entrada)


@app.post(
    "/revisiones", response_model=RegistroRevision, status_code=201,
    responses={422: {"model": ErrorEntrada}},
)
def registrar_accion_medica(entrada: RevisionEntrada) -> RegistroRevision:
    """Registrar la acción sobre un aviso de demostración."""
    return registrar_revision(entrada)
