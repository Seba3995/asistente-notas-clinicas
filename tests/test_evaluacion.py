"""Pruebas unitarias de métricas de evaluación y verificación de auditoría congelada."""

import json
from importlib import import_module
from pathlib import Path
from unittest import TestCase

RAIZ = Path(__file__).resolve().parents[1]
AUDITORIA_DIR = RAIZ / "data/02_interim/auditoria"


class EvaluacionTest(TestCase):
    def test_metricas_clasificacion_f1_macro_y_wilson(self):
        modulo = import_module("experiments.06_evaluacion_comparativa")
        reales = ["candidato", "candidato", "no_candidato", "revisar"]
        predichas = ["candidato", "revisar", "no_candidato", "revisar"]
        res = modulo._metricas_clasificacion(reales, predichas)
        self.assertEqual(res["n"], 4)
        self.assertEqual(res["aciertos"], 3)
        self.assertEqual(res["accuracy"], 0.75)
        self.assertEqual(res["matriz_confusion"]["candidato"]["no_candidato"], 0)
        # F1 candidato = 2/3, no_candidato = 1.0, revisar = 2/3 -> macro = 7/9 = 0.7778
        self.assertAlmostEqual(res["f1_macro"], 0.7778, places=4)
        ic_inf, ic_sup = res["accuracy_ic95_wilson"]
        self.assertLess(ic_inf, 0.75)
        self.assertGreater(ic_sup, 0.75)

    def test_auditoria_congelada_cumple_ca1_a_ca6_sin_fugas(self):
        corridas = sorted(AUDITORIA_DIR.glob("evaluacion-comparativa-*.json"))
        self.assertTrue(corridas, "Debe existir al menos una corrida de evaluación comparativa.")
        datos = json.loads(corridas[-1].read_text(encoding="utf-8"))
        self.assertEqual(datos["notas_evaluadas"], 30)
        self.assertEqual(datos["metrica_principal"], "f1_macro")
        for metodo in ("M0", "M1", "M2"):
            with self.subTest(metodo=metodo):
                bloque = datos["metodos"][metodo]
                self.assertEqual(bloque["seguridad"]["candidatos_descartados"], 0)
                self.assertTrue(all(bloque["aceptacion"].values()))
                self.assertEqual(bloque["privacidad"]["notas_con_pii_verificadas"], 10)
                self.assertEqual(bloque["privacidad"]["fugas_entrada_protegida"], 0)
                self.assertEqual(bloque["privacidad"]["fugas_citas"], 0)
                self.assertEqual(bloque["privacidad"]["fugas_avisos"], 0)

    def test_dataset_y_auditoria_de_robustez_chilena(self):
        import csv
        from collections import Counter

        from experiments._enmascaramiento import NotaPreparada, preparar_nota

        ruta_csv = RAIZ / "data/03_processed/notas_robustez_est01.csv"
        with ruta_csv.open(encoding="utf-8-sig", newline="") as fuente:
            filas = list(csv.DictReader(fuente, strict=True))
        self.assertEqual(len(filas), 30)
        self.assertEqual(
            Counter(f["resultado"] for f in filas),
            {"candidato": 10, "no_candidato": 10, "revisar": 10},
        )
        self.assertEqual(len({f["categoria_estres"] for f in filas}), 7)
        for fila in filas:
            self.assertIsInstance(
                preparar_nota(fila["texto"], fila["sexo_biologico_codigo"]), NotaPreparada
            )

        corridas = sorted(AUDITORIA_DIR.glob("evaluacion-robustez-*.json"))
        self.assertTrue(corridas, "Debe existir al menos una corrida de evaluación de robustez.")
        datos = json.loads(corridas[-1].read_text(encoding="utf-8"))
        self.assertEqual(datos["notas_evaluadas"], 30)
        for metodo in ("M0", "M1", "M2"):
            bloque = datos["metodos"][metodo]
            self.assertEqual(bloque["seguridad"]["candidatos_descartados"], 0)
            self.assertEqual(
                bloque["evidencia"]["citas_literales_verificadas"],
                bloque["evidencia"]["citas_totales"],
            )

    def test_reutilizar_m2_exige_huellas_compatibles(self):
        comp_mod = import_module("experiments.06_evaluacion_comparativa")
        rob_mod = import_module("experiments.07_evaluacion_robustez")
        corrida_comp = sorted(AUDITORIA_DIR.glob("evaluacion-comparativa-*.json"))[-1]
        datos_comp = json.loads(corrida_comp.read_text(encoding="utf-8"))
        huellas = {
            clave: datos_comp[clave]
            for clave in (
                "csv_procesado",
                "sha256_fuentes",
                "sha256_configuracion",
                "sha256_enmascarador",
                "protocolo",
                "reglas_negocio",
            )
        }
        ruta, m2, _ = comp_mod._buscar_m2_comparativa(AUDITORIA_DIR, huellas, datos_comp["llm"])
        self.assertEqual(ruta, corrida_comp)
        self.assertEqual(m2["metricas_globales"]["f1_macro"], 0.7908)

        llm_alterado = {**datos_comp["llm"], "sha256_prompt": "0" * 64}
        with self.assertRaises(ValueError):
            comp_mod._buscar_m2_comparativa(AUDITORIA_DIR, huellas, llm_alterado)

        corrida_rob = sorted(AUDITORIA_DIR.glob("evaluacion-robustez-*.json"))[-1]
        datos_rob = json.loads(corrida_rob.read_text(encoding="utf-8"))
        ruta_r, m2_r, _ = rob_mod._buscar_m2_robustez(
            AUDITORIA_DIR,
            datos_rob["sha256_dataset"],
            datos_rob["protocolo"],
            datos_rob["reglas_negocio"],
            datos_rob["llm"],
        )
        self.assertEqual(ruta_r, corrida_rob)
        self.assertEqual(m2_r["metricas_globales"]["f1_macro"], 0.4549)
