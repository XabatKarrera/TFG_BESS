"""B10: perfil horario de consumo eléctrico de bombas de calor residenciales en España (When2Heat).

Uso (desde la raíz del repo):
    python scripts/datos/when2heat_bomba_calor.py [--anio 2022] [--entrada data/when2heat/when2heat.csv]

Fuente: Open Power System Data, When2Heat Heating Profiles, versión 2023-07-27
(https://doi.org/10.25832/when2heat/2023-07-27; Ruhnau, Hirth y Praktiknjo, Sci. Data 6, 189, 2019).
Series horarias nacionales de 2008 a 2022: demanda de calor (MW) y COP.

Hipótesis (a confirmar con el tutor):
- Viviendas (SFH + MFH); sin terciario (COM).
- Bomba de calor aire-agua (ASHP): calefacción con radiadores (COP_ASHP_radiator) y ACS con COP_ASHP_water.
- Consumo eléctrico horario = calor de calefacción / COP_radiador + calor de ACS / COP_ACS.
- Año local Europe/Madrid (8760 h; el año elegido no puede ser bisiesto) y uso por posición horaria,
  igual que los perfiles de REE y OMIE.

Salida: profiles/bomba_calor_es_<año>.csv con
  hour (0..8759), bomba_calor (consumo eléctrico normalizado a máximo 1), calor_mw, electrico_mw.
El escalado (penetración en 2050) se hace en el escenario, no aquí.
"""
from __future__ import annotations

import argparse
import calendar
from pathlib import Path

import pandas as pd

CC = "ES"
CALOR = {"space": [f"{CC}_heat_demand_space_SFH", f"{CC}_heat_demand_space_MFH"],
         "water": [f"{CC}_heat_demand_water_SFH", f"{CC}_heat_demand_water_MFH"]}
COP = {"space": f"{CC}_COP_ASHP_radiator", "water": f"{CC}_COP_ASHP_water"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anio", type=int, default=2022, help="año de When2Heat (2008-2022, no bisiesto)")
    ap.add_argument("--entrada", type=Path, default=Path("data/when2heat/when2heat.csv"))
    ap.add_argument("--salida", type=Path, help="por defecto profiles/bomba_calor_es_<año>.csv")
    a = ap.parse_args()
    if calendar.isleap(a.anio):
        raise SystemExit(f"{a.anio} es bisiesto: elige un año de 8760 h")
    if not a.entrada.is_file():
        raise SystemExit(f"No existe {a.entrada}. Descárgalo de "
                         "https://data.open-power-system-data.org/when2heat/2023-07-27/when2heat.csv")

    with open(a.entrada, encoding="utf-8") as f:
        primera = f.readline()
    sep = ";" if primera.count(";") > primera.count(",") else ","
    cab = pd.read_csv(a.entrada, sep=sep, nrows=0).columns
    necesarias = ["utc_timestamp", *CALOR["space"], *CALOR["water"], *COP.values()]
    faltan = [c for c in necesarias if c not in cab]
    if faltan:
        es = [c for c in cab if c.startswith(f"{CC}_")]
        raise SystemExit(f"Faltan columnas {faltan}.\nColumnas de {CC} disponibles: {es}")
    df = pd.read_csv(a.entrada, sep=sep, usecols=necesarias, low_memory=False)
    for col in necesarias[1:]:   # decimal con coma o con punto, según la versión del fichero
        if df[col].dtype == object:
            df[col] = pd.to_numeric(df[col].str.replace(",", ".", regex=False), errors="coerce")

    df.index = pd.to_datetime(df["utc_timestamp"], utc=True)
    idx = pd.date_range(f"{a.anio}-01-01", f"{a.anio + 1}-01-01", freq="1h", tz="Europe/Madrid",
                        inclusive="left").tz_convert("UTC")
    df = df[~df.index.duplicated()].reindex(idx)
    huecos = df[necesarias[1:]].isna().any(axis=1)
    if huecos.sum() > 2:
        raise SystemExit(f"{a.anio}: {int(huecos.sum())} horas sin dato (máximo 2 se interpolan)")
    if huecos.any():
        print(f"{a.anio}: horas sin dato en When2Heat, interpoladas: "
              f"{[str(h) for h in idx[huecos.to_numpy()].tz_convert('Europe/Madrid')]}")
    df[necesarias[1:]] = df[necesarias[1:]].interpolate(limit=2, limit_direction="both")
    df = df.reset_index(drop=True)
    if df[necesarias[1:]].isna().any().any():
        raise SystemExit(f"{a.anio}: hay valores vacíos en las columnas usadas")

    calor_sp, calor_w = df[CALOR["space"]].sum(axis=1), df[CALOR["water"]].sum(axis=1)
    elec = calor_sp / df[COP["space"]] + calor_w / df[COP["water"]]
    out = pd.DataFrame({"hour": range(8760), "bomba_calor": (elec / elec.max()).round(6),
                        "calor_mw": (calor_sp + calor_w).round(1), "electrico_mw": elec.round(1)})
    salida = a.salida or Path(f"profiles/bomba_calor_es_{a.anio}.csv")
    salida.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(salida, index=False)

    loc = pd.Series(idx.tz_convert("Europe/Madrid"))
    mes = loc.dt.month
    print(f"Guardado {salida} (8760 h, {CC}, {a.anio})")
    print(f"  calor anual: {(calor_sp + calor_w).sum() / 1e6:.1f} TWh (ACS {calor_w.sum() / (calor_sp + calor_w).sum():.0%})"
          f" | electricidad: {elec.sum() / 1e6:.1f} TWh | SPF medio {((calor_sp + calor_w).sum() / elec.sum()):.2f}")
    print(f"  horas equivalentes a plena carga: {elec.sum() / elec.max():.0f} h | punta {loc[elec.idxmax()]:%Y-%m-%d %H:%M} local")
    print(f"  reparto invierno (dic-feb) / verano (jun-ago) de la electricidad: "
          f"{elec[mes.isin([12, 1, 2])].sum() / elec.sum():.0%} / {elec[mes.isin([6, 7, 8])].sum() / elec.sum():.0%}")


if __name__ == "__main__":
    main()
