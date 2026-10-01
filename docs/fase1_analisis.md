# Fase 1 — Análisis del código existente

**Estado:** borrador para revisión del tutor. **No se ha modificado ningún archivo de código.**
**Fecha:** 30/09/2026.
**Versión analizada:** `main` en `1c2f1a7` (PR #6, 28/09/2026).

Este documento responde a la primera tarea del plan de la fase 2:

- entender qué hace el código actual, cómo resuelve el problema y de dónde toma los datos;
- identificar qué hay que cambiar para usar una red "real", provocar una sobrecarga y comparar el refuerzo de la línea con una batería.

Cada afirmación se marca según cómo se ha comprobado:

- **[Verificado]**: comprobado ejecutando el código.
- **[Código]**: leído en el código fuente, sin ejecutarlo específicamente.
- **[Sin determinar]**: no se ha podido confirmar.

---

## 1. Resumen

El proyecto contiene una **demostración de extremo a extremo** que:

1. Construye la red de ejemplo **CIGRE MV** de pandapower.
2. Simula un día de 24 h con flujos de potencia AC.
3. Decide dónde instalar **una** batería, de qué tamaño y cómo operarla, mediante un **MILP** (Pyomo + HiGHS) sobre una **linealización** de la red.
4. Valida esa solución con flujos AC completos.

Tres hechos condicionan la fase nueva:

1. **La red está fijada en el código.** `network.build_network` solo acepta `cigre_mv` y la crea con una función de pandapower. No existe ningún archivo de red que se pueda sustituir.
2. **En la demo no se sobrecarga ninguna línea [Verificado].** El problema que resuelve es de **tensión**: 30 violaciones hora·nudo por debajo de 0,95 pu. La línea más cargada llega al 90,9 % (línea 2-3, hora 21) y el transformador al 99,4 %.
3. **La optimización está planteada para otra pregunta.** Minimiza el coste total del día: energía comprada + inversión + degradación + penalizaciones. Por eso incluye arbitraje de precios. La comparación "refuerzo frente a batería" necesita otro objetivo (ver §7).

---

## 2. Comprobación de ejecución

Se ha clonado el repositorio en un entorno aislado. Se usan las mismas versiones de pandapower (3.5.5), Pyomo (6.10.1), HiGHS (1.15.1), numpy (2.4.6), pandas (2.3.3) y numba (0.68.0). Hay dos diferencias con el entorno `bess-research`: Python 3.11 en lugar de 3.13, y pvlib 0.16.1 en lugar de 0.15.2.

| Comprobación | Resultado |
|---|---|
| `pytest` | 10 superadas, 1 omitida (Gurobi: sin licencia en este entorno) |
| `python -m bess_research.demo` | Termina en ~32 s. Resultados **idénticos** a los del README: nudo 10, 2,42 MW / 9,57 MWh; Vmin 0,9295 → 0,9510 pu; 30 → 0 violaciones; 2 iteraciones |
| Balance de energía (`simulate_bess` frente al MILP) | Diferencia máxima de SOC: 1,7·10⁻¹⁶ |

**[Sin determinar]** No he podido ver la carpeta local `~/proyectos/tfg-bess`. Si contiene cambios sin subir a GitHub, este análisis no los incluye.

---

## 3. Flujo de ejecución

La entrada es `python -m bess_research.demo`, que ejecuta `demo.main()`.

```
DATOS DE ENTRADA
  config/scenarios/demo_cigre_mv.yaml ─ config.load_config()
  (perfiles, PV, precios, límites, candidatos, costes)
  pandapower.networks.create_cigre_network_mv ─ la red (dentro de la librería)
        │
        ▼
PREPROCESADO
  network.build_network(sc)   red base + cargas de referencia (p_ref_mw, q_ref_mvar) + PV a 0 MW
  network.build_profiles(sc)  DataFrame de 24 h: load_factor, pv_factor (pvlib), price_eur_mwh
        │
        ▼
MODELO DE RED (una copia por hora)
  network.network_at(net, profiles, t)
      todas las cargas × load_factor[t]
      todas las PV × pv_factor[t]
        │
        ▼
SIMULACIÓN AC
  network.run_ac(net)           pp.runpp (Newton-Raphson, numba)
  network.ac_snapshot(net)      tensiones, % carga de líneas y trafos, pérdidas, P de la red externa
  validation.ac_timeseries(...) bucle de 24 h, con o sin baterías → caso base
        │
        ▼
CÁLCULO / OPTIMIZACIÓN
  linearization.linearize(...)       sensibilidades dV/dP, dCarga/dP, dPérdidas/dP, dPred/dP
                                     (diferencias centradas ±0,5 MW, 3 candidatos × 24 h)
  optimization.build_model(...)      MILP de ubicación, tamaño y operación
  optimization.solve(...)            HiGHS (appsi_highs) o Gurobi (gurobi_direct)
  optimization.extract(...)          tablas design y operation
  bucle en demo.main():              validación AC → si hay violaciones, re-linealiza (máx. 5)
  demo._energy_balance_check(...)    comprueba el SOC con bess_model.simulate_bess
        │
        ▼
RESULTADOS
  results/demo_cigre_mv/            ac_comparison.parquet, bess_operation.parquet, profiles.parquet,
                                    design.csv, iterations.csv, summary.json
  plotting.plot_results(...)        results/figures/demo_cigre_mv_{red_ac,operacion_bess,validacion_lineal}.png
```

### Archivos del paquete `src/bess_research/`

| Archivo | Líneas | Función en el flujo |
|---|---:|---|
| `config.py` | 13 | Lee un YAML. Por defecto apunta a `config/config.yaml`, pero la demo pasa siempre el YAML del escenario. |
| `network.py` | 78 | Red, perfiles, copia por hora, flujo AC, extracción de resultados. |
| `linearization.py` | 96 | Sensibilidades AC por hora y candidato. |
| `optimization.py` | 184 | MILP en Pyomo, solvers, extracción de resultados. |
| `validation.py` | 47 | Serie AC de 24 h con baterías, modeladas como `storage` a potencia fija. |
| `bess_model.py` | 76 | Simulación independiente del SOC. |
| `plotting.py` | 102 | Tres figuras: tensión mínima/trafo/pérdidas, operación BESS, error lineal frente a AC. |
| `demo.py` | 167 | Orquesta todo lo anterior. |

**Cuadernos:**

- `00`–`02`: primeras pruebas del entorno, de un flujo sencillo y de `simulate_bess`.
- `03`: explora la red CIGRE hora a hora. Está subido sin salidas, así que no consta que se haya ejecutado.

**Pruebas (`tests/`):**

- `test_environment.py`: flujo AC, MILP, pvlib, SimBench y numba.
- `test_bess_model.py`: balance del SOC, límites y eficiencias.
- `test_linearization.py`: error lineal menor de 2·10⁻³ pu para 1 MW.

---

## 4. De dónde sale cada dato

| Dato | Origen | Tipo de dato |
|---|---|---|
| Topología, líneas, trafos, cargas | `pn.create_cigre_network_mv(with_der=False)`, dentro de pandapower | Red de referencia CIGRE (TB 575), no una red real |
| Perfil de demanda | `load_profile` en el YAML: 24 factores, **uno solo para todas las cargas** | Dato de ejemplo, sin fuente indicada |
| Potencia pico de la PV | `pv.buses` en el YAML (nudos 5, 9, 10: 1,5 / 1,5 / 1,0 MW) | Supuesto |
| Perfil de la PV | pvlib, cielo despejado en Bilbao el 21/06, × performance ratio 0,85 | Modelo físico con supuesto de cielo despejado |
| Precio horario | `price_eur_mwh` en el YAML | Dato de ejemplo, sin fuente |
| Límites (0,95–1,05 pu; 100 %) | `limits` en el YAML | Criterio de diseño |
| Candidatos y parámetros BESS | `battery` en el YAML (nudos 5, 8, 10; máx. 1 emplazamiento) | Supuesto |
| Costes (capex, degradación, penalizaciones) | `costs` en el YAML | Supuesto, sin fuente |

`config/config.yaml`, con su bloque `battery`, **no lo usa ningún código [Código]**. Es un resto de la primera etapa del proyecto.

---

## 5. Cómo se representa la red

La red es un objeto `pandapowerNet`, es decir, un conjunto de tablas pandas:

- `bus`, `line`, `trafo`, `load`, `sgen`, `switch`, `ext_grid`;
- tras el flujo, los resultados en `res_*`.

Este formato es el natural para reutilizar: pandapower ya lo lee y escribe en JSON y Excel (`pp.to_json` / `pp.from_json`, `pp.to_excel` / `pp.from_excel`).

**Red CIGRE MV [Verificado]:**

- **Nudos:** 15 (nudo 0 a 110 kV, nudos 1–14 a 20 kV).
- **Transformadores:** 2 de 25 MVA (0→1 y 0→12).
- **Líneas:** 15.
  - 12 son cables `CABLE_CIGRE_MV`, con I_max = 145 A.
  - 3 son aéreas `OHL_CIGRE_MV`, con I_max = 195 A.
  - Longitudes entre 0,24 y 4,89 km.
- **Interruptores:** S1, S2 y S3 abiertos, así que la red es radial.
- **Cargas:** 18, con 44,7 MW / 11,0 Mvar de referencia en total.
  - Casi toda la carga está **en las barras de la subestación**: 19,8 MW en el nudo 1 y 20,0 MW en el nudo 12.
  - Esa carga no pasa por ninguna línea de MT.
  - En el resto de nudos hay entre 0,03 y 0,73 MW.
- **Límite térmico:** cada línea tiene `max_i_ka`. pandapower calcula `loading_percent = I / (max_i_ka · df · parallel) · 100`.

**Qué supone esto para la fase nueva [Verificado]:**

- **El transformador se sobrecarga antes que las líneas.** Multiplicando por 1,5 la carga de un nudo del alimentador 1 (5, 10 u 11) en las horas 18–21, las líneas llegan como mucho al 94–99 %. El transformador 0-1, en cambio, ya supera el 100 % a las 20 h.
- **La punta de corriente de las líneas es a las 21 h**, no a las 20 h, que es la punta de demanda. A las 20 h la PV todavía reduce el flujo.
- **Consecuencia:** para estudiar el caso del tutor (sobrecarga de una línea que se resuelve reforzando esa línea) hará falta una de estas cosas:
  - una red en la que la carga esté repartida por los alimentadores;
  - o una sobrecarga provocada lo bastante grande y en el sitio adecuado;
  - y distinguir en todo momento si el elemento congestionado es una línea o un transformador.

---

## 6. Método matemático actual

### 6.1 Simulación

Flujo de potencia AC equilibrado (Newton-Raphson de pandapower), **independiente hora a hora**. No hay acoplamiento temporal en la red; lo único que acopla las horas es el SOC de la batería.

### 6.2 Linealización (`linearization.py`)

Para cada hora t y cada candidato c se hacen dos flujos AC adicionales, con +ΔP y −ΔP inyectados en c (ΔP = 0,5 MW). De ahí salen las sensibilidades de:

- tensiones;
- % de carga de líneas y trafos;
- pérdidas;
- potencia importada.

**Hipótesis del propio código:**

- respuesta lineal en torno al punto de operación;
- solo potencia activa (Q = 0);
- la aproximación empeora si un flujo cambia de sentido.

**Coste:** 24 × (1 + 2 × 3) = 168 flujos AC por linealización [Código].

### 6.3 MILP (`optimization.py`)

**Variables de inversión (comunes a las 24 h):**

- instalación sí/no por candidato `y[c]` (binaria);
- potencia `Pn[c]` en MW;
- energía `En[c]` en MWh.

**Variables de operación (por hora):**

- carga `Pch[c,t]` y descarga `Pdis[c,t]`;
- modo `u[c,t]` (binaria, impide cargar y descargar a la vez);
- energía almacenada `E[c,t]`.

**Restricciones:**

- número máximo de emplazamientos;
- duración de la batería entre 1 y 4 h;
- balance de energía con las eficiencias de carga y descarga;
- SOC entre el mínimo y el máximo;
- SOC final igual al inicial;
- tensiones y % de carga de ramas linealizados.

Los límites de red son **blandos**: tienen holguras penalizadas (50 000 € por pu·h y 500 € por %·h), para que el caso base siga siendo factible.

**Objetivo:**

```
min  Σ precio·P_red·Δt  +  capex anualizado/365  +  10 €/MWh descargado  +  penalizaciones
```

**Resultado:** la solución es **óptima para el modelo linealizado** y queda **validada como factible en AC** tras la re-linealización. **No está demostrado que sea óptima en AC** (el README lo dice explícitamente).

### 6.4 Validación (`validation.py`)

La operación obtenida se introduce en pandapower como elementos `storage` de potencia fija en cada hora, y se repite el flujo AC. Si aparecen violaciones, se re-linealiza en torno a esa operación (en la demo bastan 2 iteraciones).

---

## 7. Adecuación al objetivo nuevo

| Pieza | ¿Sirve? | Comentario |
|---|---|---|
| `run_ac`, `ac_snapshot`, `ac_timeseries` | Sí, ampliándolas | Falta extraer por línea y hora la corriente en A, el límite en A y P/Q; ahora solo se guardan máximos agregados. |
| `build_network` | No, tal cual | Hay que sustituirla por un cargador de red desde archivo. La CIGRE se puede mantener como caso de prueba. |
| `build_profiles` + `network_at` | Parcialmente | Aplican **un único factor a todas las cargas**. Una red real necesita perfiles por carga o por tipo de carga, y la sobrecarga provocada necesita modificar un nudo concreto en horas concretas. |
| `simulate_bess` | Sí | Modelo simplificado adecuado (potencias, energía, SOC, eficiencias). |
| `linearize` | Sí | Ya incluye sensibilidades de % de carga de cada línea y trafo. |
| MILP `build_model` | Con cambios | (a) El objetivo incluye arbitraje: la batería gana dinero con los precios y eso sesga su tamaño. (b) La carga de las líneas es una penalización, no una restricción dura. (c) Para comparar con el refuerzo, conviene "mínima inversión que elimina la congestión". |
| `plotting` | Ampliar | No hay gráficas de corriente por línea, ni de topología, ni de costes. |
| Modelo de refuerzo de líneas | No existe | Hay que crearlo. |
| Modelo económico del refuerzo | No existe | Hay que crearlo. |

**Observaciones sobre los resultados de la demo [Verificado]:**

- **El ahorro del caso base es sobre todo penalización evitada.** El objetivo "sin BESS" (87 336 €/día) está dominado por las penalizaciones de tensión, que no son un coste real. La cifra no debe leerse como ahorro económico.
- **La batería empeora ligeramente la línea más cargada** (90,9 % → 91,6 %) y las pérdidas (2,39 → 2,55 MWh/día). Es coherente con un objetivo que no valora ni la carga de las líneas por debajo del 100 % ni las pérdidas por separado.

---

## 8. Qué hay que modificar para introducir una red externa

1. **`network.build_network`**
   - Añadir un modo "desde archivo" (`network.model: file` y la ruta, en el YAML).
   - Validar lo que se carga: nudos conectados, un `ext_grid`, `max_i_ka` y longitudes presentes, red radial si se exige.
2. **`network.build_profiles` / `network_at`**
   - Aceptar perfiles por carga desde un CSV (filas = horas, columnas = identificador de carga o tipo de carga).
   - Mantener el perfil único del YAML como opción por defecto.
3. **Modificaciones del escenario (sobrecarga)**
   - Un paso nuevo entre `build_profiles` y `network_at` que aplique los factores por nudo y hora definidos en el YAML.
4. **`linearize` y `ac_timeseries`**
   - Ya excluyen los nudos del `ext_grid` y recorren todas las líneas y trafos; en principio no dependen de la CIGRE [Código].
   - **[Sin determinar]** Falta probarlos con una red que tenga varios `ext_grid`, líneas en paralelo o interruptores de línea cerrados.
5. **`plot_results`**
   - No depende de la CIGRE, pero solo dibuja magnitudes agregadas.

**Formato de red propuesto (a decidir en la Fase 2):**

- **Formato principal:** JSON de pandapower. Es exacto, lo lee una sola función y no requiere código de conversión propio.
- **Si la red real llega como tablas** (Excel/CSV exportados de un SIG o de otro programa), escribir un conversor **una sola vez**, en `networks/` o en un script, que genere el JSON.
- **Pendiente:** la elección depende de en qué formato llegue la red real.

---

## 9. Hoja de ruta propuesta

Cada fase va en una rama propia y con su Pull Request, que revisa y aprueba el tutor antes de fusionarse en `main`. Cada fase termina con pruebas y la demo actual funcionando.

| Fase | Contenido | Archivos |
|---|---|---|
| 2 | Cargar la red desde archivo y exportar la CIGRE como red de ejemplo | `network.py` (cargador + validación), `networks/cigre_mv.json`, escenario YAML, `tests/test_network_io.py` |
| 3 | Resultados por línea y hora (A, límite, %, sobrecarga sí/no) y perfiles por carga | `network.py`, `validation.py`, `data/` (perfil CSV de ejemplo), pruebas |
| 4 | Sobrecarga configurable en el YAML | módulo nuevo `scenario.py` (modificaciones del escenario), pruebas |
| 5 | Refuerzo: catálogo de conductores, elección de la sección mínima, recálculo AC | módulo nuevo `reinforcement.py`, `config/catalogo_conductores.*` |
| 6 | Coste del refuerzo (€/(A·km) del tutor u otra fórmula por conductor + obra) | módulo nuevo `economics.py`, `config/costes.yaml` |
| 7–8 | BESS contra congestión: búsqueda exhaustiva (nudo × P × E + validación AC), luego MILP adaptado (objetivo de mínima inversión, carga de líneas como restricción) | módulo nuevo `bess_sizing.py`; opción de objetivo en `optimization.py` |
| 9 | Coste del BESS (€/kW, €/kWh, fijos, O&M) | `economics.py` |
| 10 | Comparación con coste anualizado (vidas útiles distintas) | script o punto de entrada nuevo `compare.py` |
| 11 | Figuras (corrientes, topología, costes, 4 casos) y README | `plotting.py`, `README.md` |

**Criterios para esta hoja de ruta:**

- **Módulos nuevos junto a los que ya existen.** No se reorganiza el paquete en subcarpetas mientras no haga falta.
- **Separación de modelos:** el modelo eléctrico, el económico y los métodos de búsqueda/optimización van en módulos distintos.
- **Una demo nueva para el caso refuerzo frente a batería** (por ejemplo, `python -m bess_research.compare`). La demo actual se mantiene como prueba de regresión.

**Propuesta adicional:** tú y tu tutor trabajáis con Claude. Un archivo `CLAUDE.md` en la raíz del repositorio (reglas de trabajo, flujo de ramas y PR, convención de unidades, qué no se sube) haría que las sesiones de ambos sigan las mismas normas. Se crearía en su propia PR si el tutor está de acuerdo.

---

## 10. Información necesaria antes de la Fase 2

1. **Red real**
   - ¿Existe ya?
   - ¿En qué formato llega? (PowerFactory, CYMDIST, Excel/CSV, SIG, pandapower…)
   - ¿Es confidencial? Si lo es, se queda en `data/raw/`, fuera de Git.
   - Si todavía no hay red real, ¿empezamos con la CIGRE exportada o con una red SimBench MV (`1-MV-rural--0-sw`, ya probada)?
2. **Perfiles de carga**
   - ¿Hay medidas por centro de transformación o por tipo de cliente?
   - Si no las hay, ¿usamos los perfiles de SimBench, marcados como dato de ejemplo?
3. **Costes unitarios**
   - Valor del €/(A·km) que propone el tutor y su fuente.
   - Si no hay fuente, candidatos públicos a revisar: los valores unitarios de referencia de inversión de la retribución de la distribución (CNMC / Orden ministerial) y los costes de BESS de NREL ATB o de la IEA. **No los he consultado todavía.**
4. **Criterio de sobrecarga**
   - ¿I > 100 % de I_max en cualquier hora?
   - ¿Se admite algún margen o una sobrecarga temporal?
   - ¿Cuenta también el transformador?
5. **Objetivo para la batería en la comparación**
   - ¿Solo resolver la congestión (sin arbitraje)?
   - ¿O se contabilizan también sus ingresos, por separado?

---

### Respuestas recibidas (30/09/2026)

- **Red real:** todavía no está disponible. Hasta que llegue se trabajará con una **red de diseño propio**, definida en archivos de entrada que podamos editar. Esto cambia la recomendación del §8: el formato principal debe ser **tablas legibles y editables a mano** (CSV/YAML), convertidas a pandapower por un cargador con validación. El JSON de pandapower queda solo como formato de intercambio.
- **Costes de las líneas:** el tutor mencionó un proyecto europeo en vigor con datos reales. **Pendiente** de concretarlo con él.
- **CLAUDE.md:** aprobado por el alumno; se propone en su propia PR.

## 11. Incertidumbres pendientes

- Posibles cambios locales no subidos a GitHub (§2).
- Comportamiento de `linearize` y `ac_timeseries` con redes de topología distinta a la CIGRE (§8.4).
- Diferencias de resultados con Python 3.13 y pvlib 0.15.2. No se esperan, porque los resultados coinciden con el README, pero no lo he comprobado en ese entorno.
