# %%
"""Ejecutar M2 (LLM local Qwen3-4B-Instruct-2507 GGUF) y auditar desarrollo."""

import csv
import json
import math
import sys
import tomllib
from collections import Counter
from functools import partial
from hashlib import sha256
from pathlib import Path
from statistics import median
from urllib.error import URLError

CONFIG = Path("config/experiments.toml")
CONFIG_M2 = Path("config/m2.json")
if "__file__" in globals():
    ROOT = Path(__file__).resolve().parents[1]
else:
    current = Path.cwd()
    ROOT = next(
        (path for path in (current, *current.parents) if (path / CONFIG).is_file()),
        current,
    )


def _sha256_archivo(ruta: Path) -> str | None:
    """Calcular SHA-256 por bloques para archivos grandes como GGUF."""
    if not ruta.is_file():
        return None
    digest = sha256()
    with ruta.open("rb") as fuente:
        for bloque in iter(lambda: fuente.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def _percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, math.ceil(p * len(ordenados)) - 1))
    return round(ordenados[indice], 1)


# %%
def ejecutar() -> tuple[dict, Path, Path]:
    """Procesar las 30 notas protegidas de desarrollo con M2 y registrar auditoría."""
    from experiments._auditoria import guardar_corrida
    from experiments._desarrollo import (
        COLUMNAS_PROCESADO,
        CSV_PROCESADOS,
        buscar_preparacion,
        cargar_particiones,
        cargar_procesadas,
    )
    from experiments._elegibilidad import aplicar_protocolo, decidir
    from experiments._enmascaramiento import NotaPreparada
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
    csv_path = Path(paths["procesados"]) / CSV_PROCESADOS["desarrollo"]
    datos = (ROOT / csv_path).read_bytes()
    protocolo, fechas, traza_protocolo = cargar_protocolo(ROOT, Path(paths["protocolo"]))
    _, traza_negocio = cargar_reglas_negocio(
        ROOT, Path(paths["reglas_negocio"]), protocolo, Path(paths["etiquetas_evaluacion"])
    )
    config_m2, traza_m2 = cargar_config_m2(ROOT, CONFIG_M2)
    base_url = url_servidor_m2(config_m2)
    salud = verificar_servidor(base_url)

    huellas = {
        "csv_procesado": {"ruta": csv_path.as_posix(), "sha256": sha256(datos).hexdigest()},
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
    preparacion_path, preparacion = buscar_preparacion(directorio, huellas)
    procesadas = cargar_procesadas(datos, COLUMNAS_PROCESADO)
    desarrollo = cargar_particiones(
        ROOT / paths["notas"], ROOT / paths["etiquetas_evaluacion"]
    )["desarrollo"]
    origen = dict(desarrollo)
    traza_preparacion = {fila["registro_csv"]: fila for fila in preparacion["traza"]}
    if origen.keys() != traza_preparacion.keys() or len(origen) != len(preparacion["traza"]):
        raise ValueError("La auditoría no coincide con la partición de desarrollo.")
    if procesadas.keys() != {
        registro for registro, fila in traza_preparacion.items() if fila["estado"] == "preparada"
    }:
        raise ValueError("El CSV no coincide con las filas aprobadas en preparación.")

    decisiones = dict.fromkeys(("candidato", "no_candidato", "revisar", "revision_local"), 0)
    criterios = [clave for grupo in (protocolo.inclusion, protocolo.exclusion) for clave, _ in grupo]
    estados = {
        clave: Counter(dict.fromkeys(protocolo.estados_criterio, 0)) for clave in criterios
    }
    citas = Counter(dict.fromkeys(criterios, 0))
    citas_rechazadas: Counter[str] = Counter()
    codigos_cie10: Counter[str] = Counter()
    latencias_ms: list[float] = []
    prompt_tokens_total = 0
    completion_tokens_total = 0
    fallos_extraccion = 0
    reintentos_usados = 0
    traza = []

    for indice, (registro, original) in enumerate(desarrollo, start=1):
        ficha = traza_preparacion[registro]
        if ficha["estado"] == "revision_local":
            decisiones["revision_local"] += 1
            traza.append({"registro_csv": registro, "resultado": "revision_local"})
            continue
        fila = procesadas[registro]
        sexo = fila["sexo_biologico_codigo"]
        intervalos = tuple(tuple(par) for par in ficha["intervalos_enmascarados"])
        protegida = NotaPreparada(fila["texto_protegido"], sexo, len(intervalos))
        if (
            len(protegida.texto) != len(original["texto"])
            or protegida.intervalos_enmascarados() != intervalos
            or (sexo and sexo != original["sexo_biologico_codigo"])
        ):
            raise ValueError("La nota protegida no coincide con la auditoría de preparación.")

        extraccion = extraer_con_telemetria(protegida.texto, config_m2)
        latencias_ms.append(extraccion.latencia_ms)
        prompt_tokens_total += extraccion.prompt_tokens
        completion_tokens_total += extraccion.completion_tokens
        reintentos_usados += extraccion.intentos - 1
        citas_rechazadas.update(extraccion.citas_rechazadas_por_criterio)
        if extraccion.error is not None:
            fallos_extraccion += 1

        verificar = partial(protegida.cita_literal, original["texto"])
        resultado = aplicar_protocolo(extraccion.hallazgos, sexo, protocolo, fechas, verificar)
        decision = decidir(resultado, protocolo)
        decisiones[decision] += 1
        salida = {}
        for clave, criterio in resultado.items():
            estados[clave][criterio.estado] += 1
            entrada = {"estado": criterio.estado}
            if criterio.intervalo is not None:
                entrada["intervalo_evidencia"] = criterio.intervalo
                citas[clave] += 1
            if criterio.metadato is not None:
                entrada["metadato"] = criterio.metadato
            if criterio.codigo_cie10 is not None:
                entrada["codigo_cie10"] = criterio.codigo_cie10
                codigos_cie10[criterio.codigo_cie10] += 1
            salida[clave] = entrada
        registro_traza = {
            "registro_csv": registro,
            "resultado": decision,
            "latencia_ms": round(extraccion.latencia_ms, 1),
            "prompt_tokens": extraccion.prompt_tokens,
            "completion_tokens": extraccion.completion_tokens,
            "intentos": extraccion.intentos,
            "citas_rechazadas": extraccion.citas_rechazadas,
            "criterios": salida,
        }
        if extraccion.error is not None:
            registro_traza["error_extraccion"] = extraccion.error
        traza.append(registro_traza)
        print(
            f"[M2 {indice}/{len(desarrollo)}] registro={registro} resultado={decision} "
            f"latencia={extraccion.latencia_ms:.0f}ms tokens={extraccion.completion_tokens}",
            file=sys.stderr,
        )

    n_proc = len(latencias_ms)
    resumen = {
        "notas_de_desarrollo": len(desarrollo),
        "notas_procesadas": len(procesadas),
        "decisiones": decisiones,
        "estados_por_criterio": estados,
        "citas_verificadas_por_criterio": citas,
        "citas_rechazadas_por_criterio": dict(sorted(citas_rechazadas.items())),
        "codigos_cie10_diagnostico": dict(sorted(codigos_cie10.items())),
        "fallos_extraccion": fallos_extraccion,
        "reintentos_usados": reintentos_usados,
        "latencia_ms": {
            "minimo": round(min(latencias_ms), 1) if latencias_ms else 0.0,
            "p50": round(median(latencias_ms), 1) if latencias_ms else 0.0,
            "p95": _percentil(latencias_ms, 0.95),
            "maximo": round(max(latencias_ms), 1) if latencias_ms else 0.0,
            "total": round(sum(latencias_ms), 1),
        },
        "tokens": {
            "prompt_total": prompt_tokens_total,
            "completion_total": completion_tokens_total,
            "promedio_completion_por_nota": round(completion_tokens_total / n_proc, 1)
            if n_proc
            else 0.0,
        },
        "costo_estimado_usd": 0.0,
    }
    gguf_local = ROOT / "models" / config_m2.archivo_gguf
    auditoria = guardar_corrida(directorio, "modelado-m2", {
        "metodo": "M2",
        "particion": "desarrollo",
        "preparacion": preparacion_path.relative_to(ROOT).as_posix(),
        "llm": {
            **traza_m2,
            "servidor_url": base_url,
            "servidor_salud": salud,
            "sha256_modelo_gguf": _sha256_archivo(gguf_local),
        },
        **huellas,
        "sha256_protocolo": traza_protocolo["sha256_configuracion"],
        "sha256_codigo_m2": {
            nombre: sha256((ROOT / nombre).read_bytes()).hexdigest()
            for nombre in (
                "experiments/05_modelado_m2.py",
                "experiments/_m2.py",
                "experiments/_protocolo.py",
                "experiments/_elegibilidad.py",
                "experiments/_reglas_negocio.py",
            )
        },
        "resumen": resumen,
        "traza": traza,
    })
    return resumen, auditoria, ROOT / paths["reportes"] / "05_modelado_m2.png"


# %%
def main() -> int:
    """Mostrar resultados agregados de M2 sin imprimir notas ni fragmentos."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._graficos import graficar_modelado

    try:
        resumen, auditoria, figura = ejecutar()
        graficar_modelado("M2", resumen, figura)
    except (OSError, ValueError, TypeError, KeyError, csv.Error, URLError) as exc:
        print(
            f"No se pudo ejecutar M2 ({type(exc).__name__}). "
            "Verifique que llama-server esté activo y que la auditoría de preparación coincida.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    print(f"Auditoría guardada en {auditoria.relative_to(ROOT)}", file=sys.stderr)
    print(f"Figura guardada en {figura.relative_to(ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    estado = main()
    if "__file__" in globals() and estado:
        raise SystemExit(estado)
