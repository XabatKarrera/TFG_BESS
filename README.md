# TFG BESS: ubicación, dimensionado y operación de baterías en redes de distribución

Entorno de investigación en Python para estudiar la ubicación, el dimensionado (kW y kWh por separado) y la operación de sistemas de almacenamiento en baterías (BESS) en redes de distribución. Incluye flujos de potencia AC con pandapower y optimización con Pyomo y HiGHS.

> **Estado:** entorno instalado y verificado en los dos equipos del proyecto (Ubuntu 26.04, x86_64). Hay un ejemplo pequeño que funciona de principio a fin. **Todavía no es el modelo de investigación.**

---

## 1. Qué hay instalado

| Componente | Versión | Dónde | Uso |
|---|---|---|---|
| Git | 2.53 | Sistema (`apt`) | Control de versiones |
| VS Code + extensiones Python y Jupyter | 1.13x | Sistema | Editor, cuadernos y depuración |
| Miniforge (conda) | 26.7.2 | `~/miniforge3` | Gestor de entornos (canal conda-forge) |
| Entorno `bess-research` | Python 3.13.15 | `~/miniforge3/envs/bess-research` | Todo el software del proyecto |

Paquetes principales del entorno. Las versiones exactas están en `environment.lock.yml`.

| Paquete | Versión | Uso |
|---|---|---|
| numpy / scipy / pandas / pyarrow | 2.4.6 / 1.18.1 / 2.3.3 / 25.0 | Datos y cálculo; Parquet |
| matplotlib | 3.11 | Gráficos |
| pandapower | 3.5.5 (pip) | Red eléctrica y flujo de potencia AC |
| simbench | 1.6.3 (pip) | Redes y perfiles de prueba |
| pvlib | 0.15.2 | Perfiles fotovoltaicos |
| pyomo | 6.10.1 | Modelado de optimización |
| highspy (HiGHS) | 1.15.1 | Solver LP/MILP (libre) |
| gurobipy | 13.0.3 (pip) | Solver LP/MILP/MIQP comercial; licencia académica personal (ver §8) |
| jupyter / ipykernel / pytest | — | Cuadernos y pruebas |

**No instalados, a propósito:** Ipopt (solo hace falta con formulaciones no lineales), OpenDSSDirect.py (solo si se estudia BT desequilibrada).

### Por qué pandapower se instala con pip

En conda-forge, pandapower se ha quedado en la versión 3.2.1. La 3.5 exige `pandas~=2.3`, `numpy<2.5` y `networkx~=3.6`. Por eso esas tres restricciones están fijadas en `environment.yml`: así las dependencias compiladas vienen de conda y pip solo añade `pandapower`, `simbench` y el propio proyecto (`tfg-bess`).

---

## 2. Uso diario

```bash
cd ~/proyectos/TFG_BESS          # o la carpeta donde esté el repositorio
conda activate bess-research
code .                           # abre el proyecto en VS Code
```

En VS Code:

- **Intérprete:** `Ctrl+Shift+P` → *Python: Select Interpreter* → `bess-research`.
- **Cuadernos:** el kernel que hay que elegir es `Python (bess-research)`.

Antes de empezar a trabajar, actualizad la rama principal:

```bash
git switch main && git pull
```

---

## 3. Ejecutar las pruebas y el ejemplo

```bash
python -m pytest -v                       # 11 superadas
python -m pytest -m "not slow"            # sin la prueba de SimBench, más rápida
python -m bess_research.project_bess              # demostración completa (unos 30 s)
python -m bess_research.simulate                  # solo flujo AC 24 h: corriente y carga de cada línea y trafo por hora (unos 8 s)
```

La demo guarda los resultados en `results/demo_cigre_mv/` (Parquet, CSV y `summary.json`), con sus figuras en `results/demo_cigre_mv/figuras/`. La carpeta queda fuera de Git.

**Resultado de referencia**, igual en los dos equipos:

| | Sin BESS | Con BESS (nudo 10: 2,42 MW / 9,57 MWh) |
|---|---|---|
| Tensión mínima (AC) | 0,9295 pu | 0,9510 pu |
| Violaciones de tensión (hora·nudo) | 30 | 0 |
| Carga máxima del transformador | 99,4 % | 91,9 % |
| Pérdidas | 2,39 MWh/día | 2,55 MWh/día |

### Qué hace el ejemplo y qué **no** demuestra

1. **Red y perfiles.** Red CIGRE MV de pandapower (15 nudos, 20 kV, radial y equilibrada). Un día de 24 h con demanda tipo, fotovoltaica generada con pvlib (cielo despejado en Bilbao) y precio horario. Los parámetros propios del caso están en `config/scenarios/demo_cigre_mv.yaml`; la demanda y el precio, en los CSV de `profiles/` que indica el escenario; los comunes (batería, costes, límites, linealización), en `config/defaults.yaml` (ver §10).
2. **Caso base.** Flujo AC hora a hora sin baterías.
3. **Linealización.** Sensibilidades de tensiones, cargas, pérdidas e importación respecto a la potencia inyectada en cada nudo candidato. Se calculan con flujos AC completos (diferencias centradas de ±0,5 MW).
4. **Optimización MILP** con Pyomo y HiGHS:
   - decisiones comunes: si se instala en cada candidato, potencia y energía;
   - operación horaria: carga, descarga y estado de carga, con variables binarias que impiden cargar y descargar a la vez;
   - SOC final igual al inicial y duración entre 1 y 4 h;
   - coste de inversión anualizado, degradación y penalizaciones por violar límites.
5. **Validación AC.** Se repite el flujo AC con la batería operando. Si aparecen violaciones, se vuelve a linealizar alrededor de la nueva operación y se optimiza otra vez (en la demo converge en 2 iteraciones).
6. **Balance de energía independiente.** `simulate_bess` reproduce el SOC optimizado con un error de 10⁻¹⁶.

**Hipótesis y límites:**

- Hay **previsión perfecta** de las 24 h y un único escenario determinista.
- La potencia reactiva es cero y no hay límite de potencia aparente del inversor.
- La solución es **óptima para el modelo linealizado** y **factible en AC**, pero **no está demostrado que sea óptima en AC**.
- El objetivo es de coste, por lo que la batería también hace arbitraje. Eso **aumenta las pérdidas**: si reducirlas es un objetivo, hay que valorarlas de forma explícita.
- Los nudos 8 y 10 son casi equivalentes. La ubicación es poco sensible en esta red.

---

## 4. Estructura del proyecto

```
config/
  config.yaml                 parámetros generales
  defaults.yaml               parámetros comunes a todos los escenarios (§10)
  scenarios/                  un YAML por escenario, solo con lo que cambia (§10)
    demo_cigre_mv.yaml        demo de referencia
    2025/ 2030/ 2050/         escenarios anuales por horizonte; variantes en <año>/sensibilidades/
    dia/                      escenarios de un día (pruebas rápidas e histórico)
data/raw/  data/processed/    datos originales (no se modifican) / transformados   [fuera de Git]
networks/                     modelos de red editables (un CSV por tabla; ver §9 y networks/README.md)
  cigre_mv/                   red CIGRE MV de partida (hoy)
  2030/ 2050/ dia/            redes reforzadas, con la misma estructura que los escenarios
profiles/                     perfiles de demanda y precio en CSV (formato y origen en profiles/README.md)
notebooks/                    cuadernos de análisis
results/                      resultados, con la misma estructura que los escenarios [fuera de Git]
  <año>/[sensibilidades/]<escenario>/   resultados de cada escenario (figuras/ dentro)
  comparacion_anual/ sensibilidades/ flexibilidad/   tablas y figuras de los análisis
src/bess_research/            código reutilizable (paquete instalado en modo editable)
  bess_model.py               simulación de la batería (simulate_bess)
  network.py                  carga la red del escenario y genera los perfiles
  network_io.py               guardar/cargar redes como CSV
  linearization.py            sensibilidades AC
  optimization.py             modelo MILP en Pyomo
  validation.py               flujos AC con baterías
  plotting.py                 figuras
  project_bess.py             ubicación y dimensionado de baterías (y demo integrada)
  config.py                   carga de escenarios: valores por defecto, herencia, rutas
  repotenciacion.py           refuerzo de la red
  diagnostico.py              diagnóstico AC hora a hora
  comparacion/                comparación de alternativas (datos, valoracion, figuras, cli)
scripts/                      descarga de datos, análisis y lanzadores de ejecuciones largas
tests/                        pruebas automáticas (pytest)
environment.yml               qué paquetes queremos (editable)
environment.lock.yml          versiones exactas (generado; no editar a mano)
pyproject.toml                metadatos del paquete tfg-bess
```

---

## 5. Reproducibilidad: cómo añadir o actualizar paquetes

1. Añadir el paquete a `environment.yml`. Si existe en conda-forge, en la lista principal; si no, en la sección `pip:`.
2. Actualizar el entorno y regenerar el fichero de bloqueo:

   ```bash
   conda env update -f environment.yml --prune
   pip install -e . --no-deps
   pip check && conda list | grep pypi       # en pip solo deben aparecer pandapower, simbench, tfg-bess y lo añadido en pip:
   conda env export | grep -vE '^prefix:|tfg-bess' > environment.lock.yml
   python -m pytest -q
   ```

3. Hacer el commit de **los dos ficheros** en una rama y abrir una Pull Request.
4. Después de fusionar, **la otra persona** sincroniza su entorno:

   ```bash
   git switch main && git pull
   conda activate bess-research
   conda env update -f environment.lock.yml --prune
   pip install -e . --no-deps
   python -m pytest -q
   ```

**Crear el entorno desde cero** (equipo nuevo o reinstalación):

```bash
conda env create -f environment.lock.yml
conda activate bess-research
pip install -e . --no-deps
python -m ipykernel install --user --name bess-research --display-name "Python (bess-research)"
```

El fichero de bloqueo es para **linux-64**. Si alguien trabaja en Windows o macOS, habrá que generar uno multiplataforma (por ejemplo, con `conda-lock`).

**Reglas:**

- Nunca `sudo pip`.
- No instalar nada en el entorno `base`.
- Nada de credenciales en el repositorio: el `.gitignore` excluye `*.lic`, `.env*`, `*.pem` y `*.key`.

---

## 6. Flujo de trabajo con Git

- Nada directo a `main`: cada cambio va en una rama con su Pull Request, que revisa la otra persona.
- Antes de hacer un commit: `git status --short`, luego `git add .` y luego `git --no-pager diff --cached --stat`.
- La primera subida de una rama nueva es `git push -u origin <rama>`. Las siguientes, `git push`.
- Los resultados y figuras no van a Git. Si una figura concreta hace falta (por ejemplo, para la memoria), se añade expresamente con `git add -f`.
- No se sube a servicios externos ningún dato sin acuerdo previo.

---

## 7. Decisiones pendientes

**Alcance del estudio**

- [ ] **Tipo de red.** Media tensión equilibrada (actual) o baja tensión trifásica desequilibrada. Si es BT, evaluar OpenDSSDirect.py (DSS-Extensions) antes de añadir un segundo motor.
- [ ] **Red real o de prueba.** Si hay red real: formato de origen, confidencialidad y si puede estar en el repositorio.
- [ ] **Redes de prueba.** Elegir redes SimBench (MV/LV, rurales/urbanas) y sus perfiles anuales.

**Formulación**

- [ ] **Representación de la red en la optimización.** Sensibilidades AC (actual), LinDistFlow (radial) u OPF AC completo. Esta última opción requiere Ipopt y es no convexa.
- [ ] **Potencia reactiva e inversor.** Añadir Q y el límite de potencia aparente, por ejemplo con una aproximación poligonal.
- [ ] **Objetivo.** Valorar las pérdidas de forma explícita, permitir o limitar el arbitraje, o usar un presupuesto de inversión en lugar de un coste.
- [ ] **Degradación.** Pasar del coste lineal por MWh a un modelo por ciclos o profundidad de descarga.
- [ ] **Escenarios.** Estructura en dos etapas: ubicación y tamaño comunes, operación por escenario. Definir qué información futura se supone conocida (previsión perfecta dentro del día o no anticipatividad).
- [ ] **Perfiles correlacionados** de demanda, meteorología, fotovoltaica, vehículo eléctrico y bombas de calor, con distintas penetraciones y ubicaciones.
- [ ] **Evaluación fuera de muestra.** Escenarios no usados en la optimización y comparación sistemática con el caso sin baterías.

**Herramientas**

- [x] **Gurobi.** Instalado (`gurobipy` 13.0.3). Cada persona necesita su propia licencia académica para modelos grandes (ver §8).
- [x] **numba.** Activada en `network.run_ac`. En redes pequeñas acelera el flujo AC en torno a un 10 %; para series largas, lo que más reduce el tiempo es reutilizar la red entre pasos (opción `recycle` de pandapower) en lugar de copiarla en cada hora.
- [x] **Limpieza.** Eliminado `src/__init__.py`.
- [x] **Entorno antiguo.** Eliminado `bess-research-old`.

---

## 8. Gurobi

`gurobipy` se instala con el entorno (sección `pip:` de `environment.yml`). **La licencia es personal y no va en el repositorio.**

| Situación | Qué se puede resolver |
|---|---|
| Sin licencia (la de prueba incluida en pip) | Modelos de hasta unas 2000 variables y 2000 restricciones. La demo cabe: 1380 variables y 1609 restricciones |
| Con licencia académica *Named-User* | Sin límite de tamaño, en un equipo, durante un año |

Si un modelo supera el límite sin licencia, Gurobi falla con *Model too large for size-limited license*. HiGHS sigue disponible siempre.

### Obtener la licencia académica (cada persona, en su equipo)

Requisitos: ser estudiante, PDI o PTGAS de la universidad y hacer un uso no comercial (docencia o investigación).

1. Registrarse como usuario **Academic** en gurobi.com con el correo `@ehu.eus`.
2. Descargar las herramientas de licencia (pip no las incluye):

   ```bash
   cd ~/Downloads
   wget -N https://packages.gurobi.com/lictools/licensetools13.0.3_linux64.tar.gz
   mkdir -p ~/gurobi-tools
   tar -xzf licensetools13.0.3_linux64.tar.gz -C ~/gurobi-tools
   ```

3. **Conectado a la red de la universidad** (en el campus o por VPN): en portal.gurobi.com → *Licenses → Request* → **Named-User Academic** → *GENERATE NOW*.
4. Activar la licencia con la clave que muestra el portal. La clave no se comparte ni se guarda en el repositorio. Cuando pregunte la carpeta, pulsar Enter para aceptar `~`:

   ```bash
   ~/gurobi-tools/grbgetkey CLAVE
   chmod 600 ~/gurobi.lic
   ```

5. Comprobarlo: al crear un modelo debe aparecer *Academic license - for non-commercial use only*.

   ```bash
   python -c "import gurobipy as gp; m = gp.Model(); x = m.addVars(3000, lb=1.0); m.setObjective(x.sum()); m.optimize(); print('Estado:', m.Status)"
   ```

   El resultado debe ser `Estado: 2`.

**Renovación:** la licencia dura un año. Antes de que caduque, se solicita una nueva en el portal y se repiten los pasos 3 y 4.

---

## 9. Modelos de red editables

Cada red se guarda en una carpeta de `networks/` con **un fichero CSV por tabla** de pandapower y un `network.yaml` con los datos generales. El escenario indica qué red usar con `network.folder` (por ejemplo, `networks/cigre_mv`).

| Fichero | Contenido | Columnas principales |
|---|---|---|
| `bus.csv` | Nudos | `name`, `vn_kv` (tensión nominal), `in_service`, `geo` (coordenadas del esquema) |
| `line.csv` | Líneas y cables | `from_bus`, `to_bus`, `length_km`, `r_ohm_per_km`, `x_ohm_per_km`, `c_nf_per_km`, `max_i_ka`, `in_service` |
| `trafo.csv` | Transformadores | `hv_bus`, `lv_bus`, `sn_mva`, `vn_hv_kv`, `vn_lv_kv`, `vk_percent`, `vkr_percent` |
| `switch.csv` | Interruptores | `bus`, `element`, `et` (`l` = línea, `t` = trafo), `closed` |
| `load.csv` | Cargas de **referencia (punta)** | `bus`, `p_mw`, `q_mvar`; los perfiles las escalan cada hora |
| `ext_grid.csv` | Red externa (nudo de referencia) | `bus`, `vm_pu`, `va_degree` |

**Cómo editar a mano:**

- Con LibreOffice Calc (separador: coma; decimales: punto) o directamente en VS Code.
- La columna `index` es el identificador de cada elemento. Las referencias entre tablas (`bus`, `from_bus`, `element`…) usan esos números.
- Al añadir una línea hay que rellenar sus parámetros eléctricos: `std_type` es solo una etiqueta y pandapower no la usa para calcular.
- Para desconectar un elemento sin borrarlo, pon `in_service` a `False`.
- Después de editar: `python -m pytest -q` y la demo. Git mostrará exactamente qué filas han cambiado.

**La fotovoltaica no está en estos ficheros:** la añade cada escenario (`pv.buses` en su YAML), porque su ubicación y su penetración son variables de estudio. Si una red incluye `sgen.csv`, esos generadores se tratan también como FV: su `p_mw` es la potencia pico y siguen el perfil de pvlib.

**Regenerar la red CIGRE MV original** (sobrescribe los cambios hechos a mano):

```bash
python -m bess_research.network_io export-cigre-mv networks/cigre_mv --overwrite
```

**Crear una red nueva:** copia una carpeta existente (`cp -r networks/cigre_mv networks/mi_red`), edítala y apunta el escenario a ella con `network.folder`.

Las redes reforzadas que genera `python -m bess_research.repotenciacion --out-network` se guardan con la misma estructura que los escenarios (`networks/2030/`, `networks/2050/`, cada una con `sensibilidades/`, y `networks/dia/`). La lista está en `networks/README.md`.

## 10. Escenarios y valores por defecto

Un escenario se carga con `bess_research.config.load_scenario(ruta)`, fusionando por capas:

1. `config/defaults.yaml`: parámetros comunes (batería, costes, límites, linealización, paso temporal).
2. El escenario padre, si el YAML tiene `hereda: <nombre>` (y los padres de este, en cadena).
3. El propio YAML del escenario: solo lo que cambia.

La fusión es **profunda**: si un escenario escribe solo `battery: {p_max_mw: 2.0}`, conserva el resto de `battery`. Las listas se sustituyen enteras.

Para que una errata no pase desapercibida, una clave que no exista en `defaults.yaml` ni sea propia de un escenario da error, con la ruta y una sugerencia (por ejemplo, `clave desconocida 'battery.p_max_mv'. ¿Quizá 'p_max_mw'?`). Cada fichero de la cadena de herencia se valida por separado. Un parámetro común nuevo se añade primero a `defaults.yaml`; las claves propias de un escenario están en `SCENARIO_ONLY_KEYS` (`src/bess_research/config.py`).

### Herencia (`hereda`)

Una variante (una sensibilidad, otra red, otro precio) no copia el escenario entero: indica de quién hereda y solo lo que cambia.

```yaml
# Sensibilidad: presupuesto de sobrecarga B = 50 %·h
hereda: sin_actuar_2050_anual
scenario: {name: sin_actuar_2050_anual_B50}
limits: {overload_budget_pct_h: 50}
```

- La variante necesita su propio `scenario.name`; si no lo tiene, da error (escribiría en la carpeta de resultados del padre).
- El padre se busca por su nombre: primero en la misma carpeta y después en cualquier subcarpeta de `config/scenarios/`.
- Cada horizonte cuelga de `base_2025` (2050 no hereda de 2030), para que un cambio en 2030 no pase sin querer a 2050.

### Carpetas, nombres y rutas

- `config/scenarios/<año>/`: casos principales de cada horizonte; `<año>/sensibilidades/`: variantes; `dia/`: escenarios de un día.
- `scenario.name` coincide con el nombre del fichero y es único en todas las subcarpetas (lo comprueba `tests/test_escenarios.py`).
- `load_scenario` acepta también la ruta antigua (`config/scenarios/<nombre>.yaml`): si no existe, busca el fichero por su nombre (`scenario_path`).
- Los resultados van en `results_dir(nombre)`: `results/<la misma subcarpeta>/<nombre>/`. Si solo existe la carpeta plana antigua `results/<nombre>/`, devuelve esa. No se construye la ruta a mano.

**Crear un escenario nuevo:** para un caso principal, copia uno del mismo año y cambia `scenario.name`, `network.folder`, los CSV de `profiles`, `pv.buses` y `battery.candidate_buses`. Para una variante, crea en `<año>/sensibilidades/` un YAML con `hereda`, `scenario.name` y solo lo que cambia.
## Papers

This repository contains the code of two companion papers:

- **Article 1** — "How far can distributed flexibility replace reinforcement? A power-flow-validated planning methodology and its impact on flexible-access hosting capacity", submitted to Electric Power Systems Research. Code: `src/` (planning model), `scripts/articulo/`, `scripts/revision/`, `scripts/analisis/` and `scripts/datos/`, with scenarios in `config/` and networks in `networks/`. Release: `v1.0-epsr`.
- **Article 2** — "How long can local flexibility markets defer reinforcement? Reliability, market power and product design in distribution planning", submitted to Sustainable Energy, Grids and Networks. Code: `scripts/articulo2/` (Supplementary Section S10 maps each script to its outputs). Release: `art2-energy-v1`.

Result files are not stored in the repository; the scripts regenerate them. Licence: MIT.