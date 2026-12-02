"""Perfil anual de carga 2025 (8760 h) a partir de los perfiles finales de REE.

Uso (desde la raíz del repo):
    python scripts/datos/ree_perfiles_carga_2025.py
    python scripts/datos/ree_perfiles_carga_2025.py --con-ve
    python scripts/datos/ree_perfiles_carga_2025.py --datadis data/datadis/bizkaia_2025.csv

Entrada: ficheros PERFF_2025MM.gz de REE (perfiles finales, uno por mes) en
data/ree/perfiles_finales_2025/. Columnas: AÑO;MES;DIA;HORA;VERANO/INVIERNO;
P2.0TD;P3.0TD;P3.0TDVE. Las filas van en orden cronológico real desde las 00:00
locales del 1 de enero (el 30-03 tiene 23 filas y el 26-10, 25), así que la fila i
es la hora i del año local, igual que en los perfiles de irradiancia y precio.

Correspondencia: residencial = P2.0TD, comercial_industrial = P3.0TD, ve = P3.0TDVE.

Normalización: cada columna se divide por su máximo anual, de modo que el factor
vale 1 en la hora punta del año y p_mw de load.csv es la potencia punta de cada carga.

--datadis (opcional): reescala la energía de cada día del perfil residencial con la
energía diaria real de Bizkaia (CSV de Datadis: date;sumEnergy_kWh...). Los días sin
dato usan el cociente medio Datadis/REE de su mes. La forma dentro del día no cambia.

Salida: profiles/perfil_2025_anual.csv  (hour, residencial, comercial_industrial[, ve])
"""

import argparse
import gzip
import io
import re
from pathlib import Path

import numpy as np
import pandas as pd

ENTRADA = Path("data/ree/perfiles_finales_2025")
SALIDA = Path("profiles/perfil_2025_anual.csv")
ANIO = 2025
TZ = "Europe/Madrid"
COLUMNAS = {"P2.0TD": "residencial", "P3.0TD": "comercial_industrial", "P3.0TDVE": "ve"}


def sin_29_feb(idx: pd.DatetimeIndex) -> np.ndarray:
    """Máscara que quita el 29 de febrero de los años bisiestos: el modelo trabaja con 8760 h."""
    return ~((idx.month == 2) & (idx.day == 29))


def leer_perfiles(anio: int = ANIO, entrada: Path | None = None) -> pd.DataFrame:
    entrada = Path(entrada) if entrada else Path(f"data/ree/perfiles_finales_{anio}")
    ficheros = {}
    for f in entrada.glob(f"*PERFF_{anio}*.gz"):
        m = re.search(rf"PERFF_{anio}(\d\d)", f.name)
        if m:
            ficheros[int(m.group(1))] = f
    faltan = sorted(set(range(1, 13)) - set(ficheros))
    if faltan:
        raise SystemExit(f"Faltan los meses {faltan} en {entrada}")
    partes = []
    for mes in range(1, 13):
        texto = gzip.open(ficheros[mes]).read().decode("latin-1")
        d = pd.read_csv(io.StringIO(texto), sep=";", header=0).iloc[:, :8]
        d.columns = ["anio", "mes", "dia", "hora", "verano", "P2.0TD", "P3.0TD", "P3.0TDVE"]
        partes.append(d)
    df = pd.concat(partes, ignore_index=True)

    idx = pd.date_range(f"{anio}-01-01", f"{anio + 1}-01-01", freq="1h", tz=TZ, inclusive="left")
    if len(df) != len(idx):
        raise SystemExit(f"Se esperaban {len(idx)} horas y hay {len(df)}")
    # Comprobación: la fecha de cada fila coincide con la fecha local de su hora
    fechas_ree = pd.to_datetime(df[["anio", "mes", "dia"]].rename(
        columns={"anio": "year", "mes": "month", "dia": "day"}))
    fechas_idx = pd.to_datetime(idx.tz_localize(None).normalize())
    # La hora REE k cubre (k-1, k]: su inicio es la hora k-1, siempre el mismo día local
    if not (fechas_ree.to_numpy() == fechas_idx.to_numpy()).all():
        raise SystemExit("Las fechas de los ficheros de REE no casan con el año local")
    df.index = idx
    return df[sin_29_feb(df.index)]


def ajuste_datadis(serie: pd.Series, fichero: Path) -> pd.Series:
    dd = pd.read_csv(fichero, sep=";", encoding="cp1252", index_col=False)
    dd["fecha"] = pd.to_datetime(dd["date"]).dt.date
    real = dd.groupby("fecha")["sumEnergy_kWh"].sum()

    dia = pd.Series(serie.index.date, index=serie.index)
    perfil_diario = serie.groupby(dia.to_numpy()).sum()
    comunes = perfil_diario.index.intersection(real.index)
    # Cociente día a día, con ambas series normalizadas a su media en los días comunes
    cociente = (real[comunes] / real[comunes].mean()) / (perfil_diario[comunes] / perfil_diario[comunes].mean())
    cociente.index = pd.to_datetime(cociente.index)
    # Media mensual; un mes sin ningún dato (p. ej. julio) se interpola entre sus vecinos
    mensual = (cociente.groupby(cociente.index.month).mean()
               .reindex(range(1, 13)).interpolate(limit_direction="both"))
    sin_mes = sorted(set(range(1, 13)) - set(cociente.index.month))
    if sin_mes:
        print(f"Datadis: meses sin ningún dato {sin_mes}, interpolados entre los meses vecinos")
    factor_dia = pd.Series(
        [cociente[pd.Timestamp(d)] if pd.Timestamp(d) in cociente.index else mensual[pd.Timestamp(d).month]
         for d in perfil_diario.index],
        index=perfil_diario.index)
    print(f"Datadis: {len(comunes)} días con dato, {len(perfil_diario) - len(comunes)} rellenados con la media mensual")
    print(f"  cociente diario Datadis/REE: mín {cociente.min():.2f}, máx {cociente.max():.2f}")
    return serie * dia.map(factor_dia).to_numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--con-ve", action="store_true", help="añade la columna 've' (P3.0TDVE)")
    ap.add_argument("--datadis", type=Path, help="CSV diario de Datadis para ajustar el residencial")
    ap.add_argument("--anio", type=int, default=ANIO, help="año de los perfiles finales (data/ree/perfiles_finales_<año>)")
    ap.add_argument("--salida", type=Path, help="por defecto profiles/perfil_<año>_anual.csv")
    args = ap.parse_args()

    df = leer_perfiles(args.anio)
    cols = ["P2.0TD", "P3.0TD"] + (["P3.0TDVE"] if args.con_ve else [])
    out = pd.DataFrame({COLUMNAS[c]: df[c].astype(float) for c in cols}, index=df.index)
    if args.datadis:
        out["residencial"] = ajuste_datadis(out["residencial"], args.datadis)

    out = out / out.max()
    salida = args.salida or Path(f"profiles/perfil_{args.anio}_anual.csv")
    salida.parent.mkdir(parents=True, exist_ok=True)
    res = out.reset_index(drop=True)
    res.insert(0, "hour", np.arange(len(res)))
    res.round(6).to_csv(salida, index=False)

    print(f"Guardado {salida} ({len(res)} horas)")
    for c in out.columns:
        punta = out[c].idxmax()
        print(f"  {c:21s} factor medio {out[c].mean():.3f} | punta {punta:%Y-%m-%d %H:%M} local")


if __name__ == "__main__":
    main()
