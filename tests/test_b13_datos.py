"""B13: año y semilla en los scripts de datos (29-02 fuera, día del año por posición)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd


def _mod(nombre):
    p = Path("scripts/datos") / f"{nombre}.py"
    spec = importlib.util.spec_from_file_location(nombre, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _idx(anio):
    return pd.date_range(f"{anio}-01-01", f"{anio + 1}-01-01", freq="1h", tz="Europe/Madrid", inclusive="left")


def test_sin_29_feb():
    ree = _mod("ree_perfiles_carga_2025")
    assert ree.sin_29_feb(_idx(2024)).sum() == 8760
    assert ree.sin_29_feb(_idx(2025)).all()


def test_dia_del_anio_igual_que_dayofyear_en_2025():
    ve = _mod("ve_perfiles_anual")
    i = _idx(2025)
    assert np.array_equal(ve.dia_del_anio(i), i.dayofyear - 1)


def test_dia_del_anio_en_bisiesto_sin_29_feb():
    ve = _mod("ve_perfiles_anual")
    i = _idx(2024)
    i = i[~((i.month == 2) & (i.day == 29))]
    d = ve.dia_del_anio(i)
    assert len(i) == 8760 and d.max() == 364 and (np.diff(d) >= 0).all()
