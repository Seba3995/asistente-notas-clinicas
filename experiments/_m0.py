"""Línea base de patrones literales para el protocolo ficticio EST-01."""

import re
from calendar import monthrange
from collections.abc import Callable
from datetime import date

from experiments._elegibilidad import (
    DiagnosticoClinico,
    Hallazgos,
    Participacion,
    RangoFecha,
)

MESES = dict(zip((
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
    "septiembre", "octubre", "noviembre", "diciembre",
), range(1, 13), strict=True))
FECHA = rf"\d{{4}}-\d{{2}}-\d{{2}}|(?:{'|'.join(MESES)}) de \d{{4}}|\d{{4}}"
DECIMAL = r"\d+(?:[.,]\d+)?(?![.,]\d)"
DOSIS_INSULINA = r"(?: (?:glargina|NPH))? \d+ (?:UI|U)(?: cada noche| en la mañana| al día)?"
OTRO_MEDICAMENTO = rf"[\w-]+ {DECIMAL} (?:mg|g|mcg)(?: cada \d+ horas?| al día| diarios?)?"


def frase(patron: str, *, campo_en_lista: bool = False) -> re.Pattern[str]:
    """Reconocer una frase explícita y capturarla sin sus separadores."""
    separador = r"[.!?;\n]|,\s+" if campo_en_lista else r"[.!?;\n]"
    return re.compile(
        rf"(?:^|{separador})[ \t]*(?P<cita>{patron})(?=[ \t]*(?:{separador}|$))",
        re.IGNORECASE,
    )


PATRONES = {
    "edad": frase(r"(?:paciente (?:hombre |mujer |varón )?de |edad: )(?P<valor>\d+) años"),
    "diagnostico": frase(
        r"(?:antecedentes: )?diabetes (?:mellitus )?tipo 2"
        rf"(?: (?:(?:diagnosticad[ao] en|desde) (?P<fecha>{FECHA})"
        r"|diagnosticad[ao] hace (?P<anios>\d+) años?))?",
        campo_en_lista=True,
    ),
    "hba1c": frase(
        r"(?:(?:laboratorio(?: reciente)?|exámenes(?: recientes)?): )?"
        rf"(?:HbA1c|hemoglobina glicosilada)\s*:?\s*(?P<valor>{DECIMAL})(?:\s*%)?",
        campo_en_lista=True,
    ),
    "renal": frase(rf"VFG(?: estimada)?\s*:?\s*(?P<valor>{DECIMAL})\s*mL/min", campo_en_lista=True),
    "embarazo": frase(
        r"(?P<negacion>sin embarazo|no está embarazada|"
        r"(?:test|prueba) de embarazo negativ[ao])"
        r"|(?:cursa (?:un )?)?embarazo de \d+ semanas?|está embarazada"
        r"|(?:test|prueba) de embarazo positiv[ao]"
    ),
    "insulina": frase(
        r"(?P<negacion>no (?:usa|recibe) insulina|sin insulina)"
        rf"|(?:usa|recibe) insulina(?: desde \d{{4}}|{DOSIS_INSULINA})?"
        rf"|(?:medicamentos(?: actuales)?|tratamiento actual): "
        rf"(?:{OTRO_MEDICAMENTO}, )*insulina{DOSIS_INSULINA}(?:, {OTRO_MEDICAMENTO})*"
    ),
    "otro_estudio": frase(
        r"(?P<negacion>(?P<negacion_protocolo>no participa en otros estudios clínicos)"
        r"|no ha participado en (?:otros estudios clínicos|otro estudio clínico)"
        r" en los últimos (?P<meses_negados>\d+) meses)"
        r"|participa(?: actualmente)? en otro estudio(?: clínico)?"
        r"|participa actualmente en el estudio [A-Z]+-\d+"
        r"|(?:participó en (?:otro|un) estudio(?: clínico)?"
        r"(?P<fin_narrado> que terminó)?|(?P<fin_directo>terminó) (?:otro|un) estudio(?: clínico)?)"
        rf" (?:en (?P<fecha>{FECHA})|hace (?P<meses>\d+) meses?)"
    ),
}


def _rango_fecha(texto: str) -> RangoFecha | None:
    try:
        if "-" in texto:
            dia = date.fromisoformat(texto)
            return RangoFecha(inicio=dia, fin=dia)
        if texto.isdecimal():
            anio = int(texto)
            return RangoFecha(inicio=date(anio, 1, 1), fin=date(anio, 12, 31))
        mes, anio = texto.casefold().split(" de ")
        numero, anio = MESES[mes], int(anio)
        return RangoFecha(
            inicio=date(anio, numero, 1), fin=date(anio, numero, monthrange(anio, numero)[1])
        )
    except ValueError:
        return None


def _diagnostico_dm2(match: re.Match[str]) -> DiagnosticoClinico:
    if match["anios"]:
        antiguedad = int(match["anios"])
    elif match["fecha"]:
        antiguedad = _rango_fecha(match["fecha"])
    else:
        antiguedad = None
    return DiagnosticoClinico(codigo_cie10="E11", antiguedad=antiguedad)


def _participacion(match: re.Match[str]) -> Participacion:
    if match["negacion"]:
        if match["negacion_protocolo"]:
            return Participacion(tipo="negada", convencion_protocolo=True)
        meses = int(match["meses_negados"]) if match["meses_negados"] else None
        return Participacion(tipo="negada", meses=meses)
    if not match["meses"] and not match["fecha"]:
        return Participacion(tipo="actual")
    tipo = "finalizada" if match["fin_directo"] or match["fin_narrado"] else "previa"
    if match["meses"]:
        return Participacion(tipo=tipo, meses=int(match["meses"]))
    return Participacion(tipo=tipo, fecha=_rango_fecha(match["fecha"]))


def _numero(match: re.Match[str]) -> float:
    return float(match["valor"].replace(",", "."))


def _evidencias[T](
    clave: str, texto: str, valor: Callable[[re.Match[str]], T]
) -> list[dict]:
    return [
        {"valor": valor(match), "intervalo": match.span("cita")}
        for match in PATRONES[clave].finditer(texto)
    ]


def extraer(texto_protegido: str) -> Hallazgos:
    """Extraer valores y posiciones en el contrato común de EST-01."""
    return Hallazgos.model_validate({
        "edad": _evidencias("edad", texto_protegido, lambda m: int(m["valor"])),
        "diagnostico": _evidencias("diagnostico", texto_protegido, _diagnostico_dm2),
        "hba1c": _evidencias("hba1c", texto_protegido, _numero),
        "renal": _evidencias("renal", texto_protegido, _numero),
        "embarazo": _evidencias("embarazo", texto_protegido, lambda m: not m["negacion"]),
        "insulina": _evidencias("insulina", texto_protegido, lambda m: not m["negacion"]),
        "otro_estudio": _evidencias("otro_estudio", texto_protegido, _participacion),
    })
