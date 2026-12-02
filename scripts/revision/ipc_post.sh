#!/usr/bin/env bash
# ipc_post.sh — Postproceso sin MILP tras el IPC (acciones.csv ya en € de 2025, MILP repetidos).
# Uso (raíz del repo, con el envoltorio):  bash scripts/revision/ipc_post.sh
set -u
cd "$(dirname "$0")/../.."
ANTES=results/revision/IPC/antes
mkdir -p "$ANTES" logs

echo "INICIO_POST $(date '+%d-%m %T')"
# Copia de los resultados de postproceso actuales (solo si no existe ya)
for f in results/comparacion_anual/costes.csv results/comparacion_anual_rep/costes.csv; do
  [ -f "$f" ] && [ ! -f "$ANTES/$f" ] && { mkdir -p "$ANTES/$(dirname "$f")"; cp "$f" "$ANTES/$f"; }
done
find results/revision -path results/revision/IPC -prune -o -type f \( -name "*.csv" -o -name "*.json" \) -print |
while read -r f; do [ -f "$ANTES/$f" ] || { mkdir -p "$ANTES/$(dirname "$f")"; cp "$f" "$ANTES/$f"; }; done
echo "copia previa hecha"

paso() {  # paso <nombre> <comando...>
  local n=$1; shift
  echo "== $n $(date +%T)"
  if "$@" > "logs/ipc_post_$n.log" 2>&1; then echo "   ok"; else echo "FALLO $n (ver logs/ipc_post_$n.log)"; fi
}
paso comparacion_anual     python -m bess_research.comparacion --years 2030 2050 --sufijo _anual
paso comparacion_anual_rep python -m bess_research.comparacion --years 2030 2050 --sufijo _anual_rep
paso b6_van                python scripts/revision/b6_van.py
paso b7c_subconjuntos      python scripts/revision/b7c_subconjuntos.py
paso b7c_evaluar           python scripts/revision/b7c_evaluar.py
paso b11_curvas            python scripts/revision/b11_curvas.py
paso b14_b8                python scripts/revision/b14_b8_costes.py
paso coherencia            python scripts/revision/coherencia.py
echo "FIN_POST $(date '+%d-%m %T')"
