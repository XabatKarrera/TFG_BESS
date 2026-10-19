"""Comparación: figuras 01-08."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import offset_copy

from .. import plotting  # noqa: F401  (estilo común de las figuras)
from ..config import PROJECT_ROOT, load_scenario
from ..costes import annualized_cost
from ..diagnostico import diagnose
from ..network import build_profiles
from ..plotting import INK, INK2
from .datos import ARBITRAGE, BATTERIES, COLOR, CRITICAL, LABEL, STYLE, WIDTH, XLABEL
from .valoracion import periodo
from . import datos as _datos


# --------------------------------------------------------------------------- figuras
def _save(fig, name: str) -> Path:
    path = _datos.OUT / "figuras" / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path


def _header(fig, points: float):
    return offset_copy(fig.transFigure, fig=fig, x=0, y=points, units="points")


def _title(fig, text: str, sub: str | None = None) -> None:
    """Título y subtítulo por encima del área de la figura (sin solaparse con los paneles)."""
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


def _scenario_legend(ax, keys, loc="best"):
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


def fig_curva_dia(all_runs: dict[str, dict]) -> Path:
    """1. Curva del día: demanda por categoría + VE (apiladas), FV y potencia en la subestación."""
    first = all_runs[next(iter(all_runs))]
    # (título, escenario, baterías, escenario que fija el día de punta con el año completo)
    panels = [("Base (hoy)", first["base"], {}, first["sin_actuar"])]
    panels += [(f"{y.split('_')[0]} sin actuar", r["sin_actuar"],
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
                    label=f"Subestación: {LABEL[k].lower()}")
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_title(title, loc="left")
        ax.set_ylabel("MW")
    axes[0].legend(loc="upper left", ncols=3)
    if len(axes) > 1:
        axes[1].legend(loc="upper left", ncols=3)
    axes[-1].set_xlabel("Hora")
    axes[-1].set_xticks(range(0, 24, 2))
    _title(fig, f"Curva del día{' de punta' if anual else ''}: demanda, FV y potencia en la subestación",
           "Demanda por categoría y VE apiladas; potencia neta en la subestación (negativa = flujo inverso)")
    fig.tight_layout()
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
    _limit(ax, limit, f"Límite {limit:g} %", axis="x")
    ax.set_yticks(y, data.index)
    ax.set_xlabel(f"Carga máxima del {periodo(runs)} (%)")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", ncols=2)
    _title(fig, f"{year}: carga máxima por elemento",
           f"Líneas y trafos con carga máxima ≥ {min_show:g} % en algún escenario")
    fig.tight_layout()
    return _save(fig, f"02_carga_max_{year}")


def fig_tensiones(year: str, runs: dict, lim: dict) -> Path:
    """3. Tensión mínima y máxima del periodo simulado en cada nudo de MT, con la banda admisible."""
    keys = list(runs)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.axhspan(lim["v_min_pu"], lim["v_max_pu"], color="#f0efec", zorder=0)
    nodes = sorted(runs[keys[0]]["tables"]["nudos"].nudo.unique())
    x = np.arange(len(nodes))
    for i, k in enumerate(keys):
        g = runs[k]["tables"]["nudos"].groupby("nudo").vm_pu
        lo, hi = g.min().reindex(nodes).to_numpy(), g.max().reindex(nodes).to_numpy()
        xi = x + (i - (len(keys) - 1) / 2) * 0.18
        ax.vlines(xi, lo, hi, color=COLOR[k], lw=2.2, label=LABEL[k], linestyles=STYLE[k])
        ax.scatter(np.r_[xi, xi], np.r_[lo, hi], s=12, color=COLOR[k], zorder=3, edgecolor="white", linewidth=0.5)
    for v, lab in ((lim["v_min_pu"], f"{lim['v_min_pu']} p.u."), (lim["v_max_pu"], f"{lim['v_max_pu']} p.u.")):
        _limit(ax, v, lab)
    ax.set_xticks(x, [str(b) for b in nodes])
    ax.set_xlabel("Nudo de MT")
    ax.set_ylabel("Tensión (p.u.)")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncols=min(len(keys), 4))
    _title(fig, f"{year}: rango de tensión por nudo en el {periodo(runs)}",
           f"Cada barra va de la tensión mínima a la máxima {'del año' if periodo(runs) == 'año' else 'de las 24 h'}; banda gris = límites ±7 %")
    fig.tight_layout()
    return _save(fig, f"03_tensiones_{year}")


# ---------------------------------------------- versiones de las figuras con el año completo
_MES_DIA = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]   # primer día de cada mes (2025)
_MES_TXT = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _eje_meses(ax, por_hora: bool = False):
    """Marcas del eje x en el primer día de cada mes (x en días, o en horas si por_hora)."""
    f = 24 if por_hora else 1
    ax.set_xticks([d * f for d in _MES_DIA], _MES_TXT)


def _mapa_calor_anual(year: str, runs: dict, limit: float, min_show: float) -> Path:
    """4 (año completo). Carga máxima diaria por elemento; en rojo los días con sobrecarga."""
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
    vmax = max(np.nanmax(m.loc[order].to_numpy()) for m in mats.values())
    cmap = plt.matplotlib.colors.LinearSegmentedColormap.from_list(
        "azul", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
    rojo = plt.matplotlib.colors.ListedColormap([CRITICAL])
    fig, axes = plt.subplots(len(keys), 1, figsize=(8.5, 1.0 + 0.32 * len(order) * len(keys)), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, k in zip(axes, keys):
        m = mats[k].loc[order].to_numpy()
        im = ax.imshow(m, aspect="auto", cmap=cmap, vmin=0, vmax=vmax, interpolation="nearest")
        ax.imshow(np.ma.masked_where(~(m > limit), np.ones_like(m)), aspect="auto", cmap=rojo,
                  vmin=0, vmax=1, interpolation="nearest")
        ax.set_yticks(range(len(order)), order, fontsize=7)
        ax.set_title(LABEL[k], loc="left", fontsize=10)
        ax.grid(False)
    _eje_meses(axes[-1])
    axes[-1].set_xlabel("Día del año")
    cb = fig.colorbar(im, ax=axes, shrink=0.6, pad=0.02)
    cb.set_label("Carga máxima del día (%)")
    cb.ax.axhline(limit, color=CRITICAL, lw=1.5)
    fig.legend(handles=[Patch(color=CRITICAL, label=f"Día con alguna hora > {limit:g} %")],
               loc="lower right", bbox_to_anchor=(0.99, 1.0), bbox_transform=_header(fig, 4))
    _title(fig, f"{year}: carga máxima diaria por elemento",
           f"Elementos con carga ≥ {min_show:g} % en algún escenario; rojo = día con sobrecarga")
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
    axes[-1].set_xlabel("Horas del año, ordenadas de mayor a menor potencia")
    _scenario_legend(axes[0], keys)
    _title(fig, f"{year}: monótona de potencia en los trafos",
           "P en el lado de AT ordenada de mayor a menor; por debajo de 0 la red de MT exporta hacia AT")
    fig.tight_layout()
    return _save(fig, f"05_potencia_trafos_{year}")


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
        ax.grid(axis="x", visible=False)
    axes[-1].set_xticks(pos)
    axes[-1].set_xlabel("Posición de la toma")
    _scenario_legend(axes[0], keys)
    _title(fig, f"{year}: horas en cada posición de la toma",
           "Horas del año en cada posición del cambiador (topes ±9)")
    fig.tight_layout()
    return _save(fig, f"06_tomas_{year}")


def _perdidas_anual(year: str, runs: dict) -> Path:
    """7 (año completo). Energía perdida cada día en líneas y trafos."""
    fig, ax = plt.subplots(figsize=(8, 3.6))
    handles = []
    for k, r in runs.items():
        h = r["tables"]["horas"]
        dt = r["sc"]["time"]["timestep_hours"]
        e = (h.perdidas_mw * dt).groupby(h.hora // 24).sum()
        ax.plot(e.index, e.to_numpy(), color=COLOR[k], ls=STYLE[k], lw=min(WIDTH[k], 2.5),
                zorder=1 if k == "sin_actuar" else 2, alpha=0.55 if k == "sin_actuar" else 1)
        handles.append(Line2D([], [], color=COLOR[k], ls=STYLE[k], lw=WIDTH[k],
                              label=f"{LABEL[k]}: {h.perdidas_mw.sum() * dt:.0f} MWh/año"))
    ax.legend(handles=handles, loc="upper center", ncols=2)
    _eje_meses(ax)
    ax.set_xlabel("Día del año")
    ax.set_ylabel("MWh/día")
    ax.set_ylim(bottom=0)
    _title(fig, f"{year}: pérdidas en líneas y trafos", "Energía perdida cada día; total del año en la leyenda")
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
        ax.set_yticks(range(len(order)), order, fontsize=7)
        ax.set_title(LABEL[k], loc="left", fontsize=10)
        ax.grid(False)
    np.atleast_1d(axes)[-1].set_xticks(range(0, 24, 2))
    np.atleast_1d(axes)[-1].set_xlabel("Hora")
    cb = fig.colorbar(im, ax=axes, shrink=0.6, pad=0.02)
    cb.set_label("Carga (%)")
    cb.ax.axhline(limit, color=CRITICAL, lw=1.5)
    fig.legend(handles=[Patch(fill=False, ec=CRITICAL, lw=1.4, label=f"> {limit:g} % (sobrecarga)")],
               loc="lower right", bbox_to_anchor=(0.99, 1.0), bbox_transform=_header(fig, 4))
    _title(fig, f"{year}: carga por hora y elemento",
           f"Elementos con carga ≥ {min_show:g} % en algún escenario; recuadro rojo = por encima del límite")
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
    _scenario_legend(np.atleast_1d(axes)[0], keys, loc="lower left")
    _title(fig, f"{year}: {title}", sub)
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
                              label=f"{LABEL[k]}: {h.perdidas_mw.sum() * dt:.2f} MWh/{periodo(runs)}"))
    ax.legend(handles=handles, loc="upper left", ncols=2)
    ax.set_xlabel("Hora")
    ax.set_ylabel("MW")
    ax.set_xticks(range(0, 24, 2))
    _title(fig, f"{year}: pérdidas en líneas y trafos", f"Potencia de pérdidas por hora; total del {periodo(runs)} en la leyenda")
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
                ax.annotate("No factible:\nquedan sobrecargas\n(" + f"{r.coste_anual_red_eur_anio / 1e3:,.0f}".replace(",", ".")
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
            ax.annotate(f"{total:,.0f}".replace(",", "."), (x[i], up), xytext=(0, 5),
                        textcoords="offset points", ha="center", va="bottom", fontsize=9,
                        fontweight="bold", color=INK)
            if r.clave in ARBITRAGE:
                ax.scatter(x[i], arb, marker="D", s=46, facecolor="white", edgecolor=INK, lw=1.4, zorder=4)
                ax.annotate(f"neto:\n{arb:,.0f}".replace(",", "."), (x[i] + 0.21, arb), xytext=(4, 0),
                            textcoords="offset points", ha="left", va="center", fontsize=7, color=INK2)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xticks(x, [XLABEL.get(r.clave, r.alternativa) for r in dy.itertuples()])
        ax.set_xlim(-0.6, len(dy) - 0.05)
        ax.set_title(y.split("_")[0], loc="left")
        ax.yaxis.set_major_formatter(plt.matplotlib.ticker.FuncFormatter(
            lambda v, _: f"{v:,.0f}".replace(",", ".")))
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
           f"Coste para el operador de red; FRC al {rate:.2f} %".replace(".", ",")
           + ": red 40 años, baterías 15 años; año completo simulado. Rombo negro = suma de las barras (el ahorro de pérdidas resta). Mismo eje en los dos años")
    for t in fig.texts:          # subir título y subtítulo por encima de la leyenda
        t.set_transform(t.get_transform() + plt.matplotlib.transforms.ScaledTranslation(0, 46 / 72, fig.dpi_scale_trans))
    fig.tight_layout()
    return _save(fig, "08_costes")
