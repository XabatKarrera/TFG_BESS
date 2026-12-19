"""Parche: agregador único en la trayectoria.
  · a2_montecarlo.py: --un-agregador (todos los tipos de --agrupar son de UN solo propietario; con BAT en la
    lista, la batería es del mismo agregador).
  · a2_trayectoria.py: --agrupar y --un-agregador (salidas con sufijo) y la columna bat_cabe (coste de la
    batería por MW firme ≤ reserva por MW firme), para comprobar por qué la batería deja de ayudar.
  · a2_valor_aplazamiento.py: --sufijo.
Uso desde la raíz del repo:  python parche_trayectoria_agr.py   (luego se puede borrar)"""
from pathlib import Path


def cambiar(ruta, pares):
    p = Path(ruta); s = p.read_text()
    for a, b in pares:
        if b in s:
            continue
        if a not in s:
            raise SystemExit(f"No encuentro el texto esperado en {ruta}:\n{a[:100]}")
        s = s.replace(a, b, 1)
    p.write_text(s); print("OK", ruta)


cambiar("scripts/articulo2/a2_montecarlo.py", [
('''AGRUPAR: frozenset[str] = frozenset()
''',
'''AGRUPAR: frozenset[str] = frozenset()
UN_AGREGADOR = False      # True: todos los tipos de AGRUPAR son del MISMO agregador (p. ej. RES,VE,BAT)
'''),
('''    return f"AGR_{o.tipo}" if o.tipo in AGRUPAR else o.id''',
'''    if o.tipo not in AGRUPAR:
        return o.id
    return "AGR" if UN_AGREGADOR else f"AGR_{o.tipo}"'''),
('''    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS, C_RES_MIN, AGRUPAR
    if args.agrupar:
        AGRUPAR = frozenset(t.strip().upper() for t in args.agrupar.split(","))
        suf = "_agr" + "".join(sorted(AGRUPAR)).lower()''',
'''    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS, C_RES_MIN, AGRUPAR, UN_AGREGADOR
    if args.agrupar:
        AGRUPAR = frozenset(t.strip().upper() for t in args.agrupar.split(","))
        UN_AGREGADOR = args.un_agregador
        suf = "_agr" + "".join(sorted(AGRUPAR)).lower() + ("_uno" if UN_AGREGADOR else "")'''),
('''        print(f"Sensibilidad: un solo agregador para los tipos {sorted(AGRUPAR)}")''',
'''        print(f"Sensibilidad: {'UN agregador para' if UN_AGREGADOR else 'un agregador por tipo en'} {sorted(AGRUPAR)}")'''),
('''    ap.add_argument("--coste-res-min", type=float, default=None,''',
'''    ap.add_argument("--un-agregador", action="store_true",
                    help="con --agrupar: todos esos tipos son de un mismo propietario (si no, uno por tipo)")
    ap.add_argument("--coste-res-min", type=float, default=None,'''),
])

cambiar("scripts/articulo2/a2_trayectoria.py", [
('''    ap.add_argument("--n", type=int, default=400)
    args = ap.parse_args()''',
'''    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--agrupar", default="", help="como en a2_montecarlo.py, p. ej. RES,VE o RES,VE,BAT")
    ap.add_argument("--un-agregador", action="store_true", help="como en a2_montecarlo.py")
    args = ap.parse_args()
    global SALIDA, SALIDA_S
    if args.agrupar:
        MC.AGRUPAR = frozenset(t.strip().upper() for t in args.agrupar.split(","))
        MC.UN_AGREGADOR = args.un_agregador
        suf = "_agr" + "".join(sorted(MC.AGRUPAR)).lower() + ("_uno" if MC.UN_AGREGADOR else "")
        SALIDA, SALIDA_S = (x.with_name(x.stem + suf + x.suffix) for x in (SALIDA, SALIDA_S))
        print(f"Sensibilidad: {'UN agregador para' if MC.UN_AGREGADOR else 'un agregador por tipo en'} "
              f"{sorted(MC.AGRUPAR)} · sufijo {suf}")'''),
('''                    filas.append((t, i, con_bat, regla, r["resuelve"], r["pago_keur"], r["m"], firme_dr))''',
'''                    filas.append((t, i, con_bat, regla, r["resuelve"], r["pago_keur"], r["m"], firme_dr,
                                  bat[0].coste_keur_mw <= d.R))   # la batería (q = V) cabe bajo la reserva'''),
('''    L = pd.DataFrame(filas, columns=["anio", "sorteo", "con_bateria", "regla", "resuelve", "pago_keur", "m", "firme_dr_mw"])''',
'''    L = pd.DataFrame(filas, columns=["anio", "sorteo", "con_bateria", "regla", "resuelve", "pago_keur", "m", "firme_dr_mw",
                                     "bat_cabe"])'''),
('''                        "pago_mediana_keur": g.pago_keur.median(), "firme_dr_mediana_mw": g.firme_dr_mw.median()}).reset_index()''',
'''                        "pago_mediana_keur": g.pago_keur.median(), "firme_dr_mediana_mw": g.firme_dr_mw.median(),
                        "p_bat_cabe": g.bat_cabe.mean()}).reset_index()'''),
('''                                                                  "reserva_keur", "firme_dr_mediana_mw"]]''',
'''                                                                  "reserva_keur", "firme_dr_mediana_mw", "p_bat_cabe"]]'''),
])

cambiar("scripts/articulo2/a2_valor_aplazamiento.py", [
('''def main() -> None:
    r = float(json.loads(VAN_JSON.read_text())["tasa"])''',
'''def main() -> None:
    global SORTEOS, SALIDA
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sufijo", default="", help="sufijo de a2_trayectoria.py, p. ej. _agrresve_uno")
    suf = ap.parse_args().sufijo
    if suf:
        SORTEOS, SALIDA = (x.with_name(x.stem + suf + x.suffix) for x in (SORTEOS, SALIDA))
    r = float(json.loads(VAN_JSON.read_text())["tasa"])'''),
])
