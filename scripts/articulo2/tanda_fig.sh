#!/usr/bin/env bash
# Artículo 2 · SEGAN · θ = 2/3 y 3 semillas con ventana adaptable; curvas, V/F, figuras v5 y resumen gráfico.
set -u
T() { nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@"; }
B=(--necesidad ac --n 2000 --dos-carteras --ventana-adaptable)
echo "=== 1) trayectorias $(date)"
T "${B[@]}" --theta 0.667 --agrupar RES,VE --un-agregador
for s in 2027 2028 2029; do T "${B[@]}" --semilla $s; done
echo "=== 2) curvas $(date)"
C=(tray2_2c_va_ac_th0.667_agrresve_uno_n2000 tray2_2c_va_ac_s2027_n2000 tray2_2c_va_ac_s2028_n2000 tray2_2c_va_ac_s2029_n2000 tray2_2c_ac_n2000)
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${C[@]}"
echo "=== 3) V/F $(date)"
python scripts/articulo2/a2_vf.py
echo "=== 4) figuras $(date)"
python scripts/articulo2/a2_figuras.py
python scripts/articulo2/a2_graphical_abstract.py
echo "=== 5) resumen $(date)"
python - "${C[@]}" <<'PY'
import sys, pandas as pd
d = "results/articulo2/"; pd.set_option("display.width", 200)
for c in sys.argv[1:]:
    x = pd.read_csv(d + f"curva_fiabilidad_{c}.csv")
    x = x[(x.regla == "pay_as_bid") & (x.con_bateria == False)]
    print(f"\n{c} (PAB, sin batería; T0 = {sorted(x.T0.unique())}):")
    print(x.pivot_table(index="criterio_cobertura", columns="p_min", values="anios_aplazamiento").astype(int).to_string())
L = pd.read_csv(d + "tray2_2c_va_ac_th0.667_agrresve_uno_n2000_sorteos.csv")
print("\nθ = 2/3 (PAB): P(cubre) y m por año")
print(L[L.regla == "pay_as_bid"].groupby(["con_bateria", "anio"]).agg(p=("cubre", "mean"), m=("m", "median")).round(3).unstack(0).to_string())
PY
echo "FIN $(date)"
