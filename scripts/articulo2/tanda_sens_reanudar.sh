#!/usr/bin/env bash
# Artículo 2 · SEGAN · sensibilidades de la Tabla 4 con ventana year-specific (zona 1, n = 2000, dos carteras).
set -u
mkdir -p logs
T() {
  touch logs/casos_sens.txt
  if cut -d"|" -f2- logs/casos_sens.txt | grep -qxF -- "$*"; then echo "  (ya hecho: $*)"; return; fi
  nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@" || { echo "FALLO: $*"; return; }
  c=$(ls -t results/articulo2/tray2_*_sorteos.csv | head -n 1); c=$(basename "$c" _sorteos.csv)
  echo "$c|$*" >> logs/casos_sens.txt; echo "  -> $c"
}
O=(--n 2000 --dos-carteras --ventana-adaptable)
B=(--necesidad ac "${O[@]}")
echo "=== 1) trayectorias $(date)"
T --necesidad lineal "${O[@]}"
for d in 0 0.1 0.3; do T "${B[@]}" --delta $d; done
for o in 0.90 0.99; do T "${B[@]}" --objetivo-entrega $o; done
for r in 0 0.6; do T "${B[@]}" --rho-max $r; done
T "${B[@]}" --psi 1,2
for l in 0.8 0.6; do T "${B[@]}" --lambda-reserva $l; done
T "${B[@]}" --theta 1
echo "=== 2) curvas $(date)"
mapfile -t C < <(cut -d'|' -f1 logs/casos_sens.txt)
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${C[@]}"
echo "=== 3) resumen $(date)"
python - <<'PY'
import pandas as pd
d = "results/articulo2/"
filas = []
for linea in open("logs/casos_sens.txt"):
    c, opc = linea.rstrip("\n").split("|", 1)
    x = pd.read_csv(d + f"curva_fiabilidad_{c}.csv")
    x = x[(x.criterio_cobertura == "estricto") & (x.regla == "pay_as_bid") & (x.con_bateria == False)].set_index("p_min")
    f = {"caso": c, "opciones": opc.replace("--n 2000 --dos-carteras --ventana-adaptable", "").strip(), "T0": int(x.T0.iloc[0])}
    f.update({f"{p:.2f}": int(x.anios_aplazamiento.loc[p]) for p in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)})
    f["m_VAN_0.90"] = round(float(x.m_van_med.loc[0.90]), 3)
    filas.append(f)
print(pd.DataFrame(filas).to_string(index=False))
PY
echo "FIN $(date)"
