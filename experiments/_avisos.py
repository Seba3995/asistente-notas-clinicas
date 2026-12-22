"""Generación de avisos al médico tratante y registro de revisión humana (R7 / CA6)."""

import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import Field, model_validator

from experiments._elegibilidad import CodigoCIE10, Criterio
from experiments._enmascaramiento import _EMAIL, _MASK, _PHONE, _RUT
from experiments._protocolo import ModeloEST01, ProtocoloEST01
from experiments._reglas_negocio import ReglasNegocio

AccionMedico = Literal["visto", "acepto_evaluar", "descarto"]

_PATRON_PACIENTE = re.compile(r"^PAC-[0-9]{3}$")
_NOMBRES_CRITERIO = {
    "edad": "edad",
    "diagnostico": "DM2 >=1 año",
    "hba1c": "HbA1c",
    "embarazo": "embarazo",
    "renal": "VFG",
    "insulina": "insulina",
    "otro_estudio": "otro estudio",
}


class AvisoMedico(ModeloEST01):
    """Aviso breve y sin datos personales dirigido al médico tratante (R7 / CA6)."""

    paciente_id: str = Field(pattern=r"^PAC-[0-9]{3}$")
    estudio_id: Literal["EST-01"]
    texto: str = Field(min_length=1)
    palabras: int = Field(ge=1, le=60)
    criterios_cumplidos: tuple[str, ...]
    criterios_pendientes: tuple[str, ...]
    codigo_cie10: CodigoCIE10 | None = None

    @model_validator(mode="after")
    def validar_contenido_aviso(self) -> "AvisoMedico":
        conteo = len(self.texto.split())
        if conteo != self.palabras or conteo > 60:
            raise ValueError("El aviso supera el límite de 60 palabras o el conteo no coincide.")
        if self.paciente_id not in self.texto:
            raise ValueError("El aviso debe identificar al paciente mediante su código PAC-###.")
        if contiene_datos_personales(self.texto):
            raise ValueError("El aviso contiene posibles datos personales o máscaras.")
        return self


class RegistroRevision(ModeloEST01):
    """Registro de la acción humana del médico tratante respecto de un aviso (R7)."""

    paciente_id: str = Field(pattern=r"^PAC-[0-9]{3}$")
    estudio_id: Literal["EST-01"]
    accion: AccionMedico
    registrado_utc: str = Field(min_length=1)


def contiene_datos_personales(texto: str, fragmentos_prohibidos: tuple[str, ...] = ()) -> bool:
    """Comprobar ausencia de correos, teléfonos, RUT, máscaras o fragmentos enmascarados."""
    if _MASK in texto:
        return True
    if any(patron.search(texto) for patron in (_EMAIL, _PHONE, _RUT)):
        return True
    texto_cf = texto.casefold()
    return any(
        frag.strip() and frag.strip().casefold() in texto_cf
        for frag in fragmentos_prohibidos
    )


def generar_aviso(
    paciente_id: str,
    decision: str,
    criterios: dict[str, Criterio],
    protocolo: ProtocoloEST01,
    reglas_negocio: ReglasNegocio,
) -> AvisoMedico | None:
    """Emitir un aviso breve (<=60 palabras) solo para posibles candidatos (R7 / CA6)."""
    regla_aviso = reglas_negocio.reglas.R7
    if decision != regla_aviso.resultado_que_activa_aviso:
        return None
    if not _PATRON_PACIENTE.fullmatch(paciente_id):
        raise ValueError("El código de paciente no cumple el patrón PAC-### exigido en R7.")

    inclusiones = tuple(clave for clave, _ in protocolo.inclusion)
    exclusiones = tuple(clave for clave, _ in protocolo.exclusion)

    cumplidos: list[str] = []
    pendientes: list[str] = []
    for clave in inclusiones:
        estado = criterios[clave].estado
        etiqueta = _NOMBRES_CRITERIO[clave]
        if clave == "diagnostico" and criterios[clave].codigo_cie10:
            etiqueta = f"{etiqueta} ({criterios[clave].codigo_cie10})"
        if estado == "cumple":
            cumplidos.append(etiqueta)
        elif estado == "sin_info":
            pendientes.append(etiqueta)
    for clave in exclusiones:
        if criterios[clave].estado == "sin_info":
            pendientes.append(_NOMBRES_CRITERIO[clave])

    cumplidos_txt = ", ".join(cumplidos) if cumplidos else "ninguno"
    pendientes_txt = ", ".join(pendientes) if pendientes else "ninguno"
    texto = (
        f"Posible candidato {protocolo.estudio_id}: {paciente_id}. "
        f"Cumple: {cumplidos_txt}; sin exclusiones confirmadas. "
        f"Pendientes: {pendientes_txt}. "
        "Verifique evidencia y decida si conversa con el paciente; "
        "el equipo científico confirma elegibilidad."
    )
    palabras = len(texto.split())
    if palabras > regla_aviso.max_palabras:
        raise ValueError("El aviso generado excede el límite máximo de palabras de R7.")

    return AvisoMedico(
        paciente_id=paciente_id,
        estudio_id=protocolo.estudio_id,
        texto=texto,
        palabras=palabras,
        criterios_cumplidos=tuple(cumplidos),
        criterios_pendientes=tuple(pendientes),
        codigo_cie10=criterios["diagnostico"].codigo_cie10,
    )


def registrar_accion(
    paciente_id: str,
    accion: AccionMedico,
    protocolo: ProtocoloEST01,
) -> RegistroRevision:
    """Registrar la respuesta del médico tratante frente a un aviso (visto/acepto/descarto)."""
    return RegistroRevision(
        paciente_id=paciente_id,
        estudio_id=protocolo.estudio_id,
        accion=accion,
        registrado_utc=datetime.now(UTC).isoformat(),
    )
