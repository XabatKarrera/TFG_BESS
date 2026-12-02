#!/usr/bin/env bash
# Artículo 2 · SEGAN · tanda «ws» (zona 2 con ventana base estándar), 30-11-2026.
set -u
mkdir -p logs
echo "=== 0) parche $(date)"
python scripts/articulo2/a2_parche_ventana_z2.py || { echo "ABORTO: parche"; exit 1; }
T() { nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@"; }
AGR=(--theta 1 --agrupar RES,VE --un-agregador)
B=(--zona z2 --necesidad ac --n 2000 --dos-carteras)
echo "=== 1) trayectorias $(date)"
T "${B[@]}" --ventana-adaptable
T "${B[@]}" --ventana-adaptable "${AGR[@]}"
T "${B[@]}"
echo "=== 2) curvas y G v2 $(date)"
C=(tray2_z2_2c_va_ws_ac_n2000 tray2_z2_2c_va_ws_ac_th1_agrresve_uno_n2000 tray2_z2_2c_ws_ac_n2000)
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${C[@]}"
nice -n 19 python scripts/articulo2/a2_plazo_fallo_v2.py --casos "${C[@]}" --costes 0,3,10,23
echo "=== 3) resumen $(date)"
python - <<'PY'
import pandas as pd
d = "results/articulo2/"
pd.set_option("display.width", 220)
for c in ["tray2_z2_2c_va_ws_ac_n2000", "tray2_z2_2c_va_ws_ac_th1_agrresve_uno_n2000", "tray2_z2_2c_ws_ac_n2000"]:
    print(f"\n######## {c}")
    try:
        print(pd.read_csv(d + f"ventana_{c[6:]}.csv").to_string(index=False))
    except FileNotFoundError:
        pass
    L = pd.read_csv(d + f"{c}_sorteos.csv")
    g = L[L.regla == "pay_as_bid"].groupby(["con_bateria", "anio"]).agg(
        p=("cubre", "mean"), p_est=("cubre_estricto", "mean"), m=("m", "median"), V=("V_mw", "median"),
        fuera=("n_eventos_fuera", lambda x: (x > 0).mean()))
    print(g.round(3).unstack(0).to_string())
    x = pd.read_csv(d + f"curva_fiabilidad_{c}.csv")
    x = x[x.criterio_cobertura == "estricto"]
    print("curva (años / m_VAN):")
    print(x.pivot_table(index="p_min", columns=["con_bateria", "regla"], values=["anios_aplazamiento", "m_van_med"]).round(3).to_string())
    p = pd.read_csv(d + f"plazo_fallo2_{c}_precio.csv")
    p = p[(p.regla == "pay_as_bid") & (p.coste_keur_mwh.isin([3, 23])) & (p.fijo_keur.isin([0, 10]))]
    print("precio de la fiabilidad (PAB):")
    print(p.pivot_table(index="p_min_conjunta", columns=["con_bateria", "coste_keur_mwh", "fijo_keur"],
                        values=["anios_aplazamiento", "precio_fiabilidad_keur"]).round(1).to_string())
PY
echo "FIN $(date)"
