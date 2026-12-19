#!/usr/bin/env bash
# Artículo 2 · SEGAN · tanda p3 (30-11-2026): cierre de las simulaciones.
#   0) parche p3 (dos carteras, m_VAN y G v2 desde la primera necesidad)
#   1) 4 casos con 2000 sorteos y dos carteras: zona 1 y 2, central y agregador θ = 1
#   2) curvas y G v2 (casos nuevos + centrales de antes, que G v2 ya mide bien)
#   3) V/F por zona y año
set -u
mkdir -p logs
echo "=== 0) parche $(date)"
python scripts/articulo2/a2_parche_p3.py || { echo "ABORTO: parche"; exit 1; }

T() { nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@"; }
AGR=(--theta 1 --agrupar RES,VE --un-agregador)
echo "=== 1) trayectorias $(date)"
T --necesidad ac --n 2000 --dos-carteras
T --necesidad ac "${AGR[@]}" --n 2000 --dos-carteras
T --zona z2 --necesidad ac --n 2000 --dos-carteras
T --zona z2 --necesidad ac "${AGR[@]}" --n 2000 --dos-carteras

echo "=== 2) curvas y G v2 $(date)"
C=(tray2_2c_ac_n2000 tray2_2c_ac_th1_agrresve_uno_n2000 tray2_z2_2c_ac_n2000 tray2_z2_2c_ac_th1_agrresve_uno_n2000)
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${C[@]}"
nice -n 19 python scripts/articulo2/a2_plazo_fallo_v2.py --casos "${C[@]}" tray2_ac_n2000 tray2_z2_ac_n2000
python - <<'EOF'
import pandas as pd
d = "results/articulo2/"
pd.set_option("display.width", 220)
for c in ["tray2_2c_ac_n2000", "tray2_2c_ac_th1_agrresve_uno_n2000", "tray2_z2_2c_ac_n2000", "tray2_z2_2c_ac_th1_agrresve_uno_n2000"]:
    x = pd.read_csv(d + f"curva_fiabilidad_{c}.csv")
    x = x[x.criterio_cobertura == "estricto"]
    print(f"\n### curva (estricto), {c}: años / m_VAN por batería y regla")
    print(x.pivot_table(index="p_min", columns=["con_bateria", "regla"], values=["anios_aplazamiento", "m_van_med"]).round(3).to_string())
    p = pd.read_csv(d + f"plazo_fallo2_{c}_precio.csv")
    p = p[(p.regla == "pay_as_bid") & (p.coste_keur_mwh == 3) & (p.fijo_keur == 10)]
    print(f"### precio de la fiabilidad, {c}, PAB, c = 3, K_f = 10")
    print(p.pivot_table(index="p_min_conjunta", columns="con_bateria",
                        values=["anios_aplazamiento", "beneficio_med_keur", "precio_fiabilidad_keur"]).round(1).to_string())
EOF

echo "=== 3) V/F $(date)"
nice -n 19 python scripts/articulo2/a2_vf.py
echo "FIN $(date)"
