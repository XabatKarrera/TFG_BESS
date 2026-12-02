"""Aplazamiento frente a la referencia sin mercado con el mismo p: T0(p) = último año con P(sin necesidad hasta t) >= p."""
import pandas as pd
d = "results/articulo2/"
pd.set_option("display.width", 200)
CASOS = ["tray2_2c_va_ac_n2000", "tray2_2c_va_ac_th1_agrresve_uno_n2000", "tray2_z2_2c_va_ws_ac_n2000",
         "tray2_z2_2c_va_ws_ac_th1_agrresve_uno_n2000", "tray2_z2_2c_ws_ac_n2000"]
PS = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
def ultimo(serie, p):
    ok = (serie >= p).cumprod().astype(bool)
    return int(serie.index[ok.values].max()) if ok.any() else int(serie.index.min()) - 1
for c in CASOS:
    L = pd.read_csv(d + f"{c}_sorteos.csv", usecols=["anio", "sorteo", "con_bateria", "regla", "V_mw", "cubre", "cubre_estricto"])
    v = L[(L.regla == "pay_as_bid") & (L.con_bateria == False)].pivot(index="sorteo", columns="anio", values="V_mw").fillna(0) > 1e-6
    sin = (~v.cummax(axis=1)).mean()
    print(f"\n######## {c}\nP(sin necesidad hasta t):", " ".join(f"{t}:{x:.3f}" for t, x in sin.items()))
    filas = []
    for (cb, rg), g in L.groupby(["con_bateria", "regla"]):
        pc = g.groupby("anio").cubre.mean(); pe = g.groupby("anio").cubre_estricto.mean()
        for p in PS:
            T0 = ultimo(sin, p)
            filas.append({"bat": cb, "regla": rg, "p": p, "T0": T0, "T_ok": ultimo(pc, p), "T_est": ultimo(pe, p),
                          "apl_ok": ultimo(pc, p) - T0, "apl_est": ultimo(pe, p) - T0})
    r = pd.DataFrame(filas)
    print(r.pivot_table(index="p", columns=["bat", "regla"], values=["T0", "apl_ok", "apl_est"]).astype(int).to_string())
