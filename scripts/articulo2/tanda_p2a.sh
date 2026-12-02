#!/usr/bin/env bash
# Artículo 2 · SEGAN · tanda p2a (27-11-2026). Ejecutar desde la raíz del repo, con bess-research activado.
#   0) Diagnóstico para H: qué otras líneas de la CIGRE MV se congestionan en 2029–2040 (rápido).
#   1) J: caso central en AC con ψ ∈ [1, 2] (calibrado con el equilibrio de referencia, ψ_eq ≈ 1,7).
#   2) R2.1: agregador con la cota de reserva secreta, θ = 2/3.
#   3) F: incertidumbre de la demanda δ = 0,1 y 0,3 (el central es 0,2).
#   4) Objetivo de entrega 0,99 (el central es 0,95).
#   5) Curvas de fiabilidad de todos los casos nuevos.
set -u
mkdir -p logs
T() { nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@"; }

echo "=== 0) diagnóstico de líneas $(date)"
nice -n 19 python - <<'EOF'
import pandas as pd
from pathlib import Path
R = Path("results/comparacion_anual")
f = {2025: R/"2030_anual/base/lineas.csv", 2030: R/"2030_anual/sin_actuar/lineas.csv",
     2050: R/"2050_anual/sin_actuar/lineas.csv"}
mx = {a: pd.read_csv(p).groupby("nombre").carga_pct.max() for a, p in f.items()}
K = 0.9919
filas = []
for t in range(2029, 2041):
    a, b = (2025, 2030) if t <= 2030 else (2030, 2050)
    w = (t - a) / (b - a)
    filas.append(((mx[a] * (1 - w) + mx[b] * w) * K).rename(t))
tab = pd.concat(filas, axis=1)
print("Carga máxima lineal (%, ×K) por línea; solo las que pasan del 70 % antes de 2041")
print(tab[tab.max(axis=1) > 70].round(1).to_string())
print("\nNota: es el máximo interpolado de los máximos anuales (aproximado), no la serie horaria.")
EOF

echo "=== 1-4) trayectorias $(date)"
T --necesidad ac --psi 1,2
T --necesidad ac --theta 0.667 --agrupar RES,VE --un-agregador
T --necesidad ac --delta 0.1
T --necesidad ac --delta 0.3
T --necesidad ac --objetivo-entrega 0.99

echo "=== 5) curvas de fiabilidad $(date)"
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos \
  tray2_ac_psi1-2 tray2_ac_th0.667_agrresve_uno tray2_ac_d0.1 tray2_ac_d0.3 tray2_ac_obj0.99

echo "FIN $(date)"
