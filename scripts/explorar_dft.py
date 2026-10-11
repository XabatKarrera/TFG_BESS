"""Resumen de las sesiones de recarga doméstica del DfT (2017) por tipo de día.
Uso: python explorar_dft.py  (solo lee e imprime)
Filtros: inicio en 2017, 0 < energía <= 100 kWh, conexión > 0 y potencia media <= 7,8 kW.
"""
from pathlib import Path
import pandas as pd

F = Path("data/dft/electric-chargepoint-analysis-2017-raw-domestics-data.csv")
df = pd.read_csv(F, usecols=["CPID", "StartDate", "StartTime", "Energy", "PluginDuration"])
n0 = len(df)
df["inicio"] = pd.to_datetime(df.StartDate + " " + df.StartTime, errors="coerce")
df = df[df.inicio.dt.year == 2017]
n_2017 = len(df)
kw = df.Energy / df.PluginDuration
df = df[(df.Energy > 0) & (df.Energy <= 100) & (df.PluginDuration > 0) & (kw <= 7.8)]
print(f"Sesiones: {n0} en el fichero, {n_2017} empiezan en 2017, {len(df)} tras filtrar "
      f"({100 * len(df) / n_2017:.1f} %); {df.CPID.nunique()} puntos de recarga")

try:
    import holidays
    fest = set(holidays.UK(subdiv="ENG", years=2017))
    nota = "festivos de Inglaterra incluidos en domingo/festivo"
except ImportError:
    fest = set()
    nota = "sin paquete holidays: los festivos cuentan como laborable"

def tipo(fecha):
    if fecha.dayofweek == 5:
        return "sábado"
    if fecha.dayofweek == 6 or fecha.date() in fest:
        return "domingo/festivo"
    return "laborable"

df["tipo"] = df.inicio.dt.normalize().map(tipo)
n_dias = pd.Series([tipo(d) for d in pd.date_range("2017-01-01", "2017-12-31")]).value_counts()
print(f"Tipos de día: {nota}\n")

orden = ["laborable", "sábado", "domingo/festivo"]
g = df.groupby("tipo")
res = pd.DataFrame({
    "días": n_dias, "sesiones/día": g.size() / n_dias,
    "kWh medios": g.Energy.mean(), "kWh mediana": g.Energy.median(),
    "conexión media (h)": g.PluginDuration.mean(), "conexión mediana (h)": g.PluginDuration.median(),
}).loc[orden]
print("Por tipo de día:")
print(res.round(2).to_string(), "\n")

hora = (pd.crosstab(df.inicio.dt.hour, df.tipo, normalize="columns") * 100)[orden]
hora.index.name = "hora de conexión"
print("Reparto de la hora de conexión (% de las sesiones de cada tipo de día):")
print(hora.round(1).to_string(), "\n")

mes = df.groupby(df.inicio.dt.month).agg(sesiones=("Energy", "size"), puntos=("CPID", "nunique"),
                                         kWh_medios=("Energy", "mean"))
mes["sesiones_por_punto"] = mes.sesiones / mes.puntos
print("Por mes (sesiones_por_punto corrige el crecimiento del nº de puntos durante 2017):")
print(mes.round(2).to_string())
