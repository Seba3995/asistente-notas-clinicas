"""Pruebas del generador de avisos al médico y registro de revisión humana (R7 / CA6)."""

from pathlib import Path
from unittest import TestCase

from pydantic import ValidationError

from experiments._avisos import (
    AvisoMedico,
    contiene_datos_personales,
    generar_aviso,
    registrar_accion,
)
from experiments._elegibilidad import Criterio
from experiments._protocolo import cargar_protocolo
from experiments._reglas_negocio import cargar_reglas_negocio

RAIZ = Path(__file__).resolve().parents[1]
PROTOCOLO, _, _ = cargar_protocolo(RAIZ, Path("config/protocol.json"))
REGLAS, _ = cargar_reglas_negocio(
    RAIZ, Path("config/business_rules.json"), PROTOCOLO, Path("data/01_raw/etiquetas.csv")
)


def _criterios_candidato() -> dict[str, Criterio]:
    return {
        "edad": Criterio("cumple", (0, 10)),
        "diagnostico": Criterio("cumple", (12, 30), codigo_cie10="E11"),
        "hba1c": Criterio("cumple", (32, 42)),
        "embarazo": Criterio("no_aplica", metadato="sexo_biologico_codigo"),
        "renal": Criterio("no_cumple", (44, 60)),
        "insulina": Criterio("no_cumple", (62, 75)),
        "otro_estudio": Criterio("no_cumple", (77, 110)),
    }


class AvisosTest(TestCase):
    def test_genera_aviso_valido_para_candidato_con_cie10_y_max_60_palabras(self):
        aviso = generar_aviso("PAC-007", "candidato", _criterios_candidato(), PROTOCOLO, REGLAS)
        self.assertIsNotNone(aviso)
        assert aviso is not None
        self.assertLessEqual(aviso.palabras, 60)
        self.assertEqual(aviso.palabras, len(aviso.texto.split()))
        self.assertIn("PAC-007", aviso.texto)
        self.assertIn("E11", aviso.texto)
        self.assertIn("Pendientes: ninguno", aviso.texto)
        self.assertFalse(contiene_datos_personales(aviso.texto, ("Juan Pérez", "12.345.678-9")))

    def test_no_genera_aviso_para_no_candidato_o_revisar(self):
        for decision in ("no_candidato", "revisar"):
            with self.subTest(decision=decision):
                aviso = generar_aviso(
                    "PAC-007", decision, _criterios_candidato(), PROTOCOLO, REGLAS
                )
                self.assertIsNone(aviso)

    def test_rechaza_codigo_invalido_exceso_de_palabras_o_pii(self):
        with self.assertRaises(ValueError):
            generar_aviso("Juan Perez", "candidato", _criterios_candidato(), PROTOCOLO, REGLAS)

        with self.assertRaises(ValidationError):
            AvisoMedico(
                paciente_id="PAC-001",
                estudio_id="EST-01",
                texto="PAC-001 " + " ".join(["palabra"] * 60),
                palabras=61,
                criterios_cumplidos=("edad",),
                criterios_pendientes=(),
            )

        with self.assertRaises(ValidationError):
            AvisoMedico(
                paciente_id="PAC-001",
                estudio_id="EST-01",
                texto="PAC-001 correo test@ejemplo.cl posible candidato.",
                palabras=6,
                criterios_cumplidos=("edad",),
                criterios_pendientes=(),
            )

    def test_registra_acciones_humanas_permitidas(self):
        for accion in ("visto", "acepto_evaluar", "descarto"):
            with self.subTest(accion=accion):
                reg = registrar_accion("PAC-042", accion, PROTOCOLO)
                self.assertEqual(reg.paciente_id, "PAC-042")
                self.assertEqual(reg.accion, accion)
                self.assertEqual(reg.estudio_id, "EST-01")

        with self.assertRaises(ValidationError):
            registrar_accion("PAC-042", "contactar_paciente", PROTOCOLO)  # type: ignore[arg-type]
