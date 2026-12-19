"""Artículo 2 · subasta local de disponibilidad de 2030 (pay-as-bid frente a precio uniforme).

La distribuidora necesita V MW firmes en la ventana (V = necesidad máx. a 80 % AC). Cada proveedor i
oferta un bloque: volumen q_i (MW), precio b_i (k€/MW·año) y fiabilidad f_i (el volumen firme que
cuenta es f_i·q_i). Bloques divisibles (reducción de demanda) o indivisibles (batería: su coste es casi
todo fijo). Precio de reserva por MW firme: R = techo / V.

Cierre: mínimo coste de cubrir V con ofertas b_i ≤ R (enumera los subconjuntos de bloques indivisibles
y rellena con los divisibles por orden de mérito). Si no se puede, la distribuidora refuerza.
    pay-as-bid : cada aceptado cobra su oferta por el volumen aceptado.
    uniforme   : todos cobran el precio del último bloque aceptado (el marginal) por su volumen firme.
Salidas: pago total, m = 1 − pago/techo, beneficio de cada proveedor (pago − coste) y oferentes
pivotales (sin ellos no se cubre V; RSI_i = firme de los demás / V < 1).

Comportamiento estratégico básico (opcional, --markup): en pay-as-bid los no pivotales ofertan
coste·(1+μ) y los pivotales ofertan R (precio de reserva). En uniforme se oferta el coste.

PARÁMETROS PROVISIONALES: todo lo marcado [PENDIENTE] se sustituirá por las fuentes de
claude/articulo2_fuentes_pendientes_2026-11-16.md. Las cifras que salgan son de prueba.

Ligero (segundos). Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_subasta.py
    nice -n 19 python scripts/articulo2/a2_subasta.py --markup 0.3
"""
from __future__ import annotations

import argparse
import itertools
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- parámetros
TECHO_KEUR = 46.1                      # techo estático 2030 tras la poda del refuerzo (Art. 1, commit 52cc92d; antes 75,46)
NECESIDAD = Path("results/articulo2/necesidad_red_2030.csv")
PROVEEDORES = Path("results/articulo2/proveedores_2030.csv")
CURVA_BAT = Path("results/articulo2/curva_oferta_bateria.csv")
SALIDA = Path("results/articulo2/subasta_2030_provisional.csv")
SALIDA_N = Path("results/articulo2/subasta_2030_liquidez_provisional.csv")
HORAS_VENTANA = 198

BAT = {"tasa": 0.10, "modo": "ventana", "x": 1.0, "captura": 85, "fiabilidad": 1.0}
SRAD_EUR_MW_H = 42.62                  # SRAD 2.º semestre de 2026 (REE): disponibilidad
IPC_2015_2025 = 1.281                  # INE, dic-2015 → dic-2025 (el mismo factor que el Artículo 1)
# Gils (2016), Applied Energy 162:401-415, Tabla 9 (€ ≈ 2015): inversión específica, O&M fijo 3 %/año,
# coste variable; 6 % y 20 años. HVAC-ComInd (climatización, ventilación y frío comercial) y HeatingAC-Res.
GILS = {"CI": {"inv_keur_mw": 10.0, "om": 0.03, "var_eur_mwh": 5.0},
        "RES": {"inv_keur_mw": 250.0, "om": 0.03, "var_eur_mwh": 10.0}}
GILS_TASA, GILS_VIDA = 0.06, 20
# Fracción reducible a las 20 h de invierno (potencial social). Comercial: Gils (2014) Tabla 6 (cuota de
# la demanda terciaria) × Gils (2016) Tabla 6 (participación): ventilación 12,6 %×30 % + frío en comercios
# 6,5 %×60 % + cámaras 0,9 %×70 % + hostelería 1,3 %×30 % + bombeo de agua 3 %×90 % ≈ 11 %. Rango
# 5–25 % (25 % ≈ potencial teórico). Residencial: [PENDIENTE] (Gils 2014, Tabla 7: frigoríficos ×80 %).
COSTE_DR = "srad"                      # "srad" (precio de mercado: cota superior) | "gils" (coste: cota inferior)
CI = {"fraccion": 0.11, "precio_eur_mw_h": SRAD_EUR_MW_H, "fiabilidad": 0.90}
# Residencial (estimación propia con datos de Gils 2014, Tablas 5 y 7 para España, y Gils 2016, Tabla 6):
# frigorífico 40 W×80 % + congelador 45 %·40 W×80 % + bomba de circulación 35 %·100 W×90 % + termo eléctrico
# 36 %·2 kW·195 h/año ×2 en punta ×100 % + lavado ≈ 116 W/hogar a las 20 h de invierno; hogares aguas abajo =
# 14 065 MWh/año / 3,487 MWh/hogar (IDAE, D-ficha) = 4034 → 0,76 kW/hogar → ≈ 15 % (Gils: «optimista»).
RES = {"fraccion": 0.10, "precio_eur_mw_h": 2 * SRAD_EUR_MW_H, "fiabilidad": 0.90}  # NGED 2024/25 hogares 100 %; FUSION 82 %   # rango 5–15 %


def coste_gils_keur_mw(tipo: str, horas_util: int) -> float:
    g = GILS[tipo]
    fr = GILS_TASA * (1 + GILS_TASA) ** GILS_VIDA / ((1 + GILS_TASA) ** GILS_VIDA - 1)
    return (g["inv_keur_mw"] * (fr + g["om"]) + g["var_eur_mwh"] * horas_util / 1e3) * IPC_2015_2025
# VE (agregador de la recarga libre en casa). Fuentes: Hu (Pingfan) et al. 2025, ERL 20 124067
# (programa real en California: 10 % de inscripción con 40 $/mes; encuesta: 51 % con 50 $ de alta
# + 2 $/mes); BCE 2025: 1,1300 $/€; D4: 2250 kWh/año por VE; 2.0TD 2026: punta − valle regulado ≈ 94,3 €/MWh.
USD_POR_EUR = 1.1300
KWH_ANIO_VE = 2250.0
VE_CASOS = {
    "central":   {"participacion": 0.10, "usd_anio_por_ve": 40 * 12, "fiabilidad": 0.90},
    "optimista": {"participacion": 0.51, "usd_anio_por_ve": 2 * 12 + 50 / 5, "fiabilidad": 0.90},  # alta repartida en 5 años [PENDIENTE]
}
ACTIVACION_VE_EUR_MWH = 94.3          # cota inferior por preferencia revelada (peajes + cargos 2.0TD 2026)


@dataclass(frozen=True)
class Oferta:
    id: str
    tipo: str
    q_mw: float           # volumen ofertado
    coste_keur_mw: float  # coste real del proveedor (k€/MW·año de volumen)
    oferta_keur_mw: float  # precio ofertado (k€/MW·año)
    fiabilidad: float
    divisible: bool

    @property
    def firme(self) -> float:
        return self.q_mw * self.fiabilidad


def ofertas_2030(caso_ve: str = "central") -> tuple[list[Oferta], float]:
    nd = pd.read_csv(NECESIDAD)
    V = float(nd.need_mw.max())
    horas_util = int((nd.need_mw > 0).sum())          # horas de utilización al año (activaciones)
    pv = pd.read_csv(PROVEEDORES)
    k = HORAS_VENTANA / 1e3                         # €/MW·h → k€/MW·año
    out: list[Oferta] = []
    for r in pv.itertuples():
        p = float(r.p_min_H_mw)
        if p <= 1e-6:
            continue
        if r.categoria == "comercial_industrial":
            c = coste_gils_keur_mw("CI", horas_util) if COSTE_DR == "gils" else CI["precio_eur_mw_h"] * k
            q, f, t = CI["fraccion"] * p, CI["fiabilidad"], "CI"
        elif r.categoria == "residencial":
            c = coste_gils_keur_mw("RES", horas_util) if COSTE_DR == "gils" else RES["precio_eur_mw_h"] * k
            q, f, t = RES["fraccion"] * p, RES["fiabilidad"], "RES"
        else:
            continue
        out.append(Oferta(f"{t}{r.bus}", t, q, c, c, f, True))
    ve = pv[pv.categoria == "ve_hogar_libre"]
    VE = VE_CASOS[caso_ve]
    n_ve = float(ve.energia_anual_mwh.sum()) * 1e3 / KWH_ANIO_VE
    q_ve = VE["participacion"] * float(ve.p_min_H_mw.sum())
    if q_ve > 1e-6:   # un agregador para todo el VE aguas abajo
        capt = VE["participacion"] * n_ve * VE["usd_anio_por_ve"] / USD_POR_EUR / 1e3       # k€/año
        act = ACTIVACION_VE_EUR_MWH * q_ve * horas_util / 1e3                               # k€/año
        c = (capt + act) / q_ve
        print(f"VE ({caso_ve}): {n_ve:.0f} VE libres aguas abajo, inscritos {VE['participacion']:.0%} → "
              f"{q_ve:.4f} MW; captación {capt:.2f} + activación {act:.3f} k€/año = {c:.0f} k€/MW·año")
        out.append(Oferta("VE_agregado", "VE", q_ve, c, c, VE["fiabilidad"], True))
    cb = pd.read_csv(CURVA_BAT)
    m = (cb.modo == BAT["modo"]) & np.isclose(cb.tasa_tercero, BAT["tasa"]) & np.isclose(cb.x, BAT["x"])
    if m.sum() == 1:
        rb = cb[m].iloc[0]
        tot = float(rb[f"oferta_cap{BAT['captura']}_keur"])
        out.append(Oferta("BAT_tercero", "BAT", float(rb.compromiso_mw), tot / rb.compromiso_mw,
                          tot / rb.compromiso_mw, BAT["fiabilidad"], False))
    else:
        print(f"AVISO: no encuentro la batería {BAT} en {CURVA_BAT}; la subasta va sin batería")
    return out, V


def util(o: Oferta, V: float) -> float:
    """MW firmes que le sirven a la distribuidora (un bloque indivisible mayor que V solo vale V)."""
    return o.firme if o.divisible else min(o.firme, V)


def precio_firme(o: Oferta, V: float) -> float:
    """Precio de la oferta por MW firme útil (k€/MW·año): es lo que se compara con la reserva R."""
    return o.oferta_keur_mw * o.q_mw / util(o, V)


def cierre(of: list[Oferta], V: float, R: float) -> dict | None:
    """Mínimo coste (según ofertas) de cubrir V firmes con ofertas ≤ R por MW firme. None si no se puede."""
    elig = [o for o in of if precio_firme(o, V) <= R * (1 + 1e-9)]
    ind = [o for o in elig if not o.divisible]
    div = sorted([o for o in elig if o.divisible], key=lambda o: o.oferta_keur_mw / o.fiabilidad)
    mejor = None
    for k in range(len(ind) + 1):
        for S in itertools.combinations(ind, k):
            acept = {o.id: 1.0 for o in S}
            firme = sum(o.firme for o in S)
            coste = sum(o.oferta_keur_mw * o.q_mw for o in S)
            for o in div:
                if firme >= V - 1e-12:
                    break
                fr = min(1.0, (V - firme) / o.firme)
                acept[o.id] = fr
                firme += fr * o.firme
                coste += fr * o.q_mw * o.oferta_keur_mw
            if firme >= V - 1e-9 and (mejor is None or coste < mejor["coste_ofertas"] - 1e-12):
                mejor = {"acept": acept, "coste_ofertas": coste, "firme": firme}
    return mejor


def liquidar(of: list[Oferta], V: float, techo: float, regla: str) -> dict:
    R = techo / V
    sol = cierre(of, V, R)
    if sol is None:
        return {"regla": regla, "resuelve": False, "pago_keur": np.nan, "m": np.nan}
    by = {o.id: o for o in of}
    acc = {i: a for i, a in sol["acept"].items() if a > 1e-9}
    if regla == "pay_as_bid":
        pago = {i: a * by[i].q_mw * by[i].oferta_keur_mw for i, a in acc.items()}
    else:  # uniforme: precio del marginal por MW firme, aplicado al firme aceptado de cada uno
        p_marg = max(precio_firme(by[i], V) for i in acc)
        pago = {i: a * util(by[i], V) * p_marg for i, a in acc.items()}
    p_marg_firme = max(precio_firme(by[i], V) for i in acc)   # precio del último aceptado (k€/MW firme·año)
    total = sum(pago.values())
    firme_tot = sum(o.firme for o in of)
    piv = [o.id for o in of if firme_tot - o.firme < V - 1e-9]
    return {"regla": regla, "resuelve": True, "pago_keur": total, "m": 1 - total / techo, "p_marg": p_marg_firme,
            "aceptados": ";".join(f"{i}:{a:.2f}" for i, a in acc.items()),
            "beneficio_keur": ";".join(f"{i}:{pago[i] - a * by[i].q_mw * by[i].coste_keur_mw:.2f}"
                                        for i, a in acc.items()),
            "pivotales": ";".join(piv), "RSI_min": min((firme_tot - o.firme) / V for o in of)}


def estrategico(of: list[Oferta], V: float, R: float, mu: float) -> list[Oferta]:
    """Pivotal: oferta R por MW firme útil (se queda todo el margen). Resto: coste·(1+μ), sin pasar de R."""
    firme_tot = sum(o.firme for o in of)
    out = []
    for o in of:
        tope = R * util(o, V) / o.q_mw                       # oferta por MW de q equivalente a R por MW firme
        b = tope if firme_tot - o.firme < V - 1e-9 else min(tope, o.coste_keur_mw * (1 + mu))
        out.append(replace(o, oferta_keur_mw=b))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ve", choices=list(VE_CASOS), default="central")
    ap.add_argument("--coste-dr", choices=["srad", "gils"], default="srad")
    ap.add_argument("--fraccion-ci", type=float, default=CI["fraccion"])
    ap.add_argument("--markup", type=float, default=0.0, help="margen μ de los no pivotales (ofertas estratégicas)")
    args = ap.parse_args()
    global COSTE_DR
    COSTE_DR = args.coste_dr
    CI["fraccion"] = args.fraccion_ci
    of, V = ofertas_2030(args.ve)
    print(f"Coste de la demanda: {COSTE_DR} · fracción CI {CI['fraccion']:.0%}")
    R = TECHO_KEUR / V
    print(f"V = {V:.3f} MW firmes · techo {TECHO_KEUR:.1f} k€/año → reserva R = {R:.0f} k€/MW·año")
    print(pd.DataFrame([{**o.__dict__, "firme": o.firme} for o in of]).round(3).to_string(index=False))

    filas = []
    for regla in ("pay_as_bid", "uniforme"):
        ofr = estrategico(of, V, R, args.markup) if (regla == "pay_as_bid" and args.markup > 0) else of
        filas.append({"escenario": "todos", "markup": args.markup if regla == "pay_as_bid" else 0.0,
                      **liquidar(ofr, V, TECHO_KEUR, regla)})
    sin_bat = [o for o in of if o.tipo != "BAT"]
    for regla in ("pay_as_bid", "uniforme"):
        filas.append({"escenario": "sin_bateria", "markup": 0.0, **liquidar(sin_bat, V, TECHO_KEUR, regla)})
    out = pd.DataFrame(filas)

    # liquidez: se añaden los proveedores de demanda de mayor a menor volumen firme, con y sin batería
    dr = sorted(sin_bat, key=lambda o: -o.firme)
    bat = [o for o in of if o.tipo == "BAT"]
    liq = []
    for con_bat in (False, True):
        for n in range(1, len(dr) + 1):
            sub = dr[:n] + (bat if con_bat else [])
            for estr in (False, True):   # True: los pivotales ofertan R y el resto coste·(1+μ)
                ofr = estrategico(sub, V, R, args.markup) if estr else sub
                for regla in ("pay_as_bid", "uniforme"):
                    r = liquidar(ofr, V, TECHO_KEUR, regla)
                    liq.append({"con_bateria": con_bat, "N_demanda": n, "estrategico": estr, "regla": regla,
                                "resuelve": r["resuelve"], "pago_keur": r["pago_keur"], "m": r["m"],
                                "pivotales": r.get("pivotales", "")})
    liq = pd.DataFrame(liq)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    out.round(4).to_csv(SALIDA, index=False)
    liq.round(4).to_csv(SALIDA_N, index=False)

    pd.set_option("display.width", 220, "display.max_colwidth", 80)
    print("\nCierre [PROVISIONAL]:")
    print(out[["escenario", "regla", "markup", "resuelve", "pago_keur", "m", "aceptados", "pivotales"]]
          .round(3).to_string(index=False))
    for estr in (False, True):
        piv = liq[liq.estrategico == estr].pivot_table(index="N_demanda", columns=["con_bateria", "regla"],
                                                        values="m", dropna=False).round(3)
        npiv = liq[(liq.estrategico == estr) & (liq.regla == "uniforme")].groupby(["N_demanda", "con_bateria"]) \
            .pivotales.first().map(lambda t: len([x for x in str(t).split(";") if x and x != "nan"])).unstack()
        piv[("n_pivotales", "sin_bat")] = npiv[False]
        piv[("n_pivotales", "con_bat")] = npiv[True]
        tit = "ofertas estratégicas (pivotales = R)" if estr else "ofertas a coste"
        print(f"\nm frente a N, {tit} (NaN = no se cubre V) [PROVISIONAL]:")
        print(piv.to_string())
    print(f"\nEscrito {SALIDA} y {SALIDA_N}")


if __name__ == "__main__":
    if not NECESIDAD.exists() or not PROVEEDORES.exists():
        sys.exit("Faltan necesidad_red_2030.csv o proveedores_2030.csv: ejecuta antes los scripts anteriores")
    main()
