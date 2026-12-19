#!/usr/bin/env bash
set -u
mkdir -p logs
A=results/articulo2

echo "=== 0) parches $(date)"
python - <<'EOF'
from pathlib import Path
p = Path("scripts/articulo2/a2_necesidad_ac_z2.py"); s = p.read_text()
if "inversa" not in s:
    s = s.replace('''    a0, b0, vmin0 = A.correr(n0, None, lA, lB)
    if max(a0, b0) <= lim:
        return max(a0, b0), 0.0, vmin0, a0, b0
''', '''    a0, b0, vmin0 = A.correr(n0, None, lA, lB)
    if max(a0, b0) <= lim:
        return max(a0, b0), 0.0, vmin0, a0, b0, 0
    a1, b1, _ = A.correr(n0, A.reparto(n0, zona, 0.05), lA, lB)
    if max(a1, b1) >= max(a0, b0):      # flujo inverso: recortar demanda no alivia
        return max(a0, b0), 0.0, vmin0, a0, b0, 1
''')
    s = s.replace('''    a, b, vmin = A.correr(n0, A.reparto(n0, zona, hi), lA, lB)
    return max(a0, b0), hi, vmin, a, b
''', '''    a, b, vmin = A.correr(n0, A.reparto(n0, zona, hi), lA, lB)
    return max(a0, b0), hi, vmin, a, b, (2 if hi >= xmax - 1e-6 else 0)
''')
    s = s.replace("L0, V, vmin, La, Lb = v_ac2(", "L0, V, vmin, La, Lb, inv = v_ac2(")
    s = s.replace('"L1213_tras": La, "L1314_tras": Lb})', '"L1213_tras": La, "L1314_tras": Lb, "inversa": inv})')
    s = s.replace('"L1213_tras", "L1314_tras"])', '"L1213_tras", "L1314_tras", "inversa"])')
    assert s.count("inversa") >= 2 and "inv = v_ac2(" in s, "parche de flujo inverso incompleto"
    p.write_text(s); print("a2_necesidad_ac_z2.py: parche de flujo inverso aplicado")
else:
    print("a2_necesidad_ac_z2.py: ya parcheado")
q = Path("scripts/articulo2/a2_zona2_preparar.py"); s = q.read_text()
if "x > 0" not in s:
    s = s.replace("s = float(np.median(sens))", "s = float(np.median([x for x in sens if x > 0]))")
    q.write_text(s); print("a2_zona2_preparar.py: s solo con horas en las que recortar alivia")
EOF
[ $? -eq 0 ] || { echo "ABORTO: parches"; exit 1; }

echo "=== 1) preparar zona 2 $(date)"
nice -n 19 python scripts/articulo2/a2_zona2_preparar.py

echo "=== 2) necesidad AC zona 2, 2029-2037 $(date)"
rm -f $A/necesidad_ac_z2_prueba.csv
nice -n 19 python scripts/articulo2/a2_necesidad_ac_z2.py --anios 2029-2037 --reanudar
python - <<'EOF'
import pandas as pd
d = pd.read_csv("results/articulo2/necesidad_ac_z2.csv")
g = d.groupby("anio").agg(cand=("hora", "size"), nec=("V_ac", lambda v: (v > 0).sum()),
                          V_ac_max=("V_ac", "max"), V_lin_max=("V_lin", "max"),
                          inversa=("inversa", lambda v: (v == 1).sum()), sin_conv=("inversa", lambda v: (v == 2).sum()))
nz = d[(d.V_ac > 0) & (d.V_lin > 0)]
g["ratio_ac_lin"] = nz.groupby("anio").apply(lambda x: (x.V_ac / x.V_lin).median())
print("\nResumen necesidad AC zona 2:"); print(g.round(3).to_string())
EOF

echo "=== 3) trayectorias zona 2 $(date)"
T() { nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py "$@"; }
AGR=(--theta 1 --agrupar RES,VE --un-agregador)
T --zona z2 --necesidad ac
T --zona z2 --necesidad ac "${AGR[@]}"
T --zona z2 --necesidad lineal
T --zona z2 --necesidad ac --n 2000
T --zona z2 --necesidad ac "${AGR[@]}" --n 2000

echo "=== 4) curvas y G v2 zona 2 $(date)"
Z2=(tray2_z2_ac tray2_z2_ac_th1_agrresve_uno tray2_z2_lineal tray2_z2_ac_n2000 tray2_z2_ac_th1_agrresve_uno_n2000)
nice -n 19 python scripts/articulo2/a2_curva_fiabilidad.py --casos "${Z2[@]}"
nice -n 19 python scripts/articulo2/a2_plazo_fallo_v2.py --casos tray2_z2_ac_n2000 tray2_z2_ac_th1_agrresve_uno_n2000

echo "=== 5) zona 1: diagnóstico de la batería y G v2 con batería $(date)"
python - <<'EOF'
import pandas as pd
d = "results/articulo2/"
pd.set_option("display.width", 220)
L = pd.read_csv(d + "tray2_ac_n2000_sorteos.csv")
print("Columnas de los sorteos:", list(L.columns))
L = L[(L.regla == "pay_as_bid") & L.anio.between(2030, 2034)]
cols = [c for c in ["cubre", "resuelve", "p_entrega", "p_entrega_tol", "ofertas_extra", "n_adjudicadas",
                    "pago_keur", "m"] if c in L.columns]
print("\nCaso central, PAB: medias por año y con/sin batería")
print(L.groupby(["anio", "con_bateria"])[cols].mean().round(3).to_string())
if "bat_adjudicada" in L.columns:
    B = L[L.con_bateria]
    print("\nCon batería disponible: según si la batería entra en la cartera")
    print(B.groupby(["anio", "bat_adjudicada"])[cols].agg(["mean", "size"]).round(3).to_string())
for c in ["tray2_ac_n2000", "tray2_ac_th1_agrresve_uno_n2000"]:
    p = pd.read_csv(d + f"plazo_fallo2_{c}_precio.csv")
    p = p[(p.regla == "pay_as_bid") & (p.coste_keur_mwh == 3) & (p.fijo_keur == 10)]
    print(f"\nPrecio de la fiabilidad, {c}, PAB, c = 3, K_f = 10: con y sin batería")
    print(p.pivot_table(index="p_min_conjunta", columns="con_bateria",
                        values=["anios_aplazamiento", "precio_fiabilidad_keur", "beneficio_med_keur"]).round(1).to_string())
EOF
echo "FIN $(date)"
