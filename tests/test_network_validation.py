"""Validación de la red al cargar los CSV: cada test rompe una cosa y comprueba el mensaje."""

import pandas as pd
import pandapower.networks as pn
import pytest

from bess_research.network_io import load_network_csv, save_network_csv
from bess_research.network_validation import NetworkValidationError, validate_network


@pytest.fixture
def red(tmp_path):
    save_network_csv(pn.create_cigre_network_mv(with_der=False), tmp_path)
    return tmp_path


def _edit(folder, table, fn):
    path = folder / f"{table}.csv"
    df = pd.read_csv(path, index_col="index")
    fn(df).to_csv(path, index_label="index")


def _error(folder) -> NetworkValidationError:
    with pytest.raises(NetworkValidationError) as exc:
        load_network_csv(folder)
    return exc.value


def test_cigre_sin_errores(red):
    net = load_network_csv(red)
    assert not [i for i in validate_network(net, raise_on_error=False) if i.level == "ERROR"]


def test_linea_a_nudo_inexistente(red):
    _edit(red, "line", lambda d: d.assign(to_bus=d.to_bus.where(d.index != 3, 999)))
    e = _error(red)
    assert any(i.table == "line" and i.element == 3 and i.field == "to_bus" and i.value == 999
               for i in e.issues)
    assert "bus.csv" in str(e) and "Solución" in str(e)


def test_max_i_ka_vacio(red):
    _edit(red, "line", lambda d: d.assign(max_i_ka=d.max_i_ka.where(d.index != 0)))
    e = _error(red)
    assert any(i.field == "max_i_ka" and i.element == 0 for i in e.issues)
    assert "vacío" in str(e)


def test_sin_ext_grid(red):
    (red / "ext_grid.csv").unlink()
    assert any(i.table == "ext_grid" for i in _error(red).issues)


def test_isla_con_cargas(red):
    bus = int(load_network_csv(red).load.bus.iloc[-1])
    _edit(red, "line", lambda d: d.assign(
        in_service=d.in_service & ~(d.from_bus.eq(bus) | d.to_bus.eq(bus))))
    assert any(i.level == "ERROR" and "isla" in i.problem for i in _error(red).issues)


def test_linea_entre_tensiones_distintas(red):
    _edit(red, "line", lambda d: d.assign(from_bus=d.from_bus.where(d.index != 0, 0)))  # bus 0 = 110 kV
    assert any(i.table == "line" and "tensión nominal" in i.problem for i in _error(red).issues)


def test_booleano_en_castellano(red):
    _edit(red, "load", lambda d: d.assign(in_service="VERDADERO"))
    assert load_network_csv(red).load.in_service.all()


def test_booleano_invalido(red):
    _edit(red, "load", lambda d: d.assign(in_service=["quizás"] + ["True"] * (len(d) - 1)))
    assert any(i.field == "in_service" and i.value == "quizás" for i in _error(red).issues)
