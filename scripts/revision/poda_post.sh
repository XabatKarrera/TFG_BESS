#!/usr/bin/env bash
# PODA, segunda parte: rehace los análisis que dependen del refuerzo, cuando poda_lote.sh ha terminado.
#   B4 (N-1), B7c (subconjuntos de refuerzo), B11 (curvas), resúmenes, tablas LaTeX y B6 (lee B7c).
#   B8/B14/B15 (b14_b8_costes.py) ya están rehechos (commit 52cc92d), pero se repiten al final con B14 completo.
# Reanudable: marcas en logs/poda_post_hecho/.  Uso (con el envoltorio): bash scripts/revision/poda_post.sh
set -u
cd "$(dirname "$0")/../.."
H=logs/poda_post_hecho; mkdir -p "$H"
A=results/revision/PODA/antes2
paso() {
  local n=$1; shift
  if [ -f "$H/$n" ]; then echo "-- salto $n"; return 0; fi
  echo "== $n $(date +%T)"
  if "$@" > "logs/poda_post_$n.log" 2>&1; then touch "$H/$n"; else echo "FALLO $n"; fi
}
diag_todos() {  # diag_todos <patrón de YAML>
  local f ok=0
  for f in $(ls $1 2>/dev/null); do
    echo "-- $f"; python -m bess_research.diagnostico --scenario "$f" || { echo "FALLO $f"; ok=1; }
  done
  return $ok
}

echo "ESPERANDO a poda_lote $(date +%T)"
until grep -q "^FIN_LOTE" logs/poda_lote.log 2>/dev/null; do sleep 60; done
echo "INICIO_LOTE $(date '+%d-%m %T')"

# Copia de los resultados de análisis de antes (una vez)
if [ ! -f "$H/copia" ]; then
  mkdir -p "$A/results/revision"
  for d in B4 B7 B11 B14 B15 latex; do [ -d results/revision/$d ] && cp -r results/revision/$d "$A/results/revision/"; done
  for f in results/articulo/mejoras.csv results/flexibilidad/resumen_flex.csv; do [ -f "$f" ] && cp --parents "$f" "$A"; done
  # B7c: las redes y YAML viejos tienen subconjuntos con L1-2 (2030) y L3-8 (2050), que ya no se refuerzan
  find networks -type d -path "*/b7c" -print | xargs -r cp -r --parents -t "$A"
  find config/scenarios -name "b7c_*.yaml" -print | xargs -r cp --parents -t "$A"
  touch "$H/copia"
fi

# B4: N-1 de la subestación sobre las redes de refuerzo podadas
paso b4_redes python scripts/revision/b4_n1.py redes
paso b4_diag diag_todos "config/scenarios/20*/sensibilidades/b4_*.yaml"
paso b4_resumen python scripts/revision/b4_n1.py resumen

# B7c: filtro -> redes -> diagnóstico -> evaluación (con los acciones.csv podados)
if [ ! -f "$H/b7c_limpio" ]; then
  find networks -type d -path "*/b7c" -prune -exec rm -rf {} +
  find config/scenarios -name "b7c_*.yaml" -delete
  touch "$H/b7c_limpio"
fi
paso b7c_subconjuntos python scripts/revision/b7c_subconjuntos.py
paso b7c_redes python scripts/revision/b7c_redes.py
paso b7c_diag diag_todos "config/scenarios/20*/sensibilidades/b7c_*.yaml"
paso b7c_evaluar python scripts/revision/b7c_evaluar.py

# B11 (las referencias de refuerzo las ha rehecho poda_lote.sh)
paso b11_curvas python scripts/revision/b11_curvas.py

# Costes, techos y B15 con B14 ya completo; resúmenes; tablas; B6 (lee las pérdidas de B7c)
paso b14_b8 python scripts/revision/b14_b8_costes.py
paso precio_corte python scripts/analisis/precio_corte.py
paso resumen_flex python scripts/analisis/resumen_flex.py
paso resumen_sensibilidades python scripts/analisis/resumen_sensibilidades.py
paso resumen_mejoras python scripts/articulo/resumen_mejoras.py
paso tablas_latex python scripts/revision/tablas_latex.py
paso b6 python scripts/revision/b6_van.py

# Coherencia: con las referencias viejas fallará en muchas líneas; es lo esperado (se actualizan después)
python scripts/revision/coherencia.py > logs/poda_post_coherencia.txt 2>&1
echo "coherencia: $(grep -ciE 'no cuadra|falla|✗' logs/poda_post_coherencia.txt) líneas que no cuadran (ver logs/poda_post_coherencia.txt)"
echo "FIN_LOTE $(date '+%d-%m %T')"
