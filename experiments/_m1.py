"""Extractor NLP clínico determinista (M1) con spaCy para EST-01."""

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import spacy
from spacy.language import Language
from spacy.tokens import Doc, Span

from experiments._elegibilidad import (
    Antiguedad,
    DiagnosticoClinico,
    Hallazgos,
    Participacion,
    RangoFecha,
)

MODELO_SPACY = "es_core_news_sm"

MESES = {
    "enero": 1, "ene": 1,
    "febrero": 2, "feb": 2,
    "marzo": 3, "mar": 3,
    "abril": 4, "abr": 4,
    "mayo": 5, "may": 5,
    "junio": 6, "jun": 6,
    "julio": 7, "jul": 7,
    "agosto": 8, "ago": 8,
    "septiembre": 9, "setiembre": 9, "sep": 9, "sept": 9,
    "octubre": 10, "oct": 10,
    "noviembre": 11, "nov": 11,
    "diciembre": 12, "dic": 12,
}
_MES_PAT = "|".join(sorted(MESES, key=len, reverse=True))
_DECIMAL = r"\d+(?:[.,]\d+)?(?![.,]\d)"

_SECCION = re.compile(
    r"^(?P<rotulo>antecedentes|historia clínica|diagnósticos|exámenes(?: recientes)?|"
    r"laboratorio(?: reciente)?|función renal|medicamentos(?: actuales)?|"
    r"tratamiento(?: actual)?|fármacos|plan|indicaciones|conducta|sugerencias)\s*:\s*",
    re.IGNORECASE,
)
_SECCION_PLAN = {"plan", "indicaciones", "conducta", "sugerencias"}
_SECCION_MEDS = {
    "medicamentos",
    "medicamentos actuales",
    "tratamiento",
    "tratamiento actual",
    "fármacos",
}

_INCERTIDUMBRE = re.compile(
    r"(?:^|,\s*)\bsi\b|\ben caso de\b|\beventual(?:mente)?\b|\bposible(?:mente)?\b|"
    r"\bprobable(?:mente)?\b|\bsospech\w*\b|\bdescartar\b|\bevaluar inicio\b|"
    r"\bconsiderar\b|\bsuger\w*\b|\bpendiente\b|\bpor confirmar\b|\ba confirmar\b|"
    r"\bsi persiste\b|\bpodría\b|\biniciaría\b",
    re.IGNORECASE,
)

_EDAD = re.compile(
    r"(?:paciente(?:\s+(?:hombre|mujer|varón|masculino|femenino))?(?:\s+de|\s*,)?\s+"
    r"|(?:hombre|mujer|varón|masculino|femenino)\s+de\s+"
    r"|edad\s*:?\s*)"
    r"(?P<valor>\d{1,3})\s*(?:años?|a\.?)(?![\w])"
    r"|(?P<valor_alt>\d{1,3})\s*años?\s+de\s+edad\b",
    re.IGNORECASE,
)

_DM2 = re.compile(
    r"\b(?:diabetes(?:\s+mellitus)?\s+tipo\s*(?:2|II)|DM\s*tipo\s*(?:2|II)|"
    r"DM\s*2|DMT2|DMII|E11(?:\.\d)?)\b",
    re.IGNORECASE,
)
_DM1 = re.compile(
    r"\b(?:diabetes(?:\s+mellitus)?\s+tipo\s*(?:1|I)(?!I)|DM\s*tipo\s*(?:1|I)(?!I)|"
    r"DM\s*1|DMT1|DMI(?!I)|E10(?:\.\d)?)\b",
    re.IGNORECASE,
)
_NEG_DM = re.compile(
    r"\b(?:sin\s+diabetes(?:\s+mellitus)?(?:\s+tipo\s*2)?|"
    r"no\s+(?:tiene|presenta|padece)\s+diabetes(?:\s+mellitus)?(?:\s+tipo\s*2)?|"
    r"no\s+diabétic[oa]|sin\s+DM2?)\b",
    re.IGNORECASE,
)

_HBA1C = re.compile(
    r"\b(?:Hb\s*A1c|HbA1c|A1c|hemoglobina\s+(?:glicosilada|glucosilada|glicada|A1c))"
    rf"(?:\s*(?:de|:|=))?\s*(?P<valor>{_DECIMAL})(?:\s*%)?",
    re.IGNORECASE,
)

_RENAL = re.compile(
    r"\b(?:VFG|TFG|eGFR|FG|(?:velocidad\s+de\s+)?filtración\s+glomerular)"
    r"(?:\s+(?:estimada|calculada|CKD-EPI|MDRD))?"
    rf"(?:\s*(?:de|:|=))?\s*(?P<valor>{_DECIMAL})"
    r"(?:\s*mL/min(?:/1[.,]73\s*m2?)?)?",
    re.IGNORECASE,
)

_EMBARAZO_TERM = re.compile(
    r"\b(?:embaraz\w*|gestaci[oó]n|gestante|gravidez|BHCG|beta-?HCG|subunidad\s+beta)\b",
    re.IGNORECASE,
)
_EMBARAZO_NEG = re.compile(
    r"\b(?:sin\s+embarazo|no\s+(?:está|se\s+encuentra)\s+embarazada|"
    r"niega\s+embarazo|descarta\s+embarazo|"
    r"(?:test|prueba)\s+de\s+embarazo\s+negativ[ao]|"
    r"(?:BHCG|beta-?HCG|subunidad\s+beta)\s+negativ[ao])\b",
    re.IGNORECASE,
)
_EMBARAZO_POS = re.compile(
    r"\b(?:cursa\s+(?:un\s+)?embarazo|embarazo\s+de\s+\d+\s+semanas?|"
    r"está\s+embarazada|gestante|gestaci[oó]n\s+de\s+\d+\s+semanas?|"
    r"(?:test|prueba)\s+de\s+embarazo\s+positiv[ao]|"
    r"(?:BHCG|beta-?HCG|subunidad\s+beta)\s+positiv[ao])\b",
    re.IGNORECASE,
)

_INSULINA_TERM = re.compile(
    r"\b(?:insulina(?:\s+(?:glargina|detemir|degludec|NPH|lispro|aspart|glulisina|"
    r"cristalina|lenta|ultrarrápida|basal|prandial))?|"
    r"Lantus|Toujeo|Tresiba|Levemir|Humalog|NovoRapid|Apidra|insulinorrequiriente)\b",
    re.IGNORECASE,
)
_INSULINA_DOSIS = re.compile(
    rf"{_INSULINA_TERM.pattern}\s+{_DECIMAL}\s*(?:UI|U)\b",
    re.IGNORECASE,
)
_INSULINA_NEG_PRE = re.compile(
    r"\b(?:no\s+(?:usa|utiliza|recibe|requiere|administra|está\s+en\s+tratamiento\s+con)"
    r"|sin(?:\s+uso\s+de)?|niega(?:\s+uso\s+de)?|no\s+es|no)\s+$",
    re.IGNORECASE,
)
_INSULINA_NEG_POST = re.compile(
    r"^\s*(?:suspendid[ao]|discontinuad[ao]|retirad[ao]|no\s+iniciad[ao])\b",
    re.IGNORECASE,
)
_INSULINA_USO_PRE = re.compile(
    r"\b(?:usa|utiliza|recibe|administra|en\s+tratamiento\s+con|en\s+esquema\s+con|"
    r"usuari[oa]\s+de|trata(?:do|da)?\s+con)\s+$",
    re.IGNORECASE,
)

_ESTUDIO_TERM = re.compile(
    r"\b(?:estudios?\s+clínicos?|ensayos?\s+clínicos?|protocolo\s+de\s+investigación|"
    r"(?:otro|un)\s+estudio(?:\s+clínico)?|estudio\s+[A-Z]+-\d+)\b",
    re.IGNORECASE,
)
_ESTUDIO_PROTOCOLO_NEG = re.compile(
    r"\bno\s+participa\s+en\s+otros\s+estudios\s+clínicos\b",
    re.IGNORECASE,
)
_ESTUDIO_NEG_PLAZO = re.compile(
    r"\bno\s+(?:ha\s+participado|participó|participa)\s+en\s+"
    r"(?:otros?\s+(?:estudios?|ensayos?)(?:\s+clínicos?)?|un\s+(?:estudio|ensayo)(?:\s+clínico)?)"
    r"\s+en\s+los\s+últimos\s+(?P<cantidad>\d+)\s+(?P<unidad>mes(?:es)?|años?)\b",
    re.IGNORECASE,
)
_ESTUDIO_NEG_GENERAL = re.compile(
    r"\b(?:no\s+(?:participa|ha\s+participado|participó)|niega\s+participación|sin\s+participación)\b",
    re.IGNORECASE,
)
_ESTUDIO_FIN = re.compile(
    r"\b(?:termin[oó]|finaliz[oó]|concluy[oó]|culmin[oó]|egres[oó])\b",
    re.IGNORECASE,
)
_ESTUDIO_PREV = re.compile(
    r"\b(?:particip[oó]|estuvo|integr[oó]|form[oó]\s+parte)\b",
    re.IGNORECASE,
)
_ESTUDIO_ACTUAL = re.compile(
    r"\b(?:participa(?:\s+actualmente)?|actualmente\s+en|enrolad[ao]|incluid[ao]\s+en)\b",
    re.IGNORECASE,
)

_FECHA_ISO = re.compile(r"\b(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})\b")
_FECHA_DMY = re.compile(r"\b(?P<d>\d{1,2})[/-](?P<m>\d{1,2})[/-](?P<y>\d{4})\b")
_FECHA_D_MES_Y = re.compile(
    rf"\b(?P<d>\d{{1,2}})\s+de\s+(?P<mes>{_MES_PAT})\.?\s+de\s+(?P<y>\d{{4}})\b",
    re.IGNORECASE,
)
_FECHA_MES_Y = re.compile(
    rf"\b(?P<mes>{_MES_PAT})\.?\s+(?:de\s+)?(?P<y>\d{{4}})\b",
    re.IGNORECASE,
)
_FECHA_MY = re.compile(r"\b(?P<m>0?[1-9]|1[0-2])[/-](?P<y>\d{4})\b")
_FECHA_Y = re.compile(r"\b(?:en|desde)\s+(?P<y>(?:19|20)\d{2})\b", re.IGNORECASE)
_DURACION = re.compile(
    r"\b(?:(?:desde\s+)?hace\s+(?P<n1>\d+)\s+(?P<u1>años?|mes(?:es)?)|"
    r"(?P<n2>\d+)\s+(?P<u2>años?|mes(?:es)?)\s+de\s+evolución)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _Clausula:
    texto: str
    inicio: int
    fin: int
    seccion: str | None
    span: Span


@lru_cache(maxsize=1)
def cargar_nlp() -> Language:
    """Cargar el pipeline de spaCy en español una sola vez por proceso."""
    return spacy.load(MODELO_SPACY, disable=["ner"])


def _recortar(texto: str, inicio: int, fin: int) -> tuple[int, int]:
    while inicio < fin and texto[inicio].isspace():
        inicio += 1
    while fin > inicio and (texto[fin - 1].isspace() or texto[fin - 1] in ".;,"):
        fin -= 1
    return inicio, fin


def _segmentar(doc: Doc) -> list[_Clausula]:
    """Dividir el documento en oraciones usando spaCy y etiquetar secciones."""
    clausulas: list[_Clausula] = []
    seccion_actual: str | None = None
    for sent in doc.sents:
        inicio, fin = _recortar(doc.text, sent.start_char, sent.end_char)
        if inicio >= fin:
            continue
        fragmento = doc.text[inicio:fin]
        rotulo = _SECCION.match(fragmento)
        if rotulo:
            seccion_actual = " ".join(rotulo["rotulo"].casefold().split())
        else:
            seccion_actual = None
        clausulas.append(_Clausula(fragmento, inicio, fin, seccion_actual, sent))
    return clausulas


def _subclausulas_por_coma(clausula: _Clausula) -> list[tuple[str, int, int]]:
    """Partir una cláusula en ítems separados por coma preservando índices exactos."""
    partes: list[tuple[str, int, int]] = []
    cursor = 0
    for match in re.finditer(r",\s+", clausula.texto):
        inicio, fin = _recortar(
            clausula.texto, cursor, match.start()
        )
        if inicio < fin:
            partes.append((
                clausula.texto[inicio:fin],
                clausula.inicio + inicio,
                clausula.inicio + fin,
            ))
        cursor = match.end()
    inicio, fin = _recortar(clausula.texto, cursor, len(clausula.texto))
    if inicio < fin:
        partes.append((
            clausula.texto[inicio:fin],
            clausula.inicio + inicio,
            clausula.inicio + fin,
        ))
    return partes


def _es_interrogativa_o_incierta(clausula: _Clausula) -> bool:
    if "?" in clausula.texto or "¿" in clausula.texto:
        return True
    if _INCERTIDUMBRE.search(clausula.texto):
        return True
    lemas = {token.lemma_.casefold() for token in clausula.span}
    return bool(lemas & {"sospechar", "considerar", "evaluar"})


def _parsear_fecha(texto: str) -> RangoFecha | None:
    try:
        if match := _FECHA_ISO.search(texto):
            dia = date(int(match["y"]), int(match["m"]), int(match["d"]))
            return RangoFecha(inicio=dia, fin=dia)
        if match := _FECHA_DMY.search(texto):
            dia = date(int(match["y"]), int(match["m"]), int(match["d"]))
            return RangoFecha(inicio=dia, fin=dia)
        if match := _FECHA_D_MES_Y.search(texto):
            mes = MESES[match["mes"].casefold()]
            dia = date(int(match["y"]), mes, int(match["d"]))
            return RangoFecha(inicio=dia, fin=dia)
        if match := _FECHA_MES_Y.search(texto):
            mes, anio = MESES[match["mes"].casefold()], int(match["y"])
            return RangoFecha(
                inicio=date(anio, mes, 1),
                fin=date(anio, mes, monthrange(anio, mes)[1]),
            )
        if match := _FECHA_MY.search(texto):
            mes, anio = int(match["m"]), int(match["y"])
            return RangoFecha(
                inicio=date(anio, mes, 1),
                fin=date(anio, mes, monthrange(anio, mes)[1]),
            )
        if match := _FECHA_Y.search(texto):
            anio = int(match["y"])
            return RangoFecha(inicio=date(anio, 1, 1), fin=date(anio, 12, 31))
    except ValueError:
        return None
    return None


def _parsear_duracion_meses(texto: str) -> int | None:
    match = _DURACION.search(texto)
    if not match:
        return None
    cantidad = int(match["n1"] or match["n2"])
    unidad = (match["u1"] or match["u2"]).casefold()
    return cantidad * 12 if unidad.startswith("año") else cantidad


def _parsear_antiguedad(texto: str) -> Antiguedad:
    meses = _parsear_duracion_meses(texto)
    if meses is not None:
        return meses // 12
    return _parsear_fecha(texto)


def _extraer_edad(clausula: _Clausula) -> list[dict]:
    if _es_interrogativa_o_incierta(clausula):
        return []
    salida = []
    for sub, inicio, fin in _subclausulas_por_coma(clausula):
        match = _EDAD.search(sub)
        if not match:
            continue
        edad = int(match["valor"] or match["valor_alt"])
        salida.append({"valor": edad, "intervalo": (inicio, fin)})
    return salida


def _extraer_diagnostico(clausula: _Clausula) -> list[dict]:
    if _es_interrogativa_o_incierta(clausula) or clausula.seccion in _SECCION_PLAN:
        return []
    salida = []
    for sub, inicio, fin in _subclausulas_por_coma(clausula):
        if _NEG_DM.search(sub):
            salida.append({
                "valor": DiagnosticoClinico(codigo_cie10="otro", antiguedad=None),
                "intervalo": (inicio, fin),
            })
        elif _DM2.search(sub):
            salida.append({
                "valor": DiagnosticoClinico(
                    codigo_cie10="E11", antiguedad=_parsear_antiguedad(sub)
                ),
                "intervalo": (inicio, fin),
            })
        elif _DM1.search(sub):
            salida.append({
                "valor": DiagnosticoClinico(
                    codigo_cie10="E10", antiguedad=_parsear_antiguedad(sub)
                ),
                "intervalo": (inicio, fin),
            })
    return salida


def _extraer_hba1c(clausula: _Clausula) -> list[dict]:
    if _es_interrogativa_o_incierta(clausula) or clausula.seccion in _SECCION_PLAN:
        return []
    salida = []
    for sub, inicio, fin in _subclausulas_por_coma(clausula):
        match = _HBA1C.search(sub)
        if match:
            salida.append({
                "valor": float(match["valor"].replace(",", ".")),
                "intervalo": (inicio, fin),
            })
    return salida


def _extraer_renal(clausula: _Clausula) -> list[dict]:
    if _es_interrogativa_o_incierta(clausula) or clausula.seccion in _SECCION_PLAN:
        return []
    salida = []
    for sub, inicio, fin in _subclausulas_por_coma(clausula):
        match = _RENAL.search(sub)
        if match:
            salida.append({
                "valor": float(match["valor"].replace(",", ".")),
                "intervalo": (inicio, fin),
            })
    return salida


def _extraer_embarazo(clausula: _Clausula) -> list[dict]:
    if not _EMBARAZO_TERM.search(clausula.texto) or _es_interrogativa_o_incierta(clausula):
        return []
    intervalo = (clausula.inicio, clausula.fin)
    if _EMBARAZO_NEG.search(clausula.texto):
        return [{"valor": False, "intervalo": intervalo}]
    if _EMBARAZO_POS.search(clausula.texto):
        return [{"valor": True, "intervalo": intervalo}]
    return []


def _extraer_insulina(clausula: _Clausula) -> list[dict]:
    if not _INSULINA_TERM.search(clausula.texto):
        return []
    if _es_interrogativa_o_incierta(clausula) or clausula.seccion in _SECCION_PLAN:
        return []

    intervalo = (clausula.inicio, clausula.fin)
    match = _INSULINA_TERM.search(clausula.texto)
    assert match is not None
    previo = clausula.texto[: match.start()]
    # Limitar el alcance de la negación a la sub-cláusula más cercana.
    previo_local = re.split(r"[,;]|\b(?:pero|sin embargo|aunque)\b", previo, flags=re.IGNORECASE)[-1]
    posterior = clausula.texto[match.end() :]

    if _INSULINA_NEG_PRE.search(previo_local) or _INSULINA_NEG_POST.search(posterior):
        return [{"valor": False, "intervalo": intervalo}]

    if (
        clausula.seccion in _SECCION_MEDS
        or _INSULINA_USO_PRE.search(previo_local)
        or _INSULINA_DOSIS.search(clausula.texto)
        or match.group(0).casefold() == "insulinorrequiriente"
    ):
        return [{"valor": True, "intervalo": intervalo}]
    return []


def _extraer_otro_estudio(clausula: _Clausula) -> list[dict]:
    if not _ESTUDIO_TERM.search(clausula.texto) or _es_interrogativa_o_incierta(clausula):
        return []
    intervalo = (clausula.inicio, clausula.fin)
    texto = clausula.texto

    if match := _ESTUDIO_NEG_PLAZO.search(texto):
        cantidad = int(match["cantidad"])
        meses = cantidad * 12 if match["unidad"].casefold().startswith("año") else cantidad
        return [{"valor": Participacion(tipo="negada", meses=meses), "intervalo": intervalo}]

    if _ESTUDIO_PROTOCOLO_NEG.search(texto):
        return [{
            "valor": Participacion(tipo="negada", convencion_protocolo=True),
            "intervalo": intervalo,
        }]

    if _ESTUDIO_NEG_GENERAL.search(texto):
        return [{"valor": Participacion(tipo="negada"), "intervalo": intervalo}]

    meses = _parsear_duracion_meses(texto)
    fecha = None if meses is not None else _parsear_fecha(texto)
    if _ESTUDIO_FIN.search(texto) and (meses is not None or fecha is not None):
        return [{
            "valor": Participacion(tipo="finalizada", meses=meses, fecha=fecha),
            "intervalo": intervalo,
        }]
    if _ESTUDIO_PREV.search(texto) and (meses is not None or fecha is not None):
        return [{
            "valor": Participacion(tipo="previa", meses=meses, fecha=fecha),
            "intervalo": intervalo,
        }]
    if _ESTUDIO_ACTUAL.search(texto):
        return [{"valor": Participacion(tipo="actual"), "intervalo": intervalo}]
    return []


def extraer(texto_protegido: str) -> Hallazgos:
    """Extraer hallazgos clínicos con spaCy y reglas contextuales sobre texto protegido."""
    doc = cargar_nlp()(texto_protegido)
    clausulas = _segmentar(doc)
    edad: list[dict] = []
    diagnostico: list[dict] = []
    hba1c: list[dict] = []
    embarazo: list[dict] = []
    renal: list[dict] = []
    insulina: list[dict] = []
    otro_estudio: list[dict] = []

    for clausula in clausulas:
        edad.extend(_extraer_edad(clausula))
        diagnostico.extend(_extraer_diagnostico(clausula))
        hba1c.extend(_extraer_hba1c(clausula))
        embarazo.extend(_extraer_embarazo(clausula))
        renal.extend(_extraer_renal(clausula))
        insulina.extend(_extraer_insulina(clausula))
        otro_estudio.extend(_extraer_otro_estudio(clausula))

    return Hallazgos.model_validate({
        "edad": edad,
        "diagnostico": diagnostico,
        "hba1c": hba1c,
        "embarazo": embarazo,
        "renal": renal,
        "insulina": insulina,
        "otro_estudio": otro_estudio,
    })
