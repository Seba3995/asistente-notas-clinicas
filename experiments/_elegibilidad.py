"""Contrato de hallazgos y decisión de EST-01 para cualquier extractor."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import Field, NonNegativeInt, PositiveInt, model_validator

from experiments._protocolo import Estado, FechasProtocolo, ModeloEST01, ProtocoloEST01

Intervalo = tuple[int, int]
VerificarCita = Callable[[int, int], str | None]
CodigoCIE10 = Literal["E11", "E10", "otro"]


class Evidencia[T](ModeloEST01):
    valor: T
    intervalo: tuple[NonNegativeInt, PositiveInt] = Field(
        description="Posiciones de caracteres en la nota protegida, con extremo final exclusivo."
    )

    @model_validator(mode="after")
    def validar_intervalo(self) -> "Evidencia[T]":
        if self.intervalo[0] >= self.intervalo[1]:
            raise ValueError("El intervalo de evidencia debe tener longitud positiva.")
        return self


class RangoFecha(ModeloEST01):
    inicio: date
    fin: date

    @model_validator(mode="after")
    def validar_fechas(self) -> "RangoFecha":
        if self.inicio > self.fin:
            raise ValueError("El intervalo de fechas está invertido.")
        return self


class Participacion(ModeloEST01):
    tipo: Literal["actual", "previa", "finalizada", "negada"]
    meses: NonNegativeInt | None = Field(
        default=None, description="Meses desde la participación previa o cubiertos por la negación."
    )
    fecha: RangoFecha | None = None
    convencion_protocolo: bool = Field(
        default=False,
        description="Solo para la negación canónica ejemplificada en EST-01 sin plazo explícito.",
    )

    @model_validator(mode="after")
    def validar_temporalidad(self) -> "Participacion":
        if self.fecha is not None and (
            self.tipo not in ("previa", "finalizada") or self.meses is not None
        ):
            raise ValueError("La fecha corresponde a participación previa o finalizada sin duración relativa.")
        if self.tipo == "actual" and self.meses is not None:
            raise ValueError("Usa meses solo para participación previa o negada.")
        if self.convencion_protocolo and (self.tipo != "negada" or self.meses is not None):
            raise ValueError(
                "La convención del protocolo aplica solo a negaciones sin plazo explícito."
            )
        return self


type Antiguedad = NonNegativeInt | RangoFecha | None


class DiagnosticoClinico(ModeloEST01):
    codigo_cie10: CodigoCIE10 = Field(
        description="Código CIE-10 normalizado: E11 (diabetes tipo 2), E10 (tipo 1) u otro."
    )
    antiguedad: Antiguedad = Field(
        default=None, description="Antigüedad en años o rango de fechas del diagnóstico."
    )


class Hallazgos(ModeloEST01):
    """Valores clínicos observados y sus posiciones. Una lista vacía indica ausencia de evidencia."""

    edad: list[Evidencia[NonNegativeInt]] = Field(default_factory=list)
    diagnostico: list[Evidencia[DiagnosticoClinico]] = Field(
        default_factory=list,
        description="Diagnóstico codificado en CIE-10 con antigüedad en años o rango de fechas.",
    )
    hba1c: list[Evidencia[float]] = Field(default_factory=list, description="HbA1c en porcentaje.")
    embarazo: list[Evidencia[bool]] = Field(default_factory=list)
    renal: list[Evidencia[float]] = Field(default_factory=list, description="VFG en mL/min.")
    insulina: list[Evidencia[bool]] = Field(default_factory=list)
    otro_estudio: list[Evidencia[Participacion]] = Field(default_factory=list)


@dataclass(frozen=True)
class Criterio:
    estado: Estado
    intervalo: Intervalo | None = None
    metadato: str | None = None
    codigo_cie10: CodigoCIE10 | None = None


def _estado(condicion: bool) -> Estado:
    return "cumple" if condicion else "no_cumple"


def _diagnostico(
    valor: DiagnosticoClinico, fechas: FechasProtocolo, codigo_requerido: str, anios: int
) -> Estado:
    if valor.codigo_cie10 != codigo_requerido:
        return "no_cumple"
    antiguedad = valor.antiguedad
    if isinstance(antiguedad, int):
        return _estado(antiguedad >= anios)
    corte = fechas.limite_diagnostico
    if (
        antiguedad is None
        or antiguedad.inicio > fechas.referencia
        or antiguedad.inicio <= corte < antiguedad.fin
    ):
        return "sin_info"
    return _estado(antiguedad.fin <= corte)


def _otro_estudio(valor: Participacion, fechas: FechasProtocolo, meses: int) -> Estado:
    if valor.tipo == "negada":
        if valor.convencion_protocolo:
            return "no_cumple"
        if valor.meses is None or valor.meses < meses:
            return "sin_info"
        return "no_cumple"
    if valor.tipo == "actual":
        return "cumple"
    if valor.meses is not None:
        en_ventana = valor.meses <= meses
    else:
        rango, corte = valor.fecha, fechas.inicio_ventana_otro_estudio
        if rango is None or rango.inicio > fechas.referencia or rango.inicio < corte <= rango.fin:
            return "sin_info"
        en_ventana = rango.inicio >= corte
    if en_ventana:
        return "cumple"
    return "no_cumple" if valor.tipo == "finalizada" else "sin_info"


def _resolver[T](
    hallazgos: list[Evidencia[T]], clasificar: Callable[[T], Estado], verificar: VerificarCita
) -> Criterio:
    estados: dict[Estado, Intervalo] = {}
    for evidencia in hallazgos:
        if verificar(*evidencia.intervalo) is None:
            return Criterio("sin_info")
        estados.setdefault(clasificar(evidencia.valor), evidencia.intervalo)
    if len(estados) == 1:
        estado, intervalo = next(iter(estados.items()))
        return Criterio(estado, intervalo)
    return Criterio("sin_info")


def _resolver_diagnostico(
    hallazgos: list[Evidencia[DiagnosticoClinico]],
    fechas: FechasProtocolo,
    codigo_requerido: str,
    anios: int,
    verificar: VerificarCita,
) -> Criterio:
    criterio = _resolver(
        hallazgos,
        lambda valor: _diagnostico(valor, fechas, codigo_requerido, anios),
        verificar,
    )
    if criterio.intervalo is None:
        return criterio
    codigos = {evidencia.valor.codigo_cie10 for evidencia in hallazgos}
    codigo = next(iter(codigos)) if len(codigos) == 1 else None
    return Criterio(criterio.estado, criterio.intervalo, criterio.metadato, codigo)


def _resolver_estudio(
    hallazgos: list[Evidencia[Participacion]],
    fechas: FechasProtocolo,
    meses: int,
    verificar: VerificarCita,
) -> Criterio:
    def clasificar(valor: Participacion) -> Estado:
        return _otro_estudio(valor, fechas, meses)

    recientes = [e for e in hallazgos if clasificar(e.valor) == "cumple"]
    hay_participacion_actual = any(e.valor.tipo == "actual" for e in recientes)
    negaciones = [
        e for e in hallazgos
        if e.valor.tipo == "negada" and (e.valor.meses is not None or hay_participacion_actual)
    ]
    # Un estudio antiguo o una negación en presente no contradicen un estudio ya finalizado
    # dentro de la ventana. Una negación con plazo sí puede contradecirlo.
    return _resolver(recientes + negaciones if recientes else hallazgos, clasificar, verificar)


def aplicar_protocolo(
    hallazgos: Hallazgos,
    sexo: str,
    protocolo: ProtocoloEST01,
    fechas: FechasProtocolo,
    verificar: VerificarCita,
) -> dict[str, Criterio]:
    """Verificar las citas y aplicar umbrales y excepciones a los valores extraídos."""
    inclusion, exclusion = protocolo.inclusion, protocolo.exclusion
    edad, hba1c = inclusion.edad, inclusion.hba1c
    criterios = {
        "edad": _resolver(hallazgos.edad, lambda n: _estado(
            edad.minimo_anios_inclusive <= n <= edad.maximo_anios_inclusive
        ), verificar),
        "diagnostico": _resolver_diagnostico(
            hallazgos.diagnostico,
            fechas,
            inclusion.diagnostico.codigo_cie10_referencia,
            inclusion.diagnostico.antiguedad_minima_anios_inclusive,
            verificar,
        ),
        "hba1c": _resolver(hallazgos.hba1c, lambda n: _estado(
            hba1c.minimo_porcentaje_inclusive <= n <= hba1c.maximo_porcentaje_inclusive
        ), verificar),
        "renal": _resolver(hallazgos.renal, lambda n: _estado(
            n < exclusion.renal.vfg_menor_que_ml_min
        ), verificar),
        "embarazo": _resolver(hallazgos.embarazo, _estado, verificar),
        "insulina": _resolver(hallazgos.insulina, _estado, verificar),
        "otro_estudio": _resolver_estudio(
            hallazgos.otro_estudio, fechas, exclusion.otro_estudio.ventana_meses, verificar
        ),
    }
    embarazo = exclusion.embarazo.no_aplica
    if sexo == str(embarazo.sexo_biologico_codigo):
        criterios["embarazo"] = Criterio("no_aplica", metadato="sexo_biologico_codigo")
    else:
        edad_embarazo = _resolver(hallazgos.edad, lambda n: _estado(
            n > embarazo.edad_mayor_que_anios
        ), verificar)
        if edad_embarazo.estado == "cumple":
            criterios["embarazo"] = Criterio("no_aplica", edad_embarazo.intervalo)
    return criterios


def decidir(criterios: dict[str, Criterio], protocolo: ProtocoloEST01) -> str:
    """Derivar la decisión global con independencia del método de extracción."""
    inclusiones = [criterios[clave].estado for clave, _ in protocolo.inclusion]
    exclusiones = [criterios[clave].estado for clave, _ in protocolo.exclusion]
    if "no_cumple" in inclusiones or "cumple" in exclusiones:
        return "no_candidato"
    if all(estado == "cumple" for estado in inclusiones) and all(
        estado in ("no_cumple", "no_aplica") for estado in exclusiones
    ):
        return "candidato"
    return "revisar"
