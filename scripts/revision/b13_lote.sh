#!/usr/bin/env bash
# B13: año 2024 y semillas del VE — repotenciación, 12 MILP y comparación (sufijos _anual_a24/_s1/_s2).
# Uso (raíz del repo, con el envoltorio):  bash scripts/revision/b13_lote.sh
set -u
cd "$(dirname "$0")/../.."
TAGS="a24 s1 s2"
echo "INICIO_LOTE $(date '+%d-%m %T')"
python scripts/revision/b13_preparar.py fase1 || { echo "FALLO fase1"; exit 1; }
for t in $TAGS; do for a in 2030 2050; do
  echo "== repot $a $t $(date +%T)"
  python -m bess_research.repotenciacion --scenario config/scenarios/$a/sensibilidades/sin_actuar_${a}_anual_${t}.yaml \
    --out-network networks/$a/cigre_mv_${a}_${t}_refuerzo > logs/b13_repot_${a}_${t}.log 2>&1 || echo "FALLO repot $a $t"
done; done
python scripts/revision/b13_preparar.py fase2 || { echo "FALLO fase2"; exit 1; }
for t in $TAGS; do
  for f in config/scenarios/2030/sensibilidades/baterias_plano_2030_anual_${t}.yaml \
           config/scenarios/2030/sensibilidades/baterias_hibrido_2030_anual_${t}.yaml \
           config/scenarios/2050/sensibilidades/flex_hibrido_2050_anual_${t}_p25.yaml \
           config/scenarios/2030/sensibilidades/baterias_2030_anual_${t}.yaml; do
    echo "== $(basename $f .yaml) $(date +%T)"
    python -m bess_research.project_bess --scenario "$f" > "logs/b13_$(basename $f .yaml).log" 2>&1 || echo "FALLO $f"
  done
  echo "== comparacion _anual_${t} $(date +%T)"
  python -m bess_research.comparacion --years 2030 2050 --sufijo _anual_${t} > logs/b13_comparacion_${t}.log 2>&1 || echo "FALLO comparacion $t"
done
echo "FIN_LOTE $(date '+%d-%m %T')"
