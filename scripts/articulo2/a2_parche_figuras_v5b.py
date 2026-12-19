"""Artículo 2 · SEGAN · figuras v5b: Fig. 5 (etiqueta solo donde cambia el año de refuerzo; sin etiquetas en
c = 10), Fig. 7 (etiqueta 2037 de la zona 1 sin pisar el eje) y resumen gráfico (nota abajo; primera etiqueta
a la derecha del eje). Idempotente; copias *.antes_v5b.
"""
from pathlib import Path
D = Path("scripts/articulo2")
PARCHES = {
    "a2_figuras.py": [
        ('"c = 10 k€/MWh, $K_f$ = 10 k€", C["b"], ":^", 5),', '"c = 10 k€/MWh, $K_f$ = 10 k€", C["b"], ":^", None),'),
        ("            for _, r in p.iterrows():                                  # años de aplazamiento junto a cada punto\n",
         "            previo = None                                              # v5b\n"
         "            for _, r in p.iterrows():                                  # año del refuerzo, solo donde cambia\n"),
        ("                if any(abs(x - a) < 0.03 and abs(y - b) < 5 and t == k for a, b, k in puestos):\n",
         "                nuevo, previo = t != previo, t\n"
         "                if dy is None or not nuevo or any(abs(x - a) < 0.03 and abs(y - b) < 5 and t == k for a, b, k in puestos):\n"),
        ('    off = {"z1": ((4, 3, "left"), (-4, -9, "right")),', '    off = {"z1": ((4, 3, "left"), (5, 3, "left")),'),
    ],
    "a2_graphical_abstract.py": [
        ('                        xytext=(0, 5), ha="center", fontsize=6, color=TXT)\n',
         '                        xytext=(3 if r.p_min_conjunta < 0.01 else 0, 5),\n'
         '                        ha="left" if r.p_min_conjunta < 0.01 else "center", fontsize=6, color=TXT)\n'),
        ('    ax.text(0.02, 0.98, "labels: reinforcement year", transform=ax.transAxes, ha="left", va="top",\n',
         '    ax.text(0.02, 0.04, "labels: reinforcement year", transform=ax.transAxes, ha="left", va="bottom",\n'),
    ],
}
for nombre, cambios in PARCHES.items():
    F = D / nombre
    s = F.read_text()
    if "v5b" in s or 'va="bottom",\n            fontsize=5.5' in s:
        print(f"{nombre}: ya aplicado"); continue
    for viejo, nuevo in cambios:
        n = s.count(viejo)
        if n != 1:
            raise SystemExit(f"ABORTO en {nombre}: el texto aparece {n} veces (debe ser 1): {viejo[:70]!r}")
        s = s.replace(viejo, nuevo)
    F.with_suffix(".py.antes_v5b").write_text(F.read_text())
    F.write_text(s)
    print(f"{nombre}: parche aplicado")
