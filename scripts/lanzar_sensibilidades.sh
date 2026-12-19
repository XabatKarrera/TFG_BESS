#!/usr/bin/env bash
# Sensibilidades una tras otra; cada una deja su log en logs/. Uso: bash scripts/lanzar_sensibilidades.sh
set -u
mkdir -p logs
rep() { [ -d networks/$2 ] && { echo "$(date +%H:%M) repotenciación $1: ya hecha"; return; }; python -u -m bess_research.repotenciacion --scenario config/scenarios/$1.yaml --out-network networks/$2 > logs/$1_repot.log 2>&1; echo "$(date +%H:%M) repotenciación $1: código $?"; }
bat() { [ -f "$(python -c "from bess_research.config import results_dir; print(results_dir('$1'))")/summary.json" ] && { echo "$(date +%H:%M) baterías $1: ya hecha"; return; }; python -u -m bess_research.project_bess --scenario config/scenarios/$1.yaml > logs/$1.log 2>&1; echo "$(date +%H:%M) baterías $1: código $?"; }
for B in 10 25 50; do rep sin_actuar_2030_anual_B$B cigre_mv_2030_refuerzo_B$B; done
rep sin_actuar_2030_anual_ve_libre 2030/sensibilidades/cigre_mv_2030_refuerzo_ve_libre
rep sin_actuar_2050_anual_ci160 2050/sensibilidades/cigre_mv_2050_refuerzo_ci160
for B in 10 25 50; do bat baterias_plano_2030_anual_B$B; bat baterias_hibrido_2030_anual_B$B; done
# bat baterias_plano_2030_anual_ve_libre   # cortada: no cabe en 2 x 5 MW / 20 MWh
bat baterias_plano_2030_anual_margen_total
# Flexibilidad de demanda 2050 (híbrido con trafos a 50 MVA): barrido de precio y combinada con baterías
for p in 50 100 200; do bat flex_hibrido_2050_anual_p$p; done
bat flex_bat_hibrido_2050_anual_p100
# B en 2050: refuerzo y flexibilidad
for B in 10 25 50; do rep sin_actuar_2050_anual_B$B cigre_mv_2050_refuerzo_B$B; done
bat flex_hibrido_2050_anual_p25_B50
