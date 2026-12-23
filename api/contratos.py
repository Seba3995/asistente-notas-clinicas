"""Esquemas públicos y ejemplos OpenAPI de la API de EST-01."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from api.dominio._avisos import AccionMedico, AvisoMedico
from api.dominio._elegibilidad import CodigoCIE10
from api.dominio._protocolo import Estado, ModeloEST01

CodigoPaciente = Annotated[str, Field(pattern=r"^PAC-[0-9]{3}$")]
CodigoSexo = Literal["1", "2", "3", "93", "99"]

EJEMPLOS_OFUSCAR = {
    "nota_con_identificadores": {
        "summary": "Nota ficticia con datos personales (preparada)",
        "description": "Enmascara nombre, correo, teléfono y RUT ficticios preservando los índices.",
        "value": {
            "datos_ficticios": True,
            "texto": (
                "Nombre: Julia Ejemplo. Correo: ejemplo@example.invalid. "
                "Teléfono: +56 9 0000 0000. RUT: 12.345.678-0. "
                "Paciente hombre de 58 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
                "HbA1c 8,4 %. VFG estimada 72 mL/min. No usa insulina. "
                "No participa en otros estudios clínicos."
            ),
        },
    },
    "nota_con_dato_dudoso": {
        "summary": "Dato personal dudoso (revision_local)",
        "description": "Bloquea la nota cuando detecta señales de identificación sin resolver.",
        "value": {
            "datos_ficticios": True,
            "texto": (
                "Sra. Ejemplo consulta por control de diabetes mellitus tipo 2 desde 2020. "
                "HbA1c 8,2 %. VFG estimada 70 mL/min."
            ),
        },
    },
}

EJEMPLOS_EVALUACION = {
    "posible_candidato": {
        "summary": "Posible candidato con aviso (cumple inclusiones, 0 exclusiones)",
        "description": "Cumple edad, DM2 >= 1 año (E11) y HbA1c; emite aviso <= 60 palabras.",
        "value": {
            "paciente_id": "PAC-001",
            "datos_ficticios": True,
            "sexo_biologico_codigo": "1",
            "texto_protegido": (
                "Paciente hombre de 58 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
                "HbA1c 8,4 %. VFG estimada 72 mL/min. No usa insulina. "
                "No participa en otros estudios clínicos."
            ),
        },
    },
    "sin_hba1c_revisar": {
        "summary": "Sin HbA1c -> revisar (ilustra CA4)",
        "description": "Sin valor de HbA1c el criterio queda sin_info y el caso pasa a revisar.",
        "value": {
            "paciente_id": "PAC-002",
            "datos_ficticios": True,
            "sexo_biologico_codigo": "2",
            "texto_protegido": (
                "Paciente mujer de 61 años. Diabetes mellitus tipo 2 desde 2019. "
                "Sin examen de HbA1c reciente registrado. VFG estimada 68 mL/min. "
                "No usa insulina. No participa en otros estudios clínicos."
            ),
        },
    },
    "uso_insulina_no_candidato": {
        "summary": "Uso actual de insulina -> no_candidato (ilustra CA5)",
        "description": "Confirma exclusión por insulina con cita literal y descarta el caso.",
        "value": {
            "paciente_id": "PAC-003",
            "datos_ficticios": True,
            "sexo_biologico_codigo": "1",
            "texto_protegido": (
                "Paciente hombre de 64 años. Diabetes mellitus tipo 2 desde 2018. "
                "HbA1c 8,7 %. VFG estimada 65 mL/min. En tratamiento con insulina glargina 18 UI noche. "
                "No participa en otros estudios clínicos."
            ),
        },
    },
    "identificador_residual_bloqueo": {
        "summary": "Identificador residual -> revision_local (ilustra R6)",
        "description": "Detiene la extracción si la nota aún contiene datos personales sin enmascarar.",
        "value": {
            "paciente_id": "PAC-004",
            "datos_ficticios": True,
            "sexo_biologico_codigo": "1",
            "texto_protegido": (
                "Correo: ejemplo@example.invalid. Paciente hombre de 58 años. "
                "Diabetes mellitus tipo 2 desde 2020. HbA1c 8,4 %."
            ),
        },
    },
}

EJEMPLOS_REVISION = {
    "acepto_evaluar": {
        "summary": "Médico acepta evaluar el caso",
        "value": {
            "paciente_id": "PAC-001",
            "datos_ficticios": True,
            "accion": "acepto_evaluar",
        },
    },
    "visto": {
        "summary": "Médico marca el aviso como visto",
        "value": {
            "paciente_id": "PAC-001",
            "datos_ficticios": True,
            "accion": "visto",
        },
    },
    "descarto": {
        "summary": "Médico descarta el caso",
        "value": {
            "paciente_id": "PAC-001",
            "datos_ficticios": True,
            "accion": "descarto",
        },
    },
}


class OfuscacionEntrada(ModeloEST01):
    """Solicitud de enmascaramiento local demostrativo para una nota ficticia."""

    datos_ficticios: Literal[True] = Field(
        description="Confirmación obligatoria (`true`) de que el texto contiene únicamente datos ficticios.",
    )
    texto: str = Field(
        min_length=1,
        max_length=5000,
        description="Nota clínica ficticia en texto libre para probar el enmascaramiento.",
        examples=["Nombre: Julia Ejemplo. Correo: ejemplo@example.invalid. HbA1c 8,4 %."],
    )


class OfuscacionSalida(ModeloEST01):
    """Resultado del enmascaramiento: nota preparada o bloqueo para revisión local."""

    estado: Literal["preparada", "revision_local"] = Field(
        description="`preparada` si el texto quedó libre de identificadores; `revision_local` si hubo señales dudosas.",
    )
    texto_protegido: str | None = Field(
        default=None,
        description="Texto con máscaras de igual longitud (`█`); `null` cuando la nota se bloquea.",
    )
    fragmentos_enmascarados: int = Field(
        default=0,
        description="Cantidad de identificadores ficticios cubiertos con máscaras.",
    )
    motivos: tuple[str, ...] = Field(
        default=(),
        description="Categorías que activaron `revision_local`, sin exponer texto de la nota.",
    )


class EvaluacionEntrada(ModeloEST01):
    """Solicitud de evaluación de elegibilidad EST-01 sobre una nota ya protegida."""

    paciente_id: CodigoPaciente = Field(
        description="Código pseudonimizado del paciente con formato `PAC-###` (único identificador permitido en el aviso).",
        examples=["PAC-001"],
    )
    datos_ficticios: Literal[True] = Field(
        description="Confirmación obligatoria (`true`) de uso exclusivo con datos ficticios.",
    )
    sexo_biologico_codigo: CodigoSexo | None = Field(
        default=None,
        description=(
            "Código de sexo biológico según Norma Técnica N.º 231 "
            "(`1` Hombre, `2` Mujer, `3` Intersexual, `93` Indeterminado, `99` Desconocido). "
            "Permite marcar embarazo como `no_aplica` para código `1`."
        ),
        examples=["1"],
    )
    texto_protegido: str = Field(
        min_length=1,
        max_length=5000,
        description="Nota ficticia previamente enmascarada localmente antes de enviarla a evaluación.",
        examples=[
            "Paciente hombre de 58 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
            "HbA1c 8,4 %. VFG estimada 72 mL/min. No usa insulina. "
            "No participa en otros estudios clínicos."
        ],
    )


class ResultadoCriterio(ModeloEST01):
    """Estado de un criterio del protocolo respaldado por evidencia literal."""

    estado: Estado = Field(
        description="Resultado del criterio: `cumple`, `no_cumple`, `sin_info` o `no_aplica`.",
    )
    cita: str | None = Field(
        default=None,
        description="Fragmento textual literal extraído de la nota protegida, sin máscaras ni alteraciones.",
    )
    motivo: Literal["sexo_biologico_codigo"] | None = Field(
        default=None,
        description="Motivo estructurado cuando un criterio no aplica por metadatos del paciente.",
    )
    codigo_cie10: CodigoCIE10 | None = Field(
        default=None,
        description="Normalización CIE-10 del diagnóstico (`E11` diabetes tipo 2, `E10` diabetes tipo 1, `otro`).",
    )


class CriteriosEvaluados(ModeloEST01):
    """Desglose de las tres inclusiones y cuatro exclusiones de EST-01."""

    edad: ResultadoCriterio
    diagnostico: ResultadoCriterio
    hba1c: ResultadoCriterio
    embarazo: ResultadoCriterio
    renal: ResultadoCriterio
    insulina: ResultadoCriterio
    otro_estudio: ResultadoCriterio


class EvaluacionSalida(ModeloEST01):
    """Evaluación preliminar de EST-01 con evidencia por criterio y aviso opcional al tratante."""

    paciente_id: CodigoPaciente = Field(description="Código `PAC-###` evaluado.")
    estudio_id: Literal["EST-01"] = Field(default="EST-01", description="Identificador del protocolo.")
    metodo: Literal["M1"] = Field(
        default="M1",
        description="Método activo: NLP clínico determinista con spaCy (`es_core_news_sm`) y CIE-10.",
    )
    fecha_referencia: date = Field(
        description="Fecha de referencia fija del protocolo EST-01 para cálculos temporales.",
    )
    resultado: Literal["candidato", "no_candidato", "revisar"] = Field(
        description="Clasificación preliminar; ante incertidumbre sin exclusión confirmada devuelve `revisar`.",
    )
    criterios: CriteriosEvaluados
    revision_local: bool = Field(
        default=False,
        description="`true` si se detectaron identificadores residuales y se bloqueó la extracción.",
    )
    motivos_revision_local: tuple[str, ...] = Field(
        default=(),
        description="Categorías de privacidad que motivaron el bloqueo local.",
    )
    aviso: AvisoMedico | None = Field(
        default=None,
        description="Aviso breve (<= 60 palabras, solo `PAC-###`) emitido únicamente cuando `resultado` es `candidato`.",
    )


class RevisionEntrada(ModeloEST01):
    """Acción del médico tratante frente a un aviso de posible candidato."""

    paciente_id: CodigoPaciente = Field(
        description="Código `PAC-###` del paciente revisado.",
        examples=["PAC-001"],
    )
    datos_ficticios: Literal[True] = Field(
        description="Confirmación obligatoria (`true`) de uso exclusivo con datos ficticios.",
    )
    accion: AccionMedico = Field(
        description="Decisión registrada por el profesional: `visto`, `acepto_evaluar` o `descarto`.",
        examples=["acepto_evaluar"],
    )


class Salud(ModeloEST01):
    """Estado de disponibilidad del servicio y método configurado."""

    estado: Literal["ok"] = Field(default="ok", description="Indicador de servicio operativo.")
    metodo: Literal["M1"] = Field(default="M1", description="Método de extracción activo en la API.")


class ErrorEntrada(ModeloEST01):
    """Respuesta estable de error 422 sin reflejar el texto recibido."""

    detail: str = Field(
        default="La entrada no coincide con el contrato de la API.",
        description="Mensaje fijo que omite los valores enviados para prevenir fugas en respuestas de error.",
    )
