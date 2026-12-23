# %%
"""Evaluación de robustez lingüística de M0, M1 y M2 congelados en 30 notas sintéticas.

Evalúa el conjunto independiente data/03_processed/notas_robustez_est01.csv, construido con
jerga clínica chilena inspirada en el Chilean Waiting List Corpus (Dunstan et al., Zenodo
7555181), para medir generalización fuera de la plantilla oficial sin modificar los métodos.
"""

import argparse
import csv
import json
import sys
import time
import tomllib
from collections import Counter
from functools import partial
from hashlib import sha256
from pathlib import Path
from statistics import median
from urllib.error import URLError

CONFIG = Path("config/experiments.toml")
CONFIG_M2 = Path("config/m2.json")
CSV_ROBUSTEZ = Path("data/03_processed/notas_robustez_est01.csv")

if "__file__" in globals():
    ROOT = Path(__file__).resolve().parents[1]
else:
    current = Path.cwd()
    ROOT = next(
        (path for path in (current, *current.parents) if (path / CONFIG).is_file()),
        current,
    )


def _buscar_m2_robustez(
    directorio: Path,
    sha256_dataset: str,
    traza_protocolo: dict,
    traza_negocio: dict,
    traza_m2: dict,
) -> tuple[Path, dict, dict]:
    """Localizar la auditoría de robustez previa más reciente compatible para reutilizar M2."""
    for ruta in sorted(directorio.glob("evaluacion-robustez-*.json"), reverse=True):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        llm = datos.get("llm") or {}
        m2 = (datos.get("metodos") or {}).get("M2")
        if m2 is None:
            continue
        if (
            datos.get("sha256_dataset") == sha256_dataset
            and (datos.get("protocolo") or {}).get("sha256_configuracion")
            == traza_protocolo["sha256_configuracion"]
            and (datos.get("reglas_negocio") or {}).get("sha256_configuracion")
            == traza_negocio["sha256_configuracion"]
            and llm.get("sha256_configuracion") == traza_m2["sha256_configuracion"]
            and llm.get("sha256_prompt") == traza_m2["sha256_prompt"]
            and llm.get("revision_hf") == traza_m2["revision_hf"]
        ):
            return ruta, m2, llm
    raise ValueError(
        "No se encontró una auditoría evaluacion-robustez compatible para reutilizar M2."
    )


# %%
def ejecutar(*, reutilizar_m2: bool = False) -> tuple[dict, Path, Path]:
    """Correr M0, M1 y M2 congelados sobre las 30 notas sintéticas de robustez."""
    from importlib import import_module

    import spacy

    from experiments._auditoria import guardar_corrida
    from experiments._avisos import generar_aviso
    from experiments._elegibilidad import aplicar_protocolo, decidir
    from experiments._enmascaramiento import RevisionLocal, preparar_nota
    from experiments._m0 import extraer as extraer_m0
    from experiments._m1 import MODELO_SPACY, cargar_nlp
    from experiments._m1 import extraer as extraer_m1
    from experiments._m2 import (
        cargar_config_m2,
        extraer_con_telemetria,
        url_servidor_m2,
        verificar_servidor,
    )
    from experiments._protocolo import cargar_protocolo
    from experiments._reglas_negocio import cargar_reglas_negocio

    eval_mod = import_module("experiments.06_evaluacion_comparativa")

    configuracion = (ROOT / CONFIG).read_bytes()
    paths = tomllib.loads(configuracion.decode("utf-8"))["rutas"]
    directorio = ROOT / paths["intermedios"] / "auditoria"
    protocolo, fechas, traza_protocolo = cargar_protocolo(ROOT, Path(paths["protocolo"]))
    reglas_negocio, traza_negocio = cargar_reglas_negocio(
        ROOT, Path(paths["reglas_negocio"]), protocolo, Path(paths["etiquetas_evaluacion"])
    )
    config_m2, traza_m2 = cargar_config_m2(ROOT, CONFIG_M2)
    base_url = url_servidor_m2(config_m2)
    salud = None if reutilizar_m2 else verificar_servidor(base_url)

    ruta_csv = ROOT / CSV_ROBUSTEZ
    datos_csv = ruta_csv.read_bytes()
    with ruta_csv.open(encoding="utf-8-sig", newline="") as fuente:
        filas = list(csv.DictReader(fuente, strict=True))

    # Preparar y verificar privacidad de las 30 notas sintéticas antes de extraer.
    preparadas = []
    bloqueadas = 0
    for fila in filas:
        res_prep = preparar_nota(fila["texto"], fila["sexo_biologico_codigo"])
        if isinstance(res_prep, RevisionLocal):
            bloqueadas += 1
            raise ValueError(f"Nota sintética bloqueada por privacidad: {fila['nota_id']} {res_prep.motivos}")
        preparadas.append((fila, res_prep))

    nlp = cargar_nlp()
    criterios_orden = [
        clave for grupo in (protocolo.inclusion, protocolo.exclusion) for clave, _ in grupo
    ]

    def _evaluar(nombre: str) -> dict:
        reales: list[str] = []
        predichas: list[str] = []
        por_cat: dict[str, dict[str, int]] = {}
        acuerdo_criterio = {c: 0 for c in criterios_orden}
        errores_criterio: dict[str, Counter[str]] = {c: Counter() for c in criterios_orden}
        citas_totales = 0
        citas_ok = 0
        citas_rechazadas_llm = 0
        avisos_generados = 0
        avisos_ok = 0
        latencias: list[float] = []
        discrepancias: list[dict] = []

        for idx, (fila, protegida) in enumerate(preparadas, start=1):
            nota_id = fila["nota_id"]
            cat = fila["categoria_estres"]
            sexo = protegida.sexo_biologico_codigo or ""
            verificar = partial(protegida.cita_literal, fila["texto"])

            t0 = time.perf_counter()
            if nombre == "M0":
                hallazgos = extraer_m0(protegida.texto)
                lat_ms = (time.perf_counter() - t0) * 1000.0
            elif nombre == "M1":
                hallazgos = extraer_m1(protegida.texto)
                lat_ms = (time.perf_counter() - t0) * 1000.0
            else:
                ext = extraer_con_telemetria(protegida.texto, config_m2)
                hallazgos = ext.hallazgos
                lat_ms = ext.latencia_ms
                citas_rechazadas_llm += ext.citas_rechazadas

            resultado = aplicar_protocolo(hallazgos, sexo, protocolo, fechas, verificar)
            decision = decidir(resultado, protocolo)
            if nombre != "M2":
                lat_ms = (time.perf_counter() - t0) * 1000.0
            latencias.append(lat_ms)

            for criterio in resultado.values():
                if criterio.intervalo is not None:
                    citas_totales += 1
                    ini, fin = criterio.intervalo
                    cita = protegida.cita_literal(fila["texto"], ini, fin)
                    if cita is not None and cita == fila["texto"][ini:fin]:
                        citas_ok += 1

            aviso = generar_aviso(
                fila["paciente_id"], decision, resultado, protocolo, reglas_negocio
            )
            if aviso is not None:
                avisos_generados += 1
                if aviso.palabras <= 60:
                    avisos_ok += 1

            real = fila["resultado"]
            reales.append(real)
            predichas.append(decision)
            bloque_cat = por_cat.setdefault(cat, {"aciertos": 0, "total": 0})
            bloque_cat["total"] += 1
            if decision == real:
                bloque_cat["aciertos"] += 1

            difs = {}
            for c in criterios_orden:
                est_real = fila[c]
                est_pred = resultado[c].estado
                if est_real == est_pred:
                    acuerdo_criterio[c] += 1
                else:
                    errores_criterio[c][f"{est_real}->{est_pred}"] += 1
                    difs[c] = {"esperado": est_real, "obtenido": est_pred}

            if decision != real or difs:
                discrepancias.append({
                    "nota_id": nota_id,
                    "categoria_estres": cat,
                    "resultado_esperado": real,
                    "resultado_obtenido": decision,
                    "criterios_con_diferencia": difs,
                })

            if nombre == "M2":
                print(
                    f"[Robustez M2 {idx}/{len(preparadas)}] {nota_id} ({cat}) "
                    f"real={real} pred={decision} lat={lat_ms:.0f}ms",
                    file=sys.stderr,
                )

        globales = eval_mod._metricas_clasificacion(reales, predichas)
        mc = globales["matriz_confusion"]
        n_cand = globales["por_clase"]["candidato"]["soporte"]
        return {
            "metricas_globales": globales,
            "seguridad": {
                "candidatos_referencia": n_cand,
                "candidatos_como_candidato": mc["candidato"]["candidato"],
                "candidatos_como_revisar": mc["candidato"]["revisar"],
                "candidatos_descartados": mc["candidato"]["no_candidato"],
            },
            "por_categoria": por_cat,
            "por_criterio": {
                c: {
                    "acuerdo": acuerdo_criterio[c],
                    "porcentaje": round(acuerdo_criterio[c] / len(preparadas), 4),
                    "errores": dict(sorted(errores_criterio[c].items())),
                }
                for c in criterios_orden
            },
            "evidencia": {
                "citas_totales": citas_totales,
                "citas_literales_verificadas": citas_ok,
                "citas_rechazadas_llm": citas_rechazadas_llm,
            },
            "avisos": {"generados": avisos_generados, "validos_ca6": avisos_ok},
            "eficiencia": {
                "latencia_p50_ms": round(median(latencias), 1),
                "latencia_total_ms": round(sum(latencias), 1),
                "costo_por_nota_usd": 0.0,
            },
            "discrepancias": discrepancias,
        }

    sha256_dataset = sha256(datos_csv).hexdigest()
    if reutilizar_m2:
        ruta_m2_prev, resultado_m2, llm_prev = _buscar_m2_robustez(
            directorio, sha256_dataset, traza_protocolo, traza_negocio, traza_m2
        )
        llm_auditoria = {
            **llm_prev,
            "reutilizado_desde": ruta_m2_prev.relative_to(ROOT).as_posix(),
        }
    else:
        resultado_m2 = _evaluar("M2")
        llm_auditoria = {**traza_m2, "servidor_url": base_url, "servidor_salud": salud}

    robustez = {
        "evaluacion": "evaluacion_sintetica_robustez_chilena",
        "fuente_jerga": "Chilean Waiting List Corpus (Dunstan et al., Zenodo 7555181, adaptación 100 % sintética)",
        "dataset": CSV_ROBUSTEZ.as_posix(),
        "sha256_dataset": sha256_dataset,
        "notas_evaluadas": len(preparadas),
        "notas_bloqueadas_privacidad": bloqueadas,
        "protocolo": traza_protocolo,
        "reglas_negocio": traza_negocio,
        "spacy": {
            "version": spacy.__version__,
            "modelo": MODELO_SPACY,
            "version_modelo": nlp.meta.get("version"),
        },
        "llm": llm_auditoria,
        "metodos": {
            "M0": _evaluar("M0"),
            "M1": _evaluar("M1"),
            "M2": resultado_m2,
        },
    }
    auditoria = guardar_corrida(directorio, "evaluacion-robustez", robustez)
    figura = ROOT / paths["reportes"] / "09_evaluacion_robustez.png"
    return robustez, auditoria, figura


# %%
def main(argv: list[str] | None = None) -> int:
    """Ejecutar la evaluación de robustez y publicar resumen agregado y figura."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._graficos import graficar_robustez

    parser = argparse.ArgumentParser(description="Evaluación de robustez clínica de EST-01.")
    parser.add_argument(
        "--reutilizar-m2",
        action="store_true",
        help="Reutilizar el bloque M2 de una auditoría previa con huellas idénticas.",
    )
    args = parser.parse_args(argv)

    try:
        robustez, auditoria, figura = ejecutar(reutilizar_m2=args.reutilizar_m2)
        graficar_robustez(robustez, figura)
    except (OSError, ValueError, TypeError, KeyError, csv.Error, URLError) as exc:
        print(
            f"No se pudo completar la evaluación de robustez ({type(exc).__name__}: {exc}).",
            file=sys.stderr,
        )
        return 1

    resumen = {
        m: {
            "f1_macro": d["metricas_globales"]["f1_macro"],
            "accuracy": d["metricas_globales"]["accuracy"],
            "aciertos": d["metricas_globales"]["aciertos"],
            "seguridad": d["seguridad"],
            "por_categoria": {
                k: f"{v['aciertos']}/{v['total']}" for k, v in d["por_categoria"].items()
            },
            "citas_literales": f"{d['evidencia']['citas_literales_verificadas']}/{d['evidencia']['citas_totales']}",
            "latencia_p50_ms": d["eficiencia"]["latencia_p50_ms"],
        }
        for m, d in robustez["metodos"].items()
    }
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    print(f"Auditoría guardada en {auditoria.relative_to(ROOT)}", file=sys.stderr)
    print(f"Figura guardada en {figura.relative_to(ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    estado = main()
    if "__file__" in globals() and estado:
        raise SystemExit(estado)
