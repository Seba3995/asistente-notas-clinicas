"""Pruebas unitarias de M2 con cliente LLM simulado y sin acceso a la reserva."""

import json
from functools import partial
from pathlib import Path
from unittest import TestCase

from pydantic import ValidationError

from experiments._elegibilidad import aplicar_protocolo, decidir
from experiments._enmascaramiento import NotaPreparada
from experiments._m2 import (
    ConfigM2,
    HallazgosLLM,
    RespuestaLLM,
    cargar_config_m2,
    extraer_con_telemetria,
)
from experiments._protocolo import cargar_protocolo

RAIZ = Path(__file__).resolve().parents[1]
PROTOCOLO, FECHAS, _ = cargar_protocolo(RAIZ, Path("config/protocol.json"))
CONFIG_M2, _ = cargar_config_m2(RAIZ, Path("config/m2.json"))
NOTA_EJEMPLO = (
    "Paciente hombre de 58 años. Antecedentes: Diabetes mellitus tipo 2 "
    "diagnosticada en marzo de 2020. Exámenes: HbA1c 8,4 %. "
    "VFG estimada 72 mL/min. No usa insulina. "
    "No participa en otros estudios clínicos."
)


def _payload_base(**sobrescribir) -> dict:
    base = {
        "edad": [],
        "diagnostico": [],
        "hba1c": [],
        "embarazo": [],
        "renal": [],
        "insulina": [],
        "otro_estudio": [],
    }
    base.update(sobrescribir)
    return base


def _cliente_fijo(payload: dict):
    contenido = json.dumps(_payload_base(**payload), ensure_ascii=False)

    def _invocar(texto: str, config: ConfigM2, schema: dict) -> RespuestaLLM:
        return RespuestaLLM(
            contenido=contenido, latencia_ms=42.0, prompt_tokens=300, completion_tokens=110
        )

    return _invocar


class M2Test(TestCase):
    def test_carga_config_m2_y_rechaza_parametros_invalidos(self):
        config, traza = cargar_config_m2(RAIZ, Path("config/m2.json"))
        self.assertEqual(config.modelo, "Qwen3-4B-Instruct-2507")
        self.assertEqual(config.cuantizacion, "Q4_K_M")
        self.assertEqual(config.contexto_tokens, 4096)
        self.assertEqual(config.temperature, 0.0)
        self.assertIn("sha256_prompt", traza)

        invalida = config.model_dump(mode="json")
        invalida["temperature"] = 3.5
        with self.assertRaises(ValidationError):
            ConfigM2.model_validate_json(json.dumps(invalida))

    def test_schema_json_exportable_para_grammar(self):
        schema = HallazgosLLM.model_json_schema()
        esperados = {
            "edad",
            "diagnostico",
            "hba1c",
            "embarazo",
            "renal",
            "insulina",
            "otro_estudio",
        }
        self.assertEqual(set(schema["properties"]), esperados)
        self.assertEqual(set(schema["required"]), esperados)

    def test_extraccion_estructurada_y_citas_literales_candidato(self):
        payload = {
            "edad": [{"valor": 58, "cita": "Paciente hombre de 58 años"}],
            "diagnostico": [{
                "codigo_cie10": "E11",
                "fecha_texto": "marzo de 2020",
                "cita": "Diabetes mellitus tipo 2 diagnosticada en marzo de 2020",
            }],
            "hba1c": [{"valor": 8.4, "cita": "HbA1c 8,4 %"}],
            "embarazo": [],
            "renal": [{"valor": 72.0, "cita": "VFG estimada 72 mL/min"}],
            "insulina": [{"valor": False, "cita": "No usa insulina"}],
            "otro_estudio": [{
                "tipo": "negada",
                "meses": None,
                "fecha_texto": None,
                "cita": "No participa en otros estudios clínicos",
            }],
        }
        extraccion = extraer_con_telemetria(NOTA_EJEMPLO, CONFIG_M2, _cliente_fijo(payload))
        self.assertEqual(extraccion.citas_rechazadas, 0)
        self.assertIsNone(extraccion.error)

        nota = NotaPreparada(NOTA_EJEMPLO, "1", 0)
        criterios = aplicar_protocolo(
            extraccion.hallazgos, "1", PROTOCOLO, FECHAS, partial(nota.cita_literal, NOTA_EJEMPLO)
        )
        self.assertEqual(criterios["diagnostico"].codigo_cie10, "E11")
        self.assertEqual(criterios["otro_estudio"].estado, "no_cumple")
        self.assertEqual(decidir(criterios, PROTOCOLO), "candidato")
        for clave in ("edad", "diagnostico", "hba1c", "renal", "insulina", "otro_estudio"):
            inicio, fin = criterios[clave].intervalo
            self.assertIn(NOTA_EJEMPLO[inicio:fin], NOTA_EJEMPLO)

    def test_dm1_codifica_e10_y_descarta(self):
        texto = "Paciente de 60 años. Diabetes mellitus tipo 1 desde 1995."
        payload = {
            "edad": [{"valor": 60, "cita": "Paciente de 60 años"}],
            "diagnostico": [{
                "codigo_cie10": "E10",
                "fecha_texto": "1995",
                "cita": "Diabetes mellitus tipo 1 desde 1995",
            }],
        }
        extraccion = extraer_con_telemetria(texto, CONFIG_M2, _cliente_fijo(payload))
        nota = NotaPreparada(texto, "1", 0)
        criterios = aplicar_protocolo(
            extraccion.hallazgos, "1", PROTOCOLO, FECHAS, partial(nota.cita_literal, texto)
        )
        self.assertEqual(criterios["diagnostico"].estado, "no_cumple")
        self.assertEqual(criterios["diagnostico"].codigo_cie10, "E10")
        self.assertEqual(decidir(criterios, PROTOCOLO), "no_candidato")

    def test_rechaza_citas_alucinadas_o_con_mascaras(self):
        texto = "Datos: ████████. HbA1c 8,4 %."
        payload = {
            "hba1c": [{"valor": 8.4, "cita": "HbA1c 8.4 %"}],  # alterada (punto vs coma)
            "insulina": [{"valor": True, "cita": "Datos: ████████"}],  # contiene máscara
        }
        extraccion = extraer_con_telemetria(texto, CONFIG_M2, _cliente_fijo(payload))
        self.assertEqual(extraccion.citas_rechazadas, 2)
        self.assertEqual(extraccion.citas_rechazadas_por_criterio, {"hba1c": 1, "insulina": 1})
        self.assertEqual(extraccion.hallazgos.hba1c, [])
        self.assertEqual(extraccion.hallazgos.insulina, [])

    def test_convencion_otro_estudio_solo_para_frase_canonica(self):
        texto = "Niega participación en ensayos clínicos."
        payload = {
            "otro_estudio": [{
                "tipo": "negada",
                "meses": None,
                "cita": "Niega participación en ensayos clínicos",
            }]
        }
        extraccion = extraer_con_telemetria(texto, CONFIG_M2, _cliente_fijo(payload))
        nota = NotaPreparada(texto, "1", 0)
        criterios = aplicar_protocolo(
            extraccion.hallazgos, "1", PROTOCOLO, FECHAS, partial(nota.cita_literal, texto)
        )
        self.assertEqual(criterios["otro_estudio"].estado, "sin_info")

    def test_reintento_y_degradacion_conservadora_ante_fallo(self):
        llamadas = {"n": 0}

        def cliente_inestable(texto: str, config: ConfigM2, schema: dict) -> RespuestaLLM:
            llamadas["n"] += 1
            if llamadas["n"] == 1:
                return RespuestaLLM(contenido="{json roto", latencia_ms=15.0)
            return RespuestaLLM(
                contenido=json.dumps(
                    _payload_base(insulina=[{"valor": True, "cita": "Usa insulina"}])
                ),
                latencia_ms=25.0,
                prompt_tokens=100,
                completion_tokens=20,
            )

        res = extraer_con_telemetria("Usa insulina.", CONFIG_M2, cliente_inestable)
        self.assertEqual(res.intentos, 2)
        self.assertIsNone(res.error)
        self.assertEqual(len(res.hallazgos.insulina), 1)

        def cliente_caido(texto: str, config: ConfigM2, schema: dict) -> RespuestaLLM:
            raise TimeoutError("tiempo agotado")

        fallo = extraer_con_telemetria("Usa insulina.", CONFIG_M2, cliente_caido)
        self.assertEqual(fallo.intentos, CONFIG_M2.reintentos + 1)
        self.assertEqual(fallo.error, "TimeoutError")
        nota = NotaPreparada("Usa insulina.", "1", 0)
        criterios = aplicar_protocolo(
            fallo.hallazgos, "1", PROTOCOLO, FECHAS, partial(nota.cita_literal, "Usa insulina.")
        )
        self.assertEqual(decidir(criterios, PROTOCOLO), "revisar")
