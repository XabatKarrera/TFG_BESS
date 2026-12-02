#!/usr/bin/env bash
# Termina tanda_sens: curvas solo de los casos cuya curva es más vieja que sus sorteos, y resumen.
set -u
mapfile -t C < <(cut -d'|' -f1 logs/casos_sens.txt)
F=()
for c in "${C[@]}"; do
  [ results/articulo2/curva_fiabilidad_$c.csv -nt results/articulo2/${c}_sorteos.csv ] || F+=("$c")
done
echo "=== 2) curvas pendientes: ${#F[@]} $(date)"
[ ${#F[@]} -gt 0 ] && nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${F[@]}"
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
