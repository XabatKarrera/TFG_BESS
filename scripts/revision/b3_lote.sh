#!/usr/bin/env bash
# B3: red repartida — repotenciación, MILP y comparación (Tablas 2–4 con sufijo _anual_rep).
set -e
python scripts/revision/b3_preparar.py fase1
for a in 2030 2050; do
  python -m bess_research.repotenciacion --scenario config/scenarios/$a/sensibilidades/sin_actuar_${a}_anual_rep.yaml --out-network networks/$a/cigre_mv_${a}_rep_refuerzo
done
python scripts/revision/b3_preparar.py fase2
set +e
for f in config/scenarios/2030/sensibilidades/baterias_plano_2030_anual_rep.yaml config/scenarios/2030/sensibilidades/baterias_2030_anual_rep.yaml config/scenarios/2030/sensibilidades/baterias_hibrido_2030_anual_rep.yaml config/scenarios/2050/sensibilidades/flex_hibrido_2050_anual_rep_p25.yaml; do
  echo "== $f $(date +%T)"; python -m bess_research.project_bess --scenario "$f" || echo "FALLO $f"
done
python -m bess_research.comparacion --years 2030 2050 --sufijo _anual_rep
echo "FIN_LOTE $(date +%T)"
