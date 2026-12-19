"""results_dir: misma estructura que config/scenarios, con vuelta a la ruta plana antigua."""
from bess_research.config import results_dir


def test_sigue_la_carpeta_del_escenario(tmp_path):
    assert results_dir("sin_actuar_2030_anual_B10", tmp_path) == (
        tmp_path / "2030" / "sensibilidades" / "sin_actuar_2030_anual_B10")
    assert results_dir("base_2025", tmp_path) == tmp_path / "2025" / "base_2025"
    assert results_dir("demo_cigre_mv", tmp_path) == tmp_path / "demo_cigre_mv"


def test_usa_la_ruta_plana_si_los_resultados_no_se_han_movido(tmp_path):
    (tmp_path / "sin_actuar_2030_anual").mkdir()
    assert results_dir("sin_actuar_2030_anual", tmp_path) == tmp_path / "sin_actuar_2030_anual"


def test_prefiere_la_nueva_si_existen_las_dos(tmp_path):
    (tmp_path / "sin_actuar_2030_anual").mkdir()
    (tmp_path / "2030" / "sin_actuar_2030_anual").mkdir(parents=True)
    assert results_dir("sin_actuar_2030_anual", tmp_path) == tmp_path / "2030" / "sin_actuar_2030_anual"


def test_escenario_desconocido_va_a_la_raiz(tmp_path):
    assert results_dir("no_existe_xyz", tmp_path) == tmp_path / "no_existe_xyz"
