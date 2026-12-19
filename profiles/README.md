# Perfiles temporales

Ficheros CSV con los perfiles que usan los escenarios (`config/scenarios/*.yaml`, bloque `profiles`).

## Formato

- Separador coma, decimal punto. Se pueden editar con LibreOffice Calc o VS Code.
- Columna `hour`: hora de inicio de cada paso (0, 1, …, 23 para 24 pasos de 1 h). Debe cubrir **exactamente** el horizonte del escenario (`time.horizon_hours` / `time.timestep_hours`), sin huecos.
- Una columna de valores, según el tipo de perfil:

| Tipo | Columna | Unidad | Significado |
|---|---|---|---|
| Demanda (`profiles.load`) | una columna por categoría (`residencial`, `comercial_industrial`, ...) | adimensional, ≥ 0 | Cada carga de `load.csv` sigue la columna de su `categoria` (1,0 = valor de referencia). |
| Precio (`profiles.price`) | `price_eur_mwh` | EUR/MWh | Precio de la energía importada. Puede ser negativo (ocurre en mercados reales). |

El código comprueba al cargar que existen las columnas, que el número de filas coincide con el horizonte y que no hay valores vacíos (`network.read_profile_csv`).

## Ficheros y origen de los datos

| Fichero | Tipo de dato | Origen |
|---|---|---|
| `perfil_base.csv` | **De ejemplo, sin fuente (provisional)** | Curva de la demo anterior, escrita a mano, copiada en `residencial` y `comercial_industrial`. Forma típica de un día laborable con punta a las 20 h. Pendiente de sustituir por curvas con fuente. |
| `precio_ejemplo_24h.csv` | **De ejemplo, sin fuente** | Valores escritos a mano para la demo (antes en `price_eur_mwh` del escenario). No corresponden a ningún día real de OMIE. |

Al añadir un perfil nuevo, documenta aquí su tipo (real / de ejemplo / supuesto) y su fuente.
