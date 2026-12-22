"""Esquemas públicos de la API de EST-01."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from api.dominio._avisos import AccionMedico, AvisoMedico
from api.dominio._elegibilidad import CodigoCIE10
from api.dominio._protocolo import Estado, ModeloEST01

CodigoPaciente = Annotated[str, Field(pattern=r"^PAC-[0-9]{3}$")]
CodigoSexo = Literal["1", "2", "3", "93", "99"]


class OfuscacionEntrada(ModeloEST01):
    datos_ficticios: Literal[True]
    texto: str = Field(
        min_length=1,
        max_length=5000,
        description="Texto de demostración. Usar solo datos inventados.",
        examples=["Nombre: Julia Ejemplo. Correo: ejemplo@example.invalid. HbA1c 8,4 %."],
    )


class OfuscacionSalida(ModeloEST01):
    estado: Literal["preparada", "revision_local"]
    texto_protegido: str | None = None
    fragmentos_enmascarados: int = 0
    motivos: tuple[str, ...] = ()


class EvaluacionEntrada(ModeloEST01):
    paciente_id: CodigoPaciente = Field(examples=["PAC-001"])
    datos_ficticios: Literal[True]
    sexo_biologico_codigo: CodigoSexo | None = None
    texto_protegido: str = Field(
        min_length=1,
        max_length=5000,
        description="Nota ficticia enmascarada localmente antes de enviarla.",
        examples=[
            "Paciente hombre de 58 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
            "HbA1c 8,4 %. VFG estimada 72 mL/min. No usa insulina. "
            "No participa en otros estudios clínicos."
        ],
    )


class ResultadoCriterio(ModeloEST01):
    estado: Estado
    cita: str | None = None
    motivo: Literal["sexo_biologico_codigo"] | None = None
    codigo_cie10: CodigoCIE10 | None = None


class CriteriosEvaluados(ModeloEST01):
    edad: ResultadoCriterio
    diagnostico: ResultadoCriterio
    hba1c: ResultadoCriterio
    embarazo: ResultadoCriterio
    renal: ResultadoCriterio
    insulina: ResultadoCriterio
    otro_estudio: ResultadoCriterio


class EvaluacionSalida(ModeloEST01):
    paciente_id: CodigoPaciente
    estudio_id: Literal["EST-01"] = "EST-01"
    metodo: Literal["M1"] = "M1"
    fecha_referencia: date
    resultado: Literal["candidato", "no_candidato", "revisar"]
    criterios: CriteriosEvaluados
    revision_local: bool = False
    motivos_revision_local: tuple[str, ...] = ()
    aviso: AvisoMedico | None = None


class RevisionEntrada(ModeloEST01):
    paciente_id: CodigoPaciente
    datos_ficticios: Literal[True]
    accion: AccionMedico


class Salud(ModeloEST01):
    estado: Literal["ok"] = "ok"
    metodo: Literal["M1"] = "M1"


class ErrorEntrada(ModeloEST01):
    detail: str = "La entrada no coincide con el contrato de la API."
