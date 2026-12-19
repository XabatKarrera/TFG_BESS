"""Guardar y cargar redes de pandapower como una carpeta de ficheros CSV editables.

Cada tabla de la red (bus, line, trafo, switch, load, sgen, ext_grid, ...) se guarda
en un CSV con el mismo nombre. Además, ``network.yaml`` guarda los datos generales
(nombre, frecuencia y potencia base). Así la red:

- se puede editar a mano con LibreOffice Calc o con VS Code;
- se versiona en Git con diferencias legibles línea a línea;
- se valida al cargarla (``network_validation``), antes de cualquier cálculo.

Uso desde la terminal (crea la red CIGRE MV de referencia en ``networks/cigre_mv``):

    python -m bess_research.network_io export-cigre-mv networks/cigre_mv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import pandapower as pp
import pandapower.networks as pn
import yaml

from .network_validation import ERROR, Issue, NetworkValidationError, validate_network

META_FILE = "network.yaml"
_TRUE = {"true", "1", "1.0", "verdadero", "si", "sí"}
_FALSE = {"false", "0", "0.0", "falso", "no"}


def element_tables(net: pp.pandapowerNet) -> list[str]:
    """Tablas de datos de entrada con al menos un elemento (sin resultados ni tablas internas)."""
    return [
        name for name, value in net.items()
        if isinstance(value, pd.DataFrame) and not name.startswith(("res_", "_")) and len(value) > 0
    ]


def save_network_csv(net: pp.pandapowerNet, folder: Path, overwrite: bool = False) -> list[Path]:
    """Guarda la red en ``folder``: un CSV por tabla y ``network.yaml``."""
    folder = Path(folder)
    if folder.exists() and any(folder.glob("*.csv")) and not overwrite:
        raise FileExistsError(f"{folder} ya contiene una red. Usa --overwrite (o overwrite=True) para sustituirla.")
    folder.mkdir(parents=True, exist_ok=True)

    written = []
    for table in element_tables(net):
        path = folder / f"{table}.csv"
        net[table].to_csv(path, index_label="index")
        written.append(path)

    meta = {"name": net.name or folder.name, "f_hz": float(net.f_hz), "sn_mva": float(net.sn_mva)}
    meta_path = folder / META_FILE
    meta_path.write_text(yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8")
    written.append(meta_path)
    return written


def load_network_csv(folder: Path, validate: bool = True) -> pp.pandapowerNet:
    """Carga una red guardada con ``save_network_csv`` y la valida.

    Los tipos de cada columna se ajustan a los de una red vacía de pandapower, de modo
    que una columna editada a mano (por ejemplo, ``in_service`` como True/False o
    VERDADERO/FALSO) se interpreta correctamente. Las celdas que no se pueden convertir
    se informan todas juntas, con su fila.

    Con ``validate=True`` la red pasa por ``validate_network`` antes de devolverse:
    si tiene errores se lanza ``NetworkValidationError`` con la lista completa, antes
    de que pandapower llegue a calcular nada.
    """
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"No existe la carpeta de la red: {folder}")
    meta_path = folder / META_FILE
    meta = yaml.safe_load(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    net = pp.create_empty_network(name=meta.get("name", folder.name),
                                  f_hz=meta.get("f_hz", 50.0), sn_mva=meta.get("sn_mva", 1.0))
    issues: list[Issue] = []
    for path in sorted(folder.glob("*.csv")):
        table = path.stem
        if table not in net or not isinstance(net[table], pd.DataFrame):
            raise ValueError(f"{path.name}: '{table}' no es una tabla de pandapower")
        df = pd.read_csv(path)
        if "index" not in df.columns:
            raise ValueError(f"{path.name}: falta la columna 'index' (la primera, un número distinto por fila)")
        df = df.set_index("index")
        reference = net[table]
        for col in df.columns.intersection(reference.columns):
            issues += _convert_column(df, table, col, reference[col].dtype)
        net[table] = df

    if issues:
        raise NetworkValidationError(issues, source=str(folder))
    if validate:
        validate_network(net, source=str(folder))
    return net


def _convert_column(df: pd.DataFrame, table: str, col: str, dtype) -> list[Issue]:
    """Convierte ``df[col]`` al tipo de pandapower. Devuelve las celdas que no encajan."""
    s = df[col]
    empty = s.isna()
    nullable = isinstance(dtype, pd.api.extensions.ExtensionDtype)  # admite vacíos (p. ej. Int64)

    def cells(mask, problem, fix):
        return [Issue(ERROR, table, idx, col, s[idx], problem, fix) for idx in s.index[mask]]

    if pd.api.types.is_bool_dtype(dtype):
        text = s.astype(str).str.strip().str.lower()
        bad = cells(~(text.isin(_TRUE | _FALSE) | (empty & nullable)),
                    "valor no booleano", "escribe True o False (también vale VERDADERO/FALSO o 1/0)")
        if not bad:
            values = text.isin(_TRUE).astype(object)
            values[empty] = pd.NA
            df[col] = values.astype(dtype) if nullable else values.astype(bool)
        return bad

    if pd.api.types.is_integer_dtype(dtype):
        num = pd.to_numeric(s, errors="coerce")
        ok = num.notna() & (num == num.round())
        if getattr(dtype, "kind", "") == "u":
            ok &= ~(num < 0)
        bad = cells(~(ok | (empty & nullable)), "vacío o no es un número entero válido",
                    "escribe un entero >= 0 (p. ej. un índice de bus.csv)")
        if not bad:
            df[col] = num.astype(dtype)
        return bad

    if pd.api.types.is_float_dtype(dtype):
        num = pd.to_numeric(s, errors="coerce")
        bad = cells(~empty & num.isna(), "no es un número", "usa punto decimal (0.145), no coma (0,145)")
        if not bad:
            df[col] = num.astype(dtype)
        return bad

    try:
        df[col] = s.astype(dtype)
    except (TypeError, ValueError):
        return [Issue(ERROR, table, None, col, None, f"la columna no se puede convertir a {dtype}",
                      "revisa los valores de esa columna")]
    return []


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export-cigre-mv", help="Guarda la red CIGRE MV de pandapower (sin DER) como CSV")
    exp.add_argument("folder", type=Path)
    exp.add_argument("--overwrite", action="store_true", help="Sustituir una red ya guardada")
    args = parser.parse_args()

    if args.command == "export-cigre-mv":
        net = pn.create_cigre_network_mv(with_der=False)
        net.name = "cigre_mv"
        for path in save_network_csv(net, args.folder, overwrite=args.overwrite):
            print(path)


if __name__ == "__main__":
    _main()
