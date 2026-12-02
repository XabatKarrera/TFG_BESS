#!/usr/bin/env bash
# B13: año 2024 y semillas del VE — repotenciación, 12 MILP y comparación (sufijos _anual_a24/_s1/_s2).
# Uso (raíz del repo, con el envoltorio):  bash scripts/revision/b13_lote.sh
# Reanudable: cada paso correcto deja una marca en logs/b13_hecho/ y no se repite al relanzar.
# Para empezar de cero: rm -r logs/b13_hecho
set -u
cd "$(dirname "$0")/../.."
TAGS="a24 s1 s2"
H=logs/b13_hecho; mkdir -p "$H"
paso() {  # paso <nombre> <comando...>: ejecuta si no hay marca; marca solo si acaba bien
  local n=$1; shift
  if [ -f "$H/$n" ]; then echo "-- salto $n (hecho)"; return 0; fi
  echo "== $n $(date +%T)"
  if "$@" > "logs/b13_$n.log" 2>&1; then touch "$H/$n"; else echo "FALLO $n"; fi
}
echo "INICIO_LOTE $(date '+%d-%m %T')"
python scripts/revision/b13_preparar.py fase1 || { echo "FALLO fase1"; exit 1; }
for t in $TAGS; do for a in 2030 2050; do
  paso "repot_${a}_${t}" python -m bess_research.repotenciacion \
    --scenario config/scenarios/$a/sensibilidades/sin_actuar_${a}_anual_${t}.yaml \
    --out-network networks/$a/cigre_mv_${a}_${t}_refuerzo
done; done
python scripts/revision/b13_preparar.py fase2 || { echo "FALLO fase2"; exit 1; }
for t in $TAGS; do
  for f in config/scenarios/2030/sensibilidades/baterias_plano_2030_anual_${t}.yaml \
           config/scenarios/2030/sensibilidades/baterias_hibrido_2030_anual_${t}.yaml \
           config/scenarios/2050/sensibilidades/flex_hibrido_2050_anual_${t}_p25.yaml \
           config/scenarios/2030/sensibilidades/baterias_2030_anual_${t}.yaml; do
    paso "$(basename "$f" .yaml)" python -m bess_research.project_bess --scenario "$f"
  done
  paso "comparacion_${t}" python -m bess_research.comparacion --years 2030 2050 --sufijo _anual_${t}
done
echo "FIN_LOTE $(date '+%d-%m %T')"
