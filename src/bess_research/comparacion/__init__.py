"""Comparación de escenarios: refuerzo de red frente a baterías (fase 10).

Para cada horizonte (2030, 2050) se diagnostican en AC, hora a hora y por elemento,
los cuatro escenarios con el mismo código (``diagnostico.diagnose``):

- **Base** (escenario 1): la red hoy. Referencia.
- **Sin actuar** (escenario 2): el horizonte sin actuaciones.
- **Refuerzo** (escenario 3): la red repotenciada de ``repotenciacion.py``.
- **Baterías** (escenario 4): la red del escenario 2 con las baterías y la operación que
  dejó ``project_bess.py`` en ``results/baterias_<año>/`` (``design.csv`` y
  ``bess_operation.parquet``). Hay que ejecutar antes ``project_bess``.
- **Baterías sin arbitraje** (``baterias_plano_<año>``): igual, pero optimizadas con un precio
  constante, de modo que la batería solo actúa contra la congestión. Es el caso de la
  distribuidora (D18). Si no se ha ejecutado, se omite con un aviso.
- **Híbrido con flexibilidad** (``flex_hibrido_<año>_p25``): trafos de la repotenciación y
  reducción de demanda contratada aguas abajo (D30). Coste para la red = trafos + pago por
  flexibilidad (precio del escenario × MWh reducidos). La energía que el cliente deja de
  consumir no es ahorro de la red: se neutraliza en Δ energía.

Coste anual equivalente de cada alternativa (D14 de docs/hipotesis_escenarios.md), desde
el punto de vista del operador de la red de distribución:

    coste red = inversión · FRC(r, n) + O&M + degradación + Δ pérdidas de red valoradas

El arbitraje (comprar energía barata y venderla cara) se calcula aparte y NO entra en el
coste de red: un distribuidor regulado no puede operar en el mercado con sus activos
(Directiva (UE) 2019/944, art. 36), así que ese ingreso solo existiría si la batería la
explota un tercero. Se da también el total con arbitraje, como sensibilidad.

    Δ energía = (coste de la energía − el de "sin actuar") = Δ pérdidas de red + arbitraje

- Inversión del refuerzo: ``results/sin_actuar_<año>/repotenciacion/acciones.csv``,
  anualizada a ``reinforcement.lifetime_years`` (40 años).
- Inversión de las baterías: ``design.csv`` con los costes de ``costs`` (D13), anualizada
  a ``costs.lifetime_years`` (15 años). Sin O&M propia (no hay dato en defaults.yaml).
- Degradación: ``costs.degradation_eur_per_mwh`` por MWh descargado.
- Energía: Σ precio · P en la subestación · Δt (compra a la red de AT, pérdidas
  incluidas; con flujo inverso, la exportación se valora al mismo precio).
- Pérdidas de red valoradas: Σ precio · pérdidas en líneas y trafos · Δt. El arbitraje es
  el resto de Δ energía: incluye la diferencia de precios y las pérdidas de conversión de
  las baterías (rendimiento de carga y descarga).
- Las cantidades del horizonte simulado se pasan a año con 8760 / horizon_hours: con un
  día (24 h) es × 365 y el día representa todo el año (hipótesis fuerte; ver D10); con el
  año completo (8760 h) es × 1.

Resultados en ``results/comparacion/``: ``costes.csv``, ``tecnico.csv``, las tablas del
diagnóstico de cada escenario y las figuras (``figuras/``). Uso:

    python -m bess_research.comparacion [--years 2030 2050]
"""

from . import datos, figuras, valoracion  # noqa: F401  (submódulos accesibles como comparacion.datos)
from .datos import (  # noqa: F401
    ARBITRAGE,
    BATTERIES,
    COLOR,
    CRITICAL,
    HOURS_PER_YEAR,
    HYBRIDS,
    LABEL,
    OPTIONAL,
    OUT,
    RESULTS,
    SCENARIOS,
    SC_DIR,
    STYLE,
    WIDTH,
    XLABEL,
    load_battery_results,
    run_scenarios,
    year_factor,
)
from .valoracion import (  # noqa: F401
    battery_capex,
    cost_table,
    energy_cost_day,
    flex_mw_per_hour,
    periodo,
    precio_pago_flex,
    technical_table,
    violation_hours,
)
from .figuras import (  # noqa: F401
    fig_carga_max,
    fig_costes,
    fig_curva_dia,
    fig_mapa_calor,
    fig_perdidas,
    fig_potencia_trafos,
    fig_tensiones,
    fig_tomas,
)
from .cli import (  # noqa: F401
    main,
    cli,
)
