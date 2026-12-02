"""Cota física de la batería: ¿cabe la energía diaria por debajo del límite de carga?

Para cada elemento (línea o trafo) y día: exceso S = Σ max(carga−lim, 0) y hueco
H = Σ max(lim−carga, 0)·η (rendimiento ida y vuelta). Si S > H, ninguna batería
aguas abajo puede cumplir ese día, sea cual sea su tamaño (cota optimista: ignora el
orden de las horas y las pérdidas). La carga en % se toma como proxy de la potencia.

Uso: python scripts/analisis/energia_diaria.py results/<escenario>/diagnostico [--lim 80] [--eta 0.9]
"""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("carpeta", type=Path)
ap.add_argument("--lim", type=float, default=80.0)
ap.add_argument("--eta", type=float, default=0.9)
ap.add_argument("--elemento", default=None, help="elemento de la figura (por defecto, el de más días imposibles)")
a = ap.parse_args()

df = pd.concat([
    pd.read_csv(a.carpeta / "lineas.csv", usecols=["hora", "nombre", "carga_pct"]),
    pd.read_csv(a.carpeta / "trafos.csv", usecols=["hora", "nombre", "carga_pct"]),
])
df["dia"] = df["hora"] // 24
df["exceso"] = (df["carga_pct"] - a.lim).clip(lower=0)
df["hueco"] = (a.lim - df["carga_pct"]).clip(lower=0) * a.eta

d = df.groupby(["nombre", "dia"])[["exceso", "hueco"]].sum().reset_index()
d["con_sobrecarga"] = d["exceso"] > 0
d["imposible"] = d["exceso"] > d["hueco"]

res = (d.groupby("nombre")
         .agg(dias_sobrecarga=("con_sobrecarga", "sum"), dias_imposibles=("imposible", "sum"),
              exceso_total_pct_h=("exceso", "sum"))
         .query("dias_sobrecarga > 0").sort_values("dias_imposibles", ascending=False))
print(f"Límite {a.lim} %, η = {a.eta}\n")
print(res.to_string())

out = a.carpeta / "energia_diaria.csv"
d.to_csv(out, index=False)

peor = a.elemento or res.index[0]
x = d[d["nombre"] == peor]
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(x["dia"], x["exceso"], label="Exceso a desplazar S (%·h)")
ax.plot(x["dia"], x["hueco"], label=f"Hueco para recargar H·η (%·h)")
ax.fill_between(x["dia"], x["hueco"], x["exceso"], where=x["imposible"], color="red", alpha=0.3,
                label="Días imposibles para cualquier batería")
ax.set_xlabel("Día del año"); ax.set_ylabel("%·h"); ax.set_title(f"{peor}: energía diaria frente al límite del {a.lim:.0f} %")
ax.legend(); fig.tight_layout()
nombre_fig = "energia_diaria" + (f"_{peor.replace(' ', '_')}" if a.elemento else "") + ".png"
fig.savefig(a.carpeta / nombre_fig, dpi=150)
print(f"\nDetalle diario: {out}\nFigura: {a.carpeta / nombre_fig}")
