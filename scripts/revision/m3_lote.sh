#!/usr/bin/env bash
# M3: híbrido y arbitraje de 2030 con coste fijo del emplazamiento 0. Reanudable (logs/m3_hecho/).
set -u
cd "$(dirname "$0")/../.."
H=logs/m3_hecho; mkdir -p "$H"
echo "INICIO_LOTE $(date '+%d-%m %T')"
for n in baterias_hibrido_2030_anual_sitio0 baterias_2030_anual_sitio0; do
  if [ -f "$H/$n" ]; then echo "-- salto $n"; continue; fi
  echo "== $n $(date +%T)"
  python -m bess_research.project_bess --scenario config/scenarios/2030/sensibilidades/$n.yaml > logs/m3_$n.log 2>&1 && touch "$H/$n" || echo "FALLO $n"
done
echo "FIN_LOTE $(date '+%d-%m %T')"
