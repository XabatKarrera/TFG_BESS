#!/usr/bin/env bash
# Artículo 2 · SEGAN · reanudación de p2b (28-11-2026) + segunda parte de G.
# El portátil se suspendió el 27-11 a las 12:05 tras 9 de las 25 trayectorias. Este script:
#   · salta las que ya tienen su _regla.csv (no repite nada),
#   · lanza las 14 que faltan, las curvas de fiabilidad de todos los casos de p2b y G sobre los casos nuevos.
# Lánzalo con systemd-inhibit (ver instrucciones) para que el sistema no se suspenda.
set -u
mkdir -p logs
OUT=results/articulo2
CASOS=(tray2_ac_s2027 tray2_ac_th1_agrresve_uno_s2027 tray2_ac_s2028 tray2_ac_th1_agrresve_uno_s2028
       tray2_ac_s2029 tray2_ac_th1_agrresve_uno_s2029 tray2_ac_dur4 tray2_ac_th1_agrresve_uno_dur4
       tray2_ac_abat0.90-0.95)
grep -q "_abat" scripts/articulo2/a2_trayectoria_v2.py || { echo "ABORTO: falta el parche del sufijo"; exit 1; }

run() {   # run <sufijo esperado> <opciones…>: salta si ya existe
  local suf=$1; shift
  if [ -f "$OUT/${suf}_regla.csv" ]; then echo "--- ya estaba: $suf"; CASOS+=("$suf"); return; fi
  local out; out=$(nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@" 2>&1)
  echo "$out"
  local real; real=$(echo "$out" | grep -o "sufijo tray2[^ ]*" | head -1 | cut -d' ' -f2)
  [ -n "$real" ] && CASOS+=("$real")
  [ "$real" != "$suf" ] && echo "AVISO: sufijo $real distinto del esperado $suf"
  echo "--- hecho: $* → ${real:-SIN SUFIJO (¿error?)} $(date)"
}
AGR=(--theta 1 --agrupar RES,VE --un-agregador)

echo "=== reanudación $(date)"
run tray2_ac_th1_agrresve_uno_abat0.90-0.95 --necesidad ac "${AGR[@]}" --a-bat 0.90,0.95
run tray2_ac_rho0   --necesidad ac --rho-max 0
run tray2_ac_rho0.6 --necesidad ac --rho-max 0.6
run tray2_ac_lam0.8 --necesidad ac --lambda-reserva 0.8
run tray2_ac_th1_agrresve_uno_lam0.8 --necesidad ac "${AGR[@]}" --lambda-reserva 0.8
run tray2_ac_lam0.6 --necesidad ac --lambda-reserva 0.6
run tray2_ac_th1_agrresve_uno_lam0.6 --necesidad ac "${AGR[@]}" --lambda-reserva 0.6
run tray2_ac_th1     --necesidad ac --theta 1
run tray2_ac_obj0.9  --necesidad ac --objetivo-entrega 0.90
run tray2_ac_d0      --necesidad ac --delta 0
run tray2_ac_n2000   --necesidad ac --n 2000
run tray2_ac_th1_agrresve_uno_n2000 --necesidad ac "${AGR[@]}" --n 2000
run tray2_lineal_n2000 --necesidad lineal --n 2000
run tray2_ac_psi1-2_n2000 --necesidad ac --psi 1,2 --n 2000

echo "=== curvas de fiabilidad $(date)"
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${CASOS[@]}"
echo "CASOS: ${CASOS[*]}"

echo "=== G2 $(date)"
nice -n 19 python scripts/articulo2/a2_plazo_fallo.py --casos tray2_ac_n2000 tray2_ac_th1_agrresve_uno_n2000 \
  tray2_lineal_n2000 tray2_ac_psi1-2_n2000 tray2_ac_th0.667_agrresve_uno tray2_ac_obj0.99 tray2_ac_obj0.9 tray2_ac_th1
echo "FIN $(date)"
