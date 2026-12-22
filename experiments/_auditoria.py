"""Persistir las salidas de los experimentos locales de EST-01."""

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4


def guardar_corrida(directorio: Path, etapa: str, datos: dict) -> Path:
    """Guardar una corrida nueva y publicar el JSON cuando esté completo."""
    directorio.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now(UTC)
    corrida = f"{ahora:%Y%m%dT%H%M%S%fZ}-{uuid4().hex[:8]}"
    destino = directorio / f"{etapa}-{corrida}.json"
    temporal = None
    try:
        with NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=directorio, delete=False
        ) as output:
            temporal = Path(output.name)
            json.dump(
                {"etapa": etapa, "ejecutado_utc": ahora.isoformat(), **datos},
                output,
                ensure_ascii=False,
                indent=2,
            )
            output.write("\n")
        temporal.replace(destino)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
    return destino
