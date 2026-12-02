"""Parche: añade --agrupar a a2_montecarlo.py (ofertas de un mismo agregador = un solo agente estratégico)
y la columna n_agentes; a2_sensibilidad_tramos.py la ignora como parámetro.
Uso desde la raíz del repo:  python parche_agrupar.py   (luego se puede borrar)"""
from pathlib import Path

def cambiar(ruta, pares):
    p = Path(ruta); s = p.read_text()
    for a, b in pares:
        if b in s:
            continue
        if a not in s:
            raise SystemExit(f"No encuentro el texto esperado en {ruta}:\n{a[:90]}")
        s = s.replace(a, b, 1)
    p.write_text(s); print("OK", ruta)

cambiar("scripts/articulo2/a2_montecarlo.py", [
('''C_RES_MIN: float | None = None''',
'''C_RES_MIN: float | None = None
# Propiedad de las ofertas. Por defecto, cada bloque (nudo × tipo) es un agente independiente. Con --agrupar,
# todos los bloques de los tipos indicados son de UN agregador (p. ej., Octopus en ENWL) y la prueba de pivotal
# se hace con su volumen firme total: un agregador es pivotal si sin TODOS sus bloques no se cubre V.
AGRUPAR: frozenset[str] = frozenset()


def propietario(o: S.Oferta) -> str:
    return f"AGR_{o.tipo}" if o.tipo in AGRUPAR else o.id'''),
('''    firme = sum(o.firme for o in of)
    p_hat = None''',
'''    firme = sum(o.firme for o in of)
    firme_prop: dict[str, float] = {}
    for o in of:
        firme_prop[propietario(o)] = firme_prop.get(propietario(o), 0.0) + o.firme
    p_hat = None'''),
('''        elif firme - o.firme < V - 1e-9:                  # pivotal: retiene / pide margen''',
'''        elif firme - firme_prop[propietario(o)] < V - 1e-9:   # pivotal (su propietario): retiene / pide margen'''),
('''                    filas.append((i, con_bat, n, regla, r["resuelve"], r["pago_keur"], r["m"],
                                  len([x for x in str(r.get("pivotales", "")).split(";") if x])))''',
'''                    filas.append((i, con_bat, n, regla, r["resuelve"], r["pago_keur"], r["m"],
                                  len([x for x in str(r.get("pivotales", "")).split(";") if x]),
                                  len({propietario(o) for o in dr[:n]})))'''),
('''                                     "pago_keur", "m", "n_pivotales"])''',
'''                                     "pago_keur", "m", "n_pivotales", "n_agentes"])'''),
('''    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS, C_RES_MIN''',
'''    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS, C_RES_MIN, AGRUPAR
    if args.agrupar:
        AGRUPAR = frozenset(t.strip().upper() for t in args.agrupar.split(","))
        suf = "_agr" + "".join(sorted(AGRUPAR)).lower()
        SAL_SORTEOS, SAL_RESUMEN, SAL_SENS = (x.with_name(x.stem + suf + x.suffix)
                                              for x in (SAL_SORTEOS, SAL_RESUMEN, SAL_SENS))
        print(f"Sensibilidad: un solo agregador para los tipos {sorted(AGRUPAR)}")'''),
('''    ap.add_argument("--coste-res-min", type=float, default=None,''',
'''    ap.add_argument("--agrupar", default="",
                    help="tipos con un único agregador, separados por comas (p. ej. RES,VE o RES,VE,CI)")
    ap.add_argument("--coste-res-min", type=float, default=None,'''),
('''    print(f"\\nEscrito {SAL_SORTEOS}, {SAL_RESUMEN} y {SAL_SENS}")''',
'''    if AGRUPAR:
        print("\\nAgentes distintos por N (bloques de demanda): "
              + ", ".join(f"N={n}: {a:.1f}" for n, a in L.groupby("N_demanda").n_agentes.mean().items()))
    print(f"\\nEscrito {SAL_SORTEOS}, {SAL_RESUMEN} y {SAL_SENS}")'''),
])

cambiar("scripts/articulo2/a2_sensibilidad_tramos.py", [
('''"pago_keur", "m", "n_pivotales"}''',
'''"pago_keur", "m", "n_pivotales", "n_agentes"}'''),
])
