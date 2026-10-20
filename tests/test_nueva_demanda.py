"""Demanda nueva con acceso firme o flexible (tipo 0, patrón 0.1)."""
import numpy as np
import pandas as pd
import pytest

from bess_research.config import load_scenario
from bess_research.network import build_network, build_profiles, perfil_acceso


def test_patron_01_en_hora_local():
    idx = pd.date_range("2025-01-15", periods=24, freq="1h", tz="Europe/Madrid")
    p = perfil_acceso(idx, "0.1")
    permitidas = set(range(0, 8)) | set(range(11, 18))
    assert [h for h in range(24) if p[h] == 1] == sorted(permitidas)


def test_patron_con_indice_en_utc():
    # 2025-07-01 en UTC: la hora local de Madrid es UTC+2 en verano
    idx = pd.date_range("2025-07-01", periods=24, freq="1h", tz="UTC")
    p = perfil_acceso(idx, "0.1")
    local = idx.tz_convert("Europe/Madrid").hour
    assert all(p[i] == (1.0 if (h < 8 or 11 <= h < 18) else 0.0) for i, h in enumerate(local))


def test_patron_desconocido_da_error():
    idx = pd.date_range("2025-01-15", periods=24, freq="1h", tz="Europe/Madrid")
    with pytest.raises(ValueError):
        perfil_acceso(idx, "9.9")


@pytest.mark.parametrize("acceso", ["firme", "flexible"])
def test_carga_y_perfil_del_cliente_nuevo(acceso):
    sc = load_scenario("base")
    sc["nueva_demanda"] = {"bus": 10, "p_mw": 2.0, "acceso": acceso}
    net = build_network(sc)
    nueva = net.load[net.load.categoria == f"nueva_{acceso}"]
    assert len(nueva) == 1 and int(nueva.bus.iloc[0]) == 10
    assert float(nueva.p_ref_mw.iloc[0]) == pytest.approx(2.0)
    prof = build_profiles(sc)
    assert f"load_nueva_{acceso}" in prof.columns
    if acceso == "firme":
        assert np.all(prof.load_nueva_firme == 1.0)
    else:
        assert 0 < prof.load_nueva_flexible.sum() < len(prof)


def test_sin_seccion_no_cambia_nada():
    sc = load_scenario("base")
    assert not (build_network(sc).load.categoria.astype(str).str.startswith("nueva_")).any()
