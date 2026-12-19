#!/usr/bin/env bash
# ipc_lote.sh — Revisión B8/IPC (commit 6294c10): repite los MILP con batería instalada,
# porque el coste fijo por emplazamiento pasa a € de 2025 (98014 -> 125556 €).
# Los casos con 0 baterías no cambian (subir un coste que solo se paga si y=1 no altera un óptimo con y=0).
# Uso (desde la raíz del repo, con el envoltorio habitual):  bash scripts/revision/ipc_lote.sh
set -u
cd "$(dirname "$0")/../.."
ANTES=results/revision/IPC/antes
mkdir -p "$ANTES" logs

CASOS=(
  # 288 h (rápidos: detectan fallos pronto)
  baterias_plano_2030_anual_rd8 baterias_plano_2030_anual_rd12 baterias_plano_2030_anual_rd24
  # principales
  baterias_2030_anual baterias_plano_2030_anual baterias_hibrido_2030_anual baterias_hibrido_arbitraje_2030_anual
  baterias_plano_2050_anual baterias_hibrido_2050_anual
  # B3 rep
  baterias_2030_anual_rep baterias_plano_2030_anual_rep baterias_hibrido_2030_anual_rep
  # sensibilidades 2030
  baterias_hibrido_2030_anual_B10 baterias_plano_2030_anual_B10 baterias_plano_2030_anual_B25
  baterias_plano_2030_anual_B50 baterias_plano_2030_anual_fvt3 baterias_plano_2030_anual_margen_total
)
for n in 5 10; do
  for v in 0p25 0p50 0p75; do CASOS+=("hc_hibrido_2030_n${n}_firme_${v}"); done
  for v in 0p25 0p50 0p75 1p00 1p25 1p50 1p75 2p00; do CASOS+=("hc_hibrido_2030_n${n}_flexible_${v}"); done
done

echo "INICIO_LOTE $(date '+%d-%m %T') — ${#CASOS[@]} casos"
# Copia de seguridad de los summary.json actuales (para comparar diseños antes/después)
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
echo "FIN_LOTE $(date '+%d-%m %T') — ok=$ok fallos=$fallos"
