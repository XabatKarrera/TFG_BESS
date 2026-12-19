"""Artículo 2 · SEGAN · parche «ventana base de la zona 2» (después de a2_parche_ventana.py).
La zona 2 usaba como ventana base la unión de meses × horas con necesidad central en todo el horizonte, sin filtro
de laborables (1818 h ya en 2029), con el coste calculado para 198 h. Ahora usa la ventana estándar de la zona 1
(dic–feb, 19–21 h, laborables); con --ventana-adaptable se le añade cada año la necesidad de la previsión alta.
Sufijo _ws en la zona 2. --ventana-horizonte reproduce lo antiguo. Idempotente.
"""
from pathlib import Path
F = Path("scripts/articulo2/a2_trayectoria_v2.py")
s = F.read_text()
if "--ventana-horizonte" in s:
    print("Ya aplicado; no hago nada."); raise SystemExit(0)
if "--ventana-adaptable" not in s:
    raise SystemExit("ABORTO: aplica antes a2_parche_ventana.py")
CAMBIOS = [
    ('help="la ventana de cada año cubre la necesidad de la previsión alta (sufijo _va)")\n',
     'help="la ventana de cada año cubre la necesidad de la previsión alta (sufijo _va)")\n'
     '    ap.add_argument("--ventana-horizonte", action="store_true",\n'
     '                    help="zona 2: ventana base antigua (unión sobre el horizonte); sin ella, estándar (sufijo _ws)")\n'),
    ('("_va" if a.ventana_adaptable else "")',
     '("_va" if a.ventana_adaptable else "") + ("_ws" if a.zona == "z2" and not a.ventana_horizonte else "")'),
    ('        sys.exit(f"Calendario: {len(IDX)} horas frente a {len(W)} de la ventana")\n',
     '        sys.exit(f"Calendario: {len(IDX)} horas frente a {len(W)} de la ventana")\n'
     '    if a.zona == "z2" and not a.ventana_horizonte:\n'
     '        W = CB.ventana(IDX)\n'
     '        print(f"  zona 2: ventana base estándar, {int(W.sum())} h")\n'),
]
for viejo, nuevo in CAMBIOS:
    n = s.count(viejo)
    if n != 1:
        raise SystemExit(f"ABORTO: el texto aparece {n} veces (debe ser 1): {viejo[:70]!r}")
    s = s.replace(viejo, nuevo)
F.with_suffix(".py.antes_ws").write_text(F.read_text())
F.write_text(s)
print(f"Parche aplicado a {F} (copia en {F.with_suffix('.py.antes_ws')}).")
