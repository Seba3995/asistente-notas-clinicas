"""Pruebas unitarias y de robustez sintética para M1 (NLP clínico con spaCy)."""

from functools import partial
from pathlib import Path
from unittest import TestCase

from experiments._elegibilidad import aplicar_protocolo, decidir
from experiments._enmascaramiento import NotaPreparada
from experiments._m1 import extraer
from experiments._protocolo import cargar_protocolo

RAIZ = Path(__file__).resolve().parents[1]
PROTOCOLO, FECHAS, _ = cargar_protocolo(RAIZ, Path("config/protocol.json"))
BASE = (
    "Paciente de 52 años. DM2 desde 05/2020. A1c 8,2 %. TFG 78 mL/min. "
    "No usa insulina. No participa en otros estudios clínicos."
)


def evaluar(original: str, protegido: str | None = None, sexo: str = "1") -> tuple:
    nota = NotaPreparada(original if protegido is None else protegido, sexo, 0)
    verificar = partial(nota.cita_literal, original)
    criterios = aplicar_protocolo(extraer(nota.texto), sexo, PROTOCOLO, FECHAS, verificar)
    return criterios, decidir(criterios, PROTOCOLO)


class M1Test(TestCase):
    def test_abreviaturas_clinicas_y_codificacion_cie10_e11(self):
        criterios, decision = evaluar(BASE)
        self.assertEqual(criterios["edad"].estado, "cumple")
        self.assertEqual(criterios["diagnostico"].estado, "cumple")
        self.assertEqual(criterios["diagnostico"].codigo_cie10, "E11")
        self.assertEqual(criterios["hba1c"].estado, "cumple")
        self.assertEqual(criterios["renal"].estado, "no_cumple")
        self.assertEqual(criterios["insulina"].estado, "no_cumple")
        self.assertEqual(criterios["otro_estudio"].estado, "no_cumple")
        self.assertEqual(decision, "candidato")

    def test_dm1_se_codifica_e10_y_descarta(self):
        for frase in (
            "Antecedentes: Diabetes mellitus tipo 1 desde 1995, hipertensión arterial.",
            "Paciente de 50 años con DM1 de 10 años de evolución.",
        ):
            with self.subTest(frase=frase):
                criterios, decision = evaluar(frase)
                self.assertEqual(criterios["diagnostico"].estado, "no_cumple")
                self.assertEqual(criterios["diagnostico"].codigo_cie10, "E10")
                self.assertIsNotNone(criterios["diagnostico"].intervalo)
                self.assertEqual(decision, "no_candidato")

    def test_diagnostico_dm2_sin_fecha_conserva_e11_y_pide_revision(self):
        texto = BASE.replace("DM2 desde 05/2020", "Diabetes mellitus tipo 2 en control regular")
        criterios, decision = evaluar(texto)
        self.assertEqual(criterios["diagnostico"].estado, "sin_info")
        self.assertEqual(criterios["diagnostico"].codigo_cie10, "E11")
        self.assertEqual(decision, "revisar")

    def test_preguntas_e_incertidumbre_no_generan_afirmaciones(self):
        for frase in (
            "¿Usa insulina?",
            "¿Está embarazada?",
            "Evaluar inicio de insulina glargina si persiste hiperglucemia.",
            "Plan: metformina 850 mg, insulina detemir 12 UI cada noche.",
            "Sospecha de embarazo, solicitar BHCG.",
        ):
            with self.subTest(frase=frase):
                texto = (
                    "Paciente mujer de 42 años. DM2 desde 2020. HbA1c 8,5 %. "
                    "eGFR 75 mL/min. No participa en otros estudios clínicos. "
                    + frase
                )
                criterios, decision = evaluar(texto, sexo="2")
                self.assertNotEqual(decision, "no_candidato")
                self.assertEqual(decision, "revisar")
                self.assertEqual(criterios["insulina"].estado, "sin_info")
                self.assertEqual(criterios["embarazo"].estado, "sin_info")

    def test_insulinas_variadas_y_negaciones_contextuales(self):
        for frase in (
            "Tratamiento actual: metformina 850 mg, insulina degludec 16 U al día.",
            "En tratamiento con Lantus 20 UI cada noche.",
            "Sin complicaciones, usa insulina lispro.",
        ):
            with self.subTest(frase=frase):
                texto = BASE.replace("No usa insulina.", frase)
                criterios, decision = evaluar(texto)
                self.assertEqual(criterios["insulina"].estado, "cumple")
                self.assertEqual(decision, "no_candidato")

        for frase in (
            "Niega uso de insulina.",
            "Insulina suspendida hace 6 meses.",
            "Sin uso de insulina.",
        ):
            with self.subTest(frase=frase):
                texto = BASE.replace("No usa insulina.", frase)
                criterios, decision = evaluar(texto)
                self.assertEqual(criterios["insulina"].estado, "no_cumple")
                self.assertEqual(decision, "candidato")

    def test_formatos_temporales_ampliados(self):
        texto = (
            "Mujer de 45 años. Diabetes tipo II diagnosticada el 10/11/2025. "
            "Hemoglobina glicada 9,1 %. Filtración glomerular 65 mL/min. "
            "No utiliza insulina. BHCG negativa. "
            "Finalizó ensayo clínico en ene 2026."
        )
        criterios, decision = evaluar(texto, sexo="2")
        self.assertEqual(criterios["diagnostico"].estado, "cumple")
        self.assertEqual(criterios["diagnostico"].codigo_cie10, "E11")
        self.assertEqual(criterios["embarazo"].estado, "no_cumple")
        self.assertEqual(criterios["otro_estudio"].estado, "no_cumple")
        self.assertEqual(decision, "candidato")

    def test_otro_estudio_convencion_y_negacion_sin_plazo_fuera_de_convencion(self):
        texto_fuera = BASE.replace(
            "No participa en otros estudios clínicos.",
            "Niega participación en ensayos clínicos.",
        )
        criterios, decision = evaluar(texto_fuera)
        self.assertEqual(criterios["otro_estudio"].estado, "sin_info")
        self.assertEqual(decision, "revisar")

        texto_reciente = BASE.replace(
            "No participa en otros estudios clínicos.",
            "Finalizó un ensayo clínico hace 3 meses.",
        )
        criterios, decision = evaluar(texto_reciente)
        self.assertEqual(criterios["otro_estudio"].estado, "cumple")
        self.assertEqual(decision, "no_candidato")

    def test_cita_alterada_o_enmascarada_se_rechaza(self):
        texto = "A1c 8,4 %."
        for protegido in ("A1c 6,4 %.", "A1c ███ %."):
            with self.subTest(protegido=protegido):
                criterios, decision = evaluar(texto, protegido=protegido)
                self.assertIsNone(criterios["hba1c"].intervalo)
                self.assertEqual(decision, "revisar")
