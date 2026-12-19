#!/usr/bin/env bash
# Artículo 2 · SEGAN · Fase 8: sensibilidades R1-1 (ε de la ventana) y R2-1 (escalado de costes).
# Reanudable: salta las trayectorias cuyo _sorteos.csv ya existe y las curvas ya al día.
set -u
mkdir -p logs
R=results/articulo2
O=(--necesidad ac --n 2000 --dos-carteras --ventana-adaptable)
CASOS=(
  "tray2_2c_va_vw0.5_ac_n2000|--ventana-eps 0.5"
  "tray2_2c_va_vw0_ac_n2000|--ventana-eps 0"
  "tray2_z2_2c_va_ws_vw0.5_ac_n2000|--zona z2 --ventana-eps 0.5"
  "tray2_z2_2c_va_ws_vw0_ac_n2000|--zona z2 --ventana-eps 0"
  "tray2_2c_va_cn_ac_n2000|--escala-costes ninguno"
  "tray2_2c_va_ct_ac_n2000|--escala-costes todos"
)
printf '%s\n' "${CASOS[@]}" > logs/casos_f8_fin.txt

echo "=== 1) trayectorias $(date)"
for l in "${CASOS[@]}"; do
  c=${l%%|*}; args=${l#*|}
  if [ -f "$R/${c}_sorteos.csv" ]; then echo "  ya hecho: $c"; continue; fi
  echo "  -> $c  ($(date +%H:%M))"
  # shellcheck disable=SC2086
  nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "${O[@]}" $args || echo "FALLO: $c"
  [ -f "$R/${c}_sorteos.csv" ] || echo "AVISO: no aparece $R/${c}_sorteos.csv (¿otro sufijo?)"
done

echo "=== 2) curvas $(date)"
P=()
for l in "${CASOS[@]}"; do
  c=${l%%|*}
  [ -f "$R/${c}_sorteos.csv" ] || continue
  if [ ! -f "$R/curva_fiabilidad_${c}.csv" ] || [ "$R/${c}_sorteos.csv" -nt "$R/curva_fiabilidad_${c}.csv" ]; then P+=("$c"); fi
done
if [ ${#P[@]} -gt 0 ]; then nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${P[@]}"; else echo "  curvas al día"; fi

echo "=== 3) resumen $(date)"
python - <<'PY'
import os
import pandas as pd
d = "results/articulo2/"
ref = {"z1": "tray2_2c_va_ac_n2000", "z2": "tray2_z2_2c_va_ws_ac_n2000"}
casos = [("REF z1", ref["z1"])] + [(l.split("|")[1].strip(), l.split("|")[0]) for l in open("logs/casos_f8_fin.txt").read().split("\n") if l]
casos.insert(3, ("REF z2", ref["z2"]))
filas, pc, hv = [], [], []
for et, c in casos:
    if not os.path.exists(d + f"curva_fiabilidad_{c}.csv"):
        print("falta curva:", c); continue
    x = pd.read_csv(d + f"curva_fiabilidad_{c}.csv")
    x = x[(x.criterio_cobertura == "estricto") & (x.regla == "pay_as_bid")]
    for cb in (False, True):
        y = x[x.con_bateria == cb].set_index("p_min")
        if y.empty or ("z2" not in c and cb):
            continue
        f = {"caso": et, "bat": "sí" if cb else "no", "T0": int(y.T0.iloc[0])}
        f.update({f"{p:.2f}": int(y.anios_aplazamiento.loc[p]) for p in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)})
        f["m_VAN_0.90"] = round(float(y.m_van_med.loc[0.90]), 3)
        filas.append(f)
    r = pd.read_csv(d + f"{c}_resumen.csv")
    r = r[(r.regla == "pay_as_bid")]
    for cb in (False, True):
        s = r[r.con_bateria == cb]
        if s.empty or ("z2" not in c and cb):
            continue
        pc.append({"caso": et, "bat": "sí" if cb else "no",
                   **{int(a): round(float(v), 2) for a, v in zip(s.anio, s.p_cubre_estricto)}})
    if os.path.exists(d + f"ventana{c.removeprefix('tray2')}.csv"):
        v = pd.read_csv(d + f"ventana{c.removeprefix('tray2')}.csv")
        hv.append({"caso": et, **{int(a): int(h) for a, h in zip(v.anio, v.horas)},
                   "K_SRAD_37": float(v.K_SRAD_keur_mw.iloc[-1]),
                   "fG_37": float(v.factor_gils.iloc[-1]) if "factor_gils" in v else 1.0})
pd.set_option("display.width", 200)
print("\n-- años de aplazamiento (criterio estricto, PAB) y m_VAN a p = 0.90"); print(pd.DataFrame(filas).to_string(index=False))
print("\n-- P(cubre, estricto) por año (PAB)"); print(pd.DataFrame(pc).to_string(index=False))
print("\n-- horas de ventana por año"); print(pd.DataFrame(hv).to_string(index=False))
PY
echo "FIN $(date)"
