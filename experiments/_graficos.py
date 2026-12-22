"""Figuras estáticas construidas exclusivamente con conteos agregados."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

# Paleta estándar de Okabe–Ito.
_ORANGE = "#E69F00"
_SKY_BLUE = "#56B4E9"
_BLUISH_GREEN = "#009E73"
_YELLOW = "#F0E442"
_BLUE = "#0072B2"
_VERMILION = "#D55E00"
_REDDISH_PURPLE = "#CC79A7"
_INK = "#000000"


def _barras(
    ax: Axes,
    labels: list[str],
    counts: list[int],
    colors: str | list[str],
    *,
    destacados: tuple[int, ...] = (),
) -> None:
    """Mostrar magnitudes desde cero, con conteos enteros sobre las barras."""
    bars = ax.bar(labels, counts, color=colors, width=0.64)
    anotaciones = ax.bar_label(bars, padding=5, fontsize=11, color=_INK)
    for index in destacados:
        anotaciones[index].set_fontweight("bold")
    for bar, count in zip(bars, counts, strict=True):
        if count == 0:
            ax.plot(
                bar.get_x() + bar.get_width() / 2, 0, marker="o", markersize=3,
                color=bar.get_facecolor(), clip_on=False, zorder=3,
            )
    ax.set_ylim(0, max(1, max(counts, default=0)) * 1.2)
    ax.yaxis.set_visible(False)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(_INK)
    ax.spines["bottom"].set_alpha(0.35)
    ax.tick_params(axis="both", colors=_INK, labelsize=9, length=0, pad=6)


def _guardar(fig: Figure, destino: Path) -> None:
    """Sustituir la vista de la última corrida solo después de renderizarla."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    FigureCanvasAgg(fig)
    with NamedTemporaryFile(dir=destino.parent, delete=False) as output:
        temporal = Path(output.name)
    try:
        fig.savefig(temporal, format="png", dpi=170)
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)


def graficar_comprension(perfil: dict, destino: Path) -> None:
    """Exportar el reparto y la distribución de longitud de desarrollo."""
    desarrollo = perfil["desarrollo"]
    reservadas = perfil["evaluacion_reservada"]["notas"]
    intervalos = desarrollo["longitud_por_intervalo"]
    maxima_frecuencia = max((item["notas"] for item in intervalos), default=0)
    mas_frecuentes = tuple(
        index for index, item in enumerate(intervalos) if item["notas"] == maxima_frecuencia
    )
    if len(mas_frecuentes) == 1:
        principal = intervalos[mas_frecuentes[0]]
        titulo = (
            f"{principal['notas']} de {desarrollo['notas']} notas de desarrollo "
            f"tienen entre {principal['desde']} y {principal['hasta']} palabras"
        )
    elif intervalos:
        longitud = desarrollo["palabras_por_nota"]
        titulo = (
            f"Las notas de desarrollo tienen de {longitud['minimo']} "
            f"a {longitud['maximo']} palabras"
        )
    else:
        titulo = "Este conjunto no contiene notas de desarrollo"

    fig = Figure(figsize=(9.6, 4.2), layout="constrained", facecolor="white")
    fig.get_layout_engine().set(w_pad=0.18, h_pad=0.1, wspace=0.1)
    fig.suptitle(
        titulo,
        x=0.025,
        ha="left",
        fontsize=16,
        fontweight="bold",
        color=_INK,
    )
    reparto, longitud = fig.subplots(1, 2, width_ratios=(1, 1.4), sharey=True)
    reparto.set_title(
        f"Reparto de las {perfil['conjunto']['notas']} notas ficticias",
        loc="left", color=_INK, pad=10,
    )
    _barras(
        reparto,
        ["Desarrollo", "Evaluación\nreservada"],
        [desarrollo["notas"], reservadas],
        [_BLUE, _SKY_BLUE],
    )

    longitud.set_title("Notas de desarrollo por intervalo", loc="left", color=_INK, pad=10)
    if intervalos:
        _barras(
            longitud,
            [f"{item['desde']}–{item['hasta']}" for item in intervalos],
            [item["notas"] for item in intervalos],
            [_ORANGE if i in mas_frecuentes else _BLUE for i in range(len(intervalos))],
            destacados=mas_frecuentes,
        )
        longitud.set_xlabel("Palabras por nota · Intervalos de 5 palabras", color=_INK)
    else:
        longitud.text(0.5, 0.5, "Sin notas de desarrollo", ha="center", color=_INK)
        longitud.set_axis_off()
    reparto.set_ylim(0, max(1, desarrollo["notas"], reservadas) * 1.2)
    _guardar(fig, destino)


def graficar_preparacion(resumen: dict, destino: Path) -> None:
    """Comparar el resultado del mismo enmascarador en ambas particiones."""
    total = sum(lote["notas"] for lote in resumen.values())
    mascaradas = sum(lote["preparadas_con_enmascaramiento"] for lote in resumen.values())
    fig = Figure(figsize=(9.6, 4.2), layout="constrained", facecolor="white")
    fig.get_layout_engine().set(w_pad=0.18, h_pad=0.1, wspace=0.1)
    fig.suptitle(
        f"{mascaradas} de {total} notas quedaron preparadas con máscaras",
        x=0.025,
        ha="left",
        fontsize=16,
        fontweight="bold",
        color=_INK,
    )
    axes = fig.subplots(1, 2, sharey=True)
    for ax, (clave, titulo) in zip(
        axes, (("desarrollo", "Desarrollo"), ("evaluacion", "Evaluación reservada")), strict=True
    ):
        lote = resumen[clave]
        con_mascaras = lote["preparadas_con_enmascaramiento"]
        ax.set_title(f"{titulo} · {lote['notas']} notas", loc="left", color=_INK, pad=10)
        _barras(
            ax,
            ["Preparada\nsin máscaras", "Preparada\ncon máscaras", "En revisión\nlocal"],
            [lote["preparadas"] - con_mascaras, con_mascaras, lote["revision_local"]],
            [_SKY_BLUE, _BLUISH_GREEN, _SKY_BLUE],
            destacados=(1,),
        )
    axes[0].set_ylim(0, max(1, *(lote["notas"] for lote in resumen.values())) * 1.2)
    _guardar(fig, destino)


def graficar_modelado(metodo: str, resumen: dict, destino: Path) -> None:
    """Mostrar la distribución de decisiones de un método en desarrollo."""
    decisiones = resumen["decisiones"]
    fig = Figure(figsize=(8.4, 3.8), layout="constrained", facecolor="white")
    fig.get_layout_engine().set(w_pad=0.18, h_pad=0.1)
    fig.suptitle(
        f"{metodo} dejó {decisiones['revisar']} de {resumen['notas_de_desarrollo']} notas "
        "de desarrollo en revisión clínica",
        x=0.025, ha="left", fontsize=15, fontweight="bold", color=_INK,
    )
    ax = fig.subplots()
    _barras(
        ax,
        ["Posible\ncandidato", "No candidato", "Revisión\nclínica", "Revisión local\npor privacidad"],
        [decisiones[clave] for clave in ("candidato", "no_candidato", "revisar", "revision_local")],
        [_SKY_BLUE, _SKY_BLUE, _ORANGE, _SKY_BLUE],
        destacados=(2,),
    )
    _guardar(fig, destino)


def graficar_m0(resumen: dict, destino: Path) -> None:
    """Mostrar la carga de revisión que dejó M0 en desarrollo."""
    graficar_modelado("M0", resumen, destino)
