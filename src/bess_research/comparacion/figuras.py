"""Comparación: figuras 01-09.

Todas se dibujan desde los resultados ya calculados (``dibujar``), así que la línea de comandos
puede redibujarlas sin repetir el diagnóstico AC (``--solo-figuras``). Cada figura se guarda en
PNG y en PDF vectorial (para la memoria).
"""
from __future__ import annotations

import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import offset_copy

from .. import plotting  # noqa: F401  (estilo común de las figuras)
from ..config import load_scenario
from ..plotting import INK, INK2
from .datos import ARBITRAGE, BATTERIES, COLOR, CRITICAL, LABEL, STYLE, WIDTH, XLABEL
from .valoracion import periodo
from . import datos as _datos

PERDIDAS_SEMANALES = True   # pérdidas del año: media semanal (True) o valor diario (False)
ZOOM_HORAS = 300            # horas del detalle de la monótona de carga de los trafos
OCULTAR = {"baterias_plano"}   # calculadas pero no presentadas en las figuras (caso plano)
IDIOMA = "es"   # "en": figuras en inglés y sin título, en <OUT>/figuras_en (para el artículo)

_EN_LABEL = {"base": "Base 2025", "sin_actuar": "No action", "refuerzo": "Reinforcement",
             "baterias_plano": "Battery (network only)", "baterias": "Battery (with arbitrage)",
             "baterias_hibrido": "Hybrid (transformers + battery)",
             "baterias_hibrido_arbitraje": "Hybrid, battery with arbitrage",
             "flex_hibrido": "Hybrid with demand reduction",
             "flex_ve_hibrido": "Hybrid with reduction and EV shift"}
_EN_XLABEL = {"refuerzo": "Reinforcement", "baterias_plano": "Battery\nnetwork only",
              "baterias": "Battery\nwith arbitrage", "baterias_hibrido": "Hybrid\n(battery)",
              "baterias_hibrido_arbitraje": "Hybrid\n(arbitrage)", "flex_hibrido": "Hybrid\n(reduction)",
              "flex_ve_hibrido": "Hybrid\n(+ EV shift)"}
_EN_MES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_EN_EXACTO = {
    "Carga máxima del año (%)": "Maximum annual loading (%)", "Nudo de MT": "MV bus",
    "Tensión (p.u.)": "Voltage (p.u.)", "Día del año": "Day of the year",
    "Horas del año, ordenadas de mayor a menor carga": "Hours of the year, sorted by decreasing loading",
    "Horas del año, ordenadas de mayor a menor potencia": "Hours of the year, sorted by decreasing power",
    "Carga (%)": "Loading (%)", "Horas": "Hours", "Posición de la toma": "Tap position", "Mes": "Month",
    "MWh/día (media semanal)": "MWh/day (weekly mean)", "MWh/día": "MWh/day", "Hora": "Hour of the day",
    "Toma": "Tap", "k€/año": "k€/yr", "VE": "EV", "FV": "PV", "Residencial": "Residential",
    "Comercial/industrial": "Commercial/industrial", "Subestación (neta)": "Substation (net)",
    "Inversión anualizada": "Annualised investment", "Degradación": "Degradation",
    "Pago por flexibilidad": "Flexibility payment",
    "Δ pérdidas de red (negativo = ahorro)": "Δ network losses (negative = saving)",
    "Coste para la red (total)": "Network cost (total)", "Neto con ingresos por arbitraje": "Net of arbitrage revenue",
    "Beneficio del proveedor": "Provider profit",
    "2030: batería de un tercero (pago anual)": "2030: third-party battery (annual payment)",
    "2050: reducción de demanda (pago por MWh)": "2050: demand reduction (payment per MWh)",
    "m: parte del ahorro que no se lleva el proveedor (%)": "m: share of the saving not paid to the provider (%)",
}
_EN_TROZOS = [
    ("Carga máxima del día (%); > ", "Daily maximum loading (%); > "), (" % en rojo", "% in red"),
    ("Día con alguna hora > ", "Day with at least one hour > "), ("Límite ", "Limit "),
    ("Detalle: primeras ", "Detail: first "), (" MWh/año", " MWh/yr"), (" k€/año", " k€/yr"),
    ("No factible:\nsobrecargas\n(", "Infeasible:\noverloads\n("), ("neto:\n", "net:\n"),
    ("Pago al proveedor (techo ", "Payment to provider (ceiling "), ("Coste neto del proveedor (", "Provider net cost ("),
    ("m máx. ", "max. m = "), ("(techo ", "(ceiling "), (" €/MWh: precio usado en el híbrido", " €/MWh: price used in the hybrid"),
    ("Subestación: ", "Substation: "), (" · día de punta (", " · peak day ("), (" sin actuar", " no action"),
    ("Base (hoy)", "Base 2025"), ("Trafo ", "Transformer "), ("Línea ", "Line "),
]


def set_idioma(idioma: str) -> None:
    """"es" (por defecto) o "en": figuras en inglés y sin título, en <OUT>/figuras_en."""
    global IDIOMA
    if idioma not in ("es", "en"):
        raise ValueError(f"idioma no válido: {idioma}")
    IDIOMA = idioma
    if idioma == "en":
        LABEL.update(_EN_LABEL)      # mismo diccionario que datos.LABEL
        XLABEL.update(_EN_XLABEL)


def _en(s: str) -> str:
    """Traduce un texto de figura al inglés (exacto primero; después por trozos y '80 %' -> '80%')."""
    if s in _EN_EXACTO:
        return _EN_EXACTO[s]
    for a, b in _EN_TROZOS:
        s = s.replace(a, b)
    return re.sub(r"(\d) %", r"\1%", s)


def _traducir(fig) -> None:
    """Pasa al inglés todos los textos de la figura (títulos de panel, ejes, leyendas, notas)."""
    for t in fig.findobj(plt.matplotlib.text.Text):
        s = t.get_text()
        if s and _en(s) != s:
            t.set_text(_en(s))


# ------------------------------------------------------------------- utilidades comunes
def _num(v: float, dec: int = 0) -> str:
    """Número en formato español: punto de miles y coma decimal (1.455; 0,93)."""
    s = f"{v:,.{dec}f}"
    if IDIOMA == "en":
        return s
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _ejes_es(ax, x: int | None = None, y: int | None = None) -> None:
    """Formato español en los ejes; x/y = nº de decimales (None = no se toca ese eje)."""
    fmt = plt.matplotlib.ticker.FuncFormatter
    if x is not None:
        ax.xaxis.set_major_formatter(fmt(lambda v, _: _num(v, x)))
    if y is not None:
        ax.yaxis.set_major_formatter(fmt(lambda v, _: _num(v, y)))


def _anio(year: str) -> str:
    """'2030_anual' -> '2030' (para títulos)."""
    return str(year).split("_")[0]


def _nombre(s: str) -> str:
    """Nombre de elemento en español ('Line 1-2' -> 'Línea 1-2')."""
    if IDIOMA == "en":
        return s.replace("Trafo ", "Transformer ")
    return s.replace("Line ", "Línea ")


def _save(fig, name: str) -> Path:
    """Guarda la figura en PNG y en PDF vectorial; devuelve la ruta del PNG."""
    carpeta = "figuras_en" if IDIOMA == "en" else "figuras"
    path = _datos.OUT / carpeta / "png" / f"{name}.png"
    pdf = _datos.OUT / carpeta / "pdf" / f"{name}.pdf"
    if IDIOMA == "en":
        _traducir(fig)
    for p in (path, pdf):
        p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    fig.savefig(pdf)
    plt.close(fig)
    return path


def _header(fig, points: float):
    return offset_copy(fig.transFigure, fig=fig, x=0, y=points, units="points")


def _title(fig, text: str, sub: str | None = None) -> None:
    """Título y subtítulo por encima del área de la figura (sin solaparse con los paneles)."""
    if IDIOMA == "en":      # en el artículo el título lo pone el pie de figura
        return
    fig.text(0.01, 1.0, text, ha="left", va="bottom", fontsize=12, fontweight="bold", color=INK,
             transform=_header(fig, 22 if sub else 6))
    if sub:
        fig.text(0.01, 1.0, sub, ha="left", va="bottom", fontsize=8.5, color=INK2, transform=_header(fig, 6))


def _limit(ax, y, label, axis="y"):
    (ax.axhline if axis == "y" else ax.axvline)(y, color=INK2, lw=1, ls="--", zorder=1)
    if axis == "y":
        ax.annotate(label, (0, y), xycoords=("axes fraction", "data"), xytext=(2, 3),
                    textcoords="offset points", fontsize=7, color=INK2)
    else:
        ax.annotate(label, (y, 1), xycoords=("data", "axes fraction"), xytext=(3, -10),
                    textcoords="offset points", fontsize=7, color=INK2)


def _scenario_legend(ax, keys, kind: str = "line"):
    """Leyenda de escenarios encima del panel; kind="patch" para figuras de barras."""
    if kind == "patch":
        handles = [Patch(facecolor=COLOR[k], edgecolor="white", hatch="//" if k == "base" else None,
                         label=LABEL[k]) for k in keys]
    else:
        handles = [Line2D([], [], color=COLOR[k], ls=STYLE[k], lw=WIDTH[k], label=LABEL[k]) for k in keys]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.12), ncols=min(len(keys), 4))


def _dia_punta(run: dict) -> int | None:
    """Día (0 = 1 de enero) con la punta anual de la subestación; None si solo se simula un día."""
    h = run["tables"]["horas"]
    if len(h) <= 24:
        return None
    if h.hora.max() != len(h) - 1:
        raise ValueError("fig_curva_dia: con el año completo se espera 'hora' = 0..N-1")
    return int(h.hora.iloc[int(h.p_subestacion_mw.to_numpy().argmax())]) // 24


def _dia(h: pd.DataFrame, d: int | None) -> pd.DataFrame:
    """Las 24 h del día d (hora 0-23); la tabla entera si d es None."""
    return h if d is None else h[h.hora // 24 == d].assign(hora=lambda x: x.hora % 24)


def _fecha(d: int) -> str:
    """dd/mm del día d del año de referencia de los perfiles (2025)."""
    return (pd.Timestamp("2025-01-01") + pd.Timedelta(days=d)).strftime("%d/%m")


# ------------------------------------------------------------------------------ figuras
def fig_curva_dia(all_runs: dict[str, dict]) -> Path:
    """1. Curva del día: demanda por categoría + VE (apiladas), FV y potencia en la subestación."""
    first = all_runs[next(iter(all_runs))]
    # (título, escenario, baterías, escenario que fija el día de punta con el año completo)
    panels = [("Base (hoy)", first["base"], {}, first["sin_actuar"])]
    panels += [(f"{_anio(y)} sin actuar", r["sin_actuar"],
                {k: r[k] for k in BATTERIES if k in r}, r["sin_actuar"]) for y, r in all_runs.items()]
    anual = _dia_punta(first["sin_actuar"]) is not None
    fig, axes = plt.subplots(len(panels), 1, figsize=(8, 2.9 * len(panels)), sharex=True, sharey=True)
    axes = np.atleast_1d(axes)
    stack_colors = ["#9ec5f4", "#e87ba4", "#eda100"]   # azul claro, magenta, amarillo: identidad de la demanda
    for ax, (title, run, bat, ref) in zip(axes, panels):
        d = _dia_punta(ref)
        h = _dia(run["tables"]["horas"], d)
        if d is not None:
            title += f" · día de punta ({_fecha(d)})"
        cats = [c for c in h.columns if c.startswith("demanda_") and c != "demanda_mw"]
        layers = [h[c].to_numpy() for c in cats] + [h.ve_mw.to_numpy()]
        names = [c[len("demanda_"):-len("_mw")].replace("_", "/").capitalize() for c in cats] + ["VE"]
        ax.stackplot(h.hora, layers, colors=stack_colors[:len(layers)], labels=names, alpha=0.85,
                     edgecolor="white", linewidth=0.6)
        ax.plot(h.hora, h.fv_mw, color="#008300", lw=2, label="FV")
        ax.plot(h.hora, h.p_subestacion_mw, color=INK, lw=2, label="Subestación (neta)")
        for k, b in bat.items():
            hb = _dia(b["tables"]["horas"], d)
            ax.plot(hb.hora, hb.p_subestacion_mw, color=COLOR[k], lw=2, ls="--",
                    label=f"Subestación: {LABEL[k][0].lower() + LABEL[k][1:]}")
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_title(title, loc="left")
        ax.set_ylabel("MW")
        _ejes_es(ax, y=0)
    axes[-1].set_xlabel("Hora")
    axes[-1].set_xticks(range(0, 24, 2))
    _title(fig, f"Curva del día{' de punta' if anual else ''}: demanda, FV y potencia en la subestación",
           "Demanda por categoría y VE apiladas; potencia neta en la subestación (negativa = flujo inverso)")
    fig.tight_layout()
    # Una sola leyenda para todos los paneles (incluidas las alternativas de cada año), debajo
    handles, labels = {}, []
    for ax in axes:
        for hd, lb in zip(*ax.get_legend_handles_labels()):
            if lb not in handles:
                handles[lb] = hd
                labels.append(lb)
    fig.legend([handles[lb] for lb in labels], labels, loc="upper center", bbox_to_anchor=(0.5, 0.0),
               ncols=3)
    return _save(fig, "01_curva_dia")


def _max_per_element(run) -> pd.Series:
    t = run["tables"]
    lines = t["lineas"].groupby("nombre").carga_pct.max()
    trafos = t["trafos"].groupby("nombre").carga_pct.max()
    return pd.concat([trafos, lines])


def fig_carga_max(year: str, runs: dict, limit: float, min_show: float = 40.0) -> Path:
    """2. Carga máxima de cada línea y trafo en el periodo simulado, por escenario, con el límite."""
    data = pd.DataFrame({k: _max_per_element(r) for k, r in runs.items()})
    data = data[data.max(axis=1) >= min_show]
    keys = list(runs)
    n, w = len(data), 0.8 / len(keys)
    fig, ax = plt.subplots(figsize=(8, 0.13 * n * len(keys) + 1.4))
    y = np.arange(n)[::-1]
    for i, k in enumerate(keys):
        ax.barh(y + (len(keys) / 2 - i - 0.5) * w, data[k], height=w * 0.86, color=COLOR[k],
                label=LABEL[k], hatch="//" if k == "base" else None, edgecolor="white", linewidth=0.5)
    _limit(ax, limit, f"Límite {_num(limit)} %", axis="x")
    ax.set_yticks(y, [_nombre(s) for s in data.index])
    ax.set_xlabel(f"Carga máxima del {periodo(runs)} (%)")
    _ejes_es(ax, x=0)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncols=4)
    _title(fig, f"{_anio(year)}: carga máxima por elemento",
           f"Líneas y trafos con carga máxima ≥ {_num(min_show)} % en algún escenario")
    fig.tight_layout()
    return _save(fig, f"02_carga_max_{year}")


def fig_tensiones(year: str, runs: dict, lim: dict) -> Path:
    """3. Tensión mínima y máxima del periodo simulado en cada nudo de MT, con la banda admisible."""
    keys = list(runs)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.axhspan(lim["v_min_pu"], lim["v_max_pu"], color="#f0efec", zorder=0)
    nodes = sorted(runs[keys[0]]["tables"]["nudos"].nudo.unique())
    x = np.arange(len(nodes))
    vmin_dato, vmax_dato = np.inf, -np.inf
    for i, k in enumerate(keys):
        g = runs[k]["tables"]["nudos"].groupby("nudo").vm_pu
        lo, hi = g.min().reindex(nodes).to_numpy(), g.max().reindex(nodes).to_numpy()
        vmin_dato, vmax_dato = min(vmin_dato, np.nanmin(lo)), max(vmax_dato, np.nanmax(hi))
        xi = x + (i - (len(keys) - 1) / 2) * 0.18
        ax.vlines(xi, lo, hi, color=COLOR[k], lw=2.2, label=LABEL[k])   # trazo continuo en todas
        ax.scatter(np.r_[xi, xi], np.r_[lo, hi], s=12, color=COLOR[k], zorder=3, edgecolor="white", linewidth=0.5)
    bajo, alto = min(0.92, vmin_dato - 0.005), max(1.05, vmax_dato + 0.005)
    ax.set_ylim(bajo, alto)
    fuera = [v for v in (lim["v_min_pu"], lim["v_max_pu"]) if not bajo <= v <= alto]
    for v in (lim["v_min_pu"], lim["v_max_pu"]):
        if v not in fuera:          # el límite fuera de la escala se cita en el subtítulo
            _limit(ax, v, f"{_num(v, 2)} p.u.")
    ax.set_xticks(x, [str(b) for b in nodes])
    ax.set_xlabel("Nudo de MT")
    ax.set_ylabel("Tensión (p.u.)")
    _ejes_es(ax, y=2)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncols=min(len(keys), 4))
    sub = (f"Cada barra va de la tensión mínima a la máxima {'del año' if periodo(runs) == 'año' else 'de las 24 h'}; "
           f"banda gris = límites ±7 %")
    if fuera:
        sub += "; límite " + ", ".join(f"{_num(v, 2)} p.u." for v in fuera) + " fuera de la escala"
    _title(fig, f"{_anio(year)}: rango de tensión por nudo en el {periodo(runs)}", sub)
    fig.tight_layout()
    return _save(fig, f"03_tensiones_{year}")


# ---------------------------------------------- versiones de las figuras con el año completo
_MES_DIA = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]   # primer día de cada mes (2025)
_MES_TXT = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _eje_meses(ax, por_hora: bool = False):
    """Marcas del eje x en el primer día de cada mes (x en días, o en horas si por_hora)."""
    f = 24 if por_hora else 1
    ax.set_xticks([d * f for d in _MES_DIA], _EN_MES if IDIOMA == "en" else _MES_TXT)


def _mapa_calor_anual(year: str, runs: dict, limit: float, min_show: float) -> Path:
    """4 (año completo). Carga máxima diaria por elemento; en rojo los días con sobrecarga.

    La escala de color va de 0 al límite: por encima, la celda ya se pinta en rojo, así que
    estirar la escala hasta el máximo solo apagaría los tonos entre el 40 y el 80 %.
    """
    keys = list(runs)
    mats = {}
    for k in keys:
        t = runs[k]["tables"]
        df = pd.concat([t["trafos"][["hora", "nombre", "carga_pct"]], t["lineas"][["hora", "nombre", "carga_pct"]]])
        mats[k] = df.assign(dia=df.hora // 24).pivot_table(index="nombre", columns="dia", values="carga_pct",
                                                          aggfunc="max")
    rows = pd.concat(mats.values()).groupby(level=0).max().max(axis=1)
    rows = rows[rows >= min_show].index
    order = sorted([n for n in mats[keys[0]].index if n in rows], key=lambda s: (not s.lower().startswith("trafo"), s))
    cmap = plt.matplotlib.colors.LinearSegmentedColormap.from_list(
        "azul", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
    rojo = plt.matplotlib.colors.ListedColormap([CRITICAL])
    alto = 1.0 + 0.32 * len(order) * len(keys)
    fig, axes = plt.subplots(len(keys), 1, figsize=(8.5, alto), sharex=True)
    # Márgenes fijos (en pulgadas): con los de por defecto quedaba un hueco grande arriba
    fig.subplots_adjust(top=1 - 0.15 / alto, bottom=0.55 / alto, left=0.13, right=0.86, hspace=0.32)
    axes = np.atleast_1d(axes)
    for ax, k in zip(axes, keys):
        m = mats[k].loc[order].to_numpy()
        im = ax.imshow(m, aspect="auto", cmap=cmap, vmin=0, vmax=limit, interpolation="nearest")
        ax.imshow(np.ma.masked_where(~(m > limit), np.ones_like(m)), aspect="auto", cmap=rojo,
                  vmin=0, vmax=1, interpolation="nearest")
        ax.set_yticks(range(len(order)), [_nombre(s) for s in order], fontsize=7)
        ax.set_title(LABEL[k], loc="left", fontsize=10)
        ax.grid(False)
    _eje_meses(axes[-1])
    axes[-1].set_xlabel("Día del año")
    cax = fig.add_axes([0.89, 0.35, 0.022, 0.3])
    cb = fig.colorbar(im, cax=cax)
    cb.set_label(f"Carga máxima del día (%); > {_num(limit)} % en rojo")
    cb.ax.yaxis.set_major_formatter(plt.matplotlib.ticker.FuncFormatter(lambda v, _: _num(v)))
    fig.legend(handles=[Patch(color=CRITICAL, label=f"Día con alguna hora > {_num(limit)} %")],
               loc="lower right", bbox_to_anchor=(0.99, 1.0), bbox_transform=_header(fig, 4))
    _title(fig, f"{_anio(year)}: carga máxima diaria por elemento",
           f"Elementos con carga ≥ {_num(min_show)} % en algún escenario; rojo = día con sobrecarga")
    return _save(fig, f"04_mapa_calor_{year}")


def _monotona_trafos(year: str, runs: dict) -> Path:
    """5 (año completo). Monótona de la potencia en el lado de AT de cada trafo."""
    keys = list(runs)
    trafos = runs[keys[0]]["tables"]["trafos"].groupby("trafo").nombre.first()
    fig, axes = plt.subplots(len(trafos), 1, figsize=(8, 2.6 * len(trafos) + 0.8), sharex=True, sharey=True)
    axes = np.atleast_1d(axes)
    for ax, (tid, tname) in zip(axes, trafos.items()):
        for k in keys:
            d = runs[k]["tables"]["trafos"]
            p = np.sort(d.loc[d.trafo == tid, "p_hv_mw"].to_numpy())[::-1]
            ax.plot(np.arange(1, len(p) + 1), p, color=COLOR[k], ls=STYLE[k], lw=WIDTH[k],
                    zorder=1 if k == "sin_actuar" else 2, alpha=0.55 if k == "sin_actuar" else 1)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_title(tname, loc="left")
        ax.set_ylabel("MW")
        _ejes_es(ax, x=0, y=0)
    axes[-1].set_xlabel("Horas del año, ordenadas de mayor a menor potencia")
    _scenario_legend(axes[0], keys)
    _title(fig, f"{_anio(year)}: monótona de potencia en los trafos",
           "P en el lado de AT ordenada de mayor a menor; por debajo de 0 la red de MT exporta hacia AT")
    fig.tight_layout()
    return _save(fig, f"05_potencia_trafos_{year}")


def fig_carga_trafos(year: str, runs: dict, limit: float) -> Path | None:
    """5b (año completo). Monótona de la carga de cada trafo en % de su potencia nominal.

    A diferencia de la monótona en MW, tiene en cuenta que el refuerzo cambia la potencia
    del trafo. La columna derecha amplía las primeras horas, donde se decide si se supera
    el límite (en una columna aparte, para no tapar las curvas).
    """
    if periodo(runs) != "año":
        return None
    keys = list(runs)
    trafos = runs[keys[0]]["tables"]["trafos"].groupby("trafo").nombre.first()
    fig, grid = plt.subplots(len(trafos), 2, figsize=(10, 2.8 * len(trafos) + 0.8), sharey="row",
                             gridspec_kw={"width_ratios": [2.2, 1]}, squeeze=False)
    axes = grid[:, 0]
    for (ax, ins), (tid, tname) in zip(grid, trafos.items()):
        for k in keys:
            d = runs[k]["tables"]["trafos"]
            c = np.sort(d.loc[d.trafo == tid, "carga_pct"].to_numpy())[::-1]
            kw = dict(color=COLOR[k], ls=STYLE[k], zorder=1 if k == "sin_actuar" else 2,
                      alpha=0.55 if k == "sin_actuar" else 1)
            ax.plot(np.arange(1, len(c) + 1), c, lw=WIDTH[k], **kw)
            ins.plot(np.arange(1, min(ZOOM_HORAS, len(c)) + 1), c[:ZOOM_HORAS], lw=WIDTH[k] * 0.7, **kw)
        for a in (ax, ins):
            a.axhline(limit, color=CRITICAL, lw=1, ls="--", zorder=3)
            _ejes_es(a, x=0, y=0)
        ax.annotate(f"{_num(limit)} %", (1, limit), xycoords=("axes fraction", "data"), xytext=(-2, 3),
                    textcoords="offset points", ha="right", fontsize=7, color=CRITICAL)
        ins.set_xlim(0, ZOOM_HORAS)
        ins.set_title(f"Detalle: primeras {_num(ZOOM_HORAS)} h", loc="left", fontsize=9)
        ax.set_ylim(bottom=0)
        ax.set_title(tname, loc="left")
        ax.set_ylabel("Carga (%)")
    axes[-1].set_xlabel("Horas del año, ordenadas de mayor a menor carga")
    grid[-1, 1].set_xlabel("Horas")
    _title(fig, f"{_anio(year)}: monótona de carga de los trafos",
           f"Carga en % de la potencia nominal de cada alternativa (el refuerzo la cambia); "
           f"línea roja = límite del {_num(limit)} %")
    fig.tight_layout()
    # Leyenda de toda la figura, debajo: colgada de un panel lo ensancha y separa las columnas
    fig.legend(handles=[Line2D([], [], color=COLOR[k], ls=STYLE[k], lw=WIDTH[k], label=LABEL[k]) for k in keys],
               loc="upper center", bbox_to_anchor=(0.5, 0.0), ncols=4)
    return _save(fig, f"05b_carga_trafos_{year}")


def _horas_toma(year: str, runs: dict) -> Path:
    """6 (año completo). Horas del año en cada posición de la toma de cada trafo."""
    keys = list(runs)
    trafos = runs[keys[0]]["tables"]["trafos"].groupby("trafo").nombre.first()
    todas = pd.concat([runs[k]["tables"]["trafos"].toma for k in keys]).dropna()
    pos = np.arange(int(round(todas.min())) - 1, int(round(todas.max())) + 2)
    w = 0.8 / len(keys)
    fig, axes = plt.subplots(len(trafos), 1, figsize=(8, 2.4 * len(trafos) + 0.8), sharex=True, sharey=True)
    axes = np.atleast_1d(axes)
    for ax, (tid, tname) in zip(axes, trafos.items()):
        for i, k in enumerate(keys):
            d = runs[k]["tables"]["trafos"]
            c = (d.loc[d.trafo == tid, "toma"].dropna().round().astype(int)
                 .value_counts().reindex(pos, fill_value=0))
            ax.bar(pos + (i - (len(keys) - 1) / 2) * w, c.to_numpy(), width=w * 0.9, color=COLOR[k],
                   hatch="//" if k == "base" else None, edgecolor="white", linewidth=0.5)
        ax.set_title(tname, loc="left")
        ax.set_ylabel("Horas")
        _ejes_es(ax, y=0)
        ax.grid(axis="x", visible=False)
    axes[-1].set_xticks(pos)
    axes[-1].set_xlabel("Posición de la toma")
    _scenario_legend(axes[0], keys, kind="patch")
    _title(fig, f"{_anio(year)}: horas en cada posición de la toma",
           "Horas del año en cada posición del cambiador (topes ±9)")
    fig.tight_layout()
    return _save(fig, f"06_tomas_{year}")


def _perdidas_anual(year: str, runs: dict) -> Path:
    """7 (año completo). Energía perdida en líneas y trafos: media semanal de la energía diaria."""
    fig, ax = plt.subplots(figsize=(8, 3.6))
    handles = []
    for k, r in runs.items():
        h = r["tables"]["horas"]
        dt = r["sc"]["time"]["timestep_hours"]
        e = (h.perdidas_mw * dt).groupby(h.hora // 24).sum()        # MWh/día
        if PERDIDAS_SEMANALES:
            e = e.groupby(e.index // 7).mean()
            x = e.index * 7 + 3                                       # centro de cada semana, en días
        else:
            x = e.index
        ax.plot(x, e.to_numpy(), color=COLOR[k], ls=STYLE[k], lw=min(WIDTH[k], 2.5),
                zorder=1 if k == "sin_actuar" else 2, alpha=0.55 if k == "sin_actuar" else 1)
        handles.append(Line2D([], [], color=COLOR[k], ls=STYLE[k], lw=WIDTH[k],
                              label=f"{LABEL[k]}: {_num(h.perdidas_mw.sum() * dt)} MWh/año"))
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2)
    _eje_meses(ax)
    ax.set_xlim(0, 365)
    ax.set_xlabel("Mes")
    ax.set_ylabel("MWh/día (media semanal)" if PERDIDAS_SEMANALES else "MWh/día")
    _ejes_es(ax, y=1)
    ax.set_ylim(bottom=0)
    _title(fig, f"{_anio(year)}: pérdidas en líneas y trafos",
           ("Media semanal de la energía perdida cada día" if PERDIDAS_SEMANALES else "Energía perdida cada día")
           + "; total del año en la leyenda")
    fig.tight_layout()
    return _save(fig, f"07_perdidas_{year}")


def fig_mapa_calor(year: str, runs: dict, limit: float, min_show: float = 40.0) -> Path:
    """4. Mapa de calor hora × elemento del % de carga (una fila de paneles por escenario)."""
    if periodo(runs) == "año":
        return _mapa_calor_anual(year, runs, limit, min_show)
    keys = list(runs)
    mats = {}
    for k in keys:
        t = runs[k]["tables"]
        df = pd.concat([t["trafos"][["hora", "nombre", "carga_pct"]], t["lineas"][["hora", "nombre", "carga_pct"]]])
        mats[k] = df.pivot_table(index="nombre", columns="hora", values="carga_pct")
    rows = pd.concat(mats.values()).groupby(level=0).max().max(axis=1)
    rows = rows[rows >= min_show].index
    order = [n for n in mats[keys[0]].index if n in rows]
    order = sorted(order, key=lambda s: (not s.lower().startswith("trafo"), s))
    vmax = max(m.loc[order].to_numpy().max() for m in mats.values())
    cmap = plt.matplotlib.colors.LinearSegmentedColormap.from_list(
        "azul", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
    fig, axes = plt.subplots(len(keys), 1, figsize=(8.5, 1.0 + 0.32 * len(order) * len(keys)), sharex=True)
    for ax, k in zip(np.atleast_1d(axes), keys):
        m = mats[k].loc[order]
        im = ax.imshow(m.to_numpy(), aspect="auto", cmap=cmap, vmin=0, vmax=vmax, interpolation="nearest")
        over = np.argwhere(m.to_numpy() > limit)
        for r, c in over:
            ax.add_patch(plt.Rectangle((c - 0.5, r - 0.5), 1, 1, fill=False, ec=CRITICAL, lw=1.4))
        ax.set_yticks(range(len(order)), [_nombre(s) for s in order], fontsize=7)
        ax.set_title(LABEL[k], loc="left", fontsize=10)
        ax.grid(False)
    np.atleast_1d(axes)[-1].set_xticks(range(0, 24, 2))
    np.atleast_1d(axes)[-1].set_xlabel("Hora")
    cb = fig.colorbar(im, ax=axes, shrink=0.6, pad=0.02)
    cb.set_label("Carga (%)")
    cb.ax.axhline(limit, color=CRITICAL, lw=1.5)
    fig.legend(handles=[Patch(fill=False, ec=CRITICAL, lw=1.4, label=f"> {_num(limit)} % (sobrecarga)")],
               loc="lower right", bbox_to_anchor=(0.99, 1.0), bbox_transform=_header(fig, 4))
    _title(fig, f"{_anio(year)}: carga por hora y elemento",
           f"Elementos con carga ≥ {_num(min_show)} % en algún escenario; recuadro rojo = por encima del límite")
    return _save(fig, f"04_mapa_calor_{year}")


def _per_trafo(year, runs, col, fname, title, sub, ylabel, step=False, extra=None):
    keys = list(runs)
    trafos = runs[keys[0]]["tables"]["trafos"].groupby("trafo").nombre.first()
    fig, axes = plt.subplots(len(trafos), 1, figsize=(8, 2.6 * len(trafos) + 0.8), sharex=True, sharey=True)
    for ax, (tid, tname) in zip(np.atleast_1d(axes), trafos.items()):
        for k in keys:
            d = runs[k]["tables"]["trafos"]
            d = d[d.trafo == tid].sort_values("hora")
            kw = dict(color=COLOR[k], ls=STYLE[k], lw=WIDTH[k], zorder=1 if k == "sin_actuar" else 2,
                      alpha=0.55 if k == "sin_actuar" else 1)
            if step:
                ax.step(d.hora, d[col], where="mid", **kw)
            else:
                ax.plot(d.hora, d[col], **kw)
        if extra:
            extra(ax)
        ax.set_title(tname, loc="left")
        ax.set_ylabel(ylabel)
    np.atleast_1d(axes)[-1].set_xlabel("Hora")
    np.atleast_1d(axes)[-1].set_xticks(range(0, 24, 2))
    _scenario_legend(np.atleast_1d(axes)[0], keys)
    _title(fig, f"{_anio(year)}: {title}", sub)
    fig.tight_layout()
    return _save(fig, fname)


def fig_potencia_trafos(year: str, runs: dict) -> Path:
    """5. Potencia activa en el lado de AT de cada trafo (negativa = flujo inverso)."""
    if periodo(runs) == "año":
        return _monotona_trafos(year, runs)

    def zero(ax):
        ax.axhline(0, color=INK2, lw=1)
    return _per_trafo(year, runs, "p_hv_mw", f"05_potencia_trafos_{year}", "potencia en los trafos",
                      "P en el lado de AT; por debajo de 0 la red de MT exporta hacia AT", "MW", extra=zero)


def fig_tomas(year: str, runs: dict) -> Path:
    """6. Posición de la toma del regulador de cada trafo por hora."""
    if periodo(runs) == "año":
        return _horas_toma(year, runs)

    def tops(ax):
        for v in (-9, 9):
            ax.axhline(v, color=INK2, lw=1, ls="--")
        ax.set_ylim(-10, 10)
    return _per_trafo(year, runs, "toma", f"06_tomas_{year}", "posición de la toma por hora",
                      "Las líneas discontinuas son los topes del cambiador (±9)", "Toma", step=True, extra=tops)


def fig_perdidas(year: str, runs: dict) -> Path:
    """7. Pérdidas por hora y totales del periodo simulado."""
    if periodo(runs) == "año":
        return _perdidas_anual(year, runs)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    handles = []
    for k, r in runs.items():
        h = r["tables"]["horas"]
        dt = r["sc"]["time"]["timestep_hours"]
        ax.plot(h.hora, h.perdidas_mw, color=COLOR[k], ls=STYLE[k], lw=WIDTH[k],
                zorder=1 if k == "sin_actuar" else 2, alpha=0.55 if k == "sin_actuar" else 1)
        handles.append(Line2D([], [], color=COLOR[k], ls=STYLE[k], lw=WIDTH[k],
                              label=f"{LABEL[k]}: {_num(h.perdidas_mw.sum() * dt, 2)} MWh/{periodo(runs)}"))
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2)
    ax.set_xlabel("Hora")
    ax.set_ylabel("MW")
    ax.set_xticks(range(0, 24, 2))
    _title(fig, f"{_anio(year)}: pérdidas en líneas y trafos",
           f"Potencia de pérdidas por hora; total del {periodo(runs)} en la leyenda")
    fig.tight_layout()
    return _save(fig, f"07_perdidas_{year}")


def fig_costes(costs: pd.DataFrame) -> Path:
    """8. Coste anual equivalente para el operador de red, por componentes; arbitraje aparte.

    Un panel por horizonte con eje y común. Las alternativas no factibles no se dibujan
    (su coste aplastaría la escala): se anotan como texto.
    """
    d = costs[costs.clave != "sin_actuar"]
    comps = [("inversion_anualizada_eur_anio", "Inversión anualizada", "#104281"),
             ("om_eur_anio", "O&M", "#3987e5"),
             ("degradacion_eur_anio", "Degradación", "#9ec5f4"),
             ("flexibilidad_eur_anio", "Pago por flexibilidad", "#eda100"),
             ("delta_perdidas_eur_anio", "Δ pérdidas de red (negativo = ahorro)", "#c3c2b7")]
    years = list(dict.fromkeys(d.anio))
    nmax = max(int((d.anio == y).sum()) for y in years)   # ancho según el nº de alternativas
    fig, axes = plt.subplots(1, len(years), figsize=(max(5.4, 1.3 * nmax) * len(years), 4.6), squeeze=False, sharey=True)
    for ax, y in zip(axes[0], years):
        dy = d[d.anio == y].reset_index(drop=True)
        x = np.arange(len(dy))
        for i, r in dy.iterrows():
            if not r.resuelve:   # no cumple el 80 %: su coste no es comparable y aplastaría la escala
                ax.annotate("No factible:\nsobrecargas\n(" + _num(r.coste_anual_red_eur_anio / 1e3)
                            + " k€/año)", (x[i], 0), xytext=(0, 6), textcoords="offset points",
                            ha="center", va="bottom", fontsize=8, color=INK2, style="italic")
                continue
            up = down = 0.0
            for col, _, color in comps:
                v = r[col] / 1e3
                if abs(v) < 1e-9:
                    continue
                ax.bar(x[i], v, bottom=up if v > 0 else down, color=color, width=0.42,
                       edgecolor="white", linewidth=1)
                up, down = (up + v, down) if v > 0 else (up, down + v)
            total = r.coste_anual_red_eur_anio / 1e3
            arb = r.coste_anual_con_arbitraje_eur_anio / 1e3
            ax.scatter(x[i], total, marker="D", s=46, color=INK, zorder=4)
            ax.annotate(_num(total), (x[i], up), xytext=(0, 5),
                        textcoords="offset points", ha="center", va="bottom", fontsize=9,
                        fontweight="bold", color=INK)
            if r.clave in ARBITRAGE:
                ax.scatter(x[i], arb, marker="D", s=46, facecolor="white", edgecolor=INK, lw=1.4, zorder=4)
                ax.annotate(f"neto:\n{_num(arb)}", (x[i] + 0.21, arb), xytext=(4, 0),
                            textcoords="offset points", ha="left", va="center", fontsize=7, color=INK2)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xticks(x, [XLABEL.get(r.clave, r.alternativa) for r in dy.itertuples()])
        ax.set_xlim(-0.6, len(dy) - 0.05)
        ax.set_title(_anio(y), loc="left")
        _ejes_es(ax, y=0)
        ax.grid(axis="x", visible=False)
    ok = d[d.resuelve.astype(bool)]        # límites según las alternativas dibujadas
    cols = [c for c, _, _ in comps]
    alto = ok[cols].clip(lower=0).sum(axis=1).max() / 1e3
    bajo = min(ok[cols].clip(upper=0).sum(axis=1).min() / 1e3, 0.0)
    axes[0][0].set_ylim(bajo * 1.25, alto * 1.15)
    axes[0][0].set_ylabel("k€/año")
    handles = [Patch(color=c, label=lab) for _, lab, c in comps]
    handles += [Line2D([], [], marker="D", color=INK, ls="", label="Coste para la red (total)"),
                Line2D([], [], marker="D", mfc="white", mec=INK, ls="", label="Neto con ingresos por arbitraje")]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.01, 1.0), bbox_transform=_header(fig, -2),
               ncols=3)
    rate = float(costs.tasa_descuento.iloc[0]) * 100
    _title(fig, "Coste anual equivalente: refuerzo, baterías y flexibilidad",
           f"Coste para el operador de red; FRC al {_num(rate, 2)} %"
           + ": red 40 años, baterías 15 años; año completo simulado. Rombo negro = suma de las barras (el ahorro de pérdidas resta). Mismo eje en los dos años")
    for t in fig.texts:          # subir título y subtítulo por encima de la leyenda
        t.set_transform(t.get_transform() + plt.matplotlib.transforms.ScaledTranslation(0, 46 / 72, fig.dpi_scale_trans))
    fig.tight_layout()
    return _save(fig, "08_costes")


def _valor(txt) -> float:
    """Primer número de un texto ('33.3 €/MWh × 1758 MWh/año' -> 33.3)."""
    m = re.search(r"-?\d+(?:\.\d+)?", str(txt))
    return float(m.group()) if m else np.nan


def fig_precio_corte(path: Path) -> Path | None:
    """9. Precio techo de la flexibilidad y reparto del ahorro (results/flexibilidad/precio_corte.csv).

    Pago = precio techo × (1 − m), con m = parte del ahorro frente al refuerzo que no se lleva el
    proveedor (la decide la competencia). Solo el criterio vigente, con Δ pérdidas. 2030: pago anual a
    una batería de un tercero frente a su coste neto (la zona entre los dos es su beneficio). 2050:
    pago por MWh de reducción de demanda con B = 0 y B = 50, frente al precio usado en el híbrido.
    """
    path = Path(path)
    if not path.is_file():
        return None
    d = pd.read_csv(path)
    mcol = next((c for c in d.columns if c.startswith("m (")), None)
    if mcol is None or "criterio" not in d or "B (%·h)" not in d:
        print(f"aviso: {path} es del formato antiguo; ejecuta scripts/analisis/precio_corte.py")
        return None
    d = d[d.criterio == "con Δ pérdidas"].copy()
    d["m"] = d[mcol].astype(str).str.extract(r"(\d+)\s*%")[0].astype(float) / 100
    d["medias"] = d[mcol].astype(str).str.startswith("reparto")
    d["pago"] = d["pago al proveedor"].map(_valor)
    mm = np.linspace(0, 0.8, 161)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4))

    # ---- 2030: batería de un tercero (k€/año)
    r = d[d["año"] == 2030]
    if not r.empty:
        techo = float(r["precio techo (k€/año)"].iloc[0])
        coste = float(r["coste neto proveedor (k€/año)"].iloc[0])
        pago = techo * (1 - mm)
        a1.plot(mm * 100, pago, color="#104281", lw=2, label=f"Pago al proveedor (techo {_num(techo, 1)} k€/año)")
        p = r[~r.medias]
        a1.scatter(p.m * 100, p.pago, color="#104281", s=22, zorder=3)
        a1.axhline(coste, color=CRITICAL, lw=1.5, ls=":", label=f"Coste neto del proveedor ({_num(coste, 1)} k€/año)")
        a1.fill_between(mm * 100, coste, pago, where=pago >= coste, color="#9ec5f4", alpha=0.45,
                        label="Beneficio del proveedor")
        mmax = 1 - coste / techo      # por encima, el pago no cubre el coste del proveedor
        a1.scatter([mmax * 100], [coste], s=40, color=CRITICAL, zorder=4)
        a1.annotate(f"m máx. {_num(mmax * 100)} %", (mmax * 100, coste), xytext=(-6, -14),
                    textcoords="offset points", ha="right", fontsize=8, color=CRITICAL)
    a1.set_title("2030: batería de un tercero (pago anual)", loc="left")
    a1.set_ylabel("k€/año")

    # ---- 2050: reducción de demanda (€/MWh), B = 0 frente a B = 50
    d50 = d[(d["año"] == 2050) & d.proveedor.astype(str).str.startswith("reducción")]
    for b, g in d50.groupby("B (%·h)"):
        techo = float(g["precio techo (€/MWh)"].iloc[0])
        color = "#104281" if int(b) == 0 else "#b8860b"
        a2.plot(mm * 100, techo * (1 - mm), color=color, lw=2,
                label=f"B = {int(b)} %·h (techo {_num(techo, 1)} €/MWh)")
        a2.scatter(g.m * 100, g.pago, color=color, s=22, zorder=3)
    try:
        ref = float(load_scenario("flex_hibrido_2050_anual_p25")["flexibility"]["price_eur_mwh"])
        a2.axhline(ref, color=CRITICAL, lw=1.5, ls=":", label=f"{_num(ref)} €/MWh: precio usado en el híbrido")
    except FileNotFoundError:
        pass
    a2.set_title("2050: reducción de demanda (pago por MWh)", loc="left")
    a2.set_ylabel("€/MWh")

    for a in (a1, a2):
        a.set_xlabel("m: parte del ahorro que no se lleva el proveedor (%)")
        a.set_xlim(0, 80)
        a.set_ylim(bottom=0)
        _ejes_es(a, x=0, y=0)
        a.legend(loc="upper right", fontsize=7)
    _title(fig, "Precio techo de la flexibilidad y reparto del ahorro",
           "Pago = precio techo × (1 − m). El precio techo es el coste anual de la obra evitada; m lo decide "
           "la competencia entre proveedores. Criterio con Δ pérdidas.")
    fig.tight_layout()
    return _save(fig, "09_precio_corte")


# --------------------------------------------------------------------------- todas
def dibujar(all_runs: dict[str, dict], costs: pd.DataFrame) -> list[Path]:
    """Todas las figuras a partir de los resultados ya calculados (sin diagnóstico AC)."""
    # Alternativas que no se presentan (siguen en costes.csv): el caso plano, batería solo para la red,
    # no tiene modelo de negocio legal (la distribuidora no puede tenerla y un tercero no cobraría).
    all_runs = {y: {k: r for k, r in rr.items() if k not in OCULTAR} for y, rr in all_runs.items()}
    costs = costs[~costs.clave.isin(OCULTAR)]
    figs = [fig_curva_dia(all_runs)]
    for y, runs in all_runs.items():
        lim = runs["sin_actuar"]["sc"]["limits"]
        carga = lim["loading_max_percent"]
        figs += [fig_carga_max(y, runs, carga), fig_tensiones(y, runs, lim), fig_mapa_calor(y, runs, carga),
                 fig_potencia_trafos(y, runs), fig_carga_trafos(y, runs, carga), fig_tomas(y, runs),
                 fig_perdidas(y, runs)]
    figs.append(fig_costes(costs))
    figs.append(fig_precio_corte(_datos.RESULTS / "flexibilidad" / "precio_corte.csv"))
    return [f for f in figs if f is not None]
