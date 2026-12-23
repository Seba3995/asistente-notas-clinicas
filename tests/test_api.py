"""Pruebas HTTP de la PoC y los casos de aceptación publicados."""

import csv
import json
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient

from api.main import app

DATOS = Path(__file__).resolve().parents[1] / "data/01_raw"
NOTA_CANDIDATA = (
    "Paciente hombre de 58 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
    "HbA1c 8,4 %. VFG estimada 72 mL/min. No usa insulina. No participa en otros estudios clínicos."
)


class ApiTest(TestCase):
    def setUp(self):
        self.cliente = self.enterContext(TestClient(app))

    def evaluar(self, texto: str, paciente: str = "PAC-001", sexo: str = "1") -> dict:
        respuesta = self.cliente.post("/evaluaciones", json={
            "paciente_id": paciente,
            "datos_ficticios": True,
            "sexo_biologico_codigo": sexo,
            "texto_protegido": texto,
        })
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()

    def test_swagger_publica_los_contratos(self):
        self.assertEqual(self.cliente.get("/salud").json(), {"estado": "ok", "metodo": "M1"})
        self.assertIn("Swagger UI", self.cliente.get("/docs").text)
        rutas = self.cliente.get("/openapi.json").json()["paths"]
        self.assertEqual(set(rutas), {"/salud", "/ofuscar", "/evaluaciones", "/revisiones"})

    def test_ofusca_antes_de_extraer_y_entrega_un_aviso_acotado(self):
        datos = ("Julia Ejemplo", "ejemplo@example.invalid", "+56 9 0000 0000", "12.345.678-0")
        original = (
            f"Nombre: {datos[0]}, correo: {datos[1]}, teléfono: {datos[2]}, RUT: {datos[3]}. "
            + NOTA_CANDIDATA
        )
        respuesta = self.cliente.post("/ofuscar", json={"datos_ficticios": True, "texto": original})
        self.assertEqual(respuesta.status_code, 200)
        nota = respuesta.json()
        self.assertEqual(nota["estado"], "preparada")
        self.assertEqual(nota["fragmentos_enmascarados"], len(datos))
        salida = self.evaluar(nota["texto_protegido"])
        self.assertEqual(salida["resultado"], "candidato")
        aviso = salida["aviso"]
        self.assertIn("PAC-001", aviso["texto"])
        self.assertLessEqual(len(aviso["texto"].split()), 60)
        for dato in datos:
            self.assertNotIn(dato, respuesta.text)
            self.assertNotIn(dato, str(salida))
        for criterio in salida["criterios"].values():
            if criterio["cita"] is not None:
                self.assertIn(criterio["cita"], original)

    def test_bloquea_una_nota_con_identificadores_residuales(self):
        correo = "ejemplo@example.invalid"
        salida = self.evaluar(f"Correo: {correo}. {NOTA_CANDIDATA}")
        self.assertTrue(salida["revision_local"])
        self.assertEqual(salida["resultado"], "revisar")
        self.assertIsNone(salida["aviso"])
        self.assertTrue(all(criterio["cita"] is None for criterio in salida["criterios"].values()))
        self.assertNotIn(correo, str(salida))

    def test_validacion_no_devuelve_la_entrada_invalida(self):
        invalido = "entrada-no-valida@example.invalid"
        respuesta = self.cliente.post("/evaluaciones", json={
            "paciente_id": invalido, "datos_ficticios": False, "texto_protegido": invalido,
        })
        self.assertEqual(respuesta.status_code, 422)
        self.assertNotIn(invalido, respuesta.text)

    def test_ejemplos_ca4_y_ca5_del_paquete(self):
        ejemplos = json.loads((DATOS / "ejemplos_aceptacion.json").read_bytes())
        with (DATOS / "notas_clinicas.csv").open(encoding="utf-8-sig", newline="") as fuente:
            notas = {fila["nota_id"]: fila for fila in csv.DictReader(fuente)}
        for caso, criterio in (("CA4", "hba1c"), ("CA5", "insulina")):
            with self.subTest(caso=caso):
                ejemplo = ejemplos[caso]
                nota = notas[ejemplo["nota_id"]]
                ofuscada = self.cliente.post("/ofuscar", json={
                    "datos_ficticios": True, "texto": nota["texto"],
                })
                self.assertEqual(ofuscada.json()["estado"], "preparada")
                salida = self.evaluar(
                    ofuscada.json()["texto_protegido"], nota["paciente_id"], nota["sexo_biologico_codigo"]
                )
                self.assertEqual(salida["fecha_referencia"], ejemplos["fecha_referencia"])
                self.assertEqual(salida["resultado"], ejemplo["esperado"]["resultado"])
                self.assertEqual(salida["criterios"][criterio]["estado"], ejemplo["esperado"][criterio])
                self.assertIsNone(salida["aviso"])
                if caso == "CA5":
                    self.assertIn(salida["criterios"][criterio]["cita"], nota["texto"])

    def test_ca1_en_la_particion_de_evaluacion(self):
        with (DATOS / "etiquetas.csv").open(encoding="utf-8-sig", newline="") as fuente:
            etiquetas = {fila["nota_id"]: fila["resultado"] for fila in csv.DictReader(fuente)}
        with (DATOS / "notas_clinicas.csv").open(encoding="utf-8-sig", newline="") as fuente:
            notas = [fila for fila in csv.DictReader(fuente) if fila["nota_id"] in etiquetas]
        self.assertEqual(len(notas), 30)

        candidatos = descartados = 0
        for nota in notas:
            ofuscada = self.cliente.post("/ofuscar", json={
                "datos_ficticios": True, "texto": nota["texto"],
            }).json()
            self.assertEqual(ofuscada["estado"], "preparada")
            salida = self.evaluar(
                ofuscada["texto_protegido"], nota["paciente_id"], nota["sexo_biologico_codigo"]
            )
            if etiquetas[nota["nota_id"]] == "candidato":
                candidatos += 1
                descartados += salida["resultado"] == "no_candidato"
        self.assertEqual(candidatos, 10)
        self.assertEqual(descartados, 0)

    def test_devuelve_un_comprobante_de_revision(self):
        respuesta = self.cliente.post("/revisiones", json={
            "paciente_id": "PAC-001", "accion": "acepto_evaluar", "datos_ficticios": True,
        })
        self.assertEqual(respuesta.status_code, 201)
        registro = respuesta.json()
        self.assertEqual(registro["accion"], "acepto_evaluar")
        self.assertEqual(registro["paciente_id"], "PAC-001")
        self.assertTrue(registro["registrado_utc"].endswith("+00:00"))

    def test_ejemplos_openapi_y_tags_en_orden_del_flujo(self):
        esquema = self.cliente.get("/openapi.json").json()
        self.assertEqual(
            [tag["name"] for tag in esquema["tags"]],
            ["Privacidad", "Elegibilidad EST-01", "Revisión médica", "Estado"],
        )

        ej_ofuscar = esquema["paths"]["/ofuscar"]["post"]["requestBody"]["content"][
            "application/json"
        ]["examples"]
        r_prep = self.cliente.post("/ofuscar", json=ej_ofuscar["nota_con_identificadores"]["value"])
        self.assertEqual(r_prep.status_code, 200)
        self.assertEqual(r_prep.json()["estado"], "preparada")
        self.assertEqual(r_prep.json()["fragmentos_enmascarados"], 4)

        r_bloq = self.cliente.post("/ofuscar", json=ej_ofuscar["nota_con_dato_dudoso"]["value"])
        self.assertEqual(r_bloq.status_code, 200)
        self.assertEqual(r_bloq.json()["estado"], "revision_local")

        ej_eval = esquema["paths"]["/evaluaciones"]["post"]["requestBody"]["content"][
            "application/json"
        ]["examples"]
        r_cand = self.cliente.post("/evaluaciones", json=ej_eval["posible_candidato"]["value"])
        self.assertEqual(r_cand.json()["resultado"], "candidato")
        self.assertIsNotNone(r_cand.json()["aviso"])
        self.assertLessEqual(r_cand.json()["aviso"]["palabras"], 60)

        r_ca4 = self.cliente.post("/evaluaciones", json=ej_eval["sin_hba1c_revisar"]["value"])
        self.assertEqual(r_ca4.json()["resultado"], "revisar")
        self.assertEqual(r_ca4.json()["criterios"]["hba1c"]["estado"], "sin_info")

        r_ca5 = self.cliente.post(
            "/evaluaciones", json=ej_eval["uso_insulina_no_candidato"]["value"]
        )
        self.assertEqual(r_ca5.json()["resultado"], "no_candidato")
        self.assertEqual(r_ca5.json()["criterios"]["insulina"]["estado"], "cumple")

        r_pii = self.cliente.post(
            "/evaluaciones", json=ej_eval["identificador_residual_bloqueo"]["value"]
        )
        self.assertTrue(r_pii.json()["revision_local"])
        self.assertEqual(r_pii.json()["resultado"], "revisar")

        ej_rev = esquema["paths"]["/revisiones"]["post"]["requestBody"]["content"][
            "application/json"
        ]["examples"]
        for clave, item in ej_rev.items():
            with self.subTest(ejemplo=clave):
                resp = self.cliente.post("/revisiones", json=item["value"])
                self.assertEqual(resp.status_code, 201)
                self.assertEqual(resp.json()["accion"], clave)
