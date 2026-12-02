"""Descarga el precio marginal del mercado diario de OMIE (zona española) para 2025.

Uso (desde la raíz del repo):
    python scripts/datos/omie_descarga_precios.py               # descarga + agregación
    python scripts/datos/omie_descarga_precios.py --solo-agregar

Ficheros diarios marginalpdbc_AAAAMMDD.1 de OMIE. Formato de cada línea de datos:
    año;mes;día;periodo;precio_PT;precio_ES;
- Hasta el 30-09-2025, periodos horarios (23, 24 o 25 según el cambio de hora).
- Desde el 01-10-2025, periodos de 15 min (92, 96 o 100). Se agregan a la media
  horaria, igual que se hace para la facturación.
Los periodos son consecutivos en tiempo real desde las 00:00 locales, así que el
instante UTC de cada uno es (medianoche local en UTC) + (periodo - 1) * duración,
lo que resuelve los días de 23 y 25 h sin casos especiales.

Salidas:
  data/omie/precio_es_2025_horario_utc.csv  timestamp_utc, price_eur_mwh, n_periodos
  data/omie/precio_es_2025_perfil.csv       hour, price_eur_mwh (formato de profiles.price)
"""

import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ANIO = 2025
TZ = "Europe/Madrid"
RAW = Path(f"data/omie/raw/marginalpdbc_{ANIO}")
SALIDA = Path(f"data/omie/precio_es_{ANIO}_horario_utc.csv")
PERFIL = Path(f"data/omie/precio_es_{ANIO}_perfil.csv")
URL = "https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc&filename={nombre}"


def descargar():
    RAW.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (TFG UPV/EHU, descarga de precios OMIE)"
    d, fin = date(ANIO, 1, 1), date(ANIO, 12, 31)
    while d <= fin:
        destino = RAW / f"marginalpdbc_{d:%Y%m%d}.txt"
        if not destino.exists():
            ok = False
            for version in (1, 2, 3):  # OMIE puede publicar versiones corregidas
                nombre = f"marginalpdbc_{d:%Y%m%d}.{version}"
                for intento in range(4):
                    try:
                        r = s.get(URL.format(nombre=nombre), timeout=60)
                        break
                    except requests.RequestException:
                        time.sleep(2 ** intento)
                else:
                    r = None
                if r is not None and r.status_code == 200 and "MARGINALPDBC" in r.text[:50]:
                    destino.write_text(r.text, encoding="utf-8")
                    ok = True
                    break
            print(f"{d}: {'ok' if ok else 'NO DISPONIBLE'}")
            time.sleep(0.3)
        d += timedelta(days=1)


def leer_dia(fichero: Path) -> pd.Series:
    filas = []
    for linea in fichero.read_text(encoding="utf-8").splitlines():
        partes = linea.strip().rstrip(";").split(";")
        if len(partes) < 6 or not partes[0].isdigit():
            continue  # cabecera "MARGINALPDBC;" y cierre "*"
        filas.append((int(partes[3]), float(partes[5].replace(",", "."))))
    filas.sort()
    n = len(filas)
    if n in (23, 24, 25):
        paso = 60
    elif n in (92, 96, 100):
        paso = 15
    else:
        raise ValueError(f"{fichero.name}: {n} periodos, no reconocido")
    dia = pd.Timestamp(fichero.stem.split("_")[1]).tz_localize(TZ)
    inicio = dia.tz_convert("UTC")
    tiempos = [inicio + pd.Timedelta(minutes=paso * (p - 1)) for p, _ in filas]
    return pd.Series([v for _, v in filas], index=pd.DatetimeIndex(tiempos))


def agregar():
    serie = pd.concat([leer_dia(f) for f in sorted(RAW.glob("*.txt"))]).sort_index()
    horaria = serie.resample("1h").agg(["mean", "count"])
    idx = pd.date_range(f"{ANIO}-01-01", f"{ANIO + 1}-01-01", freq="1h", tz=TZ,
                        inclusive="left").tz_convert("UTC")
    horaria = horaria.reindex(idx)
    local = idx.tz_convert(TZ)
    horaria = horaria[~((local.month == 2) & (local.day == 29))]  # 8760 h también en bisiestos
    horaria.columns = ["price_eur_mwh", "n_periodos"]
    horaria["n_periodos"] = horaria["n_periodos"].fillna(0).astype(int)
    horaria.index.name = "timestamp_utc"
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    horaria.to_csv(SALIDA)

    vacias = horaria["price_eur_mwh"].isna()
    print(f"\nGuardado {SALIDA} ({len(horaria)} horas)")
    print(f"Horas sin precio: {vacias.sum()}")
    p = horaria["price_eur_mwh"]
    print(f"Precio medio: {p.mean():.2f} €/MWh  |  mín {p.min():.2f}  |  máx {p.max():.2f}")
    print(f"Horas con precio <= 0: {(p <= 0).sum()}  |  con precio < 0: {(p < 0).sum()}")
    print("Medias mensuales (€/MWh):")
    mensual = p.tz_convert(TZ).groupby(lambda t: t.month).mean().round(1)
    print("  " + "  ".join(f"{m:02d}:{v}" for m, v in mensual.items()))

    if vacias.any():
        print(f"Primeras horas vacías: {list(horaria.index[vacias][:10])}")
    else:
        perfil = pd.DataFrame({"hour": range(len(horaria)), "price_eur_mwh": p.to_numpy()})
        perfil.to_csv(PERFIL, index=False)
        print(f"Perfil para profiles.price: {PERFIL}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anio", type=int, default=ANIO, help="año a descargar/agregar (por defecto 2025)")
    ap.add_argument("--solo-agregar", action="store_true", help="no descarga; agrega los ficheros de data/omie/raw")
    a = ap.parse_args()
    ANIO = a.anio
    RAW = Path(f"data/omie/raw/marginalpdbc_{ANIO}")
    SALIDA = Path(f"data/omie/precio_es_{ANIO}_horario_utc.csv")
    PERFIL = Path(f"data/omie/precio_es_{ANIO}_perfil.csv")
    if not a.solo_agregar:
        descargar()
    agregar()
