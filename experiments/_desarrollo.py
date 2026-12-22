"""Cargar el lote de desarrollo de EST-01 respetando la partición del paquete."""

import csv
from pathlib import Path
from tempfile import NamedTemporaryFile

CSV_PROCESADO = "notas_desarrollo.csv"
COLUMNAS_PROCESADO = ("registro_csv", "sexo_biologico_codigo", "texto_protegido")


def cargar_desarrollo(
    notas: Path, etiquetas: Path
) -> tuple[list[tuple[int, dict[str, str]]], set[str]]:
    """Seleccionar notas por pertenencia a la reserva usando solo nota_id."""
    with etiquetas.open(encoding="utf-8-sig", newline="") as source:
        claves = [row["nota_id"] for row in csv.DictReader(source, strict=True)]
    reservadas = set(claves)
    if len(claves) != 30 or len(reservadas) != 30 or not all(reservadas):
        raise ValueError("El conjunto reservado no es válido.")

    with notas.open(encoding="utf-8-sig", newline="") as source:
        filas = list(csv.DictReader(source, strict=True))
    claves_notas = {row["nota_id"] for row in filas}
    if len(filas) != 60 or len(claves_notas) != 60 or not reservadas <= claves_notas:
        raise ValueError("Las claves no corresponden al conjunto EST-01.")

    desarrollo = []
    for registro, row in enumerate(filas, start=1):
        if row["nota_id"] in reservadas:
            continue
        if not row["nota_id"] or row["texto"] is None:
            raise ValueError("Faltan campos de la nota.")
        desarrollo.append((registro, row))
    return desarrollo, reservadas


def guardar_procesadas(destino: Path, filas: list[dict]) -> None:
    """Publicar solo el texto preparado de desarrollo y su referencia de fila."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = None
    try:
        with NamedTemporaryFile(
            "w", encoding="utf-8", newline="", dir=destino.parent, delete=False
        ) as output:
            temporal = Path(output.name)
            writer = csv.DictWriter(output, COLUMNAS_PROCESADO, lineterminator="\n")
            writer.writeheader()
            writer.writerows(filas)
        temporal.replace(destino)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
