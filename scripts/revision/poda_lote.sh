#!/usr/bin/env bash
# PODA: rehace con poda de líneas todas las repotenciaciones del artículo y lo que depende de ellas.
#   1. copia de seguridad (una sola vez) de las redes de refuerzo y de todos los acciones.csv
#   2. repotenciaciones: B13 (a24, s1, s2), B3 (rep) y sensibilidades (B10/B25/B50, fvt3, fvt9, ve_libre, ci160)
#   3. diagnóstico de los refuerzo_* de las sensibilidades (pérdidas para B14)
#   4. comparaciones _anual_a24, _s1, _s2 y _rep
#   5. B11: las 22 referencias de refuerzo con cliente nuevo (b11_refuerzo.py), lo más largo
#   6. informe antes/después (scripts/revision/poda_informe.py)
# La base (2030, 2050) y comparacion_anual ya se rehicieron a mano (copia en results/revision/PODA/antes).
# Quedan fuera, para revisarlos aparte: B4 (b4_n1.py) y B7c (b7c_redes.py, b7c_subconjuntos.py).
# Reanudable: marcas en logs/poda_hecho/.  Uso (raíz del repo, con el envoltorio): bash scripts/revision/poda_lote.sh
set -u
cd "$(dirname "$0")/../.."
H=logs/poda_hecho; mkdir -p "$H"
A=results/revision/PODA/antes2
paso() {  # paso <nombre> <comando...>
  local n=$1; shift
  if [ -f "$H/$n" ]; then echo "-- salto $n"; return 0; fi
  echo "== $n $(date +%T)"
  if "$@" > "logs/poda_$n.log" 2>&1; then touch "$H/$n"; else echo "FALLO $n"; fi
}
yaml() { find config/scenarios -name "$1.yaml" | head -1; }
repot() { local y; y=$(yaml "$1"); [ -n "$y" ] || { echo "no existe $1.yaml"; return 1; }
          python -m bess_research.repotenciacion --scenario "$y" --out-network "$2"; }
diag() { local y; y=$(yaml "$1"); [ -n "$y" ] || { echo "no existe $1.yaml"; return 1; }
         python -m bess_research.diagnostico --scenario "$y"; }

echo "INICIO_LOTE $(date '+%d-%m %T')"

# 1. Copia de seguridad (solo la primera vez: al reanudar no hay que pisarla con lo nuevo)
if [ ! -f "$H/copia" ]; then
  mkdir -p "$A"
  find results -path results/revision -prune -o -path "*/repotenciacion/acciones.csv" -print | xargs -r cp --parents -t "$A"
  find networks -path networks/dia -prune -o -type d -name "*refuerzo*" -print | xargs -r cp -r --parents -t "$A"
  for d in results/comparacion_anual_a24 results/comparacion_anual_s1 results/comparacion_anual_s2 results/comparacion_anual_rep; do
    [ -d "$d" ] && cp -r --parents "$d" "$A"; done
  echo "copia: $(find $A -name acciones.csv | wc -l) acciones.csv, $(find $A/networks -name line.csv | wc -l) redes" && touch "$H/copia"
fi

# 2. Repotenciaciones
for t in a24 s1 s2 rep; do for a in 2030 2050; do
  paso "repot_${a}_${t}" repot "sin_actuar_${a}_anual_${t}" "networks/$a/cigre_mv_${a}_${t}_refuerzo"
done; done
for s in 2030:B10:B10 2030:B25:B25 2030:B50:B50 2030:fvt3:fvterceros3mw 2030:ve_libre:ve_libre \
         2050:B10:B10 2050:B25:B25 2050:B50:B50 2050:fvt9:fvterceros9mw 2050:ci160:ci160; do
  IFS=: read -r a tag red <<< "$s"
  paso "repot_${a}_${tag}" repot "sin_actuar_${a}_anual_${tag}" "networks/$a/sensibilidades/cigre_mv_${a}_refuerzo_${red}"
  paso "diag_${a}_${tag}" diag "refuerzo_${a}_anual_${tag}"
done

# 4. Comparaciones
for t in a24 s1 s2 rep; do
  paso "comparacion_${t}" python -m bess_research.comparacion --years 2030 2050 --sufijo _anual_${t}
done

# 5. B11: hay que borrar las redes y los diagnósticos para que b11_refuerzo.py los rehaga
if [ ! -f "$H/b11" ]; then
  find networks/2030/b11 -maxdepth 1 -type d -name "hc_refuerzo_*" -exec rm -rf {} +
  find results -type d -path "*hc_refuerzo_2030_*_red/diagnostico" -exec rm -rf {} +
fi
paso b11 python scripts/revision/b11_refuerzo.py

# 6. Informe
python scripts/revision/poda_informe.py | tee logs/poda_informe.txt
echo "FIN_LOTE $(date '+%d-%m %T')"
