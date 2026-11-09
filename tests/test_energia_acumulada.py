"""B1: tests de la prueba de energía acumulada (sequent-peak) y de la prueba de ciclo diario."""
import numpy as np
import pytest

from bess_research.energia_acumulada import (carga_activa_con_signo, exceso_y_margen, prueba_diaria,
                                             sequent_peak)


def _dos_dias():
    """Contraejemplo de R1-1: el día 1 tiene mucho margen y nada de exceso; el día 2, más exceso
    que margen. La prueba diaria da el día 2 imposible, pero una batería grande que carga el día 1
    puede cubrirlo: es factible con E_min finita."""
    d = np.zeros(48)
    h = np.zeros(48)
    h[0:12] = 2.0            # día 1: 24 MWh de margen
    d[30:34] = 3.0           # día 2: 12 MWh de exceso ...
    h[40:44] = 1.0           # ... y solo 4 MWh de margen ese día
    return d, h


def test_contraejemplo_dos_dias():
    d, h = _dos_dias()
    imposibles, _ = prueba_diaria(d, h, eta=1.0, h0=0)
    assert imposibles == 1                                   # el día 2 falla con ciclo diario
    e_min, factible = sequent_peak(d, h, eta=1.0)
    assert factible                                          # pero no "a cualquier tamaño"
    assert e_min == pytest.approx(12.0)                      # basta guardar los 12 MWh del exceso


def test_infactible_si_la_recarga_del_horizonte_no_cubre_el_exceso():
    d = np.array([5.0, 5.0, 0.0, 0.0])
    h = np.array([0.0, 0.0, 4.0, 4.0])
    e, ok = sequent_peak(d, h, eta=0.9)                      # 10 > 0.9·8
    assert not ok and np.isinf(e)


def test_ciclico_cuenta_el_exceso_del_principio_con_la_recarga_del_final():
    d = np.array([3.0, 0.0, 0.0])
    h = np.array([0.0, 0.0, 5.0])
    e, ok = sequent_peak(d, h, eta=1.0)
    assert ok and e == pytest.approx(3.0)


def test_ventana_de_mediodia_empareja_punta_y_valle_siguiente():
    """Punta a las 20:00 del día 1 y valle a las 02:00 del día 2: con día natural (h0=0) el día 1 es
    imposible; con ventana 12:00–12:00 la punta se recarga en la noche siguiente."""
    d, h = np.zeros(48), np.zeros(48)
    d[20] = 2.0
    h[26] = 3.0
    assert prueba_diaria(d, h, eta=1.0, h0=0)[0] == 1
    assert prueba_diaria(d, h, eta=1.0, h0=12)[0] == 0


def test_carga_activa_con_signo_y_flujo_inverso():
    # 100 % de carga con P = 8, Q = 6 (|S| = 10): L^P = 80, L^Q = 60, cap = sqrt(80²−60²)
    lp, cap, sn = carga_activa_con_signo([100.0, 100.0], [8.0, -8.0], [6.0, 6.0], l_max=80.0)
    assert lp[0] == pytest.approx(80.0) and lp[1] == pytest.approx(-80.0)
    assert cap[0] == pytest.approx(np.sqrt(80 ** 2 - 60 ** 2))
    assert sn == pytest.approx(10.0)
    d, h = exceso_y_margen(lp, cap, sn)
    assert d[1] == 0.0                                       # el flujo inverso no es exceso directo ...
    assert h[1] > h[0]                                       # ... y deja más margen de recarga
