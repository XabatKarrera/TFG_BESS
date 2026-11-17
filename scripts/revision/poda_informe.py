"""PODA: qué refuerzos ha quitado la poda en cada repotenciación (antes → ahora).

Compara cada results/**/repotenciacion/acciones.csv con su copia de antes de la poda:
results/revision/PODA/antes (la base, hecha a mano) o, si no está ahí, results/revision/PODA/antes2 (poda_lote.sh).
Uso: python scripts/revision/poda_informe.py
"""
from pathlib import Path

import pandas as pd

ANTES = [Path("results/revision/PODA/antes"), Path("results/revision/PODA/antes2")]
filas = []
for f in sorted(p for p in Path("results").rglob("repotenciacion/acciones.csv") if "revision" not in p.parts):
    viejo = next((a / f for a in ANTES if (a / f).exists()), None)
    if viejo is None:
        continue
    a, n = pd.read_csv(viejo), pd.read_csv(f)
    quitadas = sorted(set(a.nombre) - set(n.nombre))
    nuevas = sorted(set(n.nombre) - set(a.nombre))
    filas.append({"escenario": f.parent.parent.name,
                  "antes_k€/año": round(a.anual_eur.sum() / 1e3, 1), "ahora_k€/año": round(n.anual_eur.sum() / 1e3, 1),
                  "Δ": round((n.anual_eur.sum() - a.anual_eur.sum()) / 1e3, 1),
                  "quitadas": ", ".join(quitadas) or "—", "añadidas": ", ".join(nuevas) or "—"})
df = pd.DataFrame(filas)
pd.set_option("display.width", 220)
print(df.to_string(index=False))
print(f"\n{len(df)} repotenciaciones; {int((df.quitadas != '—').sum())} con alguna línea quitada; "
      f"{int((df.añadidas != '—').sum())} con algo añadido (debería ser 0).")
print("Nota: anual_eur es inversión anualizada + O&M, sin pérdidas; el coste con pérdidas sale de comparacion/B14.")
