"""Parche: añade --coste-res-min a a2_montecarlo.py y --sufijo a a2_sensibilidad_tramos.py.
Uso desde la raíz del repo:  python parche_resmin.py   (luego se puede borrar)"""
from pathlib import Path

def cambiar(ruta, pares):
    p = Path(ruta); s = p.read_text()
    for a, b in pares:
        if b in s:
            continue
        if a not in s:
            raise SystemExit(f"No encuentro el texto esperado en {ruta}:\n{a[:80]}")
        s = s.replace(a, b, 1)
    p.write_text(s); print("OK", ruta)

cambiar("scripts/articulo2/a2_montecarlo.py", [
('''        c_res = 2 * K_SRAD + p.u_coste_res * (self.c_res_gils - 2 * K_SRAD)''',
'''        lo = 2 * K_SRAD if C_RES_MIN is None else C_RES_MIN
        c_res = lo + p.u_coste_res * (self.c_res_gils - lo)'''),
('''SAL_SENS = Path("results/articulo2/mc_2030_sensibilidad.csv")''',
'''SAL_SENS = Path("results/articulo2/mc_2030_sensibilidad.csv")
# Extremo bajo del coste residencial (k€/MW·año). None = 2 × SRAD (16,9). Sensibilidad --coste-res-min 8.1:
# precio medio observado en NGED 2024/25 (Scheduled Availability + Operational Utilisation): £18,54/MW/h de
# disponibilidad + £1113/MWh de utilización, con 1 £ = 1,1670 € (BCE 2025), 198 h y ≈ 2,9 MWh/MW·año.
C_RES_MIN: float | None = None'''),
('''    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS
    RANGOS["psi"] = (0.0, args.psi_max)''',
'''    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS, C_RES_MIN
    RANGOS["psi"] = (0.0, args.psi_max)
    if args.coste_res_min is not None:
        C_RES_MIN = args.coste_res_min
        suf = f"_resmin{args.coste_res_min:g}"
        SAL_SORTEOS, SAL_RESUMEN, SAL_SENS = (x.with_name(x.stem + suf + x.suffix)
                                              for x in (SAL_SORTEOS, SAL_RESUMEN, SAL_SENS))
        print(f"Sensibilidad: coste residencial ~ U({args.coste_res_min:g}, Gils) k€/MW·año")'''),
('''    ap.add_argument("--psi-max", type=float, default=1.0,''',
'''    ap.add_argument("--coste-res-min", type=float, default=None,
                    help="extremo bajo del coste residencial en k€/MW·año (por defecto 2 × SRAD)")
    ap.add_argument("--psi-max", type=float, default=1.0,'''),
])

cambiar("scripts/articulo2/a2_sensibilidad_tramos.py", [
('''def main() -> None:
    L = pd.read_csv(ENT)''',
'''def main() -> None:
    global ENT, SAL_SENS, SAL_BAT
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sufijo", default="", help="sufijo de la sensibilidad, p. ej. _resmin8.1")
    suf = ap.parse_args().sufijo
    if suf:
        ENT, SAL_SENS, SAL_BAT = (x.with_name(x.stem + suf + x.suffix) for x in (ENT, SAL_SENS, SAL_BAT))
    L = pd.read_csv(ENT)'''),
])
