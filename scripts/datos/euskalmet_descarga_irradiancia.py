"""Descarga la irradiancia de 2025 de una estación de Euskalmet y la agrega a horas UTC.

Uso (desde la raíz del repo, con EUSKALMET_PRIVATE_KEY y EUSKALMET_EMAIL exportadas):
    python scripts/datos/euskalmet_descarga_irradiancia.py            # descarga + agregación
    python scripts/datos/euskalmet_descarga_irradiancia.py --solo-agregar

Notas sobre la API (comprobadas con C03A/K0AY, 21-06-2025 12 h):
- La hora de la ruta es hora LOCAL (Europe/Madrid); el campo dateRange trae el
  intervalo en milisegundos UTC, así que el tiempo UTC se toma de ahí y el cambio
  de hora queda resuelto.
- Cada hora trae 6 valores de 10 minutos (W/m2, medias de 10 min).
- Descarga reanudable: guarda un JSON por día local en data/euskalmet/raw/<est>_<sensor>/.
  Si se corta, al relanzar solo pide los días que faltan.
"""

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from euskalmet_api import BASE_URL, make_token  # noqa: E402

ESTACION, SENSOR = "C03A", "K0AY"  # Zorrotza (Bilbao), piranómetro Kipp & Zonen
MEDIDA = "measuresForSun/irradiance"
ANIO = 2025
HILOS = 4
RAW = Path(f"data/euskalmet/raw/{ESTACION}_{SENSOR}")
SALIDA = Path(f"data/euskalmet/ghi_{ESTACION}_{ANIO}_horaria_utc.csv")


def pedir_hora(token, d: date, hora: int):
    ruta = (f"/euskalmet/readings/forStation/{ESTACION}/{SENSOR}/measures/{MEDIDA}"
            f"/at/{d:%Y/%m/%d}/{hora:02d}")
    for intento in range(4):
        try:
            r = requests.get(BASE_URL + ruta, headers={"Authorization": f"Bearer {token}"}, timeout=60)
            if r.status_code == 404:
                return None  # sin dato para esa hora
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(2 ** intento)
    return {"error": "fallo tras reintentos", "hora": hora}


def descargar():
    RAW.mkdir(parents=True, exist_ok=True)
    clave = os.environ["EUSKALMET_PRIVATE_KEY"]
    email = os.environ["EUSKALMET_EMAIL"]
    d, fin = date(ANIO, 1, 1), date(ANIO, 12, 31)
    while d <= fin:
        fichero = RAW / f"{d:%Y-%m-%d}.json"
        if not fichero.exists():
            token = make_token(clave, email)  # token nuevo por día (caduca en 1 h)
            with ThreadPoolExecutor(HILOS) as ex:
                horas = list(ex.map(lambda h: pedir_hora(token, d, h), range(24)))
            if any(isinstance(h, dict) and "error" in h for h in horas if h):
                print(f"{d}: errores de red, se reintentará en la próxima ejecución")
            else:
                fichero.write_text(json.dumps(horas), encoding="utf-8")
                n = sum(h is not None for h in horas)
                print(f"{d}: {n}/24 horas con datos")
        d += timedelta(days=1)


def agregar():
    filas = []
    for fichero in sorted(RAW.glob(f"{ANIO}-*.json")):  # solo los días locales del año pedido
        for h in json.loads(fichero.read_text(encoding="utf-8")):
            if not h or "values" not in h:
                continue
            inicio_ms = int(h["dateRange"].split("[")[1].split("..")[0])
            for slot, valor in zip(h["slots"], h["values"]):
                minuto = int(slot["lowerEndPointDesc"].split(":")[1])
                t = datetime.fromtimestamp(inicio_ms / 1000, tz=timezone.utc) + timedelta(minutes=minuto)
                filas.append((t, valor))

    s = pd.Series({t: v for t, v in filas}, dtype=float).sort_index()
    s = s.clip(lower=0)  # valores nocturnos ligeramente negativos del piranómetro
    horaria = s.resample("1h").agg(["mean", "count"])
    # Año local completo (Europe/Madrid) expresado en UTC: 2024-12-31 23:00 ... 2025-12-31 22:00 UTC
    idx = pd.date_range(f"{ANIO}-01-01", f"{ANIO + 1}-01-01", freq="1h", tz="Europe/Madrid",
                        inclusive="left").tz_convert("UTC")
    horaria = horaria.reindex(idx)
    local = idx.tz_convert("Europe/Madrid")
    horaria = horaria[~((local.month == 2) & (local.day == 29))]  # 8760 h también en bisiestos
    if POSICIONES_DE:
        # Cada hora toma la marca UTC de la misma posición del año local POSICIONES_DE (8760 h), para
        # que case por posición con la carga y el precio (REE y OMIE se leen por posición).
        dest = pd.date_range(f"{POSICIONES_DE}-01-01", f"{POSICIONES_DE + 1}-01-01", freq="1h",
                             tz="Europe/Madrid", inclusive="left").tz_convert("UTC")
        dest = dest[~((dest.tz_convert("Europe/Madrid").month == 2) & (dest.tz_convert("Europe/Madrid").day == 29))]
        assert len(dest) == len(horaria), (len(dest), len(horaria))
        horaria.index = dest
    horaria.columns = ["ghi_wm2", "n_valores_10min"]
    horaria["n_valores_10min"] = horaria["n_valores_10min"].fillna(0).astype(int)
    horaria.index.name = "timestamp_utc"
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    horaria.to_csv(SALIDA)

    incompletas = horaria[horaria["n_valores_10min"] < 6]
    vacias = horaria["ghi_wm2"].isna()
    print(f"\nGuardado {SALIDA} ({len(horaria)} horas)")
    print(f"Horas sin ningún dato: {vacias.sum()}  |  horas incompletas (<6 valores): {len(incompletas)}")
    print(f"Irradiación anual: {horaria['ghi_wm2'].sum() / 1000:.0f} kWh/m2 (sin rellenar huecos)")
    if vacias.any():
        dias = sorted({t.date() for t in horaria.index[vacias]})
        print(f"Días con alguna hora vacía ({len(dias)}): {', '.join(map(str, dias[:20]))}"
              + (" ..." if len(dias) > 20 else ""))


POSICIONES_DE = None

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anio", type=int, default=ANIO, help="año local a descargar/agregar (por defecto 2025)")
    ap.add_argument("--solo-agregar", action="store_true", help="no descarga; agrega los JSON de data/euskalmet/raw")
    ap.add_argument("--posiciones-de", type=int, help="reubica las horas en las marcas UTC de este año (p. ej. 2025)")
    a = ap.parse_args()
    ANIO, POSICIONES_DE = a.anio, a.posiciones_de
    SALIDA = Path(f"data/euskalmet/ghi_{ESTACION}_{ANIO}_horaria_utc"
                  + (f"_pos{POSICIONES_DE}" if POSICIONES_DE else "") + ".csv")
    if not a.solo_agregar:
        descargar()
    agregar()
