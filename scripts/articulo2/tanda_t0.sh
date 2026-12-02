#!/usr/bin/env bash
set -u
C=(tray2_2c_va_ac_n2000 tray2_2c_va_ac_th1_agrresve_uno_n2000 tray2_z2_2c_va_ws_ac_n2000 tray2_z2_2c_va_ws_ac_th1_agrresve_uno_n2000 tray2_z2_2c_ws_ac_n2000)
echo "=== curvas $(date)"
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${C[@]}"
echo "=== G v2 $(date)"
nice -n 19 python scripts/articulo2/a2_plazo_fallo_v2.py --casos "${C[@]}" --costes 0,3,10,23
echo "=== resumen $(date)"
python - "${C[@]}" <<'PY'
import sys, pandas as pd
d = "results/articulo2/"; pd.set_option("display.width", 220)
for c in sys.argv[1:]:
    x = pd.read_csv(d + f"curva_fiabilidad_{c}.csv")
    x = x[x.criterio_cobertura.isin(["estricto", "ventana"])]
    print(f"\n######## {c}  (T0 = {sorted(x.T0.unique())})")
    print(x.pivot_table(index="p_min", columns=["criterio_cobertura", "con_bateria", "regla"], values="anios_aplazamiento").astype(int).to_string())
    print("m_VAN (estricto, PAB):", x[(x.criterio_cobertura == "estricto") & (x.regla == "pay_as_bid")]
          .pivot_table(index="p_min", columns="con_bateria", values="m_van_med").round(3).to_dict())
    p = pd.read_csv(d + f"plazo_fallo2_{c}_precio.csv")
    p = p[(p.regla == "pay_as_bid") & (p.coste_keur_mwh == 3) & (p.fijo_keur == 10)]
    print("precio (PAB, c = 3, K_f = 10):")
    print(p.pivot_table(index="p_min_conjunta", columns="con_bateria", values=["T0", "anios_aplazamiento", "beneficio_med_keur", "precio_fiabilidad_keur"]).round(1).to_string())
PY
echo "FIN $(date)"
