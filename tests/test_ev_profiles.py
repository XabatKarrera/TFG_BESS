"""Perfiles de recarga de VE: forma, reproducibilidad y fichero perfil_cargado.csv."""

import numpy as np
import pandas as pd
import pytest

from bess_research.config import PROJECT_ROOT
from bess_research.ev_profiles import (EV_COLUMNS, EVProfileParams, build_loaded_profile,
                                       ev_profiles, hourly_energy)


def test_reparto_por_horas_conserva_la_energia():
    e = hourly_energy(np.array([23.5]), 1.0)          # cruza la medianoche
    assert e[23] == pytest.approx(0.5) and e[0] == pytest.approx(0.5)
    assert hourly_energy(np.array([10.2, 3.0]), 0.83).sum() == pytest.approx(2 * 0.83)


def test_forma_de_los_perfiles():
    df = ev_profiles()
    assert list(df.hour) == list(range(24))
    for c in EV_COLUMNS:
        assert df[c].max() == pytest.approx(1.0) and (df[c] >= 0).all()
    assert int(df.ve_hogar_libre.idxmax()) in (19, 20)
    assert int(df.ve_hogar_valle.idxmax()) == 0
    assert df.ve_hogar_valle[2:].sum() == 0              # todo dentro de 00-02 h
    assert int(df.ve_trabajo.idxmax()) in (8, 9, 10)


def test_reproducible_con_la_semilla():
    pd.testing.assert_frame_equal(ev_profiles(), ev_profiles())
    assert not ev_profiles(EVProfileParams(seed=1)).equals(ev_profiles())


def test_perfil_cargado_del_repo_esta_al_dia(tmp_path):
    out = build_loaded_profile("profiles/perfil_base.csv", str(tmp_path / "cargado.csv"))
    repo = pd.read_csv(PROJECT_ROOT / "profiles" / "perfil_cargado.csv")
    pd.testing.assert_frame_equal(repo, out, check_dtype=False)
    base = pd.read_csv(PROJECT_ROOT / "profiles" / "perfil_base.csv")
    assert list(repo.columns) == list(base.columns) + list(EV_COLUMNS)


def test_recarga_gestionada_reparte_el_valle():
    g = ev_profiles().ve_hogar_gestionada
    assert g[8:].sum() == 0                  # toda dentro de 00-08 h
    assert g[1:7].min() > 0.8                # casi plana: no hay una punta a las 00 h
