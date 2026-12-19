#!/usr/bin/env bash
# Artículo 2 · SEGAN · tanda p2b (27-11-2026), larga (para ~24 h; debería tardar 3–5 h).
# Espera a que termine p2a, parchea el sufijo de a2_trayectoria_v2.py (para que --n, --dur-bat, --a-bat y
# --rho-max no sobrescriban los CSV del caso central) y lanza las sensibilidades.
# Ejecutar desde la raíz del repo, con bess-research activado.
set -u
mkdir -p logs
echo "=== esperando a que termine p2a $(date)"
while ! grep -q "^FIN" logs/p2a.log 2>/dev/null; do sleep 60; done
echo "=== p2a terminada $(date)"

# --- parche del sufijo (idempotente) ---
python - <<'EOF'
from pathlib import Path
p = Path("scripts/articulo2/a2_trayectoria_v2.py")
s = p.read_text()
viejo = '           + (f"_obj{a.objetivo_entrega:g}" if a.objetivo_entrega != 0.95 else ""))'
nuevo = ('           + (f"_obj{a.objetivo_entrega:g}" if a.objetivo_entrega != 0.95 else "")\n'
         '           + (f"_n{a.n}" if a.n != 400 else "") + (f"_dur{a.dur_bat}" if a.dur_bat != 2 else "")\n'
         '           + (f"_abat{a.a_bat.replace(\',\', \'-\')}" if a.a_bat != "0.95,0.99" else "")\n'
         '           + (f"_rho{a.rho_max:g}" if a.rho_max != 0.3 else ""))')
if "_abat" in s:
    print("parche ya aplicado")
elif viejo in s:
    p.write_text(s.replace(viejo, nuevo)); print("parche aplicado")
else:
    raise SystemExit("NO encuentro la línea del sufijo: no lanzo nada para no sobrescribir resultados")
EOF
[ $? -eq 0 ] || { echo "ABORTO: parche fallido"; exit 1; }

CASOS=()
run() {
  local out; out=$(nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@" 2>&1)
  echo "$out"
  local suf; suf=$(echo "$out" | grep -o "sufijo tray2[^ ]*" | head -1 | cut -d' ' -f2)
  [ -n "$suf" ] && CASOS+=("$suf")
  echo "--- hecho: $* → ${suf:-SIN SUFIJO (¿error?)} $(date)"
}
AGR=(--theta 1 --agrupar RES,VE --un-agregador)

echo "=== A) robustez de semilla"
for s in 2027 2028 2029; do run --necesidad ac --semilla $s; run --necesidad ac "${AGR[@]}" --semilla $s; done

echo "=== B) batería: duración 4 h y disponibilidad menor"
run --necesidad ac --dur-bat 4
run --necesidad ac "${AGR[@]}" --dur-bat 4
run --necesidad ac --a-bat 0.90,0.95
run --necesidad ac "${AGR[@]}" --a-bat 0.90,0.95

echo "=== C) correlación de la entrega"
run --necesidad ac --rho-max 0
run --necesidad ac --rho-max 0.6

echo "=== D) reserva reducida en la trayectoria"
for l in 0.8 0.6; do run --necesidad ac --lambda-reserva $l; run --necesidad ac "${AGR[@]}" --lambda-reserva $l; done

echo "=== E–G) θ = 1 con independientes, objetivo 0,90, demanda determinista"
run --necesidad ac --theta 1
run --necesidad ac --objetivo-entrega 0.90
run --necesidad ac --delta 0

echo "=== H) casos finales con 2000 sorteos (figuras e IC del artículo)"
run --necesidad ac --n 2000
run --necesidad ac "${AGR[@]}" --n 2000
run --necesidad lineal --n 2000
run --necesidad ac --psi 1,2 --n 2000

echo "=== curvas de fiabilidad $(date)"
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${CASOS[@]}"
echo "CASOS: ${CASOS[*]}"
echo "FIN $(date)"
