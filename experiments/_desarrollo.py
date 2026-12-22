"""Leer y exportar las particiones de EST-01 sin usar las clases de referencia."""

import csv
import json
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile

CSV_PROCESADOS = {"desarrollo": "notas_desarrollo.csv", "evaluacion": "notas_evaluacion.csv"}
COLUMNAS_PROCESADO = ("registro_csv", "sexo_biologico_codigo", "texto_protegido")


def cargar_particiones(
    notas: Path, etiquetas: Path
) -> dict[str, list[tuple[int, dict[str, str]]]]:
    """Separar las notas por pertenencia a la reserva usando solo nota_id."""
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

    particiones = {nombre: [] for nombre in CSV_PROCESADOS}
    for registro, row in enumerate(filas, start=1):
        if not row["nota_id"] or row["texto"] is None or row["sexo_biologico_codigo"] is None:
            raise ValueError("Faltan campos de la nota.")
        nombre = "evaluacion" if row["nota_id"] in reservadas else "desarrollo"
        particiones[nombre].append((registro, row))
    return particiones


def guardar_procesadas(destino: Path, filas: list[dict]) -> None:
    """Publicar solo el texto preparado, el código de sexo y su referencia de fila."""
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


def buscar_preparacion(
    directorio: Path, huellas: dict, particion: str = "desarrollo"
) -> tuple[Path, dict]:
    """Obtener la traza de preparación asociada al CSV de la partición y sus fuentes."""
    for ruta in sorted(directorio.glob("preparacion-*.json"), reverse=True):
        corrida = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(corrida, dict) or corrida.get("etapa") != "preparacion":
            continue
        lote = corrida.get("particiones", {}).get(particion, {})
        if lote.get("csv_procesado") == huellas["csv_procesado"] and all(
            corrida.get(clave) == valor
            for clave, valor in huellas.items()
            if clave != "csv_procesado"
        ):
            return ruta, lote
    raise ValueError(
        "El CSV protegido, sus fuentes, el protocolo o las reglas difieren de la preparación."
    )


def cargar_procesadas(datos: bytes, columnas: tuple[str, ...]) -> dict[int, dict[str, str]]:
    """Leer una copia en memoria del CSV cuyo contenido se verificó."""
    reader = csv.DictReader(StringIO(datos.decode("utf-8"), newline=""), strict=True)
    if reader.fieldnames != list(columnas):
        raise ValueError("El CSV protegido tiene un esquema inesperado.")
    filas = {}
    for fila in reader:
        registro = int(fila["registro_csv"])
        if registro in filas or None in fila or None in fila.values():
            raise ValueError("El CSV protegido contiene filas incompletas o duplicadas.")
        filas[registro] = fila
    return filas
