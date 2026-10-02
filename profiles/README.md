# Perfiles temporales

Ficheros CSV con los perfiles que usan los escenarios (`config/scenarios/*.yaml`, bloque `profiles`).

## Formato

- Separador coma, decimal punto. Se pueden editar con LibreOffice Calc o VS Code.
- Columna `hour`: hora de inicio de cada paso (0, 1, …, 23 para 24 pasos de 1 h). Debe cubrir **exactamente** el horizonte del escenario (`time.horizon_hours` / `time.timestep_hours`), sin huecos.
- Una columna de valores, según el tipo de perfil:

| Tipo | Columna | Unidad | Significado |
|---|---|---|---|
| Demanda (`profiles.load`) | `load_factor` | adimensional, ≥ 0 | Multiplica las cargas de referencia de `load.csv` de la red (1,0 = valor de referencia). Por ahora se aplica el mismo factor a todas las cargas. |
| Precio (`profiles.price`) | `price_eur_mwh` | EUR/MWh | Precio de la energía importada. Puede ser negativo (ocurre en mercados reales). |

El código comprueba al cargar que existen las columnas, que el número de filas coincide con el horizonte y que no hay valores vacíos (`network.read_profile_csv`).

## Ficheros y origen de los datos

| Fichero | Tipo de dato | Origen |
|---|---|---|
| `demanda_dia_verano_24h.csv` | **De ejemplo, sin fuente** | Valores escritos a mano para la demo (antes en `load_profile` del escenario). Forma típica de un día laborable con punta a las 20 h. |
| `precio_ejemplo_24h.csv` | **De ejemplo, sin fuente** | Valores escritos a mano para la demo (antes en `price_eur_mwh` del escenario). No corresponden a ningún día real de OMIE. |

Al añadir un perfil nuevo, documenta aquí su tipo (real / de ejemplo / supuesto) y su fuente.
