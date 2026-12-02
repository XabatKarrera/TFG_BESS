# CLAUDE.md — Normas del proyecto TFG BESS

Este archivo lo lee Claude al trabajar en este repositorio. Lo comparten el alumno y el tutor para que todas las sesiones sigan las mismas reglas. Si una norma cambia, se cambia aquí mediante una Pull Request.

## Qué es el proyecto

TFG sobre redes de distribución de **Media Tensión (MT), equilibradas**. Compara dos formas de resolver una sobrecarga térmica en una línea:

- **A. Reforzar la línea:** aumentar la sección del conductor.
- **B. Instalar baterías (BESS):** en el nodo o nodos adecuados.

La meta son resultados cuantitativos, técnicos y económicos, para analizarlos en la memoria. El código **no decide** qué alternativa es mejor.

**Fuera de alcance por ahora** (el diseño no debe impedirlos):

- redes desequilibradas;
- mercados locales de flexibilidad.

**Documentación de referencia:**

- `README.md`: entorno, demo y estructura.
- `docs/`: análisis y planes de cada fase.

## Entorno y comandos

```bash
conda activate bess-research        # Python 3.13, pandapower 3.5, Pyomo, HiGHS, Gurobi
python -m pytest -q                 # todas las pruebas
python -m pytest -q -m "not slow"   # sin SimBench
python -m bess_research.project_bess  # demo de referencia (~30 s)
```

- No instales nada fuera de `environment.yml`.
- Si hace falta un paquete nuevo, sigue el procedimiento del README (§5) y actualiza también `environment.lock.yml`.
- Nunca uses `sudo pip` ni el entorno `base`.

## Flujo de trabajo con Git (obligatorio)

- **Nunca** trabajes, hagas commit ni fusiones en `main`. **El tutor aprueba cada Pull Request antes de que llegue a `main`.**
- Una rama por fase o tarea: `fase2/red-desde-archivo`, `docs/...`, `fix/...`.
- **No hagas push, no abras PR y no publiques nada sin permiso explícito** de la persona que trabaja en la sesión.
- Commits pequeños y con mensaje en castellano. Antes de cada commit: `git status --short` y `git --no-pager diff --cached --stat`.

### Varias ramas pendientes a la vez

Cuando hay más de una rama sin fusionar, cada una funciona por separado, pero juntas pueden chocar: conflictos de Git o, peor, fallos sin conflicto (por ejemplo, una rama cambia el formato del escenario y otra trae pruebas escritas para el formato anterior). Por eso:

- **Antes de abrir o actualizar una PR**, haz `git fetch` y mira qué ramas no están en `main` (`git rev-list --count origin/main..origin/<rama>`).
- **Fija el orden de fusión** y compruébalo en una rama temporal: fusiona las ramas en ese orden sobre `origin/main`, y después de cada fusión ejecuta `pytest` y la demo de referencia. Borra la rama temporal al terminar.
- **Corrige cada problema en la rama que se fusiona más tarde**, para que cada PR funcione sobre `main` más las PR anteriores:
  - rama ya publicada: fusiona en ella la rama anterior (`git merge`) y resuelve ahí el conflicto. No reescribas su historia ni uses `push --force`;
  - rama aún sin publicar: rebásala sobre la anterior (`git rebase`) y adapta su commit.
- **Indica el orden** en la descripción de cada PR ("va después de #N") e informa al tutor.

## Cómo trabajar

- **Por fases pequeñas.** Al terminar cada una, informa de:
  - qué has cambiado;
  - cómo lo has comprobado;
  - qué queda pendiente.

  No empieces la siguiente fase sin confirmación.
- **Antes de dar por terminado un cambio:**
  - `pytest` pasa;
  - la demo de referencia sigue dando el mismo resultado (nudo 10, 0,22 MW / 0,53 MWh; Vmin 0,9330 pu), salvo que el cambio busque modificarlo. Lo comprueba `tests/test_regresion_demo.py`.
  - Añade pruebas para lo nuevo.
- **Aprovecha el código existente.** No reescribas módulos enteros ni reorganices carpetas sin justificarlo antes.
- **Explica las decisiones técnicas.** Es un TFG: prioriza métodos comprensibles y defendibles. No introduzcas un algoritmo más complejo sin explicar antes por qué hace falta.
- **Distingue lo verificado (ejecutado) de lo que solo se ha leído o supuesto.**

## Diseño del código

- **Separa tres modelos en módulos distintos:**
  - eléctrico (red, flujo AC);
  - económico (costes);
  - búsqueda/optimización (ubicación y tamaño).
- **Parámetros en configuración** (`config/`, escenarios YAML), no en el código. Evita valores "mágicos".
- **Unidades explícitas en nombres y columnas:** `_kw`, `_mw`, `_kwh`, `_a`, `_ka`, `_km`, `_pu`, `_pct`, `_eur`. Se sigue la convención de pandapower (MW, kA) internamente y se convierte solo al mostrar resultados.
- **Valida los datos de entrada** con mensajes de error claros.
- **Toda solución que salga de una aproximación** (linealización u otra) se verifica con flujo AC completo. Se indica si es óptima para el modelo aproximado o para el modelo AC.

## Datos

- **Cada dato se marca** como **real** (con fuente), **de ejemplo** (con fuente) o **supuesto**. No se inventan datos de redes, costes ni perfiles; si falta uno, se dice y se proponen fuentes.
- **Redes de trabajo:** mientras no llegue la red real, se usan redes **diseñadas por nosotros** a partir de datos de entrada editables. Se identifican siempre como red de diseño propio, no como red real.
- **La red real, cuando llegue, puede ser confidencial:**
  - va en `data/raw/`, que está fuera de Git;
  - no se sube a ningún servicio externo sin autorización.
- **Resultados y figuras** van en `results/`, también fuera de Git, con la misma estructura que `config/scenarios`. La carpeta de un escenario se obtiene con `results_dir(nombre)` (`bess_research.config`); no se construye a mano. Una figura concreta para la memoria se añade con `git add -f`.
- **Escenarios:** una variante se escribe con `hereda` y solo lo que cambia, en `<año>/sensibilidades/`; no se copia un YAML entero (README §10).
- **Nunca** se guardan credenciales ni licencias en el repositorio (`*.lic`, `.env*`, claves). La licencia de Gurobi es personal.

## Normas de trabajo

- No ejecutes comandos por tu cuenta: dime qué comando ejecutar y yo lo copio y ejecuto en mi terminal. Después te pego la salida relevante.
- No lances simulaciones sin preguntarme antes.
- Minimiza el uso de tokens: respuestas breves, lee solo los archivos necesarios para la tarea y evita exploraciones amplias del repo.
- Antes de una tarea que pueda consumir muchos tokens, avísame y espera mi confirmación.
