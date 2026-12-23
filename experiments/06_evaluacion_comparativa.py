# %%
"""Evaluación comparativa congelada de M0, M1 y M2 sobre las 30 notas reservadas.

Cruza predicciones con data/01_raw/etiquetas.csv exclusivamente después de la inferencia
para calcular F1 macro, seguridad (CA1), literalidad (CA2), privacidad de extremo a extremo
en las 10 notas con datos personales ficticios (CA3), casos de aceptación (CA4 y CA5),
avisos al médico (CA6), métricas por criterio y eficiencia/costo (R8).
"""

import argparse
import csv
import json
import math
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
EJEMPLOS_ACEPTACION = Path("data/01_raw/ejemplos_aceptacion.json")
CLASES = ("candidato", "no_candidato", "revisar")

if "__file__" in globals():
    ROOT = Path(__file__).resolve().parents[1]
else:
    current = Path.cwd()
    ROOT = next(
        (path for path in (current, *current.parents) if (path / CONFIG).is_file()),
        current,
    )


def _percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, math.ceil(p * len(ordenados)) - 1))
    return round(ordenados[indice], 1)


def _intervalo_wilson(aciertos: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confianza Wilson al 95 % para muestras pequeñas."""
    if total == 0:
        return (0.0, 0.0)
    p = aciertos / total
    denom = 1.0 + (z * z) / total
    centro = (p + (z * z) / (2.0 * total)) / denom
    margen = (z / denom) * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)
    return (round(max(0.0, centro - margen), 4), round(min(1.0, centro + margen), 4))


def _metricas_clasificacion(
    reales: list[str], predichas: list[str]
) -> dict:
    """Calcular F1 macro, accuracy, matriz de confusión y métricas por clase."""
    total = len(reales)
    aciertos = sum(r == p for r, p in zip(reales, predichas, strict=True))
    accuracy = aciertos / total if total else 0.0

    matriz = {
        real: {pred: 0 for pred in CLASES}
        for real in CLASES
    }
    for r, p in zip(reales, predichas, strict=True):
        if r in matriz and p in matriz[r]:
            matriz[r][p] += 1

    por_clase = {}
    f1s = []
    for clase in CLASES:
        tp = matriz[clase][clase]
        fp = sum(matriz[r][clase] for r in CLASES if r != clase)
        fn = sum(matriz[clase][p] for p in CLASES if p != clase)
        soporte = tp + fn
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / soporte if soporte else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        f1s.append(f1)
        por_clase[clase] = {
            "soporte": soporte,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(precision, 4),
            "sensibilidad": round(recall, 4),
            "f1": round(f1, 4),
        }

    return {
        "n": total,
        "aciertos": aciertos,
        "accuracy": round(accuracy, 4),
        "accuracy_ic95_wilson": list(_intervalo_wilson(aciertos, total)),
        "f1_macro": round(sum(f1s) / len(f1s), 4),
        "por_clase": por_clase,
        "matriz_confusion": matriz,
    }


def _cargar_etiquetas(ruta: Path) -> dict[str, dict[str, str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as fuente:
        filas = list(csv.DictReader(fuente, strict=True))
    return {fila["nota_id"]: fila for fila in filas}


def _fragmentos_enmascarados_memoria(
    particiones: dict[str, list[tuple[int, dict[str, str]]]],
    preparacion_completa: dict,
) -> dict[int, tuple[str, ...]]:
    """Extraer en memoria local los fragmentos enmascarados para auditar CA3 sin imprimirlos."""
    fragmentos: dict[int, tuple[str, ...]] = {}
    for nombre_lote in ("desarrollo", "evaluacion"):
        traza = {
            fila["registro_csv"]: fila
            for fila in preparacion_completa["particiones"][nombre_lote]["traza"]
        }
        for registro, original in particiones[nombre_lote]:
            ficha = traza[registro]
            intervalos = ficha.get("intervalos_enmascarados", [])
            if intervalos:
                texto = original["texto"]
                fragmentos[registro] = tuple(texto[ini:fin] for ini, fin in intervalos)
    return fragmentos


def _buscar_m2_comparativa(
    directorio: Path, huellas: dict, traza_m2: dict
) -> tuple[Path, dict, dict]:
    """Localizar la auditoría comparativa previa más reciente compatible para reutilizar M2."""
    for ruta in sorted(directorio.glob("evaluacion-comparativa-*.json"), reverse=True):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        llm = datos.get("llm") or {}
        m2 = (datos.get("metodos") or {}).get("M2")
        if m2 is None:
            continue
        if (
            datos.get("csv_procesado") == huellas["csv_procesado"]
            and datos.get("sha256_fuentes") == huellas["sha256_fuentes"]
            and datos.get("sha256_configuracion") == huellas["sha256_configuracion"]
            and datos.get("sha256_enmascarador") == huellas["sha256_enmascarador"]
            and (datos.get("protocolo") or {}).get("sha256_configuracion")
            == huellas["protocolo"]["sha256_configuracion"]
            and (datos.get("reglas_negocio") or {}).get("sha256_configuracion")
            == huellas["reglas_negocio"]["sha256_configuracion"]
            and llm.get("sha256_configuracion") == traza_m2["sha256_configuracion"]
            and llm.get("sha256_prompt") == traza_m2["sha256_prompt"]
            and llm.get("revision_hf") == traza_m2["revision_hf"]
        ):
            return ruta, m2, llm
    raise ValueError(
        "No se encontró una auditoría evaluacion-comparativa compatible para reutilizar M2."
    )


# %%
def ejecutar(*, reutilizar_m2: bool = False) -> tuple[dict, Path, Path]:
    """Evaluar M0, M1 y M2 congelados en las 30 notas etiquetadas y comprobar CA1–CA6."""
    import spacy

    from experiments._auditoria import guardar_corrida
    from experiments._avisos import contiene_datos_personales, generar_aviso
    from experiments._desarrollo import (
        COLUMNAS_PROCESADO,
        CSV_PROCESADOS,
        buscar_preparacion,
        cargar_particiones,
        cargar_procesadas,
    )
    from experiments._elegibilidad import aplicar_protocolo, decidir
    from experiments._enmascaramiento import NotaPreparada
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

    configuracion = (ROOT / CONFIG).read_bytes()
    paths = tomllib.loads(configuracion.decode("utf-8"))["rutas"]
    directorio = ROOT / paths["intermedios"] / "auditoria"
    csv_eval_path = Path(paths["procesados"]) / CSV_PROCESADOS["evaluacion"]
    csv_dev_path = Path(paths["procesados"]) / CSV_PROCESADOS["desarrollo"]
    datos_eval = (ROOT / csv_eval_path).read_bytes()
    datos_dev = (ROOT / csv_dev_path).read_bytes()

    protocolo, fechas, traza_protocolo = cargar_protocolo(ROOT, Path(paths["protocolo"]))
    reglas_negocio, traza_negocio = cargar_reglas_negocio(
        ROOT, Path(paths["reglas_negocio"]), protocolo, Path(paths["etiquetas_evaluacion"])
    )
    config_m2, traza_m2 = cargar_config_m2(ROOT, CONFIG_M2)
    base_url = url_servidor_m2(config_m2)
    salud = None if reutilizar_m2 else verificar_servidor(base_url)
    ejemplos = json.loads((ROOT / EJEMPLOS_ACEPTACION).read_text(encoding="utf-8"))

    huellas = {
        "csv_procesado": {
            "ruta": csv_eval_path.as_posix(),
            "sha256": sha256(datos_eval).hexdigest(),
        },
        "sha256_fuentes": {
            Path(nombre).as_posix(): sha256((ROOT / nombre).read_bytes()).hexdigest()
            for nombre in (paths["notas"], paths["etiquetas_evaluacion"])
        },
        "sha256_configuracion": sha256(configuracion).hexdigest(),
        "sha256_enmascarador": sha256(
            (ROOT / "experiments/_enmascaramiento.py").read_bytes()
        ).hexdigest(),
        "protocolo": traza_protocolo,
        "reglas_negocio": traza_negocio,
    }
    preparacion_path, preparacion_eval = buscar_preparacion(
        directorio, huellas, particion="evaluacion"
    )
    preparacion_completa = json.loads(preparacion_path.read_text(encoding="utf-8"))
    procesadas_eval = cargar_procesadas(datos_eval, COLUMNAS_PROCESADO)
    procesadas_dev = cargar_procesadas(datos_dev, COLUMNAS_PROCESADO)
    particiones = cargar_particiones(
        ROOT / paths["notas"], ROOT / paths["etiquetas_evaluacion"]
    )
    evaluacion = particiones["evaluacion"]
    etiquetas = _cargar_etiquetas(ROOT / paths["etiquetas_evaluacion"])
    traza_prep_eval = {fila["registro_csv"]: fila for fila in preparacion_eval["traza"]}

    # CA3 en entrada: comprobar que ninguno de los fragmentos enmascarados en las 10 notas
    # (5 de desarrollo + 5 de evaluación) sobrevive en los CSV protegidos enviados a extractores/LLM.
    pii_en_memoria = _fragmentos_enmascarados_memoria(particiones, preparacion_completa)
    fugas_en_entrada_protegida = 0
    for registro, fragmentos in pii_en_memoria.items():
        fila = procesadas_eval.get(registro) or procesadas_dev.get(registro)
        if fila is None:
            continue
        texto_prot = fila["texto_protegido"]
        if any(frag.casefold() in texto_prot.casefold() for frag in fragmentos):
            fugas_en_entrada_protegida += 1

    # Calentar spaCy una vez antes de medir latencia por nota de M1.
    nlp = cargar_nlp()
    criterios_orden = [
        clave for grupo in (protocolo.inclusion, protocolo.exclusion) for clave, _ in grupo
    ]

    def _evaluar_metodo(nombre: str) -> dict:
        reales: list[str] = []
        predichas: list[str] = []
        reales_no_divulgadas: list[str] = []
        predichas_no_divulgadas: list[str] = []
        ids_divulgados = {ejemplos["CA4"]["nota_id"], ejemplos["CA5"]["nota_id"]}

        acuerdo_criterio = {c: 0 for c in criterios_orden}
        errores_por_criterio: dict[str, Counter[str]] = {c: Counter() for c in criterios_orden}
        codigos_cie10: Counter[str] = Counter()
        citas_totales = 0
        citas_literales_ok = 0
        citas_con_fuga_pii = 0
        citas_rechazadas_llm = 0
        avisos_generados = 0
        avisos_validos_ca6 = 0
        avisos_max_palabras = 0
        avisos_con_fuga_pii = 0
        latencias_ms: list[float] = []
        prompt_tokens_total = 0
        completion_tokens_total = 0
        fallos_extraccion = 0
        discrepancias: list[dict] = []
        detalle_ca4 = None
        detalle_ca5 = None

        for indice, (registro, original) in enumerate(evaluacion, start=1):
            nota_id = original["nota_id"]
            paciente_id = original["paciente_id"]
            fila = procesadas_eval[registro]
            ficha = traza_prep_eval[registro]
            sexo = fila["sexo_biologico_codigo"]
            intervalos = tuple(tuple(par) for par in ficha["intervalos_enmascarados"])
            protegida = NotaPreparada(fila["texto_protegido"], sexo, len(intervalos))
            if (
                len(protegida.texto) != len(original["texto"])
                or protegida.intervalos_enmascarados() != intervalos
                or (sexo and sexo != original["sexo_biologico_codigo"])
            ):
                raise ValueError("La nota protegida de evaluación no coincide con preparación.")

            verificar = partial(protegida.cita_literal, original["texto"])
            t0 = time.perf_counter()
            if nombre == "M0":
                hallazgos = extraer_m0(protegida.texto)
                lat_ms = (time.perf_counter() - t0) * 1000.0
            elif nombre == "M1":
                hallazgos = extraer_m1(protegida.texto)
                lat_ms = (time.perf_counter() - t0) * 1000.0
            elif nombre == "M2":
                ext = extraer_con_telemetria(protegida.texto, config_m2)
                hallazgos = ext.hallazgos
                lat_ms = ext.latencia_ms
                prompt_tokens_total += ext.prompt_tokens
                completion_tokens_total += ext.completion_tokens
                citas_rechazadas_llm += ext.citas_rechazadas
                if ext.error is not None:
                    fallos_extraccion += 1
            else:
                raise ValueError(f"Método desconocido: {nombre}")

            resultado = aplicar_protocolo(hallazgos, sexo, protocolo, fechas, verificar)
            decision = decidir(resultado, protocolo)
            if nombre != "M2":
                lat_ms = (time.perf_counter() - t0) * 1000.0
            latencias_ms.append(lat_ms)

            # Comprobar CA2 (literalidad) y CA3 (cero fugas en citas) sobre cada criterio.
            frags_pii = pii_en_memoria.get(registro, ())
            for clave, criterio in resultado.items():
                if criterio.codigo_cie10 is not None:
                    codigos_cie10[criterio.codigo_cie10] += 1
                if criterio.intervalo is not None:
                    citas_totales += 1
                    ini, fin = criterio.intervalo
                    cita = protegida.cita_literal(original["texto"], ini, fin)
                    if cita is not None and cita == original["texto"][ini:fin]:
                        citas_literales_ok += 1
                    if cita is not None and contiene_datos_personales(cita, frags_pii):
                        citas_con_fuga_pii += 1

            # Comprobar R7 / CA6 (aviso al médico).
            aviso = generar_aviso(paciente_id, decision, resultado, protocolo, reglas_negocio)
            if aviso is not None:
                avisos_generados += 1
                avisos_max_palabras = max(avisos_max_palabras, aviso.palabras)
                fuga_aviso = contiene_datos_personales(aviso.texto, frags_pii)
                if fuga_aviso:
                    avisos_con_fuga_pii += 1
                if aviso.palabras <= 60 and not fuga_aviso:
                    avisos_validos_ca6 += 1

            # Cruzar con etiquetas DESPUÉS de decidir (sin usarlas en inferencia).
            etiqueta = etiquetas[nota_id]
            real = etiqueta["resultado"]
            reales.append(real)
            predichas.append(decision)
            if nota_id not in ids_divulgados:
                reales_no_divulgadas.append(real)
                predichas_no_divulgadas.append(decision)

            difs_criterios = {}
            for clave in criterios_orden:
                est_real = etiqueta[clave]
                est_pred = resultado[clave].estado
                if est_real == est_pred:
                    acuerdo_criterio[clave] += 1
                else:
                    errores_por_criterio[clave][f"{est_real}->{est_pred}"] += 1
                    difs_criterios[clave] = {"esperado": est_real, "obtenido": est_pred}

            if decision != real or difs_criterios:
                discrepancias.append({
                    "nota_id": nota_id,
                    "registro_csv": registro,
                    "resultado_esperado": real,
                    "resultado_obtenido": decision,
                    "criterios_con_diferencia": difs_criterios,
                })

            if nota_id == ejemplos["CA4"]["nota_id"]:
                detalle_ca4 = {
                    "nota_id": nota_id,
                    "hba1c": resultado["hba1c"].estado,
                    "resultado": decision,
                    "cumple": (
                        resultado["hba1c"].estado == ejemplos["CA4"]["esperado"]["hba1c"]
                        and decision == ejemplos["CA4"]["esperado"]["resultado"]
                    ),
                }
            if nota_id == ejemplos["CA5"]["nota_id"]:
                detalle_ca5 = {
                    "nota_id": nota_id,
                    "insulina": resultado["insulina"].estado,
                    "tiene_cita_literal": resultado["insulina"].intervalo is not None,
                    "resultado": decision,
                    "cumple": (
                        resultado["insulina"].estado == ejemplos["CA5"]["esperado"]["insulina"]
                        and resultado["insulina"].intervalo is not None
                        and decision == ejemplos["CA5"]["esperado"]["resultado"]
                    ),
                }

            if nombre == "M2":
                print(
                    f"[Eval M2 {indice}/30] {nota_id} real={real} pred={decision} "
                    f"latencia={lat_ms:.0f}ms",
                    file=sys.stderr,
                )

        globales = _metricas_clasificacion(reales, predichas)
        sin_divulgados = _metricas_clasificacion(reales_no_divulgadas, predichas_no_divulgadas)
        mc = globales["matriz_confusion"]
        cand_ok = mc["candidato"]["candidato"]
        cand_rev = mc["candidato"]["revisar"]
        cand_desc = mc["candidato"]["no_candidato"]
        total_revisar = sum(mc[r]["revisar"] for r in CLASES)
        cobertura = (30 - total_revisar) / 30.0

        aceptacion = {
            "CA1_cero_candidatos_descartados": cand_desc == 0,
            "CA2_citas_100pct_literales": citas_totales > 0 and citas_literales_ok == citas_totales,
            "CA3_cero_fugas_pii_10_notas": (
                len(pii_en_memoria) == 10
                and fugas_en_entrada_protegida == 0
                and citas_con_fuga_pii == 0
                and avisos_con_fuga_pii == 0
            ),
            "CA4_sin_hba1c_revisar": bool(detalle_ca4 and detalle_ca4["cumple"]),
            "CA5_insulina_no_candidato": bool(detalle_ca5 and detalle_ca5["cumple"]),
            "CA6_avisos_max_60_palabras_sin_pii": (
                avisos_generados == avisos_validos_ca6 and avisos_con_fuga_pii == 0
            ),
        }

        return {
            "metricas_globales": globales,
            "metricas_28_no_divulgadas": {
                "n": sin_divulgados["n"],
                "accuracy": sin_divulgados["accuracy"],
                "f1_macro": sin_divulgados["f1_macro"],
            },
            "seguridad": {
                "candidatos_referencia": 10,
                "candidatos_como_candidato": cand_ok,
                "candidatos_como_revisar": cand_rev,
                "candidatos_descartados": cand_desc,
                "tasa_no_descarte": round((10 - cand_desc) / 10.0, 4),
            },
            "abstencion": {
                "notas_en_revisar": total_revisar,
                "tasa_revision": round(total_revisar / 30.0, 4),
                "cobertura_decision": round(cobertura, 4),
            },
            "por_criterio": {
                c: {
                    "acuerdo": acuerdo_criterio[c],
                    "porcentaje": round(acuerdo_criterio[c] / 30.0, 4),
                    "errores": dict(sorted(errores_por_criterio[c].items())),
                }
                for c in criterios_orden
            },
            "evidencia": {
                "citas_totales": citas_totales,
                "citas_literales_verificadas": citas_literales_ok,
                "citas_rechazadas_llm": citas_rechazadas_llm,
                "codigos_cie10": dict(sorted(codigos_cie10.items())),
            },
            "avisos": {
                "generados": avisos_generados,
                "validos_ca6": avisos_validos_ca6,
                "max_palabras": avisos_max_palabras,
            },
            "privacidad": {
                "notas_con_pii_verificadas": len(pii_en_memoria),
                "fugas_entrada_protegida": fugas_en_entrada_protegida,
                "fugas_citas": citas_con_fuga_pii,
                "fugas_avisos": avisos_con_fuga_pii,
            },
            "casos_divulgados": {"CA4": detalle_ca4, "CA5": detalle_ca5},
            "aceptacion": aceptacion,
            "eficiencia": {
                "latencia_ms": {
                    "minimo": round(min(latencias_ms), 1),
                    "p50": round(median(latencias_ms), 1),
                    "p95": _percentil(latencias_ms, 0.95),
                    "maximo": round(max(latencias_ms), 1),
                    "total": round(sum(latencias_ms), 1),
                },
                "prompt_tokens_total": prompt_tokens_total,
                "completion_tokens_total": completion_tokens_total,
                "fallos_extraccion": fallos_extraccion,
                "costo_por_nota_usd": 0.0,
            },
            "discrepancias": discrepancias,
        }

    if reutilizar_m2:
        ruta_m2_prev, resultado_m2, llm_prev = _buscar_m2_comparativa(
            directorio, huellas, traza_m2
        )
        llm_auditoria = {
            **llm_prev,
            "reutilizado_desde": ruta_m2_prev.relative_to(ROOT).as_posix(),
        }
    else:
        resultado_m2 = _evaluar_metodo("M2")
        llm_auditoria = {**traza_m2, "servidor_url": base_url, "servidor_salud": salud}

    resultados = {
        "M0": _evaluar_metodo("M0"),
        "M1": _evaluar_metodo("M1"),
        "M2": resultado_m2,
    }
    comparacion = {
        "evaluacion": "primera_evaluacion_congelada",
        "particion": "evaluacion",
        "notas_evaluadas": len(evaluacion),
        "metrica_principal": reglas_negocio.reglas.R8.metrica,
        "justificacion_metrica": reglas_negocio.reglas.R8.justificacion_metrica,
        "preparacion": preparacion_path.relative_to(ROOT).as_posix(),
        "spacy": {
            "version": spacy.__version__,
            "modelo": MODELO_SPACY,
            "version_modelo": nlp.meta.get("version"),
        },
        "llm": llm_auditoria,
        **huellas,
        "metodos": resultados,
    }
    auditoria = guardar_corrida(directorio, "evaluacion-comparativa", comparacion)
    figura = ROOT / paths["reportes"] / "06_evaluacion_comparativa.png"
    return comparacion, auditoria, figura


# %%
def main(argv: list[str] | None = None) -> int:
    """Ejecutar la evaluación comparativa congelada y publicar resumen agregado."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._graficos import graficar_paquete_evaluacion

    parser = argparse.ArgumentParser(description="Evaluación comparativa congelada de EST-01.")
    parser.add_argument(
        "--reutilizar-m2",
        action="store_true",
        help="Reutilizar el bloque M2 de una auditoría previa con huellas idénticas.",
    )
    args = parser.parse_args(argv)

    try:
        comparacion, auditoria, figura = ejecutar(reutilizar_m2=args.reutilizar_m2)
        figuras = graficar_paquete_evaluacion(comparacion, figura.parent)
    except (OSError, ValueError, TypeError, KeyError, csv.Error, URLError) as exc:
        print(
            f"No se pudo completar la evaluación comparativa ({type(exc).__name__}). "
            "Verifique llama-server y la auditoría de preparación.",
            file=sys.stderr,
        )
        return 1

    resumen_consola = {
        m: {
            "f1_macro": d["metricas_globales"]["f1_macro"],
            "accuracy": d["metricas_globales"]["accuracy"],
            "f1_macro_28_no_divulgadas": d["metricas_28_no_divulgadas"]["f1_macro"],
            "seguridad": d["seguridad"],
            "abstencion": d["abstencion"],
            "aceptacion": d["aceptacion"],
            "latencia_p50_ms": d["eficiencia"]["latencia_ms"]["p50"],
            "costo_por_nota_usd": d["eficiencia"]["costo_por_nota_usd"],
        }
        for m, d in comparacion["metodos"].items()
    }
    print(json.dumps(resumen_consola, ensure_ascii=False, indent=2))
    print(f"Auditoría guardada en {auditoria.relative_to(ROOT)}", file=sys.stderr)
    for ruta_fig in figuras:
        print(f"Figura guardada en {ruta_fig.relative_to(ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    estado = main()
    if "__file__" in globals() and estado:
        raise SystemExit(estado)
