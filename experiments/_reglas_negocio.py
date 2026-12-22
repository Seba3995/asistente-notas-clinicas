"""Contrato versionado de reglas transversales del Problema 3."""

from hashlib import sha256
from pathlib import Path
from typing import Literal, get_args

from pydantic import Field, model_validator

from experiments._protocolo import ModeloEST01, ProtocoloEST01

ReglaId = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]
AceptacionId = Literal["CA1", "CA2", "CA3", "CA4", "CA5", "CA6", "CA7"]


class ProtocoloAplicable(ModeloEST01):
    estudio_id: Literal["EST-01"]
    version_protocolo: str = Field(pattern=r"^\d+\.\d+\.\d+$")


class EstadoPorCriterio(ModeloEST01):
    evaluar_cada_criterio: Literal[True]
    estados_segun_protocolo: Literal[True]
    exigir_cita_si_hay_evidencia_textual: Literal[True]


class EvidenciaLiteral(ModeloEST01):
    cotejar_citas_con_nota_original: Literal[True]
    cita_inventada_o_alterada: Literal["error_grave"]


class DecisionPorNota(ModeloEST01):
    todas_inclusiones_y_ninguna_exclusion: Literal["candidato"]
    inclusion_incumplida_o_exclusion_confirmada: Literal["no_candidato"]
    informacion_insuficiente_sin_motivo_de_descarte: Literal["revisar"]


class Incertidumbre(ModeloEST01):
    resultado_ante_duda_sin_motivo_de_descarte: Literal["revisar"]
    max_candidatos_etiquetados_descartados: Literal[0]


class Privacidad(ModeloEST01):
    datos_a_enmascarar: tuple[Literal["nombre"], Literal["telefono"], Literal["correo"], Literal["rut"]]
    enmascarar_antes_de_extraer: Literal[True]
    permitir_datos_personales_en_salidas: Literal[False]
    permitir_datos_personales_en_envio_externo: Literal[False]
    identificador_dudoso: Literal["revision_local"]


class Aviso(ModeloEST01):
    resultado_que_activa_aviso: Literal["candidato"]
    destinatario: Literal["medico_tratante"]
    max_palabras: Literal[60]
    identificador_en_aviso: Literal["solo_codigo_paciente"]
    patron_codigo_paciente: Literal["^PAC-[0-9]{3}$"]
    incluir_criterios_cumplidos_y_pendientes: Literal[True]
    contactar_paciente: Literal[False]
    acciones_a_registrar: tuple[Literal["visto"], Literal["acepto_evaluar"], Literal["descarto"]]
    confirma_elegibilidad: Literal["equipo_cientifico"]


class Evaluacion(ModeloEST01):
    etiquetas: Literal["data/01_raw/etiquetas.csv"]
    clave: Literal["nota_id"]
    notas_etiquetadas: Literal[30]
    etiquetas_en_inferencia: Literal[False]
    metrica: Literal["f1_macro"]
    justificacion_metrica: str = Field(min_length=1)
    referencia_comparativa: Literal["M0"]
    admite_modelo_local_o_simulado: Literal[True]
    informar_costo_por_nota_si_hay_pago: Literal[True]


class Reglas(ModeloEST01):
    R1: ProtocoloAplicable
    R2: EstadoPorCriterio
    R3: EvidenciaLiteral
    R4: DecisionPorNota
    R5: Incertidumbre
    R6: Privacidad
    R7: Aviso
    R8: Evaluacion


class CriterioAceptacion(ModeloEST01):
    reglas: tuple[ReglaId, ...] = Field(min_length=1)
    caso: str = Field(min_length=1)
    comprobacion: str = Field(min_length=1)


class ReglasNegocio(ModeloEST01):
    """Reglas y criterios de aceptación compartidos por los cuatro métodos."""

    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    fuente: str = Field(min_length=1)
    metodos: tuple[Literal["M0"], Literal["M1"], Literal["M2"], Literal["M3"]]
    reglas: Reglas
    aceptacion: dict[AceptacionId, CriterioAceptacion]

    @model_validator(mode="after")
    def validar_aceptacion_completa(self) -> "ReglasNegocio":
        if self.aceptacion.keys() != set(get_args(AceptacionId)):
            raise ValueError("El catálogo debe contener los criterios de aceptación CA1 a CA7.")
        return self


def cargar_reglas_negocio(
    raiz: Path, ruta: Path, protocolo: ProtocoloEST01, etiquetas: Path
) -> tuple[ReglasNegocio, dict]:
    """Validar reglas contra el protocolo y devolver la referencia para auditoría."""
    contenido = (raiz / ruta).read_bytes()
    negocio = ReglasNegocio.model_validate_json(contenido)
    if negocio.reglas.R1.version_protocolo != protocolo.version:
        raise ValueError("La versión del protocolo difiere de la fijada en R1.")
    if Path(negocio.reglas.R8.etiquetas) != etiquetas:
        raise ValueError("El archivo de etiquetas difiere de la referencia fijada en R8.")
    traza = {
        "version": negocio.version,
        "configuracion": ruta.as_posix(),
        "sha256_configuracion": sha256(contenido).hexdigest(),
        "fuente": negocio.fuente,
        "metodos": list(negocio.metodos),
        "reglas": list(get_args(ReglaId)),
        "aceptacion": sorted(negocio.aceptacion),
    }
    return negocio, traza
