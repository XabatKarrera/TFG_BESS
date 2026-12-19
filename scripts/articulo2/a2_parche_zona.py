"""Parche (idempotente) para la zona 2: añade --zona z2 a a2_trayectoria_v2.py y hace que a2_curva_fiabilidad.py
y a2_plazo_fallo_v2.py lean reserva_z2.csv (y la necesidad de la zona 2) cuando el caso empieza por tray2_z2.
Uso, desde la raíz del repo: python scripts/articulo2/a2_parche_zona.py
"""
from pathlib import Path

D = Path("scripts/articulo2")


def parchear(ruta: Path, cambios: list[tuple[str, str]], marca: str) -> None:
    s = ruta.read_text()
    if marca in s:
        print(f"{ruta.name}: ya parcheado")
        return
    for viejo, nuevo in cambios:
        if viejo not in s:
            raise SystemExit(f"{ruta.name}: NO encuentro\n{viejo}\nNo cambio nada.")
    for viejo, nuevo in cambios:
        s = s.replace(viejo, nuevo, 1)
    ruta.write_text(s)
    print(f"{ruta.name}: parcheado")


parchear(D / "a2_trayectoria_v2.py", [
    ('NEC_AC = OUT / "necesidad_ac_trayectoria.csv"\n',
     'NEC_AC = OUT / "necesidad_ac_trayectoria.csv"\nZONA = "z1"                                   # z2: a2_zona2.py\n'),
    ('    """Devuelve {t: (V_h central, L_h, L2025_h)} con 8760 valores; V en MW."""\n',
     '    """Devuelve {t: (V_h central, L_h, L2025_h)} con 8760 valores; V en MW."""\n'
     '    if ZONA == "z2":\n'
     '        import a2_zona2 as Z2\n'
     '        return Z2.necesidad_horaria(modo, limite, anios)\n'),
    ('    ap.add_argument("--anios", default="2029-2037")\n',
     '    ap.add_argument("--anios", default="2029-2037")\n'
     '    ap.add_argument("--zona", choices=["z1", "z2"], default="z1", help="z2: alimentador 2, variante repartida")\n'),
    ('    suf = (f"_{a.necesidad}"',
     '    global ZONA\n'
     '    ZONA = a.zona\n'
     '    if a.zona == "z2":\n'
     '        import a2_zona2 as Z2\n'
     '        T.PROV_2030, T.PROV_2050, T.RESERVA = Z2.PROV_Z2[2030], Z2.PROV_Z2[2050], Z2.RESERVA_Z2\n'
     '    suf = (("_z2" if a.zona == "z2" else "") + f"_{a.necesidad}"'),
], 'ZONA = "z1"')

parchear(D / "a2_curva_fiabilidad.py", [
    ('    for caso in a.casos:\n',
     '    for caso in a.casos:\n'
     '        R = pd.read_csv(OUT / ("reserva_z2.csv" if caso.startswith("tray2_z2") else "reserva_van.csv")'
     ').set_index("anio").reserva_keur\n'),
], 'reserva_z2.csv')

parchear(D / "a2_plazo_fallo_v2.py", [
    ('    for caso in a.casos:\n',
     '    for caso in a.casos:\n'
     '        V2.ZONA = "z2" if caso.startswith("tray2_z2") else "z1"\n'
     '        R = pd.read_csv(OUT / ("reserva_z2.csv" if caso.startswith("tray2_z2") else "reserva_van.csv")'
     ').set_index("anio").reserva_keur\n'),
], 'reserva_z2.csv')
