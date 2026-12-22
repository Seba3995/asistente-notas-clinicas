"""Coordinar validación, extracción y decisión para la API."""

from functools import partial
from pathlib import Path

from api.contratos import (
    CriteriosEvaluados,
    EvaluacionEntrada,
    EvaluacionSalida,
    OfuscacionEntrada,
    OfuscacionSalida,
    ResultadoCriterio,
    RevisionEntrada,
)
from api.dominio._avisos import RegistroRevision, generar_aviso, registrar_accion
from api.dominio._elegibilidad import aplicar_protocolo, decidir
from api.dominio._enmascaramiento import RevisionLocal, preparar_nota, validar_nota_protegida
from api.dominio._m1 import extraer
from api.dominio._protocolo import ProtocoloEST01, fechas_protocolo
from api.dominio._reglas_negocio import ReglasNegocio


CONFIG = Path(__file__).resolve().parents[1] / "config"
PROTOCOLO = ProtocoloEST01.model_validate_json((CONFIG / "protocol.json").read_bytes())
REGLAS = ReglasNegocio.model_validate_json((CONFIG / "business_rules.json").read_bytes())
if REGLAS.reglas.R1.version_protocolo != PROTOCOLO.version:
    raise ValueError("La versión de EST-01 debe coincidir con la fijada en R1.")
FECHAS = fechas_protocolo(PROTOCOLO)


def ofuscar(entrada: OfuscacionEntrada) -> OfuscacionSalida:
    """Aplicar el enmascaramiento del proyecto a una nota ficticia de prueba."""
    nota = preparar_nota(entrada.texto)
    if isinstance(nota, RevisionLocal):
        return OfuscacionSalida(estado="revision_local", motivos=nota.motivos)
    return OfuscacionSalida(
        estado="preparada",
        texto_protegido=nota.texto,
        fragmentos_enmascarados=nota.fragmentos_enmascarados,
    )


def evaluar(entrada: EvaluacionEntrada) -> EvaluacionSalida:
    """Evaluar una nota protegida y devolver los criterios, las citas y el aviso, si corresponde."""
    protegida = validar_nota_protegida(entrada.texto_protegido, entrada.sexo_biologico_codigo)
    if isinstance(protegida, RevisionLocal):
        sin_evidencia = ResultadoCriterio(estado="sin_info")
        return EvaluacionSalida(
            paciente_id=entrada.paciente_id,
            fecha_referencia=FECHAS.referencia,
            resultado="revisar",
            revision_local=True,
            motivos_revision_local=protegida.motivos,
            criterios=CriteriosEvaluados(**dict.fromkeys(CriteriosEvaluados.model_fields, sin_evidencia)),
        )

    verificar = partial(protegida.cita_literal, protegida.texto)
    criterios = aplicar_protocolo(
        extraer(protegida.texto), protegida.sexo_biologico_codigo or "", PROTOCOLO, FECHAS, verificar
    )
    resultado = decidir(criterios, PROTOCOLO)
    salida = {
        clave: ResultadoCriterio(
            estado=criterio.estado,
            cita=verificar(*criterio.intervalo) if criterio.intervalo else None,
            motivo=criterio.metadato,
            codigo_cie10=criterio.codigo_cie10,
        )
        for clave, criterio in criterios.items()
    }
    return EvaluacionSalida(
        paciente_id=entrada.paciente_id,
        fecha_referencia=FECHAS.referencia,
        resultado=resultado,
        criterios=CriteriosEvaluados(**salida),
        aviso=generar_aviso(entrada.paciente_id, resultado, criterios, PROTOCOLO, REGLAS),
    )


def registrar_revision(entrada: RevisionEntrada) -> RegistroRevision:
    """Crear el comprobante de revisión para esta solicitud."""
    return registrar_accion(entrada.paciente_id, entrada.accion, PROTOCOLO)
