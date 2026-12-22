"""Figuras estáticas construidas exclusivamente con conteos agregados."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

# Paleta estándar de Okabe–Ito + grises neutros SWD para jerarquía visual.
_ORANGE = "#E69F00"
_ORANGE_SOFT = "#FBE9C8"
_ORANGE_DARK = "#9A6700"
_SKY_BLUE = "#56B4E9"
_BLUISH_GREEN = "#009E73"
_YELLOW = "#F0E442"
_BLUE = "#0072B2"
_BLUE_SOFT = "#EAF3F9"
_VERMILION = "#D55E00"
_REDDISH_PURPLE = "#CC79A7"
_INK = "#000000"
_SWD_TEXT = "#414040"
_SWD_MUTED = "#76787B"
_SWD_GRAY = "#BFBEBE"
_SWD_LIGHT = "#F2F2F2"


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


def _guardar(fig: Figure, destino: Path, *, dpi: int = 170) -> None:
    """Sustituir la vista de la última corrida solo después de renderizarla."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    FigureCanvasAgg(fig)
    with NamedTemporaryFile(dir=destino.parent, delete=False) as output:
        temporal = Path(output.name)
    try:
        fig.savefig(temporal, format="png", dpi=dpi, facecolor="white")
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


def graficar_evaluacion(comparacion: dict, destino: Path) -> None:
    """Figura 1 (SWD + Okabe–Ito): F1 macro y destino de los 10 candidatos reales."""
    metodos = sorted(
        comparacion["metodos"],
        key=lambda m: comparacion["metodos"][m]["metricas_globales"]["f1_macro"],
        reverse=True,
    )
    mejor = metodos[0]
    etiquetas_metodo = {
        "M0": "M0 · Reglas simples",
        "M1": "M1 · spaCy + CIE-10",
        "M2": "M2 · Qwen3-4B local",
    }
    f1s = [comparacion["metodos"][m]["metricas_globales"]["f1_macro"] for m in metodos]
    aciertos = [comparacion["metodos"][m]["metricas_globales"]["aciertos"] for m in metodos]
    avisos = [comparacion["metodos"][m]["seguridad"]["candidatos_como_candidato"] for m in metodos]
    revision = [comparacion["metodos"][m]["seguridad"]["candidatos_como_revisar"] for m in metodos]
    descartados = [comparacion["metodos"][m]["seguridad"]["candidatos_descartados"] for m in metodos]

    fig = Figure(figsize=(11.2, 4.7), facecolor="white")
    f1_mejor_es = f"{f1s[0]:.3f}".replace(".", ",")
    fig.suptitle(
        f"{mejor} alcanza F1 macro perfecto ({f1_mejor_es}) y avisa a los 10 candidatos sin descartes",
        x=0.035,
        y=0.955,
        ha="left",
        fontsize=14.5,
        fontweight="bold",
        color=_SWD_TEXT,
    )
    fig.text(
        0.035,
        0.875,
        "Evaluación congelada en 30 notas etiquetadas · F1 macro (métrica principal R8) "
        "y clasificación de los 10 candidatos de referencia (CA1)",
        ha="left",
        fontsize=9.8,
        color=_SWD_MUTED,
    )

    ax_f1 = fig.add_axes([0.19, 0.16, 0.34, 0.58])
    ax_cand = fig.add_axes([0.60, 0.16, 0.36, 0.58])
    ys = list(range(len(metodos)))[::-1]

    # Panel izquierdo: barras horizontales de F1 macro (énfasis único en el líder).
    colores_f1 = [_BLUE if m == mejor else _SWD_GRAY for m in metodos]
    ax_f1.barh(ys, f1s, height=0.52, color=colores_f1)
    for y, m, val, ok in zip(ys, metodos, f1s, aciertos, strict=True):
        es_mejor = m == mejor
        val_es = f"{val:.3f}".replace(".", ",")
        ax_f1.text(
            val + 0.025,
            y,
            f"{val_es}  ({ok}/30)",
            va="center",
            ha="left",
            fontsize=10.5 if es_mejor else 9.8,
            fontweight="bold" if es_mejor else "normal",
            color=_BLUE if es_mejor else _SWD_MUTED,
        )
    ax_f1.set_yticks(ys, [etiquetas_metodo.get(m, m) for m in metodos])
    for tick, m in zip(ax_f1.get_yticklabels(), metodos, strict=True):
        tick.set_color(_SWD_TEXT if m == mejor else _SWD_MUTED)
        tick.set_fontweight("bold" if m == mejor else "normal")
        tick.set_fontsize(10.5)
    ax_f1.set_xlim(0, 1.38)
    ax_f1.set_ylim(-0.55, len(metodos) - 0.35)
    ax_f1.xaxis.set_visible(False)
    ax_f1.spines[["top", "right", "bottom", "left"]].set_visible(False)
    ax_f1.tick_params(axis="y", length=0, pad=10)
    ax_f1.set_title("F1 macro global (escala 0 a 1)", loc="left", fontsize=11, color=_SWD_TEXT, pad=12)

    # Panel derecho: destino de los 10 candidatos de referencia (barras horizontales apiladas).
    for y, m, av, rev, desc in zip(ys, metodos, avisos, revision, descartados, strict=True):
        color_av = _BLUE if m == mejor else _SWD_GRAY
        ax_cand.barh(y, av, height=0.52, color=color_av)
        if rev:
            ax_cand.barh(y, rev, left=av, height=0.52, color=_ORANGE)
        if desc:
            ax_cand.barh(y, desc, left=av + rev, height=0.52, color=_VERMILION)
        if av >= 3:
            ax_cand.text(
                av / 2,
                y,
                f"{av} avisos",
                va="center",
                ha="center",
                fontsize=9.8,
                fontweight="bold" if m == mejor else "normal",
                color="white" if m == mejor else _SWD_TEXT,
            )
        if rev >= 2:
            ax_cand.text(
                av + rev / 2,
                y,
                f"{rev} a revisar",
                va="center",
                ha="center",
                fontsize=9.8,
                fontweight="bold",
                color="white",
            )
        if desc:
            ax_cand.text(
                av + rev + desc + 0.25,
                y,
                f"{desc} desc.",
                va="center",
                ha="left",
                fontsize=9.2,
                fontweight="bold",
                color=_VERMILION,
            )

    # Clave inline sin solapamiento encima de la primera barra (SWD Fig 6.5).
    ax_cand.text(0.0, len(metodos) - 0.32, "■ Aviso", color=_BLUE, fontsize=9.2, fontweight="bold")
    ax_cand.text(2.7, len(metodos) - 0.32, "■ A revisión", color=_ORANGE_DARK, fontsize=9.2, fontweight="bold")
    ax_cand.text(6.4, len(metodos) - 0.32, "■ Descartado (0)", color=_SWD_MUTED, fontsize=9.2)

    ax_cand.set_xlim(0, 11.4)
    ax_cand.set_ylim(-0.55, len(metodos) - 0.05)
    ax_cand.set_yticks([])
    ax_cand.xaxis.set_visible(False)
    ax_cand.spines[["top", "right", "bottom", "left"]].set_visible(False)
    ax_cand.set_title(
        "Destino de los 10 candidatos de referencia (CA1)",
        loc="left",
        fontsize=11,
        color=_SWD_TEXT,
        pad=12,
    )

    fig.text(
        0.035,
        0.04,
        "Fuente: evaluación congelada EST-01 (30 notas reservadas). Todos los métodos cumplen CA1 (0 candidatos descartados) y operan a costo 0,00 USD.",
        ha="left",
        fontsize=8.6,
        color=_SWD_MUTED,
    )
    _guardar(fig, destino, dpi=220)


def graficar_criterios(comparacion: dict, destino: Path) -> None:
    """Figura 2 (SWD Heatmap Table + Okabe–Ito): acuerdo por criterio y foco en errores."""
    metodos = ["M0", "M1", "M2"]
    encabezados = ["M0\nReglas simples", "M1 (seleccionado)\nspaCy + CIE-10", "M2\nQwen3-4B local"]
    criterios = [
        ("edad", "Edad (40–75 años)"),
        ("diagnostico", "Diagnóstico DM2 ≥ 1 año (CIE-10)"),
        ("hba1c", "HbA1c (7,5–10,0 %)"),
        ("embarazo", "Exclusión: embarazo"),
        ("renal", "Exclusión: VFG < 30 mL/min"),
        ("insulina", "Exclusión: uso de insulina"),
        ("otro_estudio", "Exclusión: otro estudio (6 m)"),
    ]

    fig = Figure(figsize=(11.2, 5.4), facecolor="white")
    fig.suptitle(
        "M1 acierta los 7 criterios (210/210); M2 concentra todos sus errores en insulina",
        x=0.035,
        y=0.955,
        ha="left",
        fontsize=14.5,
        fontweight="bold",
        color=_SWD_TEXT,
    )
    fig.text(
        0.035,
        0.885,
        "Acuerdo exacto sobre 30 notas etiquetadas por criterio de EST-01 · celdas en gris claro indican 30/30 (100 %)",
        ha="left",
        fontsize=9.8,
        color=_SWD_MUTED,
    )

    ax = fig.add_axes([0.29, 0.12, 0.41, 0.68])
    n_filas = len(criterios)
    n_cols = len(metodos)
    from matplotlib.patches import FancyBboxPatch

    for fila_idx, (clave, nombre) in enumerate(criterios):
        y = n_filas - 1 - fila_idx
        tiene_error = any(comparacion["metodos"][m]["por_criterio"][clave]["acuerdo"] < 30 for m in metodos)
        ax.text(
            -0.12,
            y + 0.5,
            nombre,
            va="center",
            ha="right",
            fontsize=10.2,
            fontweight="bold" if tiene_error else "normal",
            color=_SWD_TEXT if tiene_error else _SWD_MUTED,
        )
        for col_idx, metodo in enumerate(metodos):
            acuerdo = comparacion["metodos"][metodo]["por_criterio"][clave]["acuerdo"]
            if acuerdo == 30:
                fondo = _BLUE_SOFT if metodo == "M1" else _SWD_LIGHT
                color_txt = _BLUE if metodo == "M1" else _SWD_MUTED
                peso = "bold" if metodo == "M1" else "normal"
                etiqueta = "30/30"
            elif acuerdo >= 25:
                fondo = _ORANGE_SOFT
                color_txt = _ORANGE_DARK
                peso = "bold"
                etiqueta = f"{acuerdo}/30"
            else:
                fondo = _VERMILION
                color_txt = "white"
                peso = "bold"
                etiqueta = f"{acuerdo}/30"

            caja = FancyBboxPatch(
                (col_idx + 0.06, y + 0.08),
                0.88,
                0.84,
                boxstyle="round,pad=0.02,rounding_size=0.06",
                facecolor=fondo,
                edgecolor="none",
            )
            ax.add_patch(caja)
            ax.text(
                col_idx + 0.5,
                y + 0.5,
                etiqueta,
                va="center",
                ha="center",
                fontsize=10.5,
                fontweight=peso,
                color=color_txt,
            )

    for col_idx, (metodo, titulo) in enumerate(zip(metodos, encabezados, strict=True)):
        ax.text(
            col_idx + 0.5,
            n_filas + 0.28,
            titulo,
            va="bottom",
            ha="center",
            fontsize=10.2,
            fontweight="bold" if metodo == "M1" else "normal",
            color=_BLUE if metodo == "M1" else _SWD_TEXT,
        )

    # Anotaciones directas del "so what" al costado derecho de las dos filas con errores.
    y_diag = n_filas - 1 - 1 + 0.5
    ax.text(
        n_cols + 0.15,
        y_diag,
        "M0 omite DM1 (NOTA-014)\n→ 1 no_candidato pasa a revisar.\nM1 codifica CIE-10 E10 y lo corrige.",
        va="center",
        ha="left",
        fontsize=9.1,
        color=_ORANGE_DARK,
        linespacing=1.35,
    )
    y_ins = n_filas - 1 - 5 + 0.5
    ax.text(
        n_cols + 0.15,
        y_ins,
        "M2 omite 15 negaciones explícitas\n(«Sin insulina» / «No usa insulina»)\n→ envía 5 de 10 candidatos a revisar.",
        va="center",
        ha="left",
        fontsize=9.1,
        fontweight="bold",
        color=_VERMILION,
        linespacing=1.35,
    )

    ax.set_xlim(0, n_cols)
    ax.set_ylim(0, n_filas + 0.8)
    ax.set_axis_off()

    fig.text(
        0.035,
        0.04,
        "Fuente: evaluación congelada EST-01 (30 notas × 7 criterios = 210 comprobaciones). Codificación CIE-10: M1 y M2 30/30 (E11: 29, E10: 1); M0 28/30.",
        ha="left",
        fontsize=8.6,
        color=_SWD_MUTED,
    )
    _guardar(fig, destino, dpi=220)


def graficar_eficiencia(comparacion: dict, destino: Path) -> None:
    """Figura 3 (SWD Scatterplot + Okabe–Ito): frontera F1 macro vs. latencia p50."""
    m0 = comparacion["metodos"]["M0"]
    m1 = comparacion["metodos"]["M1"]
    m2 = comparacion["metodos"]["M2"]
    razon_vel = round(
        m2["eficiencia"]["latencia_ms"]["p50"] / max(0.1, m1["eficiencia"]["latencia_ms"]["p50"])
    )

    fig = Figure(figsize=(10.6, 4.9), facecolor="white")
    p50_m1_es = f"{m1['eficiencia']['latencia_ms']['p50']:.1f}".replace(".", ",")
    fig.suptitle(
        f"M1 logra F1 macro perfecto en {p50_m1_es} ms/nota "
        f"— {razon_vel}× más rápido que el LLM local",
        x=0.04,
        y=0.955,
        ha="left",
        fontsize=14.2,
        fontweight="bold",
        color=_SWD_TEXT,
    )
    fig.text(
        0.04,
        0.88,
        "F1 macro frente a latencia mediana por nota (escala logarítmica en ms) · "
        "los tres métodos operan en local a costo 0,00 USD",
        ha="left",
        fontsize=9.8,
        color=_SWD_MUTED,
    )

    ax = fig.add_axes([0.10, 0.18, 0.85, 0.62])
    ax.set_xscale("log")

    # Zona objetivo mediante Gestalt Enclosure (suave, sin borde oscuro).
    ax.axvspan(0.15, 100.0, ymin=(0.95 - 0.72) / (1.04 - 0.72), ymax=1.0, color=_BLUE_SOFT, zorder=0)
    ax.text(
        0.20,
        1.028,
        "Zona objetivo: F1 macro ≥ 0,95 y latencia < 100 ms",
        fontsize=8.8,
        color=_BLUE,
        va="top",
        ha="left",
    )

    puntos = [
        ("M0", m0, _SWD_MUTED, 110, (0.50, 0.942), "left", "M0 · Reglas simples\nF1 = 0,962 · 0,3 ms\n(1 error en DM1)"),
        ("M1", m1, _BLUE, 220, (28.0, 0.992), "left", "M1 · spaCy + CIE-10 (seleccionado)\nF1 = 1,000 · 16,2 ms · 210/210 criterios\nCosto: 0,00 USD/nota"),
        ("M2", m2, _ORANGE, 140, (7800.0, 0.818), "right", "M2 · Qwen3-4B Q4_K_M (Vulkan)\nF1 = 0,791 · 13,7 s (p50)\n15 omisiones en insulina · 0,00 USD"),
    ]
    for clave, datos, color, tam, pos_txt, align, texto in puntos:
        x = datos["eficiencia"]["latencia_ms"]["p50"]
        y = datos["metricas_globales"]["f1_macro"]
        ax.scatter([x], [y], s=tam, color=color, zorder=4, edgecolors="white", linewidths=1.4)
        es_m1 = clave == "M1"
        ax.text(
            pos_txt[0],
            pos_txt[1],
            texto,
            ha=align,
            va="center",
            fontsize=9.8 if es_m1 else 9.0,
            fontweight="bold" if es_m1 else "normal",
            color=_BLUE if es_m1 else (_ORANGE_DARK if clave == "M2" else _SWD_MUTED),
            linespacing=1.32,
        )

    # Anotación ejecutiva de parsimonia ubicada en el espacio libre inferior izquierdo.
    ax.text(
        0.22,
        0.742,
        "Decisión por parsimonia:\n"
        "Sin brecha de desempeño sobre M1 en las 30 notas reservadas,\n"
        "no se justifica añadir un LLM híbrido (M3) en esta PoC.",
        ha="left",
        va="bottom",
        fontsize=8.9,
        color=_SWD_TEXT,
        linespacing=1.35,
        bbox={"facecolor": _SWD_LIGHT, "edgecolor": "none", "pad": 7},
    )

    ax.set_xlim(0.15, 30000.0)
    ax.set_ylim(0.72, 1.04)
    ax.set_xticks([0.3, 1, 10, 100, 1000, 10000])
    ax.set_xticklabels(["0,3 ms", "1 ms", "10 ms", "100 ms", "1 s", "10 s"])
    ax.set_yticks([0.75, 0.80, 0.85, 0.90, 0.95, 1.00])
    ax.set_yticklabels(["0,75", "0,80", "0,85", "0,90", "0,95", "1,00"])
    ax.set_xlabel("Latencia mediana por nota (p50, escala logarítmica)", fontsize=10, color=_SWD_MUTED, labelpad=8)
    ax.set_ylabel("F1 macro (30 notas)", fontsize=10, color=_SWD_MUTED, labelpad=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines["left"].set_color(_SWD_GRAY)
    ax.spines["bottom"].set_color(_SWD_GRAY)
    ax.tick_params(axis="both", colors=_SWD_MUTED, labelsize=9.5, length=3)
    ax.minorticks_off()

    fig.text(
        0.04,
        0.035,
        "Fuente: primera evaluación congelada EST-01 (30 notas reservadas). M0 y M1 en CPU local; M2 en AMD RX 580 vía Vulkan.",
        ha="left",
        fontsize=8.6,
        color=_SWD_MUTED,
    )
    _guardar(fig, destino, dpi=220)


def graficar_paquete_evaluacion(comparacion: dict, directorio_reportes: Path) -> list[Path]:
    """Generar las tres figuras ejecutivas de evaluación comparativa (SWD + Okabe–Ito)."""
    rutas = [
        directorio_reportes / "06_evaluacion_comparativa.png",
        directorio_reportes / "07_evaluacion_por_criterio.png",
        directorio_reportes / "08_evaluacion_eficiencia_tradeoff.png",
    ]
    graficar_evaluacion(comparacion, rutas[0])
    graficar_criterios(comparacion, rutas[1])
    graficar_eficiencia(comparacion, rutas[2])
    return rutas


def graficar_robustez(robustez: dict, destino: Path) -> None:
    """Figura 4 (SWD + Okabe–Ito): desempeño de M0, M1 y M2 en las notas de estrés."""
    metodos = ["M0", "M1", "M2"]
    n_notas = robustez["notas_evaluadas"]
    etiquetas_m = {
        "M0": "M0\nReglas simples",
        "M1": "M1\nspaCy + CIE-10",
        "M2": "M2\nQwen3-4B local",
    }
    categorias = [
        ("abreviaturas_chilenas", "Abreviaturas chilenas (CWLC)"),
        ("umbrales_exactos", "Umbrales exactos"),
        ("negaciones_complejas", "Negaciones y preguntas"),
        ("suspendidos_y_futuros", "Suspendidos / Plan futuro"),
        ("antecedentes_familiares", "Antecedentes familiares"),
        ("multiples_hba1c", "Múltiples HbA1c históricos"),
        ("contradicciones", "Contradicciones"),
    ]
    mejor = max(metodos, key=lambda m: robustez["metodos"][m]["metricas_globales"]["f1_macro"])
    f1s = {m: robustez["metodos"][m]["metricas_globales"]["f1_macro"] for m in metodos}
    f1_mejor_es = f"{f1s[mejor]:.3f}".replace(".", ",")

    fig = Figure(figsize=(11.6, 5.7), facecolor="white")
    fig.suptitle(
        f"En estrés clínico chileno ({n_notas} notas), {mejor} lidera con F1 macro = {f1_mejor_es} "
        "y expone límites reales",
        x=0.035,
        y=0.955,
        ha="left",
        fontsize=14.0,
        fontweight="bold",
        color=_SWD_TEXT,
    )
    fig.text(
        0.035,
        0.888,
        "Aciertos por categoría de estrés clínico (jerga APS inspirada en CWLC, Dunstan et al.) "
        "y métricas globales de M0, M1 y M2 congelados",
        ha="left",
        fontsize=9.6,
        color=_SWD_MUTED,
    )

    # Panel izquierdo: heatmap table por categoría de estrés.
    ax = fig.add_axes([0.24, 0.13, 0.37, 0.67])
    from matplotlib.patches import FancyBboxPatch

    n_filas = len(categorias)
    for fila_idx, (clave, nombre) in enumerate(categorias):
        y = n_filas - 1 - fila_idx
        ax.text(
            -0.12,
            y + 0.5,
            nombre,
            va="center",
            ha="right",
            fontsize=9.8,
            color=_SWD_TEXT,
        )
        for col_idx, metodo in enumerate(metodos):
            info = robustez["metodos"][metodo]["por_categoria"][clave]
            ok, tot = info["aciertos"], info["total"]
            tasa = ok / tot if tot else 0.0
            if ok == tot:
                fondo = _BLUE_SOFT if metodo == mejor else _SWD_LIGHT
                color_txt = _BLUE if metodo == mejor else _SWD_MUTED
                peso = "bold" if metodo == mejor else "normal"
            elif tasa >= 0.5:
                fondo = _ORANGE_SOFT
                color_txt = _ORANGE_DARK
                peso = "bold"
            else:
                fondo = _VERMILION
                color_txt = "white"
                peso = "bold"

            caja = FancyBboxPatch(
                (col_idx + 0.06, y + 0.08),
                0.88,
                0.84,
                boxstyle="round,pad=0.02,rounding_size=0.06",
                facecolor=fondo,
                edgecolor="none",
            )
            ax.add_patch(caja)
            ax.text(
                col_idx + 0.5,
                y + 0.5,
                f"{ok}/{tot}",
                va="center",
                ha="center",
                fontsize=10.2,
                fontweight=peso,
                color=color_txt,
            )

    for col_idx, metodo in enumerate(metodos):
        ax.text(
            col_idx + 0.5,
            n_filas + 0.25,
            etiquetas_m[metodo],
            va="bottom",
            ha="center",
            fontsize=9.8,
            fontweight="bold" if metodo == mejor else "normal",
            color=_BLUE if metodo == mejor else _SWD_TEXT,
        )
    ax.set_xlim(0, len(metodos))
    ax.set_ylim(0, n_filas + 0.8)
    ax.set_axis_off()

    # Panel derecho: F1 macro y candidatos descartados (seguridad en estrés).
    ax_r = fig.add_axes([0.69, 0.22, 0.27, 0.54])
    orden = sorted(metodos, key=lambda m: f1s[m], reverse=True)
    ys = list(range(len(orden)))[::-1]
    colores = [_BLUE if m == mejor else _SWD_GRAY for m in orden]
    ax_r.barh(ys, [f1s[m] for m in orden], height=0.48, color=colores)
    for y, m in zip(ys, orden, strict=True):
        val_es = f"{f1s[m]:.3f}".replace(".", ",")
        desc = robustez["metodos"][m]["seguridad"]["candidatos_descartados"]
        ok = robustez["metodos"][m]["metricas_globales"]["aciertos"]
        es_mejor = m == mejor
        ax_r.text(
            f1s[m] + 0.03,
            y,
            f"{val_es} ({ok}/{n_notas})\n{desc} cand. desc.",
            va="center",
            ha="left",
            fontsize=9.2,
            fontweight="bold" if es_mejor else "normal",
            color=_VERMILION if desc > 0 else (_BLUE if es_mejor else _SWD_MUTED),
            linespacing=1.25,
        )
    ax_r.set_yticks(ys, orden)
    for tick, m in zip(ax_r.get_yticklabels(), orden, strict=True):
        tick.set_color(_BLUE if m == mejor else _SWD_TEXT)
        tick.set_fontweight("bold" if m == mejor else "normal")
        tick.set_fontsize(10.5)
    ax_r.set_xlim(0, 1.55)
    ax_r.set_ylim(-0.55, len(orden) - 0.35)
    ax_r.xaxis.set_visible(False)
    ax_r.spines[["top", "right", "bottom", "left"]].set_visible(False)
    ax_r.tick_params(axis="y", length=0, pad=8)
    ax_r.set_title(
        f"F1 macro global ({n_notas} notas)", loc="left", fontsize=10.8, color=_SWD_TEXT, pad=12
    )

    fig.text(
        0.035,
        0.04,
        "Fuente: conjunto sintético independiente basado en CWLC (Dunstan et al., Zenodo 7555181), "
        "evaluado aparte de las 30 notas oficiales de EST-01.",
        ha="left",
        fontsize=8.4,
        color=_SWD_MUTED,
    )
    _guardar(fig, destino, dpi=220)
