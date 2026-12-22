# %%
"""Perfilar los datos ficticios de EST-01.

Las etiquetas solo se consultan por nota_id para identificar las notas
reservadas. La salida contiene exclusivamente cifras agregadas.
"""

import csv
import json
import sys
import tomllib
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median

NOTE_FIELDS = (
    "nota_id",
    "paciente_id",
    "tipo_identificador",
    "sexo_biologico_codigo",
    "medico_id",
    "texto",
)
LABEL_FIELDS = (
    "nota_id",
    "resultado",
    "edad",
    "diagnostico",
    "hba1c",
    "embarazo",
    "renal",
    "insulina",
    "otro_estudio",
)
CATALOG_PATH = Path("data/reference/codigos_n231")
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
def read_csv(
    path: Path, columns: tuple[str, ...], delimiter: str = ","
) -> list[dict[str, str]]:
    """Leer un CSV con encabezado y ancho de registro verificados."""
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=delimiter, strict=True)
        if next(reader, None) != list(columns):
            raise ValueError("El encabezado no coincide con el esquema documentado.")
        return [dict(zip(columns, row, strict=True)) for row in reader]


def read_catalog(path: Path) -> set[str]:
    """Devolver los códigos de un catálogo completo y con claves únicas."""
    rows = read_csv(path, ("Código", "Valor"), delimiter=";")
    codes = {row["Código"] for row in rows}
    if not codes or len(codes) != len(rows) or not all(
        row["Código"].strip() and row["Valor"].strip() for row in rows
    ):
        raise ValueError("El catálogo está vacío, incompleto o tiene claves duplicadas.")
    return codes


def describe_notes(notes: list[dict[str, str]]) -> dict:
    """Medir el volumen y la longitud sin exponer texto ni claves."""
    lengths = [len(note["texto"].split()) for note in notes]
    return {
        "notas": len(notes),
        "pacientes_distintos": len({note["paciente_id"] for note in notes}),
        "medicos_distintos": len({note["medico_id"] for note in notes}),
        "palabras_por_nota": {
            "minimo": min(lengths, default=0),
            "mediana": median(lengths) if lengths else 0,
            "maximo": max(lengths, default=0),
            "fuera_del_rango_descrito_80_a_200": sum(
                not 80 <= size <= 200 for size in lengths
            ),
        },
    }


# %%
def profile_data() -> tuple[dict, bool]:
    """Generar el perfil y marcar fallos de integridad para la preparación."""
    with (ROOT / CONFIG_PATH).open("rb") as config:
        paths = tomllib.load(config)["rutas"]
    notes_path = Path(paths["notas"])
    labels_path = Path(paths["etiquetas_evaluacion"])
    sex_path = CATALOG_PATH / "sexo_biologico_v1.0.0.csv"
    identifier_path = CATALOG_PATH / "tipo_identificador_v1.0.0.csv"
    notes = read_csv(ROOT / notes_path, NOTE_FIELDS)
    reserved_ids = [row["nota_id"] for row in read_csv(ROOT / labels_path, LABEL_FIELDS)]
    reserved = set(reserved_ids)
    development = [note for note in notes if note["nota_id"] not in reserved]
    length_bins = Counter(
        (len(note["texto"].split()) // 5) * 5 for note in development
    )
    evaluation = [note for note in notes if note["nota_id"] in reserved]
    sex_codes = read_catalog(ROOT / sex_path)
    identifier_codes = read_catalog(ROOT / identifier_path)

    dev_patients = {note["paciente_id"] for note in development}
    eval_patients = {note["paciente_id"] for note in evaluation}
    # La normalización se limita al recuento de duplicados.
    dev_texts = {" ".join(note["texto"].split()).casefold() for note in development}
    eval_texts = {" ".join(note["texto"].split()).casefold() for note in evaluation}
    note_ids = {note["nota_id"] for note in notes}
    missing = {
        field: sum(not note[field].strip() for note in notes) for field in NOTE_FIELDS
    }
    checks = {
        "claves_nota_repetidas": len(notes) - len(note_ids),
        "claves_reservadas_repetidas": len(reserved_ids) - len(reserved),
        "claves_reservadas_vacias": sum(not key.strip() for key in reserved_ids),
        "claves_reservadas_sin_nota": len(reserved - note_ids),
        "codigos_sexo_fuera_de_catalogo": sum(
            note["sexo_biologico_codigo"] not in sex_codes for note in notes
        ),
        "tipos_identificador_fuera_de_catalogo": sum(
            note["tipo_identificador"] not in identifier_codes for note in notes
        ),
        "pacientes_en_ambos_grupos": len(dev_patients & eval_patients),
        "textos_normalizados_en_ambos_grupos": len(dev_texts & eval_texts),
    }
    report = {
        "conjunto": describe_notes(notes),
        "desarrollo": {
            **describe_notes(development),
            "longitud_por_intervalo": [
                {"desde": start, "hasta": start + 4, "notas": length_bins[start]}
                for start in range(
                    min(length_bins, default=0), max(length_bins, default=-5) + 5, 5
                )
            ],
        },
        "evaluacion_reservada": {"notas": len(evaluation)},
        "campos_vacios": missing,
        "integridad": checks,
        "textos_normalizados_repetidos": len(notes) - len(dev_texts | eval_texts),
        "sha256_fuentes": {
            path.as_posix(): sha256((ROOT / path).read_bytes()).hexdigest()
            for path in (notes_path, labels_path, sex_path, identifier_path)
        },
    }
    return report, (
        not development
        or not evaluation
        or any(missing.values())
        or any(checks.values())
    )


def main() -> int:
    """Emitir el perfil y salir con un código distinto de cero si falla."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._auditoria import guardar_corrida
    from experiments._graficos import graficar_comprension

    try:
        report, has_errors = profile_data()
        with (ROOT / CONFIG_PATH).open("rb") as config:
            paths = tomllib.load(config)["rutas"]
        artifact = guardar_corrida(
            ROOT / paths["intermedios"] / "auditoria",
            "comprension",
            {"integridad_correcta": not has_errors, "perfil": report},
        )
        figure = ROOT / paths["reportes"] / "01_comprension_datos.png"
        graficar_comprension(report, figure)
    except (OSError, ValueError, csv.Error, KeyError):
        print(
            "No se pudo completar el perfil. Revise rutas, CSV y permisos.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Auditoría guardada en {artifact.relative_to(ROOT)}", file=sys.stderr)
    print(f"Figura guardada en {figure.relative_to(ROOT)}", file=sys.stderr)
    return int(has_errors)


# %%
if __name__ == "__main__":
    status = main()
    if "__file__" in globals() and status:
        raise SystemExit(status)

# %%
