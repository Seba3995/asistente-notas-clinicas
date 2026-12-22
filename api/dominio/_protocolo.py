"""Configuración de elegibilidad formalizada manualmente a partir de EST-01."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, model_validator

Estado = Literal["cumple", "no_cumple", "sin_info", "no_aplica"]


class ModeloEST01(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Edad(ModeloEST01):
    minimo_anios_inclusive: NonNegativeInt
    maximo_anios_inclusive: NonNegativeInt

    @model_validator(mode="after")
    def validar_limites(self) -> "Edad":
        if self.minimo_anios_inclusive > self.maximo_anios_inclusive:
            raise ValueError("El intervalo de edad está invertido.")
        return self


class Diagnostico(ModeloEST01):
    condicion: Literal["Diabetes mellitus tipo 2"]
    codigo_cie10_referencia: Literal["E11"]
    antiguedad_minima_anios_inclusive: PositiveInt


class Hba1c(ModeloEST01):
    minimo_porcentaje_inclusive: float = Field(ge=0, le=100)
    maximo_porcentaje_inclusive: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validar_limites(self) -> "Hba1c":
        if self.minimo_porcentaje_inclusive > self.maximo_porcentaje_inclusive:
            raise ValueError("El intervalo de HbA1c está invertido.")
        return self


class Inclusiones(ModeloEST01):
    edad: Edad
    diagnostico: Diagnostico
    hba1c: Hba1c


class ExcepcionEmbarazo(ModeloEST01):
    sexo_biologico_codigo: Literal[1]
    edad_mayor_que_anios: NonNegativeInt
    operador: Literal["o"]


class Embarazo(ModeloEST01):
    criterio: Literal["Embarazo"]
    no_aplica: ExcepcionEmbarazo


class FuncionRenal(ModeloEST01):
    vfg_menor_que_ml_min: PositiveInt


class Insulina(ModeloEST01):
    criterio: Literal["Uso de insulina"]


class OtroEstudio(ModeloEST01):
    criterio: Literal["Participación en otro estudio clínico"]
    ventana_meses: PositiveInt


class Exclusiones(ModeloEST01):
    embarazo: Embarazo
    renal: FuncionRenal
    insulina: Insulina
    otro_estudio: OtroEstudio


class ProtocoloEST01(ModeloEST01):
    """Configuración declarativa que revisa el equipo del estudio."""

    estudio_id: Literal["EST-01"]
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    ficticio: Literal[True]
    fecha_referencia: date
    fuente: Literal["data/01_raw/criterios_EST-01.md"]
    sha256_fuente: str = Field(pattern=r"^[0-9a-f]{64}$")
    inclusion: Inclusiones
    exclusion: Exclusiones
    estados_criterio: tuple[Literal["cumple"], Literal["no_cumple"], Literal["sin_info"], Literal["no_aplica"]]
    decision: dict[Literal["candidato", "no_candidato", "revisar"], str]


@dataclass(frozen=True)
class FechasProtocolo:
    """Fechas de corte comunes para todos los métodos de extracción."""

    referencia: date
    limite_diagnostico: date
    inicio_ventana_otro_estudio: date


def _restar_meses(fecha: date, meses: int) -> date:
    anio, mes = divmod(fecha.year * 12 + fecha.month - 1 - meses, 12)
    return date(anio, mes + 1, min(fecha.day, monthrange(anio, mes + 1)[1]))


def fechas_protocolo(reglas: ProtocoloEST01) -> FechasProtocolo:
    """Calcular las fechas de corte a partir de la configuración auditada."""
    referencia = reglas.fecha_referencia
    anios = reglas.inclusion.diagnostico.antiguedad_minima_anios_inclusive
    meses = reglas.exclusion.otro_estudio.ventana_meses
    return FechasProtocolo(
        referencia, _restar_meses(referencia, 12 * anios), _restar_meses(referencia, meses)
    )
