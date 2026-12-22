"""Comprobar el contrato del desafío sin consultar las etiquetas de referencia."""

import json
from pathlib import Path
from unittest import TestCase

from pydantic import ValidationError

from experiments._protocolo import ProtocoloEST01
from experiments._reglas_negocio import ReglasNegocio, cargar_reglas_negocio

RAIZ = Path(__file__).resolve().parents[1]
CONFIG = Path("config/business_rules.json")
ETIQUETAS = Path("data/01_raw/etiquetas.csv")


class ReglasNegocioTest(TestCase):
    def setUp(self):
        self.catalogo = json.loads((RAIZ / CONFIG).read_bytes())
        self.protocolo = ProtocoloEST01.model_validate_json(
            (RAIZ / "config/protocol.json").read_bytes()
        )

    def test_audita_las_reglas_y_los_casos_de_los_cuatro_metodos(self):
        reglas, traza = cargar_reglas_negocio(RAIZ, CONFIG, self.protocolo, ETIQUETAS)
        self.assertEqual(traza["metodos"], ["M0", "M1", "M2", "M3"])
        self.assertEqual(traza["reglas"], [f"R{i}" for i in range(1, 9)])
        self.assertEqual(traza["aceptacion"], [f"CA{i}" for i in range(1, 8)])
        self.assertEqual(reglas.reglas.R8.referencia_comparativa, "M0")
        self.assertIn("aceptacion", ReglasNegocio.model_json_schema()["properties"])

    def test_rechaza_catalogos_con_reglas_o_casos_faltantes(self):
        for grupo, entrada in (("reglas", "R7"), ("aceptacion", "CA5")):
            with self.subTest(entrada=entrada):
                anterior = self.catalogo[grupo].pop(entrada)
                with self.assertRaises(ValidationError):
                    ReglasNegocio.model_validate_json(json.dumps(self.catalogo))
                self.catalogo[grupo][entrada] = anterior

    def test_rechaza_permitir_datos_personales_en_envios_externos(self):
        self.catalogo["reglas"]["R6"]["permitir_datos_personales_en_envio_externo"] = True
        with self.assertRaises(ValidationError):
            ReglasNegocio.model_validate_json(json.dumps(self.catalogo))

    def test_rechaza_version_distinta_del_protocolo_y_otras_etiquetas(self):
        otro_protocolo = self.protocolo.model_copy(update={"version": "2.0.0"})
        with self.assertRaisesRegex(ValueError, "fijada en R1"):
            cargar_reglas_negocio(RAIZ, CONFIG, otro_protocolo, ETIQUETAS)
        with self.assertRaisesRegex(ValueError, "fijada en R8"):
            cargar_reglas_negocio(RAIZ, CONFIG, self.protocolo, Path("otras_etiquetas.csv"))
