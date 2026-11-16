"""Construcción de la red de prueba y de los perfiles temporales del escenario."""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd
import pandapower as pp
from pandapower.control import DiscreteTapControl, run_control
import pvlib

from .config import PROJECT_ROOT
from .network_io import load_network_csv


def build_network(scenario: dict) -> pp.pandapowerNet:
    """Devuelve la red base del escenario (sin perfiles aplicados).

    La red se carga desde la carpeta indicada en ``network.folder`` (un CSV por tabla).
    Las cargas de esos ficheros son los valores de referencia (punta) que después
    escalan los perfiles horarios. La fotovoltaica del escenario se añade encima,
    con potencia 0 hasta que se aplica el perfil de cada hora.
    """
    folder = PROJECT_ROOT / scenario["network"]["folder"]
    net = load_network_csv(folder)
    validate_scenario_buses(scenario, net, folder)

    scaling = scenario["network"].get("load_scaling", 1.0)
    net.load["p_ref_mw"] = net.load.p_mw * scaling
    net.load["q_ref_mvar"] = net.load.q_mvar * scaling
    apply_demand_growth(net, scenario.get("demand_growth") or {})

    # Generadores que ya traiga la red: su p_mw del fichero es su potencia pico
    net.sgen["p_peak_mw"] = net.sgen.p_mw.astype(float)
    for bus, p_peak in scenario.get("pv", {}).get("buses", {}).items():
        idx = pp.create_sgen(net, bus=int(bus), p_mw=0.0, q_mvar=0.0, name=f"PV_{bus}", type="PV")
        net.sgen.loc[idx, "p_peak_mw"] = float(p_peak)
    add_new_pv(net, (scenario.get("pv") or {}).get("new_total_mw", 0.0))
    if scenario.get("ev"):
        add_ev_loads(net, scenario["ev"], build_profiles(scenario), scenario["time"]["timestep_hours"])
    if scenario.get("heat_pump"):   # la función valida la cuota (< 0 es error, 0 no añade nada)
        add_heat_pump_loads(net, scenario["heat_pump"], build_profiles(scenario), scenario["time"]["timestep_hours"])
    if scenario.get("nueva_demanda"):
        add_nueva_demanda(net, scenario["nueva_demanda"])
    add_tap_controllers(net, scenario.get("oltc") or {})
    return net


# Permisos de acceso flexibles de la demanda (CNMC, resolución de 31-07-2026, BOE-A-2026-17571):
# horas locales [inicio, fin) en que el cliente puede consumir. Tipo 0, patrón 0.1 (anexo I.7).
PATRONES_ACCESO = {"0.1": ((0, 8), (11, 18))}
ZONA_ACCESO = "Europe/Madrid"


def add_nueva_demanda(net: pp.pandapowerNet, nd: dict) -> int:
    """Añade el cliente nuevo de ``nueva_demanda`` como una carga más (después del crecimiento
    de la demanda, que no le afecta). Su perfil es ``load_nueva_firme`` (1 todas las horas) o
    ``load_nueva_flexible`` (1 en las horas permitidas del patrón, 0 en el resto)."""
    bus, p = int(nd["bus"]), float(nd["p_mw"])
    if bus not in net.bus.index:
        raise ValueError(f"nueva_demanda: el nudo {bus} no existe en la red")
    acceso = str(nd.get("acceso", "firme"))
    if acceso not in ("firme", "flexible"):
        raise ValueError(f"nueva_demanda.acceso debe ser 'firme' o 'flexible', no '{acceso}'")
    cos_phi = float(nd.get("cos_phi", 1.0))
    q = p * float(np.tan(np.arccos(cos_phi)))
    idx = pp.create_load(net, bus=bus, p_mw=0.0, q_mvar=0.0, name=f"nueva_{acceso}_{bus}")
    net.load.loc[idx, ["p_ref_mw", "q_ref_mvar"]] = [p, q]
    net.load.loc[idx, "categoria"] = f"nueva_{acceso}"
    return idx


def perfil_acceso(index: pd.DatetimeIndex, patron: str) -> np.ndarray:
    """1 en las horas locales permitidas del patrón y 0 en el resto (``index`` con zona horaria)."""
    if patron not in PATRONES_ACCESO:
        raise ValueError(f"nueva_demanda.patron '{patron}' desconocido; disponibles: {list(PATRONES_ACCESO)}")
    hora = index.tz_convert(ZONA_ACCESO).hour
    ok = np.zeros(len(index), dtype=bool)
    for ini, fin in PATRONES_ACCESO[patron]:
        ok |= (hora >= ini) & (hora < fin)
    return ok.astype(float)


def add_tap_controllers(net: pp.pandapowerNet, oltc: dict) -> list[int]:
    """Añade un regulador automático de tomas a cada trafo con ``oltc=True`` en trafo.csv.

    Modela el cambiador de tomas en carga de la subestación: en cada flujo de cargas,
    ``DiscreteTapControl`` mueve la toma hasta que la tensión del lado de MT queda dentro
    de la banda ``[oltc.vm_lower_pu, oltc.vm_upper_pu]`` (o hasta el tope de tomas).
    Los datos físicos del cambiador (lado, tomas mín./máx., escalón) se leen de
    trafo.csv; la banda, del escenario (``oltc`` en config/defaults.yaml).

    Lanza ``ValueError`` si la regulación está activada pero faltan datos o la banda es
    más estrecha que un escalón (la toma oscilaría sin converger).
    """
    if not oltc.get("enabled", False):
        return []
    lo, hi = float(oltc["vm_lower_pu"]), float(oltc["vm_upper_pu"])
    tr = net.trafo
    flagged = (list(tr.index[tr.oltc.astype(bool) & tr.in_service.astype(bool)])
               if len(tr) and "oltc" in tr.columns else [])
    problems = []
    if not flagged:
        problems.append("oltc.enabled es true, pero ningún trafo en servicio tiene oltc=True en trafo.csv")
    if not lo < hi:
        problems.append(f"oltc: vm_lower_pu ({lo}) debe ser menor que vm_upper_pu ({hi})")
    for tid in flagged:
        row = tr.loc[tid]
        name = f"trafo {tid} ('{row['name']}')"
        cols = ["tap_side", "tap_min", "tap_max", "tap_step_percent", "tap_pos", "tap_neutral"]
        empty = [c for c in cols if c not in tr.columns or pd.isna(row[c])]
        if empty:
            problems.append(f"{name}: oltc=True pero faltan datos del cambiador en trafo.csv: {', '.join(empty)}")
            continue
        if not row["tap_min"] <= row["tap_pos"] <= row["tap_max"]:
            problems.append(f"{name}: tap_pos={row['tap_pos']} fuera de [{row['tap_min']}, {row['tap_max']}]")
        if row["tap_step_percent"] <= 0:
            problems.append(f"{name}: tap_step_percent debe ser > 0 (valor: {row['tap_step_percent']})")
        elif (hi - lo) * 100 <= row["tap_step_percent"]:
            problems.append(f"{name}: la banda oltc ({lo}-{hi} p.u. = {(hi - lo) * 100:.1f} %) no es mayor que "
                            f"un escalón de toma ({row['tap_step_percent']} %); la toma oscilaría. Ensancha la banda.")
    if problems:
        raise ValueError("Regulación de tomas mal configurada:\n  - " + "\n  - ".join(problems))
    for tid in flagged:
        DiscreteTapControl(net, int(tid), lo, hi, side="lv")
    return [int(t) for t in flagged]


def add_new_pv(net: pp.pandapowerNet, total_mw) -> list[int]:
    """Nueva FV distribuida (D8, D9): ``pv.new_total_mw`` repartidos en proporción a la carga.

    Representa autoconsumo en cubiertas: cada nudo con carga recibe una parte del
    total proporcional a la potencia de referencia de sus cargas (sin VE, que se
    añaden después). Cada instalación es un sgen ``type=PV`` que sigue ``pv_factor``.
    """
    try:
        total = float(total_mw)
    except (TypeError, ValueError):
        raise ValueError(f"pv.new_total_mw debe ser un número en MW (valor: '{total_mw}')") from None
    if total < 0:
        raise ValueError(f"pv.new_total_mw debe ser >= 0 (valor: {total})")
    if total == 0:
        return []
    weights = net.load.groupby("bus").p_ref_mw.sum()
    weights = weights[weights > 0]
    created = []
    for bus, p_peak in (weights / weights.sum() * total).items():
        idx = pp.create_sgen(net, bus=int(bus), p_mw=0.0, q_mvar=0.0, name=f"PV_nueva_{bus}", type=PV_TYPE)
        net.sgen.loc[idx, "p_peak_mw"] = float(p_peak)
        created.append(int(idx))
    return created


def add_ev_loads(net: pp.pandapowerNet, ev: dict, profiles: pd.DataFrame,
                 timestep_hours: float) -> pd.DataFrame:
    """Cargas de recarga de vehículo eléctrico (D5, D6, D7). Devuelve un resumen por tipo.

    ``ev`` del escenario:

    - ``energy_share_residential``: energía diaria de recarga / energía residencial del
      mismo día (con las cargas residenciales ya crecidas y su perfil).
    - ``split``: reparto de esa energía por tipo de recarga (columnas del perfil
      cargado: ve_hogar_libre, ve_hogar_valle, ve_trabajo). Debe sumar 1.
    - ``residential_category`` / ``work_category`` (opcionales): categorías de load.csv
      donde se ubica la recarga en casa (ve_hogar_*) y en el trabajo (ve_trabajo).

    Cada tipo se reparte entre los nudos en proporción a la carga de su categoría.
    ``p_ref_mw`` = energía del tipo / suma de su perfil (normalizado a máximo 1). cos phi = 1.
    """
    res_cat = ev.get("residential_category", "residencial")
    work_cat = ev.get("work_category", "comercial_industrial")
    split = ev.get("split") or {}
    problems = []
    try:
        share = float(ev.get("energy_share_residential"))
        if share < 0:
            problems.append(f"energy_share_residential debe ser >= 0 (valor: {share})")
    except (TypeError, ValueError):
        share = 0.0
        problems.append(f"energy_share_residential debe ser un número (valor: {ev.get('energy_share_residential')!r})")
    if not split:
        problems.append("falta 'split' (reparto de la energía por tipo de recarga)")
    elif abs(sum(float(f) for f in split.values()) - 1) > 1e-6:
        problems.append(f"'split' debe sumar 1 (suma: {sum(float(f) for f in split.values()):.4f})")
    for typ, f in split.items():
        if f"load_{typ}" not in profiles.columns:
            problems.append(f"el tipo '{typ}' no tiene columna en el perfil de demanda (¿usas perfil_cargado.csv?)")
        if float(f) < 0:
            problems.append(f"'{typ}': la fracción debe ser >= 0 (valor: {f})")
    base = net.load.copy()
    cats = base.categoria.astype(str).str.strip()
    if not (cats == res_cat).any():
        problems.append(f"no hay cargas de la categoría '{res_cat}' para ubicar la recarga en casa")
    if float(split.get("ve_trabajo", 0)) > 0 and not (cats == work_cat).any():
        problems.append(f"no hay cargas de la categoría '{work_cat}' para ubicar la recarga en el trabajo")
    if f"load_{res_cat}" not in profiles.columns:
        problems.append(f"falta el perfil de la categoría '{res_cat}'")
    if problems:
        raise ValueError("ev mal configurado:\n  - " + "\n  - ".join(problems))

    e_res = base.p_ref_mw[cats == res_cat].sum() * profiles[f"load_{res_cat}"].sum() * timestep_hours
    e_ev = share * e_res
    rows = []
    for typ, f in split.items():
        f = float(f)
        if f == 0:
            continue
        host = base[cats == (work_cat if typ == "ve_trabajo" else res_cat)]
        weights = host.groupby("bus").p_ref_mw.sum()
        weights = weights[weights > 0] / weights[weights > 0].sum()
        p_peak = e_ev * f / (profiles[f"load_{typ}"].sum() * timestep_hours)
        for bus, w in weights.items():
            idx = pp.create_load(net, bus=int(bus), p_mw=0.0, q_mvar=0.0, name=f"{typ}_{bus}")
            net.load.loc[idx, "categoria"] = typ
            net.load.loc[idx, "p_ref_mw"] = p_peak * w
            net.load.loc[idx, "q_ref_mvar"] = 0.0
        rows.append({"tipo": typ, "energia_mwh_dia": e_ev * f, "p_max_mw": p_peak})
    return pd.DataFrame(rows)


def add_heat_pump_loads(net: pp.pandapowerNet, hp: dict, profiles: pd.DataFrame,
                        timestep_hours: float) -> pd.DataFrame:
    """Cargas de bombas de calor residenciales (B10). Devuelve un resumen.

    ``heat_pump`` del escenario:

    - ``energy_share_residential``: consumo eléctrico anual de las bombas de calor / energía
      residencial anual (con las cargas residenciales ya crecidas y su perfil). Es la misma
      definición que la del VE; la penetración (% de viviendas) se traduce a esta cuota fuera.
    - ``profile`` / ``column``: perfil horario normalizado a máximo 1 (por defecto When2Heat ES 2015,
      scripts/datos/when2heat_bomba_calor.py).
    - ``residential_category`` (opcional): categoría de load.csv donde se ubican.

    Se reparten entre los nudos en proporción a su carga residencial. ``p_ref_mw`` = energía /
    suma del perfil. cos phi = 1 (como el VE).
    """
    res_cat = hp.get("residential_category", "residencial")
    try:
        share = float(hp.get("energy_share_residential"))
    except (TypeError, ValueError):
        raise ValueError(f"heat_pump.energy_share_residential debe ser un número "
                         f"(valor: {hp.get('energy_share_residential')!r})")
    if share < 0:
        raise ValueError(f"heat_pump.energy_share_residential debe ser >= 0 (valor: {share})")
    if share == 0:
        return pd.DataFrame()
    base = net.load.copy()
    cats = base.categoria.astype(str).str.strip()
    if not (cats == res_cat).any():
        raise ValueError(f"heat_pump: no hay cargas de la categoría '{res_cat}'")
    for col in (f"load_{res_cat}", "load_bomba_calor"):
        if col not in profiles.columns:
            raise ValueError(f"heat_pump: falta la columna de perfil '{col}'")
    host = base[cats == res_cat]
    e_res = host.p_ref_mw.sum() * profiles[f"load_{res_cat}"].sum() * timestep_hours
    e_hp = share * e_res
    p_peak = e_hp / (profiles["load_bomba_calor"].sum() * timestep_hours)
    weights = host.groupby("bus").p_ref_mw.sum()
    weights = weights[weights > 0] / weights[weights > 0].sum()
    for bus, w in weights.items():
        idx = pp.create_load(net, bus=int(bus), p_mw=0.0, q_mvar=0.0, name=f"bomba_calor_{bus}")
        net.load.loc[idx, "categoria"] = "bomba_calor"
        net.load.loc[idx, "p_ref_mw"] = p_peak * w
        net.load.loc[idx, "q_ref_mvar"] = 0.0
    return pd.DataFrame([{"tipo": "bomba_calor", "energia_mwh": e_hp, "p_max_mw": p_peak}])


def apply_demand_growth(net: pp.pandapowerNet, growth: dict) -> None:
    """Multiplica las cargas de referencia de cada categoría por su factor de crecimiento.

    ``demand_growth`` del escenario = {categoria: factor}, p. ej.
    ``{residencial: 1.06, comercial_industrial: 1.10}``. Se aplica sobre ``p_ref_mw``
    y ``q_ref_mvar`` (después de ``load_scaling``), así que el cos phi no cambia.
    Una categoría que no aparece no crece (factor 1).

    Lanza ``ValueError`` si una categoría no existe en load.csv o su factor no es un
    número > 0: una errata no debe dejar la demanda sin crecer en silencio.
    """
    if not growth:
        return
    if "categoria" not in net.load.columns:
        raise ValueError("demand_growth necesita la columna 'categoria' en load.csv")
    cats = net.load.categoria.astype(str).str.strip()
    present = sorted(set(cats))
    problems, factors = [], {}
    for cat, value in growth.items():
        if cat not in present:
            problems.append(f"la categoría '{cat}' no aparece en load.csv (hay: {', '.join(present)})")
            continue
        try:
            f = float(value)
        except (TypeError, ValueError):
            problems.append(f"'{cat}': el factor '{value}' no es un número")
            continue
        if not f > 0:
            problems.append(f"'{cat}': el factor debe ser > 0 (valor: {f})")
            continue
        factors[cat] = f
    if problems:
        raise ValueError("demand_growth mal configurado:\n  - " + "\n  - ".join(problems))
    for cat, f in factors.items():
        mask = cats == cat
        net.load.loc[mask, "p_ref_mw"] *= f
        net.load.loc[mask, "q_ref_mvar"] *= f


def validate_scenario_buses(scenario: dict, net: pp.pandapowerNet, folder) -> None:
    """Comprueba que los nudos que cita el escenario existen y se pueden usar en esta red.

    El escenario se escribe para una red concreta: los nudos con FV (``pv.buses``) y los
    nudos candidatos a batería (``battery.candidate_buses``) son índices de ``bus.csv``.
    Si se cambia de red sin actualizarlos, aquí se detecta con un mensaje claro, en vez
    de fallar más tarde dentro de pandapower.

    Se exige que cada nudo:
    - exista en ``bus.csv`` y esté en servicio;
    - (candidatos) no sea el nudo de la red externa, donde inyectar potencia no cambia
      nada en la red de MT, y no esté repetido.
    La potencia pico de la FV debe ser un número >= 0 (MW).

    Lanza ``ValueError`` con la lista completa de problemas encontrados.
    """
    problems = []
    in_service = set(net.bus.index[net.bus.in_service.astype(bool)])
    ext_grid_buses = set(net.ext_grid.bus)

    def check_bus(bus, role):
        try:
            b = int(bus)
        except (TypeError, ValueError):
            problems.append(f"{role}: '{bus}' no es un número de nudo")
            return None
        if b not in net.bus.index:
            problems.append(f"{role}: el nudo {b} no existe en bus.csv")
        elif b not in in_service:
            problems.append(f"{role}: el nudo {b} está fuera de servicio")
        return b

    for bus, p_peak in (scenario.get("pv") or {}).get("buses", {}).items():
        check_bus(bus, "pv.buses")
        try:
            if float(p_peak) < 0:
                problems.append(f"pv.buses: potencia pico negativa en el nudo {bus} ({p_peak} MW)")
        except (TypeError, ValueError):
            problems.append(f"pv.buses: potencia pico no numérica en el nudo {bus} ('{p_peak}')")

    candidates = (scenario.get("battery") or {}).get("candidate_buses", [])
    seen = set()
    for bus in candidates:
        b = check_bus(bus, "battery.candidate_buses")
        if b is None:
            continue
        if b in ext_grid_buses:
            problems.append(f"battery.candidate_buses: el nudo {b} es el de la red externa (ext_grid)")
        if b in seen:
            problems.append(f"battery.candidate_buses: el nudo {b} está repetido")
        seen.add(b)

    if problems:
        detail = "\n  - ".join(problems)
        raise ValueError(f"El escenario no encaja con la red de {folder}:\n  - {detail}")


def read_profile_csv(path, column: str, n_steps: int, timestep_hours: float,
                     min_value: float | None = None):
    """Lee un perfil temporal desde un CSV con columnas ``hour`` y ``column``.

    ``hour`` es la hora de inicio de cada paso (0, 1, 2, ... con paso de 1 h). Se exige
    que el fichero cubra exactamente el horizonte del escenario: ni más ni menos pasos,
    sin huecos y sin valores vacíos. Así un perfil que no corresponde al escenario se
    detecta al cargarlo, en lugar de recortarse o desplazarse sin aviso.

    Devuelve un array de ``n_steps`` valores (float).
    """
    path = PROJECT_ROOT / path
    if not path.is_file():
        raise FileNotFoundError(f"No existe el fichero de perfil: {path}")
    df = pd.read_csv(path)
    for col in ("hour", column):
        if col not in df.columns:
            raise ValueError(f"{path.name}: falta la columna '{col}' (columnas: {list(df.columns)})")

    expected = np.arange(n_steps) * timestep_hours
    if len(df) != n_steps:
        raise ValueError(f"{path.name}: tiene {len(df)} filas y el escenario necesita {n_steps} "
                         f"({n_steps} pasos de {timestep_hours} h)")
    hours = pd.to_numeric(df["hour"], errors="coerce").to_numpy()
    if not np.allclose(hours, expected, equal_nan=False):
        raise ValueError(f"{path.name}: la columna 'hour' debe ser {expected[:3].tolist()}... "
                         f"(pasos consecutivos de {timestep_hours} h empezando en 0)")

    values = pd.to_numeric(df[column], errors="coerce")
    if values.isna().any():
        bad = df.loc[values.isna(), "hour"].tolist()
        raise ValueError(f"{path.name}: valores vacíos o no numéricos en '{column}' en las horas {bad}")
    if min_value is not None and (values < min_value).any():
        bad = df.loc[values < min_value, "hour"].tolist()
        raise ValueError(f"{path.name}: '{column}' debe ser >= {min_value}; falla en las horas {bad}")
    return values.to_numpy(dtype=float)


PV_TYPE = "PV"   # valor de sgen.type que identifica la fotovoltaica


def read_profile_table(path, n_steps: int, timestep_hours: float,
                       min_value: float | None = None) -> dict[str, np.ndarray]:
    """Lee todas las columnas de un CSV de perfiles: ``hour`` + una columna por perfil.

    Cada columna se valida igual que en ``read_profile_csv``. Devuelve
    ``{nombre_columna: array}`` en el orden del fichero.
    """
    full = PROJECT_ROOT / path
    if not full.is_file():
        raise FileNotFoundError(f"No existe el fichero de perfil: {full}")
    columns = [c for c in pd.read_csv(full, nrows=0).columns if c != "hour"]
    if not columns:
        raise ValueError(f"{full.name}: solo tiene la columna 'hour'; añade una columna por perfil "
                         "(p. ej. 'residencial', 'comercial_industrial')")
    return {c: read_profile_csv(path, c, n_steps, timestep_hours, min_value) for c in columns}

def read_irradiance_csv(path, index: pd.DatetimeIndex) -> np.ndarray:
    """GHI medida (W/m2) en los pasos de ``index``.

    CSV con ``timestamp_utc`` (inicio de cada hora, UTC) y ``ghi_wm2`` (media de esa hora),
    p. ej. el generado por scripts/datos/euskalmet_descarga_irradiancia.py. Los huecos de
    hasta 2 h se interpolan (en la práctica, la hora repetida del cambio de hora de octubre);
    si el fichero no cubre el horizonte o hay huecos mayores, es un error.
    """
    full = PROJECT_ROOT / path
    df = pd.read_csv(full, parse_dates=["timestamp_utc"], index_col="timestamp_utc")
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    steps = index.tz_convert("UTC")
    if steps[0] < df.index[0] or steps[-1] > df.index[-1]:
        raise ValueError(f"{full.name}: cubre {df.index[0]} – {df.index[-1]} (UTC), "
                         f"pero el horizonte va de {steps[0]} a {steps[-1]}")
    ghi = df["ghi_wm2"].reindex(steps).interpolate(limit=2, limit_area="inside")
    if ghi.isna().any():
        raise ValueError(f"{full.name}: {int(ghi.isna().sum())} horas sin dato en el horizonte "
                         f"(primera: {ghi.index[ghi.isna()][0]})")
    return ghi.clip(lower=0.0).to_numpy()

def build_profiles(scenario: dict) -> pd.DataFrame:
    """Perfiles horarios del escenario. Columnas del resultado:

    - ``load_<categoria>``: factor de cada categoría de carga, desde ``profiles.load``
      (CSV con ``hour`` y una columna por categoría). Multiplica las cargas de
      referencia de ``load.csv`` según su columna ``categoria``.
    - ``pv_factor``: factor de la FV (sgen con ``type == "PV"``), calculado con pvlib.
    - ``sgen_<tipo>``: factor de cada generador no FV, desde ``profiles.generation``
      (opcional; CSV con ``hour`` y una columna por ``type`` de sgen: CHP, WP...).
    - ``price_eur_mwh``: precio, desde ``profiles.price``.
    """
    t = scenario["time"]
    dt = t["timestep_hours"]
    n = int(t["horizon_hours"] / dt)
    index = pd.date_range(t["date"], periods=n, freq=f"{dt}h", tz=t["timezone"])

    files = scenario.get("profiles")
    if not files or "load" not in files or "price" not in files:
        raise ValueError("El escenario debe indicar los ficheros de perfiles en 'profiles.load' y 'profiles.price'")
    load = read_profile_table(files["load"], n, dt, min_value=0.0)
    generation = read_profile_table(files["generation"], n, dt, min_value=0.0) if files.get("generation") else {}
    if PV_TYPE in generation:
        raise ValueError(f"{files['generation']}: sobra la columna '{PV_TYPE}'; la FV se calcula con pvlib "
                         "a partir de 'site' y 'pv.performance_ratio'")
    price = read_profile_csv(files["price"], "price_eur_mwh", n, dt)

    site = scenario["site"]
    pv = scenario["pv"]
    if pv.get("irradiance_file"):
        if dt != 1:
            raise ValueError("pv.irradiance_file es horario: usa time.timestep_hours = 1")
        ghi = read_irradiance_csv(pv["irradiance_file"], index)
    else:
        location = pvlib.location.Location(site["latitude"], site["longitude"], tz=t["timezone"],
                                           altitude=site["altitude_m"])
        # Irradiancia de cielo despejado a mitad de cada intervalo horario
        ghi = location.get_clearsky(index + pd.Timedelta(hours=dt / 2))["ghi"].to_numpy()
    pv_factor = (ghi / 1000.0) * pv["performance_ratio"]
    
    data = {f"load_{c}": v for c, v in load.items()}
    data["pv_factor"] = np.clip(pv_factor, 0.0, 1.0)
    data.update({f"sgen_{k}": v for k, v in generation.items()})
    data["price_eur_mwh"] = price
    hp = scenario.get("heat_pump") or {}
    if float(hp.get("energy_share_residential") or 0) > 0:
        perfil = hp.get("profile", "profiles/bomba_calor_es_2015.csv")
        col = hp.get("column", "bomba_calor")
        tabla = read_profile_table(perfil, n, dt, min_value=0.0)
        if col not in tabla:
            raise ValueError(f"heat_pump: {perfil} no tiene la columna '{col}' (tiene {sorted(tabla)})")
        data["load_bomba_calor"] = tabla[col]
    nd = scenario.get("nueva_demanda")
    if nd:
        data["load_nueva_firme"] = np.ones(n)
        data["load_nueva_flexible"] = perfil_acceso(index, str(nd.get("patron", "0.1")))
    profiles = pd.DataFrame(data, index=index)
    profiles.index.name = "time"
    return profiles

def sgen_column(sgen_type: str) -> str:
    """Columna de perfil que sigue un sgen según su ``type``."""
    return "pv_factor" if sgen_type == PV_TYPE else f"sgen_{sgen_type}"


def check_profiles(net: pp.pandapowerNet, profiles: pd.DataFrame) -> None:
    """Comprueba que cada carga y cada generador de la red tiene un perfil.

    Las cargas eligen perfil por su columna ``categoria`` de load.csv y los sgen por su
    ``type`` (``PV`` = fotovoltaica). No hay perfil por defecto: un elemento sin perfil
    es un error, para que ningún generador siga la curva FV ni ninguna carga una curva
    ajena sin que se note.
    """
    problems: list[str] = []
    load_cats = sorted(c[5:] for c in profiles.columns if c.startswith("load_"))
    if len(net.load):
        if "categoria" not in net.load.columns:
            problems.append("load.csv no tiene la columna 'categoria'; añádela con la categoría de cada "
                            f"carga ({', '.join(load_cats)})")
        else:
            _missing_profiles(problems, net.load.categoria, lambda c: f"load_{c}" in profiles.columns,
                              "load", "categoria",
                              f"usa una de: {', '.join(load_cats)}, o añade esa columna al CSV de profiles.load")
    if len(net.sgen):
        types = net.sgen["type"] if "type" in net.sgen.columns else pd.Series(None, index=net.sgen.index)
        gen_types = [PV_TYPE] + sorted(c[5:] for c in profiles.columns if c.startswith("sgen_"))
        _missing_profiles(problems, types, lambda ty: sgen_column(ty) in profiles.columns, "sgen", "type",
                          f"usa '{PV_TYPE}' para fotovoltaica o un tipo con columna en profiles.generation "
                          f"(disponibles: {', '.join(gen_types)})")
    if problems:
        raise ValueError("Hay elementos de la red sin perfil:\n  - " + "\n  - ".join(problems))


def _missing_profiles(problems, values, has_profile, table, field, fix) -> None:
    """Agrupa por valor los elementos sin perfil, para dar un mensaje por categoría o tipo."""
    missing: dict = {}
    for idx, v in values.items():
        key = v.strip() if isinstance(v, str) and v.strip() else None
        if key is None or not has_profile(key):
            missing.setdefault(key, []).append(int(idx))
    for key, rows in missing.items():
        what = f"{field} vacío" if key is None else f"{field} '{key}' sin perfil"
        if key in ("wye", "delta"):
            what += (" ('wye'/'delta' es el tipo de conexión que pandapower pone por defecto, "
                     "no una tecnología)")
        problems.append(f"{table}.csv, filas {rows}: {what}; {fix}")


def network_at(net: pp.pandapowerNet, profiles: pd.DataFrame, t: int) -> pp.pandapowerNet:
    """Copia de la red con las cargas y los generadores del instante t.

    Cada carga sigue el perfil de su categoría (``load_<categoria>``) y cada sgen el de
    su tipo (``pv_factor`` si ``type == "PV"``; ``sgen_<tipo>`` si no).
    """
    check_profiles(net, profiles)
    net_t = copy.deepcopy(net)
    row = profiles.iloc[t]
    if len(net_t.load):
        f = net_t.load.categoria.str.strip().map(lambda c: row[f"load_{c}"]).astype(float)
        net_t.load["p_mw"] = net_t.load.p_ref_mw * f
        net_t.load["q_mvar"] = net_t.load.q_ref_mvar * f
    if len(net_t.sgen):
        f = net_t.sgen["type"].str.strip().map(lambda ty: row[sgen_column(ty)]).astype(float)
        net_t.sgen["p_mw"] = net_t.sgen.p_peak_mw * f
    return net_t


def bus_demand_mw(net: pp.pandapowerNet, profiles: pd.DataFrame, buses: list[int],
                  categories: list[str] | None = None) -> np.ndarray:
    """Demanda activa de cada nudo en cada hora (MW), matriz horas × nudos.

    Igual que ``network_at``: cada carga es p_ref_mw × perfil de su categoría (``load_<categoria>``).
    Con ``categories`` solo cuentan las cargas de esas categorías (p. ej. solo el VE).
    """
    cats = net.load.categoria.astype(str).str.strip()
    if categories:
        unknown = set(categories) - set(cats)
        if unknown:
            raise ValueError(f"flexibility.load_categories: categorías sin cargas en la red: {sorted(unknown)}")
    out = np.zeros((len(profiles), len(buses)))
    for j, b in enumerate(buses):
        for i in net.load.index[net.load.bus == b]:
            if categories and cats[i] not in categories:
                continue
            col = f"load_{cats[i]}"
            if col not in profiles.columns:
                raise ValueError(f"Falta el perfil '{col}' para la carga {i} del nudo {b}")
            out[:, j] += float(net.load.at[i, "p_ref_mw"]) * profiles[col].to_numpy()
    return out


def run_ac(net: pp.pandapowerNet, control: bool = True, init: str = "auto") -> None:
    """Flujo de potencia AC (Newton-Raphson). Lanza una excepción si no converge.

    Si la red tiene controladores (reguladores de tomas) y ``control`` es True, se
    resuelve con ``run_control``: las tomas se ajustan hasta que la barra de MT queda
    dentro de su banda. Cada hora parte de la toma de trafo.csv (modelo cuasi-estático,
    sin memoria entre horas). ``control=False`` deja la toma fija (útil para comparar
    y para linealizar sin saltos de toma).

    ``init="results"`` (solo con ``control=False``) arranca Newton-Raphson desde la solución
    anterior de esta misma red: converge en 1-2 iteraciones cuando la red apenas cambia
    (perturbaciones de la linealización) y la solución es la misma, con la tolerancia de NR.
    """
    if control and len(net.controller):
        run_control(net, algorithm="nr", numba=True)
    else:
        pp.runpp(net, algorithm="nr", numba=True, init=init)


def ac_snapshot(net: pp.pandapowerNet) -> dict:
    """Magnitudes AC de interés tras un flujo de potencia ya resuelto.

    Además del % de carga, guarda P y Q de cada rama en el extremo de origen (líneas) y
    en el lado de AT (trafos): dan el sentido del flujo, que la linealización necesita.
    """
    return {
        "vm_pu": net.res_bus.vm_pu.to_numpy().copy(),
        "line_loading": net.res_line.loading_percent.to_numpy().copy(),
        "trafo_loading": net.res_trafo.loading_percent.to_numpy().copy(),
        "line_p_mw": net.res_line.p_from_mw.to_numpy().copy(),
        "line_q_mvar": net.res_line.q_from_mvar.to_numpy().copy(),
        "trafo_p_mw": net.res_trafo.p_hv_mw.to_numpy().copy(),
        "trafo_q_mvar": net.res_trafo.q_hv_mvar.to_numpy().copy(),
        "losses_mw": float(net.res_line.pl_mw.sum() + net.res_trafo.pl_mw.sum()),
        "p_grid_mw": float(net.res_ext_grid.p_mw.sum()),
    }

