"""Regresiones del baseline con texto inventado y sin acceso a la reserva."""

import json
from datetime import date
from functools import partial
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from pydantic import ValidationError

from experiments._elegibilidad import Hallazgos, aplicar_protocolo, decidir
from experiments._enmascaramiento import NotaPreparada
from experiments._m0 import extraer
from experiments._protocolo import ProtocoloEST01, cargar_protocolo

RAIZ = Path(__file__).resolve().parents[1]
RUTA_PROTOCOLO = Path("config/protocol.json")
PROTOCOLO, FECHAS, TRAZA_PROTOCOLO = cargar_protocolo(RAIZ, RUTA_PROTOCOLO)
BASE = (
    "Paciente de 40 años. Diabetes mellitus tipo 2 diagnosticada en 2025-12-16. "
    "VFG estimada 30 mL/min. No ha participado en otros estudios clínicos en los últimos 6 meses. "
)


def evaluar(original: str, protegido: str | None = None, sexo: str = "1") -> tuple:
    nota = NotaPreparada(original if protegido is None else protegido, sexo, 0)
    verificar = partial(nota.cita_literal, original)
    criterios = aplicar_protocolo(extraer(nota.texto), sexo, PROTOCOLO, FECHAS, verificar)
    return criterios, decidir(criterios, PROTOCOLO)


class M0Test(TestCase):
    def test_preparacion_fija_fechas_del_protocolo(self):
        self.assertEqual(FECHAS.referencia, date(2026, 12, 16))
        self.assertEqual(FECHAS.limite_diagnostico, date(2025, 12, 16))
        self.assertEqual(FECHAS.inicio_ventana_otro_estudio, date(2026, 6, 16))

    def test_rechaza_configuracion_con_limites_invertidos(self):
        reglas = PROTOCOLO.model_dump(mode="json")
        reglas["inclusion"]["edad"]["maximo_anios_inclusive"] = 39
        with self.assertRaises(ValidationError):
            ProtocoloEST01.model_validate_json(json.dumps(reglas))

    def test_contrato_json_reutiliza_el_motor_sin_el_extractor_m0(self):
        texto = "Usa insulina."
        hallazgos = Hallazgos.model_validate_json(
            '{"insulina": [{"valor": true, "intervalo": [0, 12]}]}'
        )
        self.assertEqual(extraer(texto), hallazgos)
        self.assertIn("insulina", Hallazgos.model_json_schema()["properties"])
        nota = NotaPreparada(texto, "1", 0)
        verificar = partial(nota.cita_literal, texto)
        criterios = aplicar_protocolo(hallazgos, "1", PROTOCOLO, FECHAS, verificar)
        self.assertEqual(decidir(criterios, PROTOCOLO), "no_candidato")
        with self.assertRaises(ValidationError):
            Hallazgos.model_validate_json('{"insulina": [{"valor": true, "intervalo": [5, 3]}]}')

    def test_un_cambio_en_la_fuente_requiere_revisar_la_formalizacion(self):
        with TemporaryDirectory() as temp:
            raiz = Path(temp)
            config = raiz / RUTA_PROTOCOLO
            config.parent.mkdir(parents=True)
            config.write_bytes((RAIZ / RUTA_PROTOCOLO).read_bytes())
            fuente = raiz / PROTOCOLO.fuente
            fuente.parent.mkdir(parents=True)
            fuente.write_text("Protocolo de prueba modificado", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "requiere revisar la formalización"):
                cargar_protocolo(raiz, RUTA_PROTOCOLO)

    def test_sin_hba1c_requiere_revision(self):
        criterios, decision = evaluar(BASE + "No usa insulina.")
        self.assertEqual(criterios["hba1c"].estado, "sin_info")
        self.assertEqual(decision, "revisar")

    def test_insulina_confirmada_descarta_aun_si_faltan_criterios(self):
        for frase in (
            "Usa insulina",
            "Medicamentos: metformina 850 mg cada 12 horas, insulina NPH 10 UI en la mañana",
        ):
            with self.subTest(frase=frase):
                texto = BASE + frase + "."
                criterios, decision = evaluar(texto)
                self.assertEqual(criterios["insulina"].estado, "cumple")
                inicio, fin = criterios["insulina"].intervalo
                self.assertEqual(texto[inicio:fin], frase)
                self.assertEqual(decision, "no_candidato")

    def test_indicacion_de_insulina_sin_uso_confirmado_requiere_revision(self):
        for frase in (
            "Plan: metformina 850 mg, insulina glargina 10 UI cada noche.",
            "Si persiste la hiperglucemia, usa insulina.",
            "Usa insulina, si se confirma la indicación.",
        ):
            with self.subTest(frase=frase):
                criterios, decision = evaluar(BASE + frase)
                self.assertEqual(criterios["insulina"].estado, "sin_info")
                self.assertEqual(decision, "revisar")

    def test_embarazo_explicito_se_reconoce_con_evidencia_literal(self):
        frase = "Cursa embarazo de 12 semanas"
        texto = BASE + frase + "."
        criterios, decision = evaluar(texto, sexo="2")
        self.assertEqual(criterios["embarazo"].estado, "cumple")
        inicio, fin = criterios["embarazo"].intervalo
        self.assertEqual(texto[inicio:fin], frase)
        self.assertEqual(decision, "no_candidato")

    def test_limites_inclusivos_y_cita_literal(self):
        for valor in ("7,5", "10.0"):
            with self.subTest(valor=valor):
                frase = f"Exámenes recientes: HbA1c {valor} %"
                texto = BASE + frase + ", colesterol 140. No usa insulina."
                criterios, decision = evaluar(texto)
                inicio, fin = criterios["hba1c"].intervalo
                self.assertEqual(texto[inicio:fin], frase)
                self.assertEqual(criterios["renal"].estado, "no_cumple")
                self.assertEqual(decision, "candidato")

    def test_diagnostico_en_lista_de_antecedentes_conserva_su_fecha(self):
        frase = "Antecedentes: diabetes mellitus tipo 2 diagnosticada en marzo de 2020"
        texto = frase + ", hipertensión arterial."
        criterios, _ = evaluar(texto)
        self.assertEqual(criterios["diagnostico"].estado, "cumple")
        inicio, fin = criterios["diagnostico"].intervalo
        self.assertEqual(texto[inicio:fin], frase)

    def test_fecha_parcial_en_el_umbral_y_contradiccion(self):
        texto = BASE.replace("2025-12-16", "diciembre de 2025")
        criterios, _ = evaluar(texto + "No usa insulina. Usa insulina.")
        self.assertEqual(criterios["diagnostico"].estado, "sin_info")
        self.assertEqual(criterios["insulina"].estado, "sin_info")
        self.assertIsNone(criterios["insulina"].intervalo)

    def test_estudio_hace_seis_meses_frente_a_fecha_imprecisa(self):
        for fecha, esperado in (("2026-06-16", "cumple"), ("junio de 2026", "sin_info")):
            with self.subTest(fecha=fecha):
                texto = f"Participó en un estudio que terminó en {fecha}."
                criterios, _ = evaluar(texto)
                self.assertEqual(criterios["otro_estudio"].estado, esperado)

    def test_negacion_en_una_ventana_mas_corta_requiere_revision(self):
        texto = "No ha participado en otros estudios clínicos en los últimos 3 meses."
        criterios, _ = evaluar(texto)
        self.assertEqual(criterios["otro_estudio"].estado, "sin_info")

    def test_convencion_protocolo_acepta_negacion_canonica_de_otro_estudio(self):
        frase = "No participa en otros estudios clínicos"
        texto = BASE.replace(
            "No ha participado en otros estudios clínicos en los últimos 6 meses",
            frase,
        ) + "HbA1c 8,4 %. No usa insulina."
        criterios, decision = evaluar(texto)
        self.assertEqual(criterios["otro_estudio"].estado, "no_cumple")
        inicio, fin = criterios["otro_estudio"].intervalo
        self.assertEqual(texto[inicio:fin], frase)
        self.assertEqual(decision, "candidato")

    def test_negacion_sin_plazo_fuera_de_convencion_requiere_revision(self):
        texto = "Sin otros estudios."
        hallazgos = Hallazgos.model_validate({
            "otro_estudio": [{"valor": {"tipo": "negada"}, "intervalo": (0, len(texto))}],
        })
        nota = NotaPreparada(texto, "1", 0)
        criterios = aplicar_protocolo(
            hallazgos, "1", PROTOCOLO, FECHAS, partial(nota.cita_literal, texto)
        )
        self.assertEqual(criterios["otro_estudio"].estado, "sin_info")
        self.assertEqual(decidir(criterios, PROTOCOLO), "revisar")
        with self.assertRaises(ValidationError):
            Hallazgos.model_validate({
                "otro_estudio": [{
                    "valor": {"tipo": "negada", "meses": 6, "convencion_protocolo": True},
                    "intervalo": (0, len(texto)),
                }],
            })

    def test_contradiccion_entre_convencion_y_participacion_actual_requiere_revision(self):
        texto = (
            "No participa en otros estudios clínicos. "
            "Participa actualmente en otro estudio clínico."
        )
        criterios, decision = evaluar(texto)
        self.assertEqual(criterios["otro_estudio"].estado, "sin_info")
        self.assertEqual(decision, "revisar")

    def test_participacion_previa_sin_fecha_de_fin_no_descarta_solapamiento(self):
        for terminacion, esperado in (("", "sin_info"), (" que terminó", "no_cumple")):
            with self.subTest(terminacion=terminacion):
                texto = f"Participó en un estudio{terminacion} en enero de 2026."
                criterios, _ = evaluar(texto)
                self.assertEqual(criterios["otro_estudio"].estado, esperado)

    def test_estudio_finalizado_reciente_a_pesar_de_negacion_en_presente(self):
        for frase in (
            "No participa en otros estudios clínicos",
            "Terminó un estudio en enero de 2026",
        ):
            with self.subTest(frase=frase):
                criterios, decision = evaluar(frase + ". Terminó otro estudio en 2026-06-16.")
                self.assertEqual(criterios["otro_estudio"].estado, "cumple")
                self.assertEqual(decision, "no_candidato")

    def test_estudio_reciente_y_negacion_en_esa_ventana_requieren_revision(self):
        texto = (
            "No ha participado en otros estudios clínicos en los últimos 6 meses. "
            "Terminó otro estudio en 2026-06-16."
        )
        criterios, decision = evaluar(texto)
        self.assertEqual(criterios["otro_estudio"].estado, "sin_info")
        self.assertEqual(decision, "revisar")

    def test_cita_alterada_o_enmascarada_no_sustenta_un_descarte(self):
        texto = "HbA1c 8,4 %."
        for protegido in ("HbA1c 6,4 %.", "HbA1c ███ %."):
            with self.subTest(protegido=protegido):
                criterios, decision = evaluar(texto, protegido=protegido)
                self.assertIsNone(criterios["hba1c"].intervalo)
                self.assertEqual(decision, "revisar")

    def test_csv_modificado_no_coincide_con_la_auditoria(self):
        buscar_preparacion = import_module("experiments.03_modelado_m0").buscar_preparacion
        with TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "preparacion-prueba.json"
            ruta.write_text(
                json.dumps({
                    "etapa": "preparacion",
                    "protocolo": TRAZA_PROTOCOLO,
                    "particiones": {
                        "desarrollo": {"csv_procesado": {"sha256": "original"}},
                        "evaluacion": {"csv_procesado": {"sha256": "reservado"}},
                    },
                }),
                encoding="utf-8",
            )
            for huella in ("alterado", "reservado"):
                with self.subTest(huella=huella), self.assertRaises(ValueError):
                    buscar_preparacion(ruta.parent, {"csv_procesado": {"sha256": huella}})
            huellas = {"csv_procesado": {"sha256": "original"}, "protocolo": TRAZA_PROTOCOLO}
            _, desarrollo = buscar_preparacion(ruta.parent, huellas)
            self.assertEqual(desarrollo, {"csv_procesado": {"sha256": "original"}})
            huellas["protocolo"] = {**TRAZA_PROTOCOLO, "fecha_referencia": "2026-12-17"}
            with self.assertRaises(ValueError):
                buscar_preparacion(ruta.parent, huellas)
