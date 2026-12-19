#!/usr/bin/env bash
# Simulaciones de las mejoras del artículo 1, en serie: barrido de f (2050) y capacidad de
# acogida re-optimizada (2030 y 2050). Sigue aunque una falle (un caso no factible es un resultado).
# Uso (raíz del repo, entorno activado):  bash scripts/articulo/lanzar_mejoras.sh [todo|f|ca]
set -u
F=(flex_hibrido_2050_anual_p25_f50 flex_hibrido_2050_anual_p25_f30 flex_hibrido_2050_anual_p25_f20)
CA=(hc_hibrido_2030_n10_firme_1p0 hc_hibrido_2030_n10_flexible_1p0 hc_hibrido_2030_n10_firme_1p9 hc_hibrido_2030_n10_flexible_2p2 hc_flex_2050_n10_firme_0p5 hc_flex_2050_n10_flexible_0p5 hc_flex_2050_n10_flexible_1p4)
case "${1:-todo}" in
  f)  L=("${F[@]}") ;;
  ca) L=("${CA[@]}") ;;
  *)  L=("${F[@]}" "${CA[@]}") ;;
esac
for s in "${L[@]}"; do
  echo "=== $s · inicio $(date '+%F %T')"
  t0=$(date +%s)
  if python -m bess_research.project_bess --scenario "$s"; then estado=OK; else estado=ERROR; fi
  echo "=== $s · $estado · $(( ($(date +%s) - t0) / 60 )) min"
done
echo "=== FIN $(date '+%F %T')"
