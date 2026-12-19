# Redes

Convención: `cigre_mv_<año>_<qué se ha reforzado>[_<sensibilidad>]`. Misma estructura de carpetas que
`config/scenarios` y `results`. Las redes reforzadas las genera
`python -m bess_research.repotenciacion --scenario <escenario> --out-network networks/<año>/...`.

| Carpeta | Contenido |
|---|---|
| `cigre_mv` | Red base CIGRE MV (hoy) |
| `2030/cigre_mv_2030_refuerzo` | Refuerzo completo de 2030 (año completo) |
| `2030/cigre_mv_2030_solo_trafo` | Solo trafo 0-1 a 31,5 MVA; base del híbrido de 2030 |
| `2030/sensibilidades/cigre_mv_2030_refuerzo_B10`, `_B25`, `_B50` | Refuerzo de 2030 con presupuesto de sobrecarga B = 10, 25, 50 %·h |
| `2030/sensibilidades/cigre_mv_2030_refuerzo_fvterceros3mw` | Refuerzo de 2030 con 3 MW de FV de terceros en el nudo 10 |
| `2030/sensibilidades/cigre_mv_2030_refuerzo_ve_libre` | Refuerzo de 2030 con la recarga del VE 100 % libre |
| `2050/cigre_mv_2050_refuerzo` | Refuerzo completo de 2050 (año completo) |
| `2050/cigre_mv_2050_solo_trafos` | Solo trafos 0-1 y 0-12 a 50 MVA; base del híbrido de 2050 |
| `2050/sensibilidades/cigre_mv_2050_refuerzo_B10`, `_B25`, `_B50` | Refuerzo de 2050 con B = 10, 25, 50 %·h |
| `2050/sensibilidades/cigre_mv_2050_refuerzo_ci160` | Refuerzo de 2050 con demanda comercial/industrial +60 % |
| `2050/sensibilidades/cigre_mv_2050_refuerzo_fvterceros9mw` | Refuerzo de 2050 con 9 MW de FV de terceros (nudos 5, 8, 10) |
| `2050/sensibilidades/cigre_mv_2050_solo_trafos_B50` | Trafos del refuerzo de 2050 con B = 50 %·h; base del híbrido con flexibilidad B = 50 |
| `dia/cigre_mv_2030_refuerzo_dia` | Refuerzo de 2030 dimensionado con un día (histórico) |
| `dia/cigre_mv_2050_refuerzo_dia` | Refuerzo de 2050 dimensionado con un día (histórico) |
