"""Perfil cargado anual 2025 con recarga de VE de 8760 h basada en datos reales.

Uso (desde la raíz del repo):
    python scripts/datos/ve_perfiles_anual.py [--salida profiles/perfil_cargado_2025_anual.csv]

Sustituye a las formas diarias repetidas de perfil_cargado_anual.py. Misma salida y columnas:
  hour (0..8759), residencial, comercial_industrial, ve_hogar_libre, ve_hogar_valle,
  ve_hogar_gestionada, ve_trabajo
Cada columna ve_* está normalizada a máximo 1: solo reparte en el tiempo la energía que fija el
escenario (add_ev_loads: energy_share_residential x energía residencial del año, y split).

Hipótesis y fuentes:
- Recarga en casa: Monte Carlo sobre las sesiones reales del DfT ("Electric Chargepoint Analysis
  2017: Domestics", OGL v3.0). Para cada día de 2025 se sortea el número de sesiones (Poisson, con
  la tasa del DfT por tipo de día y mes, por punto activo) y se toman sesiones reales del mismo
  tipo de día y mes (hora de conexión y energía). Filtros: 0 < E <= 100 kWh, conexión > 0 y
  potencia media <= 7,8 kW.
  - ve_hogar_libre: empieza a cargar al conectar.
  - ve_hogar_valle: empieza en el valle; hora de inicio según la Fig. 3 de Guasch Albareda et al.
    (2025), EPSR 247, 111853 (lectura aproximada del histograma, solo la parte nocturna 00-08 h).
  - ve_hogar_gestionada: inicio uniforme en el valle de forma que la carga acabe antes de las 08 h.
  Potencia del cargador por sesión según la Tabla 1 de Guasch Albareda et al. (2025).
- Recarga en el trabajo (por defecto, --trabajo laborable): forma diaria de ve_trabajo de
  profiles/perfil_cargado.csv (hipótesis D7, ev_profiles.py: llegada al trabajo) solo en días
  laborables; cero en sábados, domingos y festivos. La energía anual no cambia: add_ev_loads la
  reparte entre los días con recarga (p_ref = energía / suma de la columna).
  Alternativa (--trabajo p3tdve): perfil P3.0TDVE de REE 2025, que corresponde a puntos de recarga
  con tarifa propia (punta a las 19 h en laborable), no específicamente al trabajo.
- Tipos de día: laborable, sábado, domingo/festivo. 2025: festivos del País Vasco (holidays,
  subdiv PV). 2017 (DfT): festivos de Inglaterra.
- Hora local: igual que perfil_cargado_anual.py, cada paso toma la hora de reloj; el 30-03 se
  salta la hora 2 y el 26-10 se repite.
"""

import argparse
import importlib.util
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

ANUAL = Path("profiles/perfil_2025_anual.csv")
DIARIO = Path("profiles/perfil_cargado.csv")
DFT = Path("data/dft/electric-chargepoint-analysis-2017-raw-domestics-data.csv")
SALIDA = Path("profiles/perfil_cargado_2025_anual.csv")
ANIO, TZ = 2025, "Europe/Madrid"
N_VEHICULOS, SEMILLA = 10_000, 42
VALLE_FIN_H = 8.0
# Guasch Albareda et al. (2025), Fig. 3: densidad de la hora de inicio, horas 0-7 (lectura aproximada)
INICIO_VALLE = np.array([0.10, 0.48, 0.06, 0.03, 0.02, 0.015, 0.015, 0.015])
# Guasch Albareda et al. (2025), Tabla 1: potencia máxima (centroides, kW) y nº de usuarios
POTENCIA_KW = np.array([3.4, 4.8, 6.6, 9.5, 22.0])
USUARIOS = np.array([11_410, 6_504, 4_668, 830, 24])
TIPOS = ("laborable", "sábado", "domingo/festivo")


def dia_del_anio(idx: pd.DatetimeIndex) -> np.ndarray:
    """Posición (0..364) del día local de cada hora. Coincide con dayofyear - 1 salvo en bisiestos sin el 29-02."""
    return pd.factorize(idx.tz_localize(None).normalize())[0]


def tipo_de_dia(fechas: pd.DatetimeIndex, festivos: set) -> np.ndarray:
    dow = fechas.dayofweek
    fest = np.array([d in festivos for d in fechas.date])
    return np.where((dow == 6) | fest, "domingo/festivo", np.where(dow == 5, "sábado", "laborable"))


def leer_dft() -> pd.DataFrame:
    df = pd.read_csv(DFT, usecols=["CPID", "StartDate", "StartTime", "Energy", "PluginDuration"])
    inicio = pd.to_datetime(df.StartDate + " " + df.StartTime, errors="coerce")
    ok = ((inicio.dt.year == 2017) & (df.Energy > 0) & (df.Energy <= 100) & (df.PluginDuration > 0)
          & (df.Energy / df.PluginDuration <= 7.8))
    df, inicio = df[ok], inicio[ok]
    fest = set(holidays.UK(subdiv="ENG", years=2017))
    return pd.DataFrame({
        "cpid": df.CPID.to_numpy(), "mes": inicio.dt.month.to_numpy(),
        "tipo": tipo_de_dia(pd.DatetimeIndex(inicio.dt.normalize()), fest),
        "hora": ((inicio - inicio.dt.normalize()) / pd.Timedelta(hours=1)).to_numpy(),
        "kwh": df.Energy.to_numpy()})


def sortear_sesiones(dft: pd.DataFrame, rng) -> pd.DataFrame:
    """Sesiones de N_VEHICULOS en cada día de 2025: día, hora de conexión, energía y potencia."""
    d17 = pd.date_range("2017-01-01", "2017-12-31")
    dias17 = pd.Series(1, index=pd.MultiIndex.from_arrays(
        [tipo_de_dia(d17, set(holidays.UK(subdiv="ENG", years=2017))), d17.month])).groupby(level=[0, 1]).sum()
    puntos = dft.groupby("mes").cpid.nunique()
    grupos = dft.groupby(["tipo", "mes"]).indices
    d25 = pd.date_range(f"{ANIO}-01-01", f"{ANIO}-12-31")
    d25 = d25[~((d25.month == 2) & (d25.day == 29))]  # 365 días también en bisiestos
    tipos25 = tipo_de_dia(d25, set(holidays.ES(subdiv="PV", years=ANIO)))
    dia, fila = [], []
    for i, (t, m) in enumerate(zip(tipos25, d25.month)):
        pool = grupos[(t, m)]
        tasa = len(pool) / (dias17[(t, m)] * puntos[m])      # sesiones por punto activo y día
        n = rng.poisson(N_VEHICULOS * tasa)
        dia.append(np.full(n, i))
        fila.append(rng.choice(pool, n))
    dia, fila = np.concatenate(dia), np.concatenate(fila)
    pot = rng.choice(POTENCIA_KW, size=len(dia), p=USUARIOS / USUARIOS.sum())
    return pd.DataFrame({"dia": dia, "hora": dft.hora.to_numpy()[fila], "kwh": dft.kwh.to_numpy()[fila],
                         "kw": pot}), tipos25


def energia_horaria(inicio_h, dur_h, kw, n_horas) -> np.ndarray:
    """kWh por hora de reloj (0..n_horas-1) de cargas a potencia constante; lo que pasa del 31-12 vuelve al 1-1."""
    extra, paso = 72, 60
    n = (n_horas + extra) * paso
    a = np.clip(np.round(inicio_h * paso).astype(int), 0, n)
    b = np.clip(np.round((inicio_h + dur_h) * paso).astype(int), 0, n)
    diff = np.zeros(n + 1)
    np.add.at(diff, a, kw)
    np.add.at(diff, b, -kw)
    kwh = np.cumsum(diff[:-1]).reshape(-1, paso).sum(axis=1) / paso
    out = kwh[:n_horas].copy()
    out[:extra] += kwh[n_horas:]
    return out


def columnas_hogar(s: pd.DataFrame, rng) -> dict:
    n_horas = 365 * 24
    dur = s.kwh.to_numpy() / s.kw.to_numpy()
    conexion = s.dia.to_numpy() * 24 + s.hora.to_numpy()
    # Noche en que se carga: la misma si se conecta antes de las 08 h, si no la siguiente
    noche = (s.dia.to_numpy() + (s.hora.to_numpy() >= VALLE_FIN_H)) * 24.0
    h_valle = rng.choice(len(INICIO_VALLE), size=len(s), p=INICIO_VALLE / INICIO_VALLE.sum()) + rng.random(len(s))
    valle = np.maximum(noche + h_valle, conexion)
    hueco = np.maximum(VALLE_FIN_H - dur, 0.0)
    gestionada = np.maximum(noche + rng.random(len(s)) * hueco, conexion)
    return {"ve_hogar_libre": energia_horaria(conexion, dur, s.kw.to_numpy(), n_horas),
            "ve_hogar_valle": energia_horaria(valle, dur, s.kw.to_numpy(), n_horas),
            "ve_hogar_gestionada": energia_horaria(gestionada, dur, s.kw.to_numpy(), n_horas)}


def trabajo_laborable(idx: pd.DatetimeIndex, tipos_dia: np.ndarray) -> np.ndarray:
    """Forma diaria de recarga en el trabajo (D7) en los días laborables; cero el resto."""
    forma = pd.read_csv(DIARIO).set_index("hour")["ve_trabajo"]
    laborable = tipos_dia[dia_del_anio(idx)] == "laborable"
    return forma.reindex(idx.hour).to_numpy() * laborable


def p3tdve(idx: pd.DatetimeIndex) -> np.ndarray:
    spec = importlib.util.spec_from_file_location("ree", Path(__file__).with_name("ree_perfiles_carga_2025.py"))
    ree = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ree)
    df = ree.leer_perfiles(ANIO)
    if not df.index.equals(idx):
        raise SystemExit("El índice horario de REE no coincide con el del año local")
    return df["P3.0TDVE"].astype(float).to_numpy()


def resumen(out: pd.DataFrame, idx: pd.DatetimeIndex, tipos_dia: np.ndarray):
    hora, mes = idx.hour, idx.month
    tipo = pd.Series(tipos_dia).reindex(dia_del_anio(idx)).to_numpy()
    print(f"{'columna':22s} {'00-08 h':>8s} {'17-22 h':>8s} {'inv/ver':>8s}  hora punta media (lab | sáb | dom)")
    for c in [c for c in out.columns if c.startswith("ve_")]:
        e = out[c].to_numpy()
        noche = e[hora < 8].sum() / e.sum()
        tarde = e[(hora >= 17) & (hora < 22)].sum() / e.sum()
        inv = e[np.isin(mes, [12, 1, 2])].sum() / 90
        ver = e[np.isin(mes, [6, 7, 8])].sum() / 92
        puntas = [int(pd.Series(e[tipo == t]).groupby(hora[tipo == t]).mean().idxmax()) for t in TIPOS]
        print(f"{c:22s} {100 * noche:7.1f}% {100 * tarde:7.1f}% {inv / ver:8.2f}  {puntas[0]:2d} h | {puntas[1]:2d} h | {puntas[2]:2d} h")


def main():
    global ANIO
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anio", type=int, default=ANIO, help="año del perfil de REE y del calendario (festivos)")
    ap.add_argument("--semilla", type=int, default=SEMILLA, help="semilla del Monte Carlo de sesiones (42 = la del artículo)")
    ap.add_argument("--entrada", type=Path, help="perfil anual de REE; por defecto profiles/perfil_<año>_anual.csv")
    ap.add_argument("--salida", type=Path, help="por defecto profiles/perfil_cargado_<año>_anual[_s<semilla>].csv")
    ap.add_argument("--trabajo", choices=["laborable", "p3tdve"], default="laborable",
                    help="laborable: forma D7 solo en días laborables; p3tdve: perfil P3.0TDVE de REE")
    args = ap.parse_args()
    ANIO = args.anio
    entrada = args.entrada or Path(f"profiles/perfil_{ANIO}_anual.csv")
    if args.salida is None:
        args.salida = Path(f"profiles/perfil_cargado_{ANIO}_anual"
                           + ("" if args.semilla == SEMILLA else f"_s{args.semilla}") + ".csv")

    anual = pd.read_csv(entrada)[["hour", "residencial", "comercial_industrial"]]
    idx = pd.date_range(f"{ANIO}-01-01", f"{ANIO + 1}-01-01", freq="1h", tz=TZ, inclusive="left")
    idx = idx[~((idx.month == 2) & (idx.day == 29))]  # 8760 h también en bisiestos
    if len(idx) != len(anual):
        raise SystemExit(f"{entrada}: {len(anual)} horas, se esperaban {len(idx)}")
    rng = np.random.default_rng(args.semilla)

    dft = leer_dft()
    sesiones, tipos25 = sortear_sesiones(dft, rng)
    print(f"DfT: {len(dft)} sesiones válidas; sorteadas {len(sesiones)} sesiones en {ANIO} "
          f"({len(sesiones) / N_VEHICULOS / 365:.2f} por vehículo y día, {sesiones.kwh.mean():.1f} kWh de media)")
    hogar = columnas_hogar(sesiones, rng)

    reloj = dia_del_anio(idx) * 24 + idx.hour      # hora de reloj de cada paso (30-03 y 26-10)
    out = anual.copy()
    for c, serie in hogar.items():
        out[c] = serie[reloj]
    out["ve_trabajo"] = trabajo_laborable(idx, tipos25) if args.trabajo == "laborable" else p3tdve(idx)
    fest = sorted(d for d in holidays.ES(subdiv="PV", years=ANIO) if pd.Timestamp(d).dayofweek < 5)
    print(f"Festivos de {ANIO} en día laborable (País Vasco, sin los locales): {len(fest)}: "
          + ", ".join(pd.Timestamp(d).strftime("%d/%m") for d in fest))
    for c in [c for c in out.columns if c.startswith("ve_")]:
        out[c] = (out[c] / out[c].max()).round(6)

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.salida, index=False)
    print(f"Guardado {args.salida} ({len(out)} horas)\n")
    resumen(out, idx, tipos25)


if __name__ == "__main__":
    main()
