# %%
"""Ejecutar M0 y auditar sus decisiones en el lote de desarrollo protegido."""

import csv
import json
import sys
import tomllib
from collections import Counter
from functools import partial
from hashlib import sha256
from io import StringIO
from pathlib import Path

CONFIG = Path("config/experiments.toml")
ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path.cwd()


# %%
def buscar_preparacion(directorio: Path, huellas: dict) -> tuple[Path, dict]:
    """Obtener la traza de desarrollo asociada al CSV y sus fuentes."""
    for ruta in sorted(directorio.glob("preparacion-*.json"), reverse=True):
        corrida = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(corrida, dict) or corrida.get("etapa") != "preparacion":
            continue
        desarrollo = corrida.get("particiones", {}).get("desarrollo", {})
        if desarrollo.get("csv_procesado") == huellas["csv_procesado"] and all(
            corrida.get(clave) == valor
            for clave, valor in huellas.items()
            if clave != "csv_procesado"
        ):
            return ruta, desarrollo
    raise ValueError("El CSV protegido, sus fuentes, el protocolo o las reglas difieren de la preparación.")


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


# %%
def ejecutar() -> tuple[dict, Path, Path]:
    """Procesar solo las filas autorizadas y guardar estados e intervalos de evidencia."""
    from experiments._auditoria import guardar_corrida
    from experiments._desarrollo import COLUMNAS_PROCESADO, CSV_PROCESADOS, cargar_particiones
    from experiments._elegibilidad import aplicar_protocolo, decidir
    from experiments._enmascaramiento import NotaPreparada
    from experiments._m0 import extraer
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
    traza = []
    for registro, original in desarrollo:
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
        verificar = partial(protegida.cita_literal, original["texto"])
        resultado = aplicar_protocolo(extraer(protegida.texto), sexo, protocolo, fechas, verificar)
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
            salida[clave] = entrada
        traza.append({"registro_csv": registro, "resultado": decision, "criterios": salida})

    resumen = {
        "notas_de_desarrollo": len(desarrollo),
        "notas_procesadas": len(procesadas),
        "decisiones": decisiones,
        "estados_por_criterio": estados,
        "citas_verificadas_por_criterio": citas,
    }
    auditoria = guardar_corrida(directorio, "modelado-m0", {
        "metodo": "M0",
        "particion": "desarrollo",
        "preparacion": preparacion_path.relative_to(ROOT).as_posix(),
        **huellas,
        "sha256_protocolo": traza_protocolo["sha256_configuracion"],
        "sha256_codigo_m0": {
            nombre: sha256((ROOT / nombre).read_bytes()).hexdigest()
            for nombre in (
                "experiments/03_modelado_m0.py",
                "experiments/_m0.py",
                "experiments/_protocolo.py",
                "experiments/_elegibilidad.py",
                "experiments/_reglas_negocio.py",
            )
        },
        "resumen": resumen,
        "traza": traza,
    })
    return resumen, auditoria, ROOT / paths["reportes"] / "03_modelado_m0.png"


# %%
def main() -> int:
    """Mostrar resultados agregados sin imprimir notas ni fragmentos."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from experiments._graficos import graficar_m0

    try:
        resumen, auditoria, figura = ejecutar()
        graficar_m0(resumen, figura)
    except (OSError, ValueError, TypeError, KeyError, csv.Error):
        print(
            "No se pudo ejecutar M0. Revise el CSV, el protocolo, las reglas y la auditoría de preparación.",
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
