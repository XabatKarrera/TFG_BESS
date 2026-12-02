"""Parche: en la prueba de pivotal solo cuentan las ofertas CREÍBLES (coste < reserva por MW firme).
Antes, una batería cuyo coste superaba la reserva (trayectoria, desde ≈ 2032) seguía sumando volumen firme y
quitaba al agregador la condición de pivotal aunque nunca pudiera ser aceptada.
Uso desde la raíz del repo:  python parche_creible.py   (luego se puede borrar)"""
from pathlib import Path

p = Path("scripts/articulo2/a2_montecarlo.py"); s = p.read_text()
a = '''    firme = sum(o.firme for o in of)
    firme_prop: dict[str, float] = {}
    for o in of:
        firme_prop[propietario(o)] = firme_prop.get(propietario(o), 0.0) + o.firme'''
b = '''    # Solo compiten de verdad las ofertas cuyo coste cabe bajo la reserva: las demás no pueden ser aceptadas
    # y no quitan a nadie la condición de pivotal.
    creible = [o.coste_keur_mw < R * S.util(o, V) / o.q_mw for o in of]
    firme = sum(o.firme for o, c in zip(of, creible) if c)
    firme_prop: dict[str, float] = {}
    for o, c in zip(of, creible):
        if c:
            firme_prop[propietario(o)] = firme_prop.get(propietario(o), 0.0) + o.firme'''
if b in s:
    print("ya aplicado")
else:
    assert a in s, "No encuentro el bloque esperado en a2_montecarlo.py"
    s = s.replace(a, b, 1)
    s = s.replace("elif firme - firme_prop[propietario(o)] < V - 1e-9:",
                  "elif firme - firme_prop.get(propietario(o), 0.0) < V - 1e-9:")
    p.write_text(s); print("OK scripts/articulo2/a2_montecarlo.py")
