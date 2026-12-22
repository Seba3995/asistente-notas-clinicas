"""Regresiones de privacidad y literalidad con notas de prueba inventadas."""

from dataclasses import asdict
from unittest import TestCase

from experiments._enmascaramiento import NotaPreparada, RevisionLocal, preparar_nota


class PreparacionTest(TestCase):
    def test_enmascara_datos_y_conserva_antecedentes_literalmente(self):
        antecedentes = "HbA1c 8,4 %. No usa insulina. Diagnóstico en 2019-04-15."
        contactos = (
            "Datos de contacto: Alba de la Vega, correo: ejemplo@invalid.test, "
            "teléfono: +56 9 0000 0000, RUT: 12.345.678-0. "
            "ALBA DE LA VEGA. PAC-123. "
        )
        original = contactos + antecedentes

        resultado = preparar_nota(original, "2")

        self.assertIsInstance(resultado, NotaPreparada)
        self.assertEqual(len(resultado.texto), len(original))
        self.assertEqual(resultado.sexo_biologico_codigo, "2")
        self.assertTrue(resultado.texto.endswith(antecedentes))
        for value in (
            "Alba de la Vega",
            "ejemplo@invalid.test",
            "+56 9 0000 0000",
            "12.345.678-0",
            "PAC-123",
        ):
            self.assertNotIn(value.casefold(), resultado.texto.casefold())
        self.assertEqual(
            resultado.cita_literal(original, len(contactos), len(original)), antecedentes
        )
        self.assertIsNone(resultado.cita_literal(original, 0, len(original)))
        self.assertIsNone(resultado.cita_literal(original, -1, len(original)))
        self.assertIsNone(
            resultado.cita_literal(original.replace("8,4", "8,5"), len(contactos), len(original))
        )

    def test_preserva_declaracion_clinica_sin_rotulo_de_identidad(self):
        original = "Paciente de 54 años. VFG 29 mL/min. Usa insulina desde 2020."
        resultado = preparar_nota(original, "metadato fuera del catálogo")
        self.assertIsInstance(resultado, NotaPreparada)
        self.assertEqual(resultado.texto, original)
        self.assertIsNone(resultado.sexo_biologico_codigo)

    def test_bloquea_una_nota_con_identificadores_dudosos(self):
        cases = {
            "Nombre: Alba. HbA1c 8,4 %.": "nombre_dudoso",
            "Correo: ejemplo@incompleto.": "correo_dudoso",
            "Teléfono: +56 9 0000.": "telefono_dudoso",
            "Teléfono: +56 9 0000 0000 12.": "telefono_dudoso",
            "Teléfono: +56 9 0000 0000.12": "telefono_dudoso",
            "RUT: 12345678.": "rut_dudoso",
        }
        for texto, reason in cases.items():
            with self.subTest(reason=reason):
                resultado = preparar_nota(texto)
                self.assertIsInstance(resultado, RevisionLocal)
                self.assertEqual(asdict(resultado), {"motivos": (reason,)})
