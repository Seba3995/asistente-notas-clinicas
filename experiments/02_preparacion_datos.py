# %%
"""Mini ETL local para preparar y auditar el CSV de desarrollo."""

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
def main() -> int:
    """Generar el CSV protegido y una traza sin texto clínico ni claves."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._auditoria import guardar_corrida
    from experiments._desarrollo import CSV_PROCESADO, cargar_desarrollo, guardar_procesadas
    from experiments._enmascaramiento import RevisionLocal, preparar_nota
    from experiments._graficos import graficar_preparacion

    try:
        with (ROOT / CONFIG_PATH).open("rb") as config:
            paths = tomllib.load(config)["rutas"]
        desarrollo, _ = cargar_desarrollo(
            ROOT / paths["notas"], ROOT / paths["etiquetas_evaluacion"]
        )

        counts = Counter()
        reasons = Counter()
        mask_counts = Counter()
        trace = []
        processed = []
        for record, row in desarrollo:
            result = preparar_nota(row["texto"], row["sexo_biologico_codigo"])
            if isinstance(result, RevisionLocal):
                counts["revision_local"] += 1
                reasons.update(result.motivos)
                trace.append({
                    "registro_csv": record,
                    "estado": "revision_local",
                    "motivos": result.motivos,
                })
            else:
                counts["preparadas"] += 1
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
            "notas_de_desarrollo": len(trace),
            "preparadas": counts["preparadas"],
            "preparadas_con_enmascaramiento": sum(mask_counts.values()),
            "notas_por_fragmentos_enmascarados": [
                {"fragmentos": fragments, "notas": count}
                for fragments, count in sorted(mask_counts.items())
            ],
            "revision_local": counts["revision_local"],
            "motivos": dict(sorted(reasons.items())),
        }
        csv_path = ROOT / paths["procesados"] / CSV_PROCESADO
        guardar_procesadas(csv_path, processed)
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
                "csv_procesado": {
                    "ruta": csv_path.relative_to(ROOT).as_posix(),
                    "sha256": sha256(csv_path.read_bytes()).hexdigest(),
                },
                "resumen": report,
                "traza": trace,
            },
        )
        figure = ROOT / paths["reportes"] / "02_preparacion_datos.png"
        graficar_preparacion(report, figure)
    except (OSError, ValueError, KeyError, csv.Error):
        print(
            "No se pudo completar la preparación. Revise rutas, CSV y permisos.",
            file=sys.stderr,
        )
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"CSV protegido guardado en {csv_path.relative_to(ROOT)}", file=sys.stderr)
    print(f"Auditoría guardada en {artifact.relative_to(ROOT)}", file=sys.stderr)
    print(f"Figura guardada en {figure.relative_to(ROOT)}", file=sys.stderr)
    return 0


# %%
if __name__ == "__main__":
    status = main()
    if "__file__" in globals() and status:
        raise SystemExit(status)

# %%
