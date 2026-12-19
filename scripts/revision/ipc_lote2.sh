#!/usr/bin/env bash
# ipc_lote2.sh — B7(b) sin margen con el coste por emplazamiento en € de 2025.
# Espera a que ipc_lote.sh escriba FIN_LOTE y entonces lanza 3 casos (de corto a largo).
# Uso: bash scripts/revision/ipc_lote2.sh   (con el envoltorio habitual)
set -u
cd "$(dirname "$0")/../.."
ANTES=results/revision/IPC/antes
mkdir -p "$ANTES" logs

echo "ESPERANDO_FIN_LOTE $(date '+%d-%m %T')"
until grep -q "^FIN_LOTE" logs/ipc_lote.log 2>/dev/null; do sleep 60; done
echo "INICIO_LOTE2 $(date '+%d-%m %T')"

CASOS=(baterias_hibrido_2030_anual_sin_margen baterias_plano_2030_anual_sin_margen baterias_2030_anual_sin_margen)
for c in "${CASOS[@]}"; do
  s=$(find results -path results/archivo -prune -o -path "*/$c/summary.json" -print | head -1)
  if [ -n "$s" ]; then mkdir -p "$ANTES/$(dirname "$s")"; cp "$s" "$ANTES/$s"; else echo "SIN_SUMMARY_PREVIO $c"; fi
done

ok=0; fallos=0
for c in "${CASOS[@]}"; do
  y=$(python -c "from bess_research.config import scenario_path; print(scenario_path('$c'))" 2>/dev/null)
  if [ -z "$y" ] || [ ! -f "$y" ]; then echo "NO_ENCONTRADO $c"; fallos=$((fallos+1)); continue; fi
  echo "== $c $(date +%T) ($y)"
  if python -m bess_research.project_bess --scenario "$y"; then ok=$((ok+1)); else echo "FALLO $c"; fallos=$((fallos+1)); fi
done
echo "FIN_LOTE2 $(date '+%d-%m %T') — ok=$ok fallos=$fallos"
