# %%
"""Mini ETL local para preparar y auditar las 60 notas ficticias de EST-01."""

import csv
import json
import sys
import tomllib
from collections import Counter
from hashlib import sha256
from pathlib import Path

CONFIG_PATH = Path("config/experiments.toml")
if "__file__" in globals():
    ROOT = Path(__file__).resolve().parents[1]
else:
    current = Path.cwd()
    ROOT = next(
        (path for path in (current, *current.parents) if (path / CONFIG_PATH).is_file()),
        current,
    )


# %%
def preparar_particion(notas: list[tuple[int, dict[str, str]]]) -> tuple[list[dict], dict]:
    """Aplicar el mismo enmascarador a cada nota y conservar solo la traza permitida."""
    from experiments._enmascaramiento import RevisionLocal, preparar_nota

    reasons = Counter()
    mask_counts = Counter()
    trace = []
    processed = []
    for record, row in notas:
        result = preparar_nota(row["texto"], row["sexo_biologico_codigo"])
        if isinstance(result, RevisionLocal):
            reasons.update(result.motivos)
            trace.append({
                "registro_csv": record,
                "estado": "revision_local",
                "motivos": result.motivos,
            })
            continue
        if result.fragmentos_enmascarados:
            mask_counts[result.fragmentos_enmascarados] += 1
        processed.append({
            "registro_csv": record,
            "sexo_biologico_codigo": result.sexo_biologico_codigo,
            "texto_protegido": result.texto,
        })
        trace.append({
            "registro_csv": record,
            "estado": "preparada",
            "intervalos_enmascarados": result.intervalos_enmascarados(),
        })
    report = {
        "notas": len(trace),
        "preparadas": len(processed),
        "preparadas_con_enmascaramiento": sum(mask_counts.values()),
        "notas_por_fragmentos_enmascarados": [
            {"fragmentos": fragments, "notas": count}
            for fragments, count in sorted(mask_counts.items())
        ],
        "revision_local": len(trace) - len(processed),
        "motivos": dict(sorted(reasons.items())),
    }
    return processed, {"resumen": report, "traza": trace}


# %%
def main() -> int:
    """Generar dos CSV protegidos y una auditoría sin texto clínico ni claves."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._auditoria import guardar_corrida
    from experiments._desarrollo import CSV_PROCESADOS, cargar_particiones, guardar_procesadas
    from experiments._graficos import graficar_preparacion
    from experiments._protocolo import cargar_protocolo
    from experiments._reglas_negocio import cargar_reglas_negocio

    try:
        with (ROOT / CONFIG_PATH).open("rb") as config:
            paths = tomllib.load(config)["rutas"]
        protocolo, _, traza_protocolo = cargar_protocolo(ROOT, Path(paths["protocolo"]))
        _, traza_negocio = cargar_reglas_negocio(
            ROOT, Path(paths["reglas_negocio"]), protocolo, Path(paths["etiquetas_evaluacion"])
        )
        notas = cargar_particiones(ROOT / paths["notas"], ROOT / paths["etiquetas_evaluacion"])
        particiones = {}
        for nombre, filas in notas.items():
            processed, ficha = preparar_particion(filas)
            csv_path = ROOT / paths["procesados"] / CSV_PROCESADOS[nombre]
            guardar_procesadas(csv_path, processed)
            ficha["csv_procesado"] = {
                "ruta": csv_path.relative_to(ROOT).as_posix(),
                "sha256": sha256(csv_path.read_bytes()).hexdigest(),
            }
            particiones[nombre] = ficha
        resumen = {nombre: ficha["resumen"] for nombre, ficha in particiones.items()}
        artifact = guardar_corrida(
            ROOT / paths["intermedios"] / "auditoria",
            "preparacion",
            {
                "sha256_fuentes": {
                    Path(name).as_posix(): sha256((ROOT / name).read_bytes()).hexdigest()
                    for name in (paths["notas"], paths["etiquetas_evaluacion"])
                },
                "sha256_configuracion": sha256((ROOT / CONFIG_PATH).read_bytes()).hexdigest(),
                "sha256_enmascarador": sha256(
                    (ROOT / "experiments/_enmascaramiento.py").read_bytes()
                ).hexdigest(),
                "protocolo": traza_protocolo,
                "reglas_negocio": traza_negocio,
                "particiones": particiones,
            },
        )
        figure = ROOT / paths["reportes"] / "02_preparacion_datos.png"
        graficar_preparacion(resumen, figure)
    except (OSError, ValueError, TypeError, KeyError, csv.Error):
        print(
            "No se pudo completar la preparación. Revise el protocolo, las reglas y los CSV.",
            file=sys.stderr,
        )
        return 1

    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    for ficha in particiones.values():
        print(f"CSV protegido guardado en {ficha['csv_procesado']['ruta']}", file=sys.stderr)
    print(f"Auditoría guardada en {artifact.relative_to(ROOT)}", file=sys.stderr)
    print(f"Figura guardada en {figure.relative_to(ROOT)}", file=sys.stderr)
    return 0


# %%
if __name__ == "__main__":
    status = main()
    if "__file__" in globals() and status:
        raise SystemExit(status)

# %%
