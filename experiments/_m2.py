"""Extractor estructurado mediante LLM local cuantizado (M2) para EST-01."""

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveFloat, PositiveInt, ValidationError

from experiments._elegibilidad import (
    CodigoCIE10,
    DiagnosticoClinico,
    Hallazgos,
    Participacion,
)
from experiments._m1 import _parsear_antiguedad, _parsear_duracion_meses, _parsear_fecha
from experiments._protocolo import ModeloEST01

_MASK = "█"
_ANIO_SUELTO = re.compile(r"^(?P<y>(?:19|20)\d{2})$")
_PROTOCOLO_NEG_ESTUDIO = re.compile(
    r"\bno\s+participa\s+en\s+otros\s+estudios\s+clínicos\b",
    re.IGNORECASE,
)

PROMPT_SISTEMA = (
    "Eres un extractor clínico determinista para el estudio EST-01. "
    "Lee la nota clínica protegida y devuelve únicamente un JSON que cumpla el esquema.\n"
    "Reglas estrictas:\n"
    "1. Extrae solo hechos confirmados explícitamente en la nota. No inventes ni infieras datos ausentes.\n"
    "2. Si un dato no aparece o está en una pregunta, sospecha, hipótesis o plan futuro, devuelve lista vacía [].\n"
    "3. Cada campo 'cita' DEBE ser una subcadena literal exacta copiada carácter por carácter de la nota, "
    "sin alterar tildes, puntuación ni mayúsculas, y sin incluir caracteres de máscara (█).\n"
    "4. edad: edad del paciente en años enteros (no confundir con años de evolución de una enfermedad).\n"
    "5. diagnostico: diabetes mellitus tipo 2 -> codigo_cie10='E11'; diabetes tipo 1 -> 'E10'; "
    "negación explícita de diabetes -> 'otro'. Copia la fecha literal en fecha_texto (ej. 'enero de 2019', '1995') "
    "o los años de evolución en antiguedad_anios si solo se indica duración; si no hay fecha ni duración, deja ambos en null.\n"
    "6. hba1c: porcentaje numérico de HbA1c / hemoglobina glicosilada (ej. 8.4).\n"
    "7. renal: valor numérico de VFG / TFG / eGFR en mL/min (no confundir con creatinina).\n"
    "8. embarazo: true si hay embarazo confirmado o test/BHCG positivo; false si se niega embarazo o test/BHCG negativo; [] si no se menciona.\n"
    "9. insulina: true solo si hay uso actual confirmado (incluyendo insulinas en medicamentos actuales como glargina, NPH, detemir, degludec, lispro, Lantus); "
    "false si dice no usa insulina, sin insulina, niega insulina o suspendida; [] si no se menciona insulina o solo es un plan futuro.\n"
    "10. otro_estudio: tipo='actual' si participa actualmente en otro estudio; 'finalizada' si terminó/finalizó otro estudio "
    "(con fecha_texto o meses); 'previa' si participó sin indicar fin; 'negada' si niega participación "
    "(llena meses solo si indica una ventana explícita en meses; si dice 'No participa en otros estudios clínicos', deja meses en null)."
)


class ConfigM2(ModeloEST01):
    """Configuración versionada y auditable del LLM local para M2."""

    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    modelo: str = Field(min_length=1)
    repo_hf: str = Field(min_length=1)
    revision_hf: str = Field(pattern=r"^[0-9a-f]{40}$")
    archivo_gguf: str = Field(min_length=1)
    cuantizacion: str = Field(min_length=1)
    contexto_tokens: PositiveInt
    temperature: float = Field(ge=0.0, le=2.0)
    seed: NonNegativeInt
    max_tokens: PositiveInt
    timeout_segundos: PositiveFloat
    reintentos: NonNegativeInt
    url_servidor_por_defecto: str = Field(min_length=1)


class _ModeloLLM(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EdadLLM(_ModeloLLM):
    valor: int = Field(ge=0, le=130)
    cita: str = Field(min_length=1)


class DiagnosticoLLM(_ModeloLLM):
    codigo_cie10: CodigoCIE10
    antiguedad_anios: int | None = Field(default=None, ge=0, le=120)
    fecha_texto: str | None = None
    cita: str = Field(min_length=1)


class NumericoLLM(_ModeloLLM):
    valor: float
    cita: str = Field(min_length=1)


class BooleanoLLM(_ModeloLLM):
    valor: bool
    cita: str = Field(min_length=1)


class ParticipacionLLM(_ModeloLLM):
    tipo: Literal["actual", "previa", "finalizada", "negada"]
    meses: int | None = Field(default=None, ge=0, le=1200)
    fecha_texto: str | None = None
    cita: str = Field(min_length=1)


class HallazgosLLM(_ModeloLLM):
    """Esquema JSON estructurado que se impone al LLM mediante gramática JSON Schema."""

    edad: list[EdadLLM]
    diagnostico: list[DiagnosticoLLM]
    hba1c: list[NumericoLLM]
    embarazo: list[BooleanoLLM]
    renal: list[NumericoLLM]
    insulina: list[BooleanoLLM]
    otro_estudio: list[ParticipacionLLM]


@dataclass(frozen=True)
class RespuestaLLM:
    """Respuesta cruda del servidor LLM con telemetría de ejecución."""

    contenido: str
    latencia_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass(frozen=True)
class ResultadoExtraccionM2:
    """Hallazgos validados en el contrato común más telemetría y citas rechazadas."""

    hallazgos: Hallazgos
    latencia_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    intentos: int = 1
    citas_rechazadas: int = 0
    citas_rechazadas_por_criterio: dict[str, int] = field(default_factory=dict)
    error: str | None = None


ClienteLLM = Callable[[str, ConfigM2, dict], RespuestaLLM]


def cargar_config_m2(raiz: Path, ruta: Path) -> tuple[ConfigM2, dict]:
    """Validar config/m2.json y devolver la referencia auditable."""
    contenido = (raiz / ruta).read_bytes()
    config = ConfigM2.model_validate_json(contenido)
    traza = {
        "version": config.version,
        "configuracion": ruta.as_posix(),
        "sha256_configuracion": sha256(contenido).hexdigest(),
        "sha256_prompt": sha256(PROMPT_SISTEMA.encode("utf-8")).hexdigest(),
        "modelo": config.modelo,
        "repo_hf": config.repo_hf,
        "revision_hf": config.revision_hf,
        "archivo_gguf": config.archivo_gguf,
        "cuantizacion": config.cuantizacion,
        "contexto_tokens": config.contexto_tokens,
        "temperature": config.temperature,
        "seed": config.seed,
        "max_tokens": config.max_tokens,
        "reintentos": config.reintentos,
    }
    return config, traza


def asegurar_modelo_gguf(raiz: Path, config: ConfigM2, carpeta: Path = Path("models")) -> Path:
    """Descargar el archivo GGUF fijado por revisión desde Hugging Face si no existe."""
    destino = raiz / carpeta / config.archivo_gguf
    if destino.is_file():
        return destino
    from huggingface_hub import hf_hub_download

    descargado = hf_hub_download(
        repo_id=config.repo_hf,
        filename=config.archivo_gguf,
        revision=config.revision_hf,
        local_dir=raiz / carpeta,
    )
    return Path(descargado)


def url_servidor_m2(config: ConfigM2) -> str:
    """Resolver la URL del servidor llama.cpp local desde entorno o configuración."""
    return os.environ.get("LLAMA_SERVER_URL", config.url_servidor_por_defecto).rstrip("/")


def verificar_servidor(base_url: str, timeout: float = 5.0) -> dict:
    """Comprobar que llama-server responde en /health antes de iniciar una corrida."""
    req = Request(f"{base_url.rstrip('/')}/health", method="GET")
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def consultar_llama_server(
    texto_protegido: str, config: ConfigM2, schema: dict, base_url: str | None = None
) -> RespuestaLLM:
    """Invocar /v1/chat/completions con gramática JSON Schema nativa en llama-server."""
    url = f"{(base_url or url_servidor_m2(config)).rstrip('/')}/v1/chat/completions"
    payload = {
        "model": config.modelo,
        "messages": [
            {"role": "system", "content": PROMPT_SISTEMA},
            {"role": "user", "content": texto_protegido},
        ],
        "temperature": config.temperature,
        "seed": config.seed,
        "max_tokens": config.max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "HallazgosLLM",
                "strict": True,
                "schema": schema,
            },
        },
    }
    datos = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=datos, headers={"Content-Type": "application/json"}, method="POST")
    inicio = time.perf_counter()
    with urlopen(req, timeout=config.timeout_segundos) as resp:
        cuerpo = json.loads(resp.read().decode("utf-8"))
    latencia_ms = (time.perf_counter() - inicio) * 1000.0
    contenido = cuerpo["choices"][0]["message"]["content"]
    uso = cuerpo.get("usage") or {}
    return RespuestaLLM(
        contenido=contenido,
        latencia_ms=latencia_ms,
        prompt_tokens=int(uso.get("prompt_tokens", 0)),
        completion_tokens=int(uso.get("completion_tokens", 0)),
    )


def _ubicar_cita_literal(texto_protegido: str, cita: str) -> tuple[int, int] | None:
    """Convertir una cita literal en intervalo exacto sin admitir máscaras ni alteraciones."""
    limpia = cita.strip()
    if not limpia or _MASK in limpia:
        return None
    pos = texto_protegido.find(limpia)
    if pos == -1:
        return None
    return (pos, pos + len(limpia))


def _parsear_fecha_llm(texto: str | None):
    if not texto:
        return None
    limpio = texto.strip()
    if match := _ANIO_SUELTO.fullmatch(limpio):
        from datetime import date
        from experiments._elegibilidad import RangoFecha

        anio = int(match["y"])
        return RangoFecha(inicio=date(anio, 1, 1), fin=date(anio, 12, 31))
    return _parsear_fecha(limpio)


def _convertir_diagnostico(item: DiagnosticoLLM) -> DiagnosticoClinico:
    antiguedad = _parsear_fecha_llm(item.fecha_texto)
    if antiguedad is None and item.antiguedad_anios is not None:
        antiguedad = item.antiguedad_anios
    if antiguedad is None:
        antiguedad = _parsear_antiguedad(item.cita)
    return DiagnosticoClinico(codigo_cie10=item.codigo_cie10, antiguedad=antiguedad)


def _convertir_participacion(item: ParticipacionLLM) -> Participacion:
    if item.tipo == "negada":
        if item.meses is not None:
            return Participacion(tipo="negada", meses=item.meses)
        es_convencion = bool(_PROTOCOLO_NEG_ESTUDIO.search(item.cita))
        return Participacion(tipo="negada", convencion_protocolo=es_convencion)
    if item.tipo == "actual":
        return Participacion(tipo="actual")
    if item.meses is not None:
        return Participacion(tipo=item.tipo, meses=item.meses)
    fecha = _parsear_fecha_llm(item.fecha_texto)
    if fecha is None:
        meses_cita = _parsear_duracion_meses(item.cita)
        if meses_cita is not None:
            return Participacion(tipo=item.tipo, meses=meses_cita)
        fecha = _parsear_fecha(item.cita)
    return Participacion(tipo=item.tipo, fecha=fecha)


def convertir_a_hallazgos(
    bruto: HallazgosLLM, texto_protegido: str
) -> tuple[Hallazgos, dict[str, int]]:
    """Mapear la salida estructurada del LLM al contrato Hallazgos verificando citas literales."""
    rechazadas: dict[str, int] = {}

    def _mapear(clave: str, items: list, transformar: Callable) -> list[dict]:
        salida = []
        for item in items:
            intervalo = _ubicar_cita_literal(texto_protegido, item.cita)
            if intervalo is None:
                rechazadas[clave] = rechazadas.get(clave, 0) + 1
                continue
            salida.append({"valor": transformar(item), "intervalo": intervalo})
        return salida

    hallazgos = Hallazgos.model_validate({
        "edad": _mapear("edad", bruto.edad, lambda x: x.valor),
        "diagnostico": _mapear("diagnostico", bruto.diagnostico, _convertir_diagnostico),
        "hba1c": _mapear("hba1c", bruto.hba1c, lambda x: x.valor),
        "embarazo": _mapear("embarazo", bruto.embarazo, lambda x: x.valor),
        "renal": _mapear("renal", bruto.renal, lambda x: x.valor),
        "insulina": _mapear("insulina", bruto.insulina, lambda x: x.valor),
        "otro_estudio": _mapear("otro_estudio", bruto.otro_estudio, _convertir_participacion),
    })
    return hallazgos, rechazadas


def extraer_con_telemetria(
    texto_protegido: str,
    config: ConfigM2,
    cliente: ClienteLLM | None = None,
) -> ResultadoExtraccionM2:
    """Ejecutar M2 con 1 reintento y degradación conservadora a Hallazgos vacío si falla."""
    schema = HallazgosLLM.model_json_schema()
    invocar = cliente or consultar_llama_server
    latencia_total = 0.0
    prompt_tokens = 0
    completion_tokens = 0
    ultimo_error: str | None = None

    for intento in range(1, config.reintentos + 2):
        try:
            respuesta = invocar(texto_protegido, config, schema)
            latencia_total += respuesta.latencia_ms
            prompt_tokens += respuesta.prompt_tokens
            completion_tokens += respuesta.completion_tokens
            bruto = HallazgosLLM.model_validate_json(respuesta.contenido)
            hallazgos, rechazadas = convertir_a_hallazgos(bruto, texto_protegido)
            return ResultadoExtraccionM2(
                hallazgos=hallazgos,
                latencia_ms=latencia_total,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                intentos=intento,
                citas_rechazadas=sum(rechazadas.values()),
                citas_rechazadas_por_criterio=rechazadas,
            )
        except (ValidationError, ValueError, KeyError, OSError, HTTPError, URLError) as exc:
            ultimo_error = type(exc).__name__

    return ResultadoExtraccionM2(
        hallazgos=Hallazgos(),
        latencia_ms=latencia_total,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        intentos=config.reintentos + 1,
        error=ultimo_error,
    )


def extraer(
    texto_protegido: str,
    config: ConfigM2,
    cliente: ClienteLLM | None = None,
) -> Hallazgos:
    """Devolver solo Hallazgos en el contrato común de EST-01."""
    return extraer_con_telemetria(texto_protegido, config, cliente).hallazgos
