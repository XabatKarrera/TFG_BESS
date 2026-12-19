#!/usr/bin/env bash
# Artículo 2 · SEGAN · G (plazo de ejecución y coste del fallo). Postproceso, sin subastas.
# 1) Ahora: con los sorteos que ya existen. 2) Cuando acabe p2b: con los casos de 2000 sorteos y sensibilidades.
set -u
G() { nice -n 19 python scripts/articulo2/a2_plazo_fallo.py "$@"; }
echo "=== G1 $(date)"
G --casos tray2_ac tray2_lineal tray2_ac_th1_agrresve_uno tray2_ac_th1_agrresve_uno_c4v0
G --casos tray2_ac tray2_ac_th1_agrresve_uno --criterio cubre_tol
G --casos tray2_ac --frac-entrega 1.0
echo "=== esperando a p2b $(date)"
while ! grep -q "^FIN" logs/p2b.log 2>/dev/null; do sleep 120; done
echo "=== G2 $(date)"
G --casos tray2_ac_n2000 tray2_ac_th1_agrresve_uno_n2000 tray2_lineal_n2000 tray2_ac_psi1-2_n2000 \
          tray2_ac_th0.667_agrresve_uno tray2_ac_obj0.99 tray2_ac_obj0.9 tray2_ac_th1
echo "FIN $(date)"
