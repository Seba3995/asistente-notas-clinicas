"""Preparación local de notas ficticias antes de extraer antecedentes."""

import re
from dataclasses import dataclass, field

_MASK = "█"
_SEX_CODES = {"1", "2", "3", "93", "99"}
_EMAIL = re.compile(r"[\w.+%'-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\w)(?:\+56[ .-]*)?[2-9](?:[ .-]*[0-9]){8}(?!\w)")
_RUT = re.compile(
    r"(?<!\w)(?:[0-9]{1,2}\.[0-9]{3}\.[0-9]{3}|[0-9]{7,8})"
    r"[ \t]*[-–][ \t]*[0-9Kk](?!\w)"
)
_CODE = re.compile(r"\b(?:PAC|NOTA|MED)-[0-9]+\b", re.IGNORECASE)
_NAME_FIELD = re.compile(
    r"\b(?:datos de contacto|nombre(?: del paciente)?|paciente)"
    r"[ \t]*[:=][ \t]*(?P<value>[^,;.!?\r\n]*)",
    re.IGNORECASE,
)
_NAME_WORD = r"[A-ZÁÉÍÓÚÑÜ][^\W\d_]+(?:['’-][^\W\d_]+)*"
_FULL_NAME = re.compile(
    rf"{_NAME_WORD}(?:[ \t]+(?:(?:de|del|la|los|y)[ \t]+)*{_NAME_WORD}){{1,4}}"
)
_CONTACT_FIELDS = {
    "correo_dudoso": r"\b(?:correo(?: electrónico)?|e-?mail)",
    "telefono_dudoso": r"\b(?:tel[eé]fono|tel\.?|celular|m[oó]vil)",
    "rut_dudoso": r"\b(?:RUT|RUN)",
}
_RESIDUAL_SIGNALS = {
    "correo_dudoso": re.compile(r"@|\barroba\b", re.IGNORECASE),
    "telefono_dudoso": re.compile(r"\+56(?![0-9])"),
    "rut_dudoso": re.compile(r"\b(?:RUT|RUN)\b[ \t]+[0-9]", re.IGNORECASE),
    "nombre_dudoso": re.compile(r"\b(?:Sr|Sra|Dr|Dra)\.[ \t]+", re.IGNORECASE),
}


@dataclass(frozen=True)
class NotaPreparada:
    """Entrada protegida para el extractor, con posiciones de caracteres intactas."""

    texto: str = field(repr=False)
    sexo_biologico_codigo: str | None
    fragmentos_enmascarados: int

    def intervalos_enmascarados(self) -> tuple[tuple[int, int], ...]:
        """Ubicar cada máscara en el texto original, con extremo final exclusivo."""
        return tuple(match.span() for match in re.finditer(f"{_MASK}+", self.texto))

    def cita_literal(self, original: str, inicio: int, fin: int) -> str | None:
        """Recuperar localmente una cita exacta si el intervalo está intacto."""
        if not 0 <= inicio < fin <= len(self.texto) or len(original) != len(self.texto):
            return None
        fragmento = self.texto[inicio:fin]
        if _MASK in fragmento or fragmento != original[inicio:fin]:
            return None
        return fragmento


@dataclass(frozen=True)
class RevisionLocal:
    """Resultado bloqueado que contiene categorías de duda sin texto de la nota."""

    motivos: tuple[str, ...]


def _name_spans(text: str) -> tuple[list[tuple[int, int]], bool]:
    spans = []
    uncertain = False
    for match in _NAME_FIELD.finditer(text):
        value = match["value"].rstrip()
        if not _FULL_NAME.fullmatch(value):
            uncertain = True
            continue
        # Cubrir también las repeticiones del nombre confirmado en la nota.
        pattern = re.compile(rf"(?<!\w){re.escape(value)}(?!\w)", re.IGNORECASE)
        spans.extend(occurrence.span() for occurrence in pattern.finditer(text))
    return spans, uncertain


def _unresolved_fields(text: str) -> set[str]:
    reasons = {
        reason for reason, pattern in _RESIDUAL_SIGNALS.items() if pattern.search(text)
    }
    for reason, label in _CONTACT_FIELDS.items():
        pattern = rf"{label}[ \t]*[:=][ \t]*(.*?)(?=\.(?:[ \t]|$)|[,;!?\r\n]|$)"
        for match in re.finditer(pattern, text, re.IGNORECASE):
            value = match[1].strip()
            if not value or value.strip(_MASK):
                reasons.add(reason)
    return reasons


def validar_nota_protegida(texto: str, sexo: str | None) -> NotaPreparada | RevisionLocal:
    """Bloquear señales residuales antes de la inferencia, preservando las máscaras."""
    motivos = _unresolved_fields(texto)
    if not texto.strip():
        motivos.add("nota_vacia")
    if any(patron.search(texto) for patron in (_EMAIL, _PHONE, _RUT, _CODE)):
        motivos.add("identificador_residual")
    if any(not valor or valor.strip(_MASK) for valor in (
        match["value"].strip() for match in _NAME_FIELD.finditer(texto)
    )):
        motivos.add("nombre_dudoso")
    if motivos:
        return RevisionLocal(tuple(sorted(motivos)))
    return NotaPreparada(texto, sexo, len(re.findall(rf"{_MASK}+", texto)))


def preparar_nota(
    texto: str, sexo_biologico_codigo: str | None = None
) -> NotaPreparada | RevisionLocal:
    """Enmascarar identificadores antes de construir la entrada del extractor.

    Parameters
    ----------
    texto : str
        Nota ficticia mantenida en el entorno local.
    sexo_biologico_codigo : str or None
        Código del catálogo N.º 231 usado por el protocolo.

    Returns
    -------
    NotaPreparada or RevisionLocal
        Texto protegido o motivos de bloqueo para revisión local.
    """
    if not texto.strip():
        return RevisionLocal(("nota_vacia",))
    if _MASK in texto:
        return RevisionLocal(("marca_en_texto_original",))

    spans, name_uncertain = _name_spans(texto)
    for pattern in (_EMAIL, _PHONE, _RUT, _CODE):
        spans.extend(match.span() for match in pattern.finditer(texto))

    masked = list(texto)
    for start, end in spans:
        masked[start:end] = _MASK * (end - start)
    protected = "".join(masked)
    reasons = _unresolved_fields(protected)
    if name_uncertain:
        reasons.add("nombre_dudoso")
    if reasons:
        return RevisionLocal(tuple(sorted(reasons)))

    sex = sexo_biologico_codigo if sexo_biologico_codigo in _SEX_CODES else None
    fragments = len(re.findall(rf"{_MASK}+", protected))
    return NotaPreparada(protected, sex, fragments)
