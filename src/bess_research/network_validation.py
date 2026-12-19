"""Validación explícita de una red de pandapower antes de calcular.

Se llama al cargar la red desde CSV (``network_io.load_network_csv``), antes de
cualquier ``runpp``. Recorre todas las comprobaciones sin parar en el primer fallo:

- índices repetidos;
- referencias a nudos que no existen (líneas, trafos, cargas, sgen, switches...);
- parámetros obligatorios vacíos o físicamente imposibles (max_i_ka, longitudes...);
- líneas entre nudos de distinta tensión y trafos incoherentes con sus nudos;
- switches mal configurados;
- ausencia de referencia de tensión (ext_grid);
- islas eléctricas sin camino hasta la red externa.

Cada problema indica qué elemento falla, en qué fichero y columna, con qué valor y
cómo arreglarlo. Los ERRORES impiden calcular (``NetworkValidationError``); los
AVISOS se emiten como ``warnings`` y no bloquean.

Uso desde la terminal, para revisar una red después de editar sus CSV:

    python -m bess_research.network_validation networks/cigre_mv
"""

from __future__ import annotations

import sys
import warnings
from dataclasses import dataclass
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.topology as top

ERROR = "ERROR"
AVISO = "AVISO"

# Columnas que apuntan a un nudo de bus.csv, por tabla
BUS_REFS: dict[str, tuple[str, ...]] = {
    "line": ("from_bus", "to_bus"),
    "trafo": ("hv_bus", "lv_bus"),
    "trafo3w": ("hv_bus", "mv_bus", "lv_bus"),
    "impedance": ("from_bus", "to_bus"),
    "switch": ("bus",),
    "load": ("bus",), "sgen": ("bus",), "gen": ("bus",), "ext_grid": ("bus",),
    "storage": ("bus",), "shunt": ("bus",), "ward": ("bus",), "xward": ("bus",),
}
SWITCH_TABLES = {"l": "line", "t": "trafo", "t3": "trafo3w", "b": "bus"}


@dataclass(frozen=True)
class Issue:
    """Un problema de la red: qué elemento, dónde, con qué valor y cómo arreglarlo."""
    level: str
    table: str
    element: Any          # índice de la fila (None si afecta a la tabla entera)
    field: str            # columna afectada ("" si no aplica)
    value: Any            # valor problemático (None si no aplica; NaN = vacío)
    problem: str
    fix: str = ""
    name: str = ""

    def __str__(self) -> str:
        who = self.table if self.element is None else f"{self.table} {self.element}"
        if self.name:
            who += f" ('{self.name}')"
        where = f"{self.table}.csv"
        if self.element is not None:
            where += f", fila index={self.element}"
        if self.field:
            where += f", columna '{self.field}'"
        msg = f"[{self.level}] {who}: {self.problem}."
        if self.value is not None:
            msg += f" Valor: {_fmt(self.value)}."
        msg += f" Dónde: {where}."
        return msg + (f" Solución: {self.fix}." if self.fix else "")


class NetworkValidationError(ValueError):
    """La red tiene errores que impiden calcular. ``issues`` tiene la lista completa."""

    def __init__(self, issues: list[Issue], source: str = ""):
        self.issues = list(issues)
        n_err = sum(i.level == ERROR for i in self.issues)
        head = f"Red no válida{f' ({source})' if source else ''}: {n_err} error(es). Corrígelos antes de calcular:"
        super().__init__("\n".join([head, *(f"  {i}" for i in self.issues)]))


class NetworkValidationWarning(UserWarning):
    """Aviso de validación: no impide calcular, pero conviene revisarlo."""


def validate_network(net: pp.pandapowerNet, source: str = "", raise_on_error: bool = True) -> list[Issue]:
    """Valida la red completa y devuelve todos los problemas encontrados.

    Si hay algún ERROR y ``raise_on_error`` es True, lanza ``NetworkValidationError``.
    Los AVISOS se emiten como ``NetworkValidationWarning``.
    """
    issues: list[Issue] = []
    if not _present(net, "bus"):
        issues.append(Issue(ERROR, "bus", None, "", None, "la red no tiene nudos",
                            "comprueba que bus.csv existe y tiene filas"))
    else:
        _check_indices(net, issues)
        refs_ok = _check_bus_refs(net, issues)
        _check_values(net, issues)
        _check_voltage_levels(net, issues)
        _check_switches(net, issues)
        ref_ok = _check_reference(net, issues)
        if refs_ok and ref_ok:  # el grafo solo se puede montar con referencias válidas
            _check_islands(net, issues)

    if raise_on_error and any(i.level == ERROR for i in issues):
        raise NetworkValidationError(issues, source)
    for i in issues:
        if i.level == AVISO:
            warnings.warn(str(i), NetworkValidationWarning, stacklevel=2)
    return issues


# --------------------------------------------------------------------------- reglas
def _pos(s): return s > 0
def _nonneg(s): return s >= 0
def _given(s): return s.notna()
def _nonneg_or_empty(s): return s.isna() | (s >= 0)
def _pu_range(s): return (s >= 0.9) & (s <= 1.1)


# (tabla, columna, condición que debe cumplirse, nivel, problema, solución)
RULES = [
    ("bus", "vn_kv", _pos, ERROR, "tensión nominal vacía o <= 0",
     "indica la tensión nominal del nudo en kV (p. ej. 20)"),
    ("line", "length_km", _pos, ERROR, "longitud vacía o <= 0",
     "indica la longitud en km; una unión de longitud nula se modela con un switch"),
    ("line", "r_ohm_per_km", _nonneg, ERROR, "resistencia vacía o negativa",
     "usa la resistencia del conductor en ohm/km (catálogo del fabricante)"),
    ("line", "x_ohm_per_km", _nonneg, ERROR, "reactancia vacía o negativa",
     "usa la reactancia del conductor en ohm/km"),
    ("line", "c_nf_per_km", _nonneg, ERROR, "capacidad vacía o negativa",
     "usa la capacidad en nF/km (0 si se desprecia)"),
    ("line", "max_i_ka", _pos, ERROR,
     "intensidad máxima admisible vacía o <= 0; sin ella no se puede calcular el % de carga ni detectar congestiones",
     "pon la intensidad admisible del conductor en kA (p. ej. 0.145 = 145 A)"),
    ("line", "parallel", lambda s: s >= 1, ERROR, "número de circuitos en paralelo < 1",
     "usa 1 para un solo circuito"),
    ("line", "df", lambda s: (s > 0) & (s <= 1), ERROR, "factor de derating fuera de (0, 1]",
     "usa 1.0 si no aplicas derating"),
    ("trafo", "sn_mva", _pos, ERROR, "potencia nominal vacía o <= 0", "indica la potencia de placa en MVA"),
    ("trafo", "vn_hv_kv", _pos, ERROR, "tensión nominal de AT vacía o <= 0", "indica la tensión de AT en kV"),
    ("trafo", "vn_lv_kv", _pos, ERROR, "tensión nominal de BT vacía o <= 0", "indica la tensión de BT en kV"),
    ("trafo", "vk_percent", _pos, ERROR, "tensión de cortocircuito vacía o <= 0",
     "usa el valor de placa (típico 4-15 %)"),
    ("trafo", "vkr_percent", _nonneg, ERROR, "parte resistiva de vk vacía o negativa",
     "usa el valor de placa (pérdidas en el cobre)"),
    ("trafo", "pfe_kw", _nonneg, ERROR, "pérdidas en el hierro vacías o negativas", "usa 0 si no se conocen"),
    ("trafo", "i0_percent", _nonneg, ERROR, "corriente de vacío vacía o negativa", "usa 0 si no se conoce"),
    ("load", "p_mw", _given, ERROR, "potencia activa vacía", "indica la potencia de referencia (punta) en MW"),
    ("load", "q_mvar", _given, ERROR, "potencia reactiva vacía", "indica la reactiva en Mvar (0 si cos phi = 1)"),
    ("load", "p_mw", _nonneg_or_empty, AVISO, "potencia negativa: la carga inyecta potencia",
     "si es generación, modélala como sgen"),
    ("load", "scaling", _nonneg, ERROR, "factor de escala vacío o negativo", "usa 1.0"),
    ("sgen", "p_mw", _given, ERROR, "potencia activa vacía", "indica la potencia pico en MW"),
    ("sgen", "q_mvar", _given, ERROR, "potencia reactiva vacía", "usa 0 si genera con cos phi = 1"),
    ("sgen", "p_mw", _nonneg_or_empty, AVISO, "potencia negativa: el generador consume",
     "si es un consumo, modélalo como load"),
    ("gen", "p_mw", _given, ERROR, "potencia activa vacía", "indica la potencia en MW"),
    ("gen", "vm_pu", _pu_range, ERROR, "consigna de tensión vacía o fuera de 0.9-1.1 p.u.",
     "la consigna va en p.u., no en kV (p. ej. 1.0)"),
    ("ext_grid", "vm_pu", _pu_range, ERROR, "consigna de tensión vacía o fuera de 0.9-1.1 p.u.",
     "la consigna va en p.u., no en kV (p. ej. 1.03)"),
    ("ext_grid", "va_degree", _given, ERROR, "ángulo de referencia vacío", "usa 0"),
    ("storage", "p_mw", _given, ERROR, "potencia vacía", "indica la potencia en MW"),
    ("storage", "max_e_mwh", _nonneg, ERROR, "capacidad vacía o negativa", "indica la energía en MWh"),
]


# --------------------------------------------------------------------------- comprobaciones
def _check_indices(net, issues):
    for table in _input_tables(net):
        df = net[table]
        for idx in df.index[df.index.duplicated()].unique():
            issues.append(Issue(ERROR, table, _py(idx), "index", _py(idx), "índice repetido",
                                f"cada fila de {table}.csv debe tener un 'index' distinto"))


def _check_bus_refs(net, issues) -> bool:
    buses = set(net.bus.index)
    oos = set(net.bus.index[~net.bus.in_service.astype(bool)]) if "in_service" in net.bus else set()
    hint = f"usa un índice existente de bus.csv (hay {len(buses)} nudos, de {min(buses)} a {max(buses)})"
    ok = True
    for table, cols in BUS_REFS.items():
        if not _present(net, table):
            continue
        df = net[table]
        active = df.in_service.astype(bool) if "in_service" in df else pd.Series(True, index=df.index)
        for col in cols:
            if col not in df.columns:
                ok = False
                issues.append(Issue(ERROR, table, None, col, None, f"falta la columna obligatoria '{col}'",
                                    f"añade la columna '{col}' a {table}.csv"))
                continue
            for idx, val in df.loc[~df[col].isin(buses), col].items():
                ok = False
                issues.append(_issue(ERROR, df, table, idx, col, val,
                                     "apunta a un nudo que no existe en bus.csv", hint))
            for idx, val in df.loc[df[col].isin(oos) & active, col].items():
                issues.append(_issue(AVISO, df, table, idx, col, val,
                                     "está en servicio pero su nudo está fuera de servicio; pandapower lo ignorará",
                                     "pon el elemento fuera de servicio o el nudo en servicio"))
    return ok


def _check_values(net, issues):
    missing = set()
    for table, col, cond, level, problem, fix in RULES:
        if not _present(net, table):
            continue
        df = net[table]
        if col not in df.columns:
            if (table, col) not in missing:
                missing.add((table, col))
                issues.append(Issue(ERROR, table, None, col, None, f"falta la columna obligatoria '{col}'",
                                    f"añade la columna '{col}' a {table}.csv"))
            continue
        num = pd.to_numeric(df[col], errors="coerce")
        for idx in df.index[~cond(num)]:
            issues.append(_issue(level, df, table, idx, col, df.at[idx, col], problem, fix))

    line = net.line if _present(net, "line") else None
    if line is not None and {"r_ohm_per_km", "x_ohm_per_km"} <= set(line.columns):
        for idx in line.index[(line.r_ohm_per_km == 0) & (line.x_ohm_per_km == 0)]:
            issues.append(_issue(ERROR, line, "line", idx, "r_ohm_per_km", (0, 0),
                                 "impedancia nula (r = x = 0): pandapower no puede resolverla",
                                 "una unión ideal entre nudos se modela con un switch de tipo 'b'"))
    trafo = net.trafo if _present(net, "trafo") else None
    if trafo is not None and {"vk_percent", "vkr_percent"} <= set(trafo.columns):
        for idx in trafo.index[trafo.vkr_percent > trafo.vk_percent]:
            issues.append(_issue(ERROR, trafo, "trafo", idx, "vkr_percent",
                                 (trafo.at[idx, "vkr_percent"], trafo.at[idx, "vk_percent"]),
                                 "vkr_percent mayor que vk_percent", "vkr es solo la parte resistiva de vk; "
                                 "comprueba si las columnas están intercambiadas"))
    load = net.load if _present(net, "load") else None
    if load is not None and {"const_z_p_percent", "const_i_p_percent"} <= set(load.columns):
        total = load.const_z_p_percent + load.const_i_p_percent
        for idx in load.index[total > 100]:
            issues.append(_issue(ERROR, load, "load", idx, "const_z_p_percent", total[idx],
                                 "la suma de los porcentajes Z e I supera el 100 %",
                                 "usa 0 en ambas columnas para una carga de potencia constante"))


def _check_voltage_levels(net, issues):
    vn = pd.to_numeric(net.bus.vn_kv, errors="coerce")
    if _present(net, "line"):
        line = net.line
        vf, vt = line.from_bus.map(vn), line.to_bus.map(vn)
        bad = vf.notna() & vt.notna() & ~np.isclose(vf.fillna(0), vt.fillna(0), rtol=0.01)
        for idx in line.index[bad]:
            issues.append(_issue(ERROR, line, "line", idx, "to_bus", (vf[idx], vt[idx]),
                                 f"une nudos de distinta tensión nominal ({vf[idx]} kV y {vt[idx]} kV)",
                                 "una línea no cambia de tensión: revisa from_bus/to_bus o pon un trafo entre ambos nudos"))
    if _present(net, "trafo"):
        tr = net.trafo
        hv_bus, lv_bus = tr.hv_bus.map(vn), tr.lv_bus.map(vn)
        swapped = np.isclose(tr.vn_hv_kv, lv_bus, rtol=0.1) & np.isclose(tr.vn_lv_kv, hv_bus, rtol=0.1)
        for col, bus_vn, bus_col in (("vn_hv_kv", hv_bus, "hv_bus"), ("vn_lv_kv", lv_bus, "lv_bus")):
            rel = (pd.to_numeric(tr[col], errors="coerce") - bus_vn).abs() / bus_vn
            for idx in tr.index[rel > 0.1]:
                fix = ("hv_bus y lv_bus parecen intercambiados" if swapped[idx]
                       else f"ajusta {col} o comprueba que {bus_col} es el nudo correcto")
                issues.append(_issue(ERROR, tr, "trafo", idx, col, tr.at[idx, col],
                                     f"no coincide con la tensión del nudo {bus_col}={tr.at[idx, bus_col]} "
                                     f"({bus_vn[idx]} kV) en más de un 10 %", fix))


def _check_switches(net, issues):
    if not _present(net, "switch"):
        return
    sw = net.switch
    for idx, row in sw.iterrows():
        et, el, bus = row.get("et"), row.get("element"), row.get("bus")
        table = SWITCH_TABLES.get(et)
        if table is None:
            issues.append(_issue(ERROR, sw, "switch", idx, "et", et, "tipo de elemento no válido",
                                 "usa 'l' (línea), 't' (trafo), 't3' (trafo de 3 dev.) o 'b' (nudo-nudo)"))
            continue
        if not _present(net, table) or el not in net[table].index:
            issues.append(_issue(ERROR, sw, "switch", idx, "element", el,
                                 f"apunta a un elemento que no existe en {table}.csv",
                                 f"usa un índice existente de {table}.csv"))
            continue
        ends = {"line": ("from_bus", "to_bus"), "trafo": ("hv_bus", "lv_bus"),
                "trafo3w": ("hv_bus", "mv_bus", "lv_bus")}.get(table)
        if ends and bus not in [net[table].at[el, c] for c in ends]:
            valid = ", ".join(str(net[table].at[el, c]) for c in ends)
            issues.append(_issue(ERROR, sw, "switch", idx, "bus", bus,
                                 f"el nudo del switch no es un extremo de {table} {el}",
                                 f"bus debe ser uno de: {valid}"))


def _reference_buses(net) -> set:
    refs = set()
    if _present(net, "ext_grid"):
        eg = net.ext_grid
        refs |= set(eg.bus[eg.in_service.astype(bool)])
    if _present(net, "gen") and "slack" in net.gen:
        g = net.gen
        refs |= set(g.bus[g.in_service.astype(bool) & g.slack.astype(bool)])
    return refs


def _check_reference(net, issues) -> bool:
    refs = _reference_buses(net)
    if not refs:
        issues.append(Issue(ERROR, "ext_grid", None, "", None,
                            "no hay ninguna ext_grid en servicio (ni un gen con slack=True): la red no tiene "
                            "referencia de tensión y el flujo de cargas no se puede plantear",
                            "añade ext_grid.csv con el nudo de conexión a la red de transporte "
                            "(normalmente el nudo de AT de la subestación) e in_service=True"))
        return False
    in_service = set(net.bus.index[net.bus.in_service.astype(bool)])
    for b in sorted(refs - in_service):
        issues.append(_issue(ERROR, net.bus, "bus", b, "in_service", False,
                             "la red externa está conectada a este nudo, pero el nudo está fuera de servicio",
                             "pon in_service=True en bus.csv o conecta la ext_grid a otro nudo"))
    return refs <= in_service


def _check_islands(net, issues):
    graph = top.create_nxgraph(net, respect_switches=True, include_out_of_service=False)
    refs = _reference_buses(net)
    for comp in nx.connected_components(graph):
        if comp & refs:
            continue
        buses = sorted(comp)
        fed = []
        for table in ("load", "sgen", "gen", "storage"):
            if _present(net, table):
                df = net[table]
                on = df[df.bus.isin(comp) & df.in_service.astype(bool)]
                fed += [f"{table} {i}" + (f" ('{_name(df, i)}')" if _name(df, i) else "") for i in on.index]
        shown = ", ".join(map(str, buses[:15])) + (" ..." if len(buses) > 15 else "")
        problem = f"isla eléctrica: {len(buses)} nudo(s) sin camino hasta la red externa (nudos {shown})"
        if fed:
            problem += "; sus cargas y generadores quedarían sin suministro y fuera del cálculo"
        issues.append(Issue(ERROR if fed else AVISO, "bus", None, "", fed or None, problem,
                            "revisa líneas o trafos con in_service=False, switches con closed=False "
                            "y from_bus/to_bus mal escritos que corten el camino"))


# --------------------------------------------------------------------------- utilidades
def _present(net, table) -> bool:
    return table in net and isinstance(net[table], pd.DataFrame) and len(net[table]) > 0


def _input_tables(net) -> list[str]:
    return [n for n, v in net.items()
            if isinstance(v, pd.DataFrame) and not n.startswith(("res_", "_")) and len(v) > 0]


def _py(v):
    return v.item() if isinstance(v, np.generic) else v


def _name(df, idx) -> str:
    if "name" not in df.columns:
        return ""
    try:
        value = df.at[idx, "name"]
    except (KeyError, ValueError):
        return ""
    return value if isinstance(value, str) else ""


def _issue(level, df, table, idx, field, value, problem, fix=""):
    return Issue(level, table, _py(idx), field, _py(value), problem, fix, _name(df, idx))


def _fmt(v) -> str:
    if isinstance(v, (list, tuple, set)):
        return ", ".join(str(_py(x)) for x in v)
    try:
        if pd.isna(v):
            return "vacío"
    except (TypeError, ValueError):
        pass
    v = _py(v)
    return repr(v) if isinstance(v, str) else str(v)


def _main() -> None:
    from .network_io import load_network_csv  # import aquí para evitar ciclo
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m bess_research.network_validation <carpeta_de_la_red>")
    try:
        net = load_network_csv(sys.argv[1], validate=False)
    except NetworkValidationError as exc:
        sys.exit(str(exc))
    issues = validate_network(net, source=sys.argv[1], raise_on_error=False)
    for i in issues:
        print(i)
    n_err = sum(i.level == ERROR for i in issues)
    print(f"\n{n_err} error(es), {len(issues) - n_err} aviso(s).")
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    _main()
