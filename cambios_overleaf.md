# Revisión EPSR — registro de cambios

Criterio (09-11-2026): primero todo el código; `main.tex` no se toca hasta la Fase 5. Cada cambio de texto se apunta aquí con su ID y se aplica de una vez al final (con versión marcada por `latexdiff`). Las cifras nuevas solo salen de `results/revision/<ID>/`.

## Seguimiento

| ID | Estado | Archivo / sección | Commit |
|---|---|---|---|
| B2 / R1-2 | Hecho: código correcto y comprobado; texto para la Fase 5 | `tests/test_objetivo_flex.py`; Ec. (1), §2.3, nomenclatura | 9b93f72 |
| B1 / R1-1 / R3-2 | Hecho: mensaje cambiado (aprobado 09-11) y comprobado con el MILP | `energia_acumulada.py`, tests; `results/revision/B1/` | a6761d0 |
| B3 / R2-1 / R3-5 | Resultados de la red repartida listos; 2050: el híbrido con flexibilidad no resuelve (decisión pendiente con Txisko) | `scripts/revision/b3_*`; `results/comparacion_anual_rep/` | 1f425b6, 974d6b6 |
| B4 / R2-2 | Hecho: N-1 (enlaces y acoplador) y justificación del 80 % con UNE 211435-2 | `scripts/revision/b4_n1.py`; `results/revision/B4/n1.csv` | (pendiente) |
| B5 / R2-3 | Datos listos (tabla 2030 frente a B, con Δ pérdidas); texto para la Fase 5 | `results/revision/B14/` | a25679f |
| B6 | Hecho: VAN 2026–2050 de 4 estrategias, año de aplazamiento y sensibilidades | `scripts/revision/b6_van.py`; `results/revision/B6/` | (pendiente) |
| B7 / R1-3 / R3-4 | Hecho: (a) días representativos, (b) sin validación AC, (c) subconjuntos de refuerzo | `scripts/revision/b7*.py`; `results/revision/B7/` | f4fedda, 3d90f52, 51dfd3e |
| B8 | Hecho: tasa del tercero e IPC en el código (1,281; todos los costes en € de 2025, ver sección IPC) | `config.apply_price_index`; `scripts/revision/ipc_*`; `results/revision/B8/` | 6294c10, 974d6b6, 340557a |
| B9 / R3-1 / R3-3 / R3-6 | Referencias verificadas en Scopus (11, de ellas 6 de EPSR); tabla rellenada con los resúmenes | `referencias_b9.bib` | (pendiente) |
| B10 / R2-4 / R2-5 | Pendiente | | |
| B11 / R3-5 | Hecho: curvas firme y flexible en los nudos 5 y 10 (2030), con pérdidas; figura del suplementario | `scripts/revision/b11_*.py`; `results/revision/B11/curvas.png` | (pendiente) |
| B12 / R1-4 | Hecho: tabla, texto y barrido fino (0,90 MW también oscila; se documenta) | `scripts/revision/b12_convergencia.py`; `results/revision/B12/` | 74c24b4, cae8f77, f3c6c31 |
| B13 / R2-6 | Pendiente | | |
| B14 | Hecho: §4.4 en la base de la Tabla 3 (con Δ pérdidas); 10 diagnósticos nuevos | `scripts/revision/b14_b8_costes.py`; YAML `refuerzo_*` de sensibilidades; `results/revision/B14/` | a25679f |
| B15 | Hecho: precio techo en €/MW·año y €/MWh; arbitraje con factor de captura | `scripts/revision/b14_b8_costes.py` (b15); `results/revision/B15/` | 4ec8abd |
| B16 | Referencias y nomenclatura preparadas; Fig. 1 pendiente del fichero fuente | `referencias.bib`, nomenclatura, Ec. (4) | — |
| R1-5 | Hecho: error de la Q fija cuantificado (≤ 0,42 pp en 16 h) | `scripts/revision/r1_5_reactiva.py`; `results/revision/R1-5/` | (pendiente) |
| R1-6 | Hecho: tiempos medidos en 40 casos anuales y texto de escalabilidad | `logs/ipc_lote.log` | (este commit) |

## Cambios de texto para la Fase 5

### B2 / R1-2 — Ec. (1): la energía reducida no es ahorro de la red

Comprobación: `optimization.py` (l. 222–231) suma `price·Pflex` y `price·(Pdn − Pup)` al objetivo; `valoracion.py` (l. 85–103) hace lo mismo en el coste. Demostrado por `tests/test_objetivo_flex.py` (3 tests).
Confirmado (09-11): los híbridos de 2050 heredan de `baterias_plano_2050_anual` el precio plano `profiles/precio_plano_anual.csv` (π̄), así que la Ec. (1) con π̄ es correcta. En el caso con desplazamiento del VE, `flexibility.price_eur_mwh = 8700` (penalización en la optimización) y `payment_price_eur_mwh = 25` (pago en la comparación); `ev_shift.price_eur_mwh = 25`.

**Buscar:**
```
&\quad + \sum_{t}\Big(\bar{\pi}\,P^{\mathrm{grid}}_{t} + c^{\mathrm{deg}}\sum_{c}P^{\mathrm{dis}}_{c,t} + \pi^{\mathrm{flex}}\sum_{n}P^{\mathrm{flex}}_{n,t}\Big)\Delta t\\
```
**Sustituir por:**
```
&\quad + \sum_{t}\Big(\bar{\pi}\big(P^{\mathrm{grid}}_{t} + \sum_{n}\Delta P^{\mathrm{dem}}_{n,t}\big) + c^{\mathrm{deg}}\sum_{c}P^{\mathrm{dis}}_{c,t}\Big)\Delta t\\
&\quad + \sum_{t}\sum_{n}\big(\pi^{\mathrm{flex}}P^{\mathrm{flex}}_{n,t} + \pi^{\mathrm{sh}}P^{\mathrm{dn}}_{n,t}\big)\Delta t\\
```

**Párrafo nuevo** justo después del `\end{equation}` de la Ec. (1):
```latex
where \ensuremath{\Delta P^{\mathrm{dem}}_{n,t} = P^{\mathrm{flex}}_{n,t} + P^{\mathrm{dn}}_{n,t} - P^{\mathrm{up}}_{n,t}} is the demand that customers forgo (\ensuremath{P^{\mathrm{flex}}}) or move within the night (\ensuremath{P^{\mathrm{dn}}} delayed, \ensuremath{P^{\mathrm{up}}} recovered). \ensuremath{P^{\mathrm{grid}}_{t}} falls by this amount plus the change in losses. Adding \ensuremath{\bar{\pi}\sum_{n}\Delta P^{\mathrm{dem}}_{n,t}} back cancels the energy that customers no longer buy, which is theirs and not a network saving: each MWh of demand reduction costs the network its payment minus the losses it avoids, as in the cost comparison of Section~\ref{sec:2-6}.
```

**Nomenclatura**, debajo de la fila de `$P^{\mathrm{flex}}_{n,t}$`:
```latex
$P^{\mathrm{dn}}$, $P^{\mathrm{up}}$ & EV charging delayed and recovered within the night & MW \\
$\Delta P^{\mathrm{dem}}_{n,t}$ & Net demand reduction seen by the network & MW \\
$\pi^{\mathrm{sh}}$ & Price of EV charging shift & \euro{}/MWh \\
```

**Frase nueva** en el párrafo de la Ec. (4) o en §2.4, donde se describe el desplazamiento del VE (`The EV charging shift keeps…`), al final:
```latex
In the EV-shift case, demand reduction is penalised at 8700~\euro{}/MWh in the optimisation, so that shifting is used first, and paid at 25~\euro{}/MWh in the comparison; shifted energy is paid at \ensuremath{\pi^{\mathrm{sh}}} = 25~\euro{}/MWh.
```

### B1 / R1-1 / R3-2 — prueba de energía: de «a cualquier tamaño» a E_min (09-11-2026)

Resultados (`results/revision/B1/energia_acumulada_<año>.csv`, commit a6761d0, η_rt = 0,9, L_max = 80 %, carga activa con signo):

| Elemento (2050) | Horas > 80 % | Exceso (MWh/año) | P_min (MW) | E_min acumulada (MWh) | Días imposibles ciclo diario (00–24 / 12–12) |
|---|---|---|---|---|---|
| Trafo 0-1 | 3647 | 15 293 | 20,25 | 5331 | 125 / 124 |
| Trafo 0-12 | 1515 | 4363 | 14,29 | 144 | 27 / 26 |
| Línea 1-2 | 2602 | 1615 | 2,87 | 174 | 60 / 55 |
| Línea 2-3 | 2645 | 1616 | 2,82 | 191 | 61 / 57 |
| Línea 3-8 | 15 | 1,2 | 0,16 | 0,16 | 0 / 0 |

2030: sin días imposibles; E_min = 5,8 MWh (T0-1), 0,16 y 0,20 MWh (líneas 1-2 y 2-3).

Conclusión: todos los elementos son factibles con almacenamiento estacional (E_min finita), así que «infeasible at any size / whatever its size» es FALSO y hay que retirarlo. Lo que sí se mantiene: con almacenamiento de ciclo diario es imposible en 2050 (55–61 días en las líneas de cabecera, 124–125 en T0-1), también con la ventana 12–12. La infactibilidad del MILP de 2050 lo es dentro de los límites probados (3 × 30 MW / 120 MWh, duración ≤ 4 h).

Texto a cambiar en la Fase 5 (redacción final cuando estén las cifras de B5/B7): Highlight 1, resumen, contribución 2, §2.5 (Ec. 5 con carga activa con signo y prueba acumulada), §4.1 (l. 145–146), §4.2 (frase de las baterías infactibles), Conclusión 2. Mensaje propuesto: «infeasible for daily-cycling storage; a seasonal store of at least 174–191 MWh downstream of the head lines (5.3 GWh for transformer 0-1) would be needed».

**Decisión (09-11):** se acepta el mensaje nuevo («infactible con ciclo diario; almacenamiento estacional ≥ E_min»).

**Comprobación con el MILP** (`config/scenarios/2050/b1_hibrido_2050_grande.yaml`: híbrido 2050, 2 emplazamientos, ≤ 60 MW / 600 MWh, duración ≤ 12 h; log `logs/b1_hibrido_2050_grande.log`; Gurobi). Dos ejecuciones, las dos cortadas por falta de memoria (OOM a 20 GB) tras 2 y 3 iteraciones de relinealización:
- En todas las iteraciones el modelo lineal es factible sin holgura (0 %·h).
- Tamaño: 48,7–49,7 MW y 585–596 MWh en total (nudo 10 + nudo 5 u 8), 3 veces E_min (cota optimista: potencia ilimitada, sin SOC 10–90 % ni pérdidas de la batería).
- Validación AC sin cerrar: carga máx. 81,4–81,7 % (161–351 horas-elemento por encima); la relinealización oscila entre los nudos 5 y 8 (dato para B12).
- Coste estimado con los parámetros del artículo (128 €/kWh, 75 €/kW, 98 k€/emplazamiento, FRC 15 años al 6,58 %, O&M 2,5 %): 78,7–80,2 M€ de inversión, unos 10,4–10,6 M€/año, frente a 187,2 k€/año del refuerzo (≈ 55 veces más).

Frase para la Fase 5 (§4.2, en lugar de «infeasible at any size»): «A battery plan becomes feasible in the linearised model only with about 49 MW / 590 MWh downstream of the head lines (three times the bound E_min, which ignores state-of-charge limits and losses), at an equivalent annual cost of about 10.4 M€/yr, some 55 times that of reinforcement; its AC validation stops at 81.7 % loading.»

Aviso para las simulaciones largas (B7, B4, B3…): la memoria crece entre iteraciones de relinealización hasta superar 20 GB incluso con 4 workers. Revisar antes de lanzar lotes (posible fuga en el bucle de `project_bess`).

### B16 — referencias, nomenclatura y símbolo de la demanda (10-11-2026)

**Referencias (`referencias.bib`)**
- [9] `ENA_CEM`: el título ya dice «v3.0»; borrar la línea `note = {Version 3.0, November 2024},` y poner `month = nov,`.
- [15] `Fang2026` («ApplicationsIn press»): borrar `note = {In press},`. Queda identificado por el DOI 10.1109/TIA.2026.3706659 (registro de Scopus, early access) y añadir `eprint`/nota del arXiv solo si EPSR lo pide: arXiv:2602.21567 (25-02-2026).
- [14] `Kang2026`: verificado en el registro de Scopus exportado el 05-11 (Energies 19(17), 4165, DOI 10.3390/en19174165). Sin cambios.
- [16] `Gu2026`: verificado como publicado en las actas de HICSS 2026 (59th HICSS, Maui, 6–9 enero 2026, ScholarSpace; ed. T. X. Bui). Sustituir `note = {arXiv:2510.11476}` por `publisher = {ScholarSpace}`. PENDIENTE: el DOI de HICSS (10.24251/HICSS.2026.…) no se ha podido leer; buscarlo en scholarspace.manoa.hawaii.edu.

**Nomenclatura completa** (R1 menores; se habían quitado para ahorrar palabras: la nomenclatura cuenta, pero R1 la pide entera). Volver a poner, en este orden:
```latex
$y_c$ & Site selection (binary) & -- \\
$L^{\max}$ & Loading limit (80\%) & \% \\
$S^{N}_e$ & Rated power of element $e$ & MVA \\
$\delta_e$, $\delta_V$ & Linearisation margins on loading and voltage & \%, p.u. \\
$s_{e,t}$, $\rho$ & Loading slack and its penalty & \%, \euro{}/(\%$\cdot$h) \\
$B$ & Annual overload budget per element & \%$\cdot$h \\
$S_{e,d}$, $H_{e,d}$ & Daily excess above and headroom below $L^{\max}$ & \%$\cdot$h \\
$E^{\min}_e$ & Minimum energy of a downstream store (sequent-peak) & MWh \\
$\eta$, $\eta_{\mathrm{rt}}$ & Battery one-way and round-trip efficiency & -- \\
$r$, $\mathrm{CRF}_N$ & Discount rate (6.58\%), capital recovery factor & -- \\
$\pi_t$, $\bar{\pi}$ & Hourly day-ahead price, constant sizing price & \euro{}/MWh \\
$Q$ & Annual flexibility volume & MWh or service-yr \\
$p^{\mathrm{ceil}}$ & Ceiling price of flexibility & \euro{}/MWh or \euro{}/yr \\
$P^{\mathrm{HC}}$ & Hosting capacity of a new customer & MW \\
```

**Símbolo de la demanda** (R1: $P_{n,t}$ se confunde con $P^{\mathrm{flex}}_{n,t}$): la demanda del nudo pasa a $D_{n,t}$.
- Nomenclatura: `$P_{n,t}$ & Demand at bus $n$ & MW \\` → `$D_{n,t}$ & Demand at bus $n$ & MW \\`.
- Ec. (4) y su texto: sustituir `P_{n,t}` por `D_{n,t}` donde sea la demanda (comprobar en la Fase 5 con `grep -n "P_{n,t}" main.tex`).

**Fig. 1** (erratas «tranformers», «Ouputs», «%/yr», «trafos»): pendiente del fichero fuente.

### B14 / B5 — §4.4 en la misma base de coste que la Tabla 3 (10-11-2026)

Antes, los costes de §4.4 no incluían Δ pérdidas y los de la Tabla 3 sí. Ahora todos las incluyen, valoradas al precio horario de mercado (OMIE 2025) frente al «sin actuar» de cada variante.

- Script: `scripts/revision/b14_b8_costes.py`. Antes de calcular, reproduce las Δ pérdidas y los costes de `costes.csv` en los casos base (2030 y 2050, diferencia ≤ 0,3 €).
- Pérdidas del refuerzo: 10 diagnósticos AC nuevos de 8760 h, uno por cada red reforzada de `networks/<año>/sensibilidades/`, con los YAML `config/scenarios/<año>/sensibilidades/refuerzo_*`. Cada uno tarda unos 42 s con un pico de 0,47 GB. Hay además 3 diagnósticos nuevos de «sin actuar»: VE libre y fvt3 de 2030, y ci160 de 2050.
- Baterías, híbridos y flexibilidad: pérdidas `con_bess` de `ac_comparison.parquet`, que coinciden con `perdidas_mwh_anio` de `costes.csv`.

**2030, coste anual en k€/año con Δ pérdidas (B5).** Los costes sin pérdidas de baterías e híbrido salen de `resumen.csv`.

| B (%·h) | Refuerzo | Baterías (precio plano) | Híbrido |
|---|---|---|---|
| 0 | 103,6 | 252,1 | 74,8 |
| 10 | 81,9 (L2-3 + T0-1) | 215,3 | 67,7 (0,15 MW / 0,20 MWh) |
| 25 | 48,7 (solo T0-1) | 183,6 | 48,7 (sin batería) |
| 50 | 48,7 | 150,0 | 48,7 |

Δ pérdidas: refuerzo B10 −10,8, B25/B50 −1,2; baterías −0,3 a −0,4; híbrido −1,2 k€/año.

**Refuerzo en las demás sensibilidades (k€/año, sin → con Δ pérdidas).**

| Caso | Sin Δ pérdidas | Δ pérdidas | Con Δ pérdidas |
|---|---|---|---|
| 2030 FV de terceros 3 MW | 119,9 | −15,2 | 104,7 |
| 2030 VE 100 % libre | 169,9 | −18,1 | 151,8 |
| 2050 base (B = 0 y 10) | 241,1 | −54,0 | 187,2 |
| 2050 B = 25 y 50 | 212,7 | −50,8 | 161,9 |
| 2050 C/I +60 % (ci160) | 248,9 | −77,7 | 171,2 |
| 2050 FV de terceros 9 MW | 248,9 | −64,3 | 184,6 |

Δ pérdidas de la flexibilidad 2050: entre −27,0 y −29,9 k€/año en todas las variantes, frente a −54,0 del refuerzo.

**Avisos sobre el mensaje:**

1. El orden entre alternativas no cambia en ningún caso. El híbrido sigue siendo la opción más barata en 2030 con B ≤ 10, y con B ≥ 25 coincide con el refuerzo de T0-1.
2. En 2050 el refuerzo ahorra mucho en pérdidas (unos 650–990 MWh/año). Con +60 % de demanda C/I sale **más barato** que en el caso base (171,2 frente a 187,2 k€/año), porque reduce más pérdidas. Si §4.4 dice que el refuerzo «se encarece» con la demanda, hay que cambiarlo: la inversión sube de 241,1 a 248,9 k€/año, pero el coste neto baja.
3. La ventaja del refuerzo sobre la flexibilidad en 2050 crece unos 24–27 k€/año al contar las pérdidas. Hay que revisar si el precio techo p* de §4.5 incluye ya este término; lo hará la parte de p* en B8.

**Texto propuesto (§4.4, primera frase):** «All costs in this section are on the same basis as Table 3, i.e. they include the change in network losses valued at the 2025 hourly market price.»

**B14-bis (cerrado, 10-11):** `results/2030/refuerzo_2030_anual/diagnostico/horas.csv` estaba desfasado (383,9 MWh). Regenerado con la red actual, da 370,05 MWh, igual que la comparación. No alimentaba ninguna figura del artículo: `figuras_articulo.py` lee `capacidad_acogida/capacidad.csv` y `horas_patron.py` recalcula con `diagnose()`.

### B8 — tasa del tercero e IPC (10-11-2026, parcial)

La red sigue al 6,58 % y 40 años. Las baterías se anualizan a 15 años con la tasa indicada. Coste anual en k€/año, con Δ pérdidas:

| Alternativa | 6,58 % | 8 % | 10 % |
|---|---|---|---|
| 2030 Refuerzo | 103,6 | 103,6 | 103,6 |
| 2030 Baterías (precio plano) | 252,1 | 270,9 | 298,6 |
| 2030 Baterías (arbitraje) | 349,8 | 369,3 | 398,1 |
| 2030 Híbrido | 74,8 | 76,8 | 79,7 |
| 2050 Refuerzo | 187,2 | 187,2 | 187,2 |
| 2050 Híbrido (trafos + baterías) | 8938,8 | 9597,5 | 10 568,9 |
| 2050 Flexibilidad + trafos | 172,6 | 172,6 | 172,6 |

Con un 10 % el híbrido de 2030 sigue siendo el más barato: 79,7 frente a 103,6 k€/año.

**IPC (pendiente):** el factor de diciembre 2015 a diciembre 2025 aún no está confirmado; la estimación provisional, sin verificar, es 1,280. Cuando esté, se ejecuta `--ipc <factor>`. Se aplica a la inversión y la O&M de red (Orden IET/2660/2015) y se quita «conservative» del texto.

**Precio techo (10-11).** `precio_techo()` usa las definiciones del resumen del 05-11 y reproduce sus cinco valores:
- 2050: p* = 33,26 €/MWh con pérdidas (33,3 en el resumen) y 46,95 sin ellas (46,9);
- 2030: techo de 55,8 k€/año, coste del tercero de 17,73 k€/año y m máximo del 68,2 %.

Tasa del tercero (2030; en 2050 no aplica porque no hay batería):

| Tasa | Coste neto del tercero (k€/año) | m máximo |
|---|---|---|
| 6,58 % | 17,7 | 68,2 % |
| 8 % | 19,7 | 64,7 % |
| 10 % | 22,6 | 59,5 % |

Texto propuesto (§4.5 o §5): «With a third-party discount rate of 8–10 % instead of 6.58 %, the provider's net cost rises to 19.7–22.6 k€/yr and the maximum margin falls from 68 % to 60–65 %; the 2030 business case remains positive.»

Falta el factor IPC: subirá C_ref y la parte de red de C_hyb,0, y por tanto p* y el techo de 2030.

### B12 / R1-4 — convergencia de la re-linealización (10-11-2026)

Script: `scripts/revision/b12_convergencia.py`, que escribe en `results/revision/B12/convergencia.csv`. Recoge 32 casos anuales (commit a25679f).

**Resultado:**
- 25 casos son factibles en AC: 0 violaciones y holgura lineal 0 en la iteración elegida. Todos convergen en 1 o 2 iteraciones, con un error lineal máximo de 0,021 pu.
- 7 casos no son factibles:
  - baterías e híbrido 2050: holgura de 39 822 y 3829 %·h, carga AC del 127,0 % y del 94,2 %;
  - flexibilidad 2050 con f20 y f30: 106,8 % y 92,9 %;
  - puntos de capacidad de acogida 2030: firme 1,9, flexible 2,2 y firme 1,0 (este último, ver aviso 2).
- Los casos con presupuesto de sobrecarga B > 0 superan el 80 % en AC (hasta un 89,2 % en baterías planas con B10) dentro del presupuesto. Tienen 0 violaciones y no son infactibles.

**Avisos sobre el mensaje:**
1. `costes.csv` asigna coste a las baterías e híbrido de 2050 (9,2 y 8,9 M€/año) aunque no son factibles. En la Tabla 3 y en §4 deben aparecer como «not feasible» o con nota, de forma coherente con B1.
2. `hc_hibrido_2030_n10_firme_1p0` **oscila**: alterna entre 11 y 22 violaciones AC durante 10 iteraciones (fases A y B) y acaba con un 80,73 % (0,73 puntos por encima del límite, 11 horas-elemento). Si §4.3 da 1,0 como capacidad firme factible, hay que decidir (**DECISIÓN PENDIENTE**) entre:
   - a) declararlo como factible con tolerancia (+0,73 puntos en 11 h);
   - b) dar 1,0 como cota superior no alcanzada y repetir el barrido con un paso menor (simulación);
   - c) aplicar un criterio de parada con tolerancia explícita (por ejemplo, 0,5 puntos) y documentarlo.
3. Las variantes f20 y f30 de la flexibilidad no son factibles. Si §4.4 las comenta, hay que decir que la fracción de flexibilidad mínima para resolver 2050 está entre el 30 % y el 50 %.

**Texto propuesto (§2.4, criterio de parada):** «The re-linearisation stops when the AC validation reports no loading or voltage violation and the linear loading slack is zero, or after five iterations per phase; the iteration with the fewest AC violations is retained. All cases reported as feasible converged within two iterations, with a maximum linearisation error of 0.021 p.u. (Table S3).» [Revisar contra el código: número máximo de iteraciones por fase y qué es la fase B.]

**Tabla S3 (suplementario, en inglés):** columnas Case | Iterations | Max. linear error (p.u.) | Linear slack (%·h) | Max. AC loading (%) | AC violations | Feasible. Filas: los 32 casos de `convergencia.csv`, agrupados por año y tipo, sin las carpetas `archivo/`, `dia/` y `demo`.

#### B12 — texto en inglés de los casos no factibles (Fase 5)

**Tabla 3, filas de 2050 «Batteries» y «Hybrid (transformers + batteries)».** Hay que sustituir el coste por «n.f.» y añadir esta nota al pie:
«n.f.: not feasible. The best linearised plan still needs 39 822 %·h (batteries) and 3829 %·h (hybrid) of loading slack, and its AC validation reaches 127.0 % and 94.2 % loading. Costs are not reported because the plan does not solve the congestion (see Section 4.2).»
- Datos: `results/revision/B12/convergencia.csv`.
- Coherente con B1, que da la cota de almacenamiento estacional.

**§2.4.** Hay que añadir la frase del criterio de parada propuesta arriba y citar la Tabla S3.

**§4.4, barrido de f.** El manuscrito ya dice que f = 0,5 es factible y 0,3 y 0,2 no lo son. Coincide con la Tabla S3, donde f20 y f30 dan 106,8 % y 92,9 % de carga AC. Basta con citar la Tabla S3.

**Tabla 5, fila 2030 1 MW firme (barrido fino, 10-11).**
- Caso 0,90 MW: las tres iteraciones dan una batería de 2,58 MW / 10,3 MWh y alternan entre 80,4 % con 12 violaciones AC y 80,3 % con 10. El error lineal baja a 0,003 pu.
- Se paró en la iteración 3 por oscilación. No hay resultados guardados; la evidencia está en `logs/b12_hc_firme_fino.log`. El caso de 0,95 MW no se lanzó.
- Decisión: no se cambia el criterio de parada. Una tolerancia nueva obligaría a repetir todos los casos y la conclusión no cambia.

Nota al pie propuesta para la Tabla 5: «Firm access for 0.9–1.0 MW requires at least 2.6–4.0 MW / 10–16 MWh of storage and the re-linearisation oscillates 0.3–0.9 pp above the 80 % limit in 10–22 element-hours; it is reported as not converged.»

### B15 — unidades del precio techo y factor de captura del arbitraje (10-11-2026)

Script: `b15()` en `scripts/revision/b14_b8_costes.py`. Escribe en `results/revision/B15/precio_techo_unidades.csv`. Todas las cifras llevan Δ pérdidas y van sin IPC.

**Precio techo en tres unidades:**

| Año | k€/año | €/MW·año | €/MWh |
|---|---|---|---|
| 2030 (batería de 0,236 MW del tercero, 158,3 MWh descargados/año) | 55,8 | 236 441 (≈ 236 €/kW·año) | 352,5 (MWh descargado) |
| 2050 (reducción de demanda, pico de 2,635 MW, 1758 MWh/año) | 58,5 | 22 188 | 33,3 (MWh reducido) |

- En 2030 el €/MW·año es alto porque una batería muy pequeña evita el refuerzo de las líneas.
- El €/MWh de 2030 es una cota inferior del valor del servicio, porque los 158 MWh incluyen también los ciclos de arbitraje.
- Comparación con el CEM y con ENWL: [PENDIENTE] cifras con fuente; no se dan de memoria.

**Factor de captura del arbitraje (2030):**

| Captura | Tercero al 6,58 %: coste / m máx. | Tercero al 10 %: coste / m máx. | Baterías con arbitraje, coste neto (k€/año) |
|---|---|---|---|
| 100 % | 17,7 / 68,2 % | 22,6 / 59,5 % | 108,3 |
| 85 % | 19,8 / 64,6 % | 24,6 / 55,9 % | 144,5 |
| 70 % | 21,8 / 60,9 % | 26,7 / 52,2 % | 180,7 |

**Avisos sobre el mensaje:**
1. El caso del tercero en 2030 sigue siendo positivo en el peor supuesto: captura del 70 % y tasa del 10 % dejan un m máximo del 52 %.
2. Las baterías con arbitraje sin refuerzo ya eran más caras que el refuerzo con previsión perfecta (108,3 frente a 103,6 k€/año). Con una captura realista lo son mucho más: 144,5–180,7 k€/año. §4.2 no debe presentar el arbitraje como lo que las hace competitivas.

**Texto propuesto (§4.2 / §4.5):** «The 2030 ceiling of 55.8 k€/yr corresponds to about 236 €/kW·yr of storage, or 353 €/MWh discharged; in 2050 it is 33.3 €/MWh of demand reduction (22.2 k€/MW·yr). Assuming that the arbitrage captures only 70–85 % of the perfect-foresight revenue, the third party's net cost rises to 19.8–21.8 k€/yr (24.6–26.7 k€/yr at a 10 % discount rate), so the maximum margin stays above 52 %; stand-alone storage with arbitrage would cost 144.5–180.7 k€/yr, well above reinforcement.»

### B7 / R1-3 / R3-4 — comparación con métodos de referencia (10-11-2026, en curso)

Plan aprobado el 10-11:
- (b) sin margen;
- (a) completa con 8, 12 y 24 días representativos por k-medoids, en 2030 y 2050;
- (c) con un filtro horario previo y MILP solo para los subconjuntos que lo pasen.

**(b) Solución lineal sin validación AC, iteración 1 con el margen actual.** Script `scripts/revision/b7b_sin_ac.py`, salida en `results/revision/B7/sin_ac.csv`.
- De los 25 casos factibles, solo 2 incumplen en la iteración 1:
  - `baterias_2030_anual` (arbitraje): 81,4 % de carga y 238 violaciones AC; el diseño pasa del nudo 8 a los nudos 1 y 5;
  - `baterias_plano_2030_anual_fvt3`: 2 violaciones; el diseño pasa del nudo 10 al 5.
  - En los dos el coste cambia entre −0,12 % y +0,03 %.
- Los casos con B > 0 superan el 80 % dentro de su presupuesto de sobrecarga.
- **Salvedad:** la iteración 1 ya usa el margen de linealización (2,5 puntos de carga y 0,003 pu), y ese margen se calibró con la validación AC.

**(b) sin margen (lanzado el 10-11).** Hay 4 YAML `*_sin_margen` en `config/scenarios/<año>/sensibilidades/`: baterías plano, híbrido y arbitraje de 2030, y flexibilidad híbrida 2050 p25. Llevan los dos márgenes a 0 y `compare_gurobi: false`. Log: `logs/b7b_sin_margen.log`. Al terminar, ejecutar `b7b_sin_ac.py` y `b12_convergencia.py`.

`config/defaults.yaml` lleva ahora `solver.compare_gurobi: true` por defecto; hacía falta porque `config.py` rechaza las claves que no están en `defaults.yaml`.

**(b) sin margen: resultados parciales (lote parado el 10-11 a las 18:03).**

| Caso | Iteración 1 (sin validación AC) | Final | Iteraciones |
|---|---|---|---|
| Baterías plano 2030 | 82,0 % de carga, 26 violaciones AC | **no converge**: oscila entre 16 y 95 violaciones con 81,8 % (fases A y B) | 8, 1 h 07 min, pico de 11,5 GB |
| Híbrido 2030 | 80,0 %, 0 violaciones | factible a la primera (batería de unos 0,2 MW) | 1, 10,6 min |
| Baterías con arbitraje 2030 | interrumpido | — | — |
| Flexibilidad 2050 p25 | sin lanzar | — | — |

**Mensaje:** cuando la batería mueve mucho los flujos, el plan lineal sin margen incumple el límite y la re-linealización sola no lo corrige. El margen, calibrado con la validación AC, es lo que lo hace factible. Con una batería pequeña, el modelo lineal ya es exacto. Esto refuerza la contribución 1 mejor que el «2 de 25» que salía con margen.

Para reanudar, se lanzan solo los casos de arbitraje 2030 y flexibilidad 2050 sin margen. Los de baterías plano e híbrido ya tienen resultados guardados.

**(a) Días representativos.** Ya hay código: commit f4fedda (módulo `dias_representativos.py`, pesos, SOC diario, `battery.fixed_design`, 6 YAML `*_rd{8,12,24}` y `scripts/revision/b7a_dias_rep.py`). El lote no ha empezado. Antes el plan decía: pendiente del código: hay que ver `build_profiles` (`network.py` 395–440) y el modelo (`optimization.py` 100–175). El modelo actual tiene un solo horizonte continuo, con `e_init == e_final == soc_initial`. Hace falta:
- pesos por día;
- ciclo diario de la batería;
- selección por k-medoids;
- fijar tamaños para comprobar cada plan en las 8760 h.

**(c) Subconjuntos.** 8 en 2030 (L1-2, L2-3, T0-1) y 32 en 2050. Las redes parciales se generan copiando filas de `line.csv` y `trafo.csv` desde la red reforzada completa. Antes del MILP, un filtro horario descarta los subconjuntos infactibles.

### B7(c) — los subconjuntos de refuerzo frente al híbrido secuencial (12-11-2026)

Scripts en `scripts/revision/`:
- `b7c_subconjuntos.py`: filtro de factibilidad y cota de coste;
- `b7c_redes.py`: 11 redes con refuerzo parcial (`networks/<año>/b7c/`) y sus YAML;
- `b7c_evaluar.py`: cota con las pérdidas AC de cada red parcial.

Salidas en `results/revision/B7/subconjuntos_*.csv`. Las 3 redes de control reproducen sus pérdidas conocidas: 554,974, 370,05 y 767,778 MWh.

**Método.** La red es radial, así que el exceso horario de cada elemento sobre el 80 % depende de su carga aguas abajo y se toma del diagnóstico sin actuar. Para cada subconjunto S reforzado:
1. **Factibilidad (2050).** El exceso de cada elemento no reforzado debe caber en la flexibilidad disponible aguas abajo, hora a hora.
2. **Cota de coste**, que es la suma de:
   - el refuerzo de S;
   - el alivio mínimo: flexibilidad a 25 €/MWh por el exceso, o la batería mínima por sequent-peak;
   - las Δ pérdidas AC de la red parcial;
   - la reducción extra de pérdidas que da el alivio, escalada con su cantidad.

**Resultado.** El híbrido secuencial es el óptimo entre los 2ⁿ subconjuntos de los dos años.
- **2030 (8 subconjuntos).** Sin reforzar T0-1, aliviarlo con batería cuesta al menos 166 k€/año. Los otros 3 subconjuntos que incluyen T0-1 tienen cotas de 89,1, 99,8 y 103,6 k€/año, frente a 74,8 del plan secuencial. Su margen mínimo es del 19 %.
- **2050 (32 subconjuntos).**
  - 23 son infactibles: sin reforzar los dos trafos falta flexibilidad en 1384–1468 h.
  - 7 de los 8 restantes tienen cotas de 179,6 a 198,5 k€/año, frente a 172,6 del plan.
  - El competidor más cercano es **todo reforzado salvo L3-8**, con flexibilidad solo para L3-8 (1,2 MWh/año): 176,3 k€/año, un 2,1 % más. Se confirma con un MILP (`b7c_2050_L12_L23_T01_T012_flex`, log en `logs/b7c_milp.log`).

**Avisos sobre el mensaje:**
1. En 2050 el margen del híbrido sobre «todo menos L3-8» es pequeño, del 2 %. Hay que decirlo así y no como una ventaja clara. Depende de la valoración de las pérdidas y del precio de la flexibilidad.
2. La razón física es que L1-2 y L2-3 están en serie y tienen el mismo exceso (unos 1615 MWh/año): reforzar solo una de las dos no ahorra flexibilidad.

**Texto propuesto (§4, nuevo párrafo o Tabla S4):** «Enumerating all 2^n reinforcement subsets confirms that the sequential hybrid is the least-cost combination. In 2030 every subset without transformer 0-1 needs at least 166 k€/yr of storage, and the other subsets containing it cost at least 89 k€/yr against 74.8 k€/yr. In 2050, 23 of the 32 subsets are infeasible with the available flexibility; the closest alternative, reinforcing every element except line 3-8, costs about 176 k€/yr, 2 % more than the hybrid (172.6 k€/yr), because lines 1-2 and 2-3 are in series and carry the same excess.»

### B9 / R3-1 / R3-3 / R3-6 — tabla del estado del arte y literatura nueva (12-11-2026, borrador)

**Candidatos encontrados** (búsqueda web del 12-11). **Hay que verificarlos todos en Scopus y exportar el .bib**; no entran en `referencias.bib` sin verificar.

*EPSR 2023–2026 (el revisor pide entre 4 y 6):*
1. Ziegler, Mateo, Gómez San Román, Prettico, «Multistage distribution expansion planning leveraging load flexibility», EPSR 228 (2024) 110094. Comillas-IIT. La flexibilidad de la carga compite con líneas y trafos, con VAN y anualidades. **El más cercano al nuestro.**
2. «Robust expansion planning of reliable and resilient smart distribution network equipped by storage devices», EPSR 229 (2024) 110081. [Autores: PENDIENTE]
3. «Assessment method of new energy hosting capacity in distribution grid considering rotary power flow controllers and demand response», EPSR (2025), PII S0378779625001580. Con DR, la capacidad de acogida sube un 13,87 %. [Autores, volumen: PENDIENTE]
4. Klein-Helmkamp, Zettl, Schmidtke, Ortmann, Ulbig, «Hierarchical provision of distribution grid flexibility with online feedback optimization», EPSR 234 (2024) 110779. Es de operación, no de planificación: citarlo solo como contexto.
5. Kotsonias, Panayiotou et al., «Operational challenges and solution approaches for low voltage distribution grids – a review», EPSR 239 (2025) 111258. Revisión.
6. [Buscar uno más de EPSR de 2025–2026 sobre BESS frente a refuerzo en MT, si Scopus lo da.]

*Fuera de EPSR (los cita la revisión interna):*
- Fang, Raffoul, Li, «Diagnosis-driven co-planning of network reinforcement and BESS», arXiv 2602.21567. Ya es la ref. [15]; **solapa con la contribución 3**.
- Martínez et al., «A hybrid PSO approach for explicit flexibility procurement in distribution network planning», IJEPES 161 (2024) 110215. Del mismo grupo parece «Distributed battery energy storage systems for deferring distribution network reinforcements under sustained load growth scenarios», J. Energy Storage (2024), PII S2352152X24029906 [comprobar autores y si es otro artículo].
- Yi, Cherkaoui, Paolone et al., «Optimal co-planning of ESSs and line reinforcement considering the dispatchability of active distribution networks», IEEE TPWRS 38(3). Red suiza real de 55 nudos.
- De Santi et al., «Managing connection queues in distribution networks with flexible connection agreements», Applied Energy 396 (2025).
- Romeo Monterde et al., «Non-firm grid connections: a review of access types, mechanisms and regulatory frameworks» (2025) [revista: PENDIENTE].
- «The role of flexible connection in accelerating load interconnection in distribution networks», arXiv 2510.11476 (2025). Con conexión flexible, la capacidad de acogida pasa de 0,88 a 1,56 MW. Cercano a la contribución 3. [Autores: PENDIENTE]

**Tabla 1 nueva (estado del arte).** Columnas pedidas por el revisor: cronológico de 8760 h · validación AC · pérdidas · precio techo · acceso flexible · capacidad remanente. «?» = [VERIFICAR] leyendo el artículo; no se rellena de memoria.

| Trabajo | 8760 h cronológico | Validación AC | Pérdidas | Precio techo | Acceso flexible | Capacidad remanente |
|---|---|---|---|---|---|---|
| Ziegler et al. (EPSR 2024) | ? | ? | ? | ? (flexibilidad contratada frente a refuerzo) | no | ? |
| Yi et al. (TPWRS) | ? | ? | ? | no | no | ? |
| Martínez et al. (IJEPES 2024) | ? | ? | ? | ? | no | ? |
| Fang et al. [15] | ? | ? | ? | no | ? | sí (capacidad de acogida de VE antes y después del BESS) |
| De Santi et al. (AE 2025) | ? | ? | ? | no | sí | ? |
| arXiv 2510.11476 | ? | ? | ? | no | sí | sí |
| Refs. [7], [14], [16] del manuscrito | ? | ? | ? | ? | ? | ? |
| **Este trabajo** | **sí** | **sí** (sucesiva, Tabla S3) | **sí** (Δ pérdidas valoradas) | **sí** (€/MWh, €/MW·año) | **sí** (CNMC tipo 0) | **sí** |

**Texto propuesto (§1.4, solape con [15]):** «Fang et al. [15] also quantify the hosting capacity for electric-vehicle charging before and after storage is installed. The present work differs in three respects: the plan is optimised over the full chronological year and validated with AC power flow; storage, demand flexibility and reinforcement are compared on the same cost basis, including the change in losses; and the remaining capacity is evaluated under the Spanish flexible-access permit (type 0).»

Siguiente paso: exportar de Scopus los candidatos verificados, leer los resúmenes y métodos para rellenar las «?», y elegir 4–6 de EPSR.

### B7 — estado al 12-11-2026 a las 16:45 (pausa)

**(b) sin margen, completo:**

| Caso | Iteración 1 (sin validación AC) | Final |
|---|---|---|
| Baterías plano 2030 | 82,0 % de carga, 26 violaciones | no converge en 8 iteraciones (81,8 %, 16/95 violaciones) |
| Baterías con arbitraje 2030 | **82,9 % de carga, 1483 violaciones** (nudo 8) | no converge en 8 iteraciones (oscila entre los nudos 1 y 8; 80,9 % / 82,3 %) |
| Híbrido 2030 | 80,0 %, 0 violaciones | factible a la primera |
| Flexibilidad 2050 p25 | [sacar violaciones con `b12_convergencia.py`] | 10 iteraciones; el objetivo oscila (23,16 M€) |

Mensaje: cuando la batería mueve mucho los flujos, la solución lineal sin margen incumple el límite en AC y la re-linealización no lo arregla. El margen, calibrado con la validación AC, es lo que da un plan factible.

**(c) confirmado con MILP.** «Todo reforzado salvo L3-8» con flexibilidad: no usa flexibilidad (0 MWh), tiene 0 violaciones y Δ pérdidas de −52,30 k€/año. **Coste 176,27 k€/año, frente a 172,64 del híbrido (+2,1 %).** La cota de `b7c_evaluar.py` (176,29) era casi exacta.

**(a)** Hay que relanzar las comprobaciones anuales: el lote del 12-11 falló porque el bucle dejó `${k}` vacío. Comando para retomar, sin variable:
`python scripts/revision/b7b_sin_ac.py | grep -E "caso|sin_margen"; python scripts/revision/b12_convergencia.py | grep -E "caso|sin_margen|b7c"` y luego lanzar `project_bess` con los YAML `baterias_plano_2030_anual_rd{8,12,24}_anual.yaml`, cada uno escrito entero. Después, `b7a_dias_rep.py comparar`.

Resultado ya disponible de (a): con días representativos la batería de 2030 sale en 1,35–1,38 MW / 2,65–3,79 MWh, frente a 2,88 MW / 9,51 MWh con el año completo. En 2050, la flexibilidad anual sale con un error del +8,5 % (8 y 12 días) y del −2,0 % (24 días).

### B7(a) — comprobación anual del plan de días representativos (12-11-2026, 23:50)

Se fija el diseño obtenido con días representativos y se ejecuta en el año completo (8760 h), sacando del log la iteración 1:

| Plan | Batería | Carga AC máx. | Violaciones AC | Holgura lineal |
|---|---|---|---|---|
| 8 y 12 días (mismo diseño) | 1,38 MW / 3,79 MWh | 85,3 % | 15 | 105,6 %·h en 34 elemento·h |
| 24 días | 1,35 MW / 2,65 MWh | 85,8 % | 26 | 161,4 %·h en 47 elemento·h |
| Año completo (referencia) | 2,88 MW / 9,51 MWh | 79,9 % | 0 | 0 |

**Mensaje:** el plan de días representativos parece entre un 0,2 % y un 1,1 % más barato (objetivo), pero se queda corto. En el año completo ni el propio modelo lineal cumple el 80 % (holgura > 0), y la red sigue sobrecargada. Esto respalda con números la contribución de las 8760 h. En 2050 (flexibilidad) el error de la energía anual reducida es del −2 % al +8,5 %.

La primera tanda de comprobaciones falló al final, en el caso sin baterías, porque `fix_no_battery` era incompatible con `fixed_design`. Se corrigió en el commit 51dfd3e y las comprobaciones se relanzan detrás de B11 (`logs/b7a_comprobar2.log`). Los resultados guardados saldrán con `b7a_dias_rep.py comparar`.

**Texto propuesto (§4 o §5, B7):** «Planning with 8, 12 or 24 representative days (k-medoids) underestimates the 2030 storage need: the battery shrinks from 2.88 MW / 9.5 MWh to 1.35–1.38 MW / 2.7–3.8 MWh. Although the planning objective changes by only 0.2–1.1 %, the plan overloads the network when it is checked over the full year: the peak AC loading reaches 85–86 % and even the linearised model cannot meet the 80 % limit.»

### B7(a) — resultado guardado (13-11-2026)

`b7a_dias_rep.py comparar` confirma la tabla del 12-11: en 8760 h, 15 y 26 violaciones AC, holgura de 105,6 y 161,4 %·h y carga AC máxima de 85,3 y 85,8 %. La columna `anual_sobrecoste_pct` (+69 % y +106 %) **no es un coste real**: incluye la penalización de la holgura del modelo lineal. En el artículo el plan se presenta como **no factible**, sin ese porcentaje.

### B11 / R3-5 — curvas de coste de conexión, 2030, acceso flexible (13-11-2026)

Scripts `b11_refuerzo.py` y `b11_curvas.py`. Salidas en `results/revision/B11/curvas.csv`, `.json` y `curvas.png/.pdf` (figura del suplementario, en inglés).
- Las pérdidas se valoran frente a «sin actuar» **sin** el cliente, así que las que añade el cliente cuentan, como pide el revisor.
- El híbrido sin cliente reproduce `costes.csv` (74,8 k€/año).
- En cada punto, el híbrido se re-optimiza con el cliente (MILP anual) y el refuerzo se recalcula con `repotenciacion` y `diagnostico`.

**Coste anual de red (k€/año) con un cliente nuevo de acceso flexible (CNMC tipo 0, patrón 0.1):**

| MW | Nudo 5, híbrido | Nudo 5, refuerzo | Nudo 10, híbrido | Nudo 10, refuerzo | Batería del híbrido (nudo 10) |
|---|---|---|---|---|---|
| 0 | 74,8 | 103,6 | 74,8 | 103,6 | 0,24 MW / 0,48 MWh |
| 0,25 | **80,1** | 105,5 | **80,4** | 105,7 | 0,24 / 0,58 |
| 0,50 | **83,8** | 107,6 | **84,4** | 108,1 | 0,24 / 0,58 |
| 0,75 | **88,3** | 109,9 | **89,3** | 110,8 | 0,26 / 0,58 |
| 1,00 | 144,9 | **112,6** | 147,7 | **113,8** | 0,70 / 2,81 |
| 1,25 | 208,8 | **115,4** | 212,2 | **117,1** | 1,28 / 5,14 |
| 1,50 | 336,7 | **118,6** | 348,0 (n.f.) | **120,8** | 2,55 / 10,2 |
| 1,75 | 1036,6 (n.f.) | **122,0** | 1102,0 (n.f.) | **124,8** | tope de 10 / 40 |
| 2,00 | 1120,2 (n.f.) | **125,7** | 1124,6 (n.f.) | **129,2** | tope de 10 / 40 |

n.f. = no factible (violaciones AC). En los dos nudos, el refuerzo de referencia usa las mismas actuaciones (L1-2, L2-3, T0-1) hasta 2 MW; su coste extra (de +1,9 a +25,6 k€/año) son las pérdidas del cliente.

**Corte:** el híbrido es más barato hasta **0,75 MW** y el refuerzo a partir de **1,0 MW**, en los dos nudos. Con acceso firme, el refuerzo cuesta 122,9 k€/año con 0,90 MW y 124,2 con 0,95 MW, mientras que el híbrido no converge (B12); el refuerzo gana desde 0,9 MW. Falta la curva firme de 0,25 a 0,75 MW.

**Avisos sobre el mensaje (contribución 3):**
1. **La «capacidad oculta» del híbrido es pequeña.** Admite unos 0,75 MW de acceso flexible casi gratis (+5 a +14 k€/año), porque la batería existente basta. Más allá, la batería crece muy deprisa y el refuerzo gana con claridad: a 1 MW, 145–148 frente a 113–114 k€/año.
2. **El refuerzo deja mucha capacidad remanente**: hasta 2 MW sin actuaciones nuevas. Esto hay que contarlo como el contrapunto honesto del híbrido: el híbrido es más barato hoy, pero cierra la puerta a clientes de más de unos 0,75 MW.
3. **Cambia una cifra de la Tabla 5.** 1 MW flexible en el nudo 10 pasa de 130,7 a **147,7 k€/año** con la misma batería (0,70 MW / 2,81 MWh), porque ahora cuentan las pérdidas del cliente, unos 17 k€/año.

**Texto propuesto (§4.3):** «Fig. S8 extends the hidden-capacity analysis to buses 5 and 10 in 0.25 MW steps, with the hybrid re-optimised for each new customer and the losses it causes included. Under flexible access, the hybrid remains cheaper than reinforcement up to 0.75 MW (+5 to +14 k€/yr, with essentially the same battery). From 1 MW the battery must grow to 0.7–2.6 MW and reinforcement becomes cheaper (113–121 k€/yr against 145–348 k€/yr); above 1.5 MW the hybrid is no longer feasible within the storage limits. Reinforcement, by contrast, connects up to 2 MW with no further works. The hybrid therefore buys the cheapest plan today at the price of most of the spare capacity that reinforcement would leave.»

### B4 / R2-2 — N-1 de la subestación (13-11-2026)

Script `scripts/revision/b4_n1.py`, con salida en `results/revision/B4/n1.csv`. Hay 16 diagnósticos AC de 8760 h: años 2030 y 2050, planes sin actuar y refuerzo, cada uno de los dos trafos fuera de servicio y dos formas de reponer el servicio.

**1. Enlaces S1–S3 cerrados (lo que pide la revisión).** El flujo de cargas solo converge en 277–5166 de las 8760 h. En las que converge, las líneas de enlace (12-13, 13-14, 14-8) o las de cabecera llegan al 220–303 % y la tensión cae a 0,61–0,66 pu.
→ En CIGRE MV, los enlaces (cables de 145 A) no pueden respaldar un trafo de subestación. Solo sirven para trasvases parciales. Esto se declara en el texto.

**2. Acoplador de barras de MT cerrado (criterio N-1 de subestación).** Converge en las 8760 h, y la carga se concentra en el trafo que queda en servicio:

| Año | Plan | Trafo que queda | Carga máx. | Horas > 100 % | Horas > 120 % | Carga de la subestación en punta (S ≈ carga × Sn) |
|---|---|---|---|---|---|---|
| 2030 | sin actuar | 25 MVA | 168,6 % | 2962 | 1047 | ≈ 42 MVA |
| 2030 | refuerzo | T0-12, 25 MVA | 167,6 % | 2912 | 1020 | ≈ 42 MVA |
| 2030 | refuerzo | T0-1, 31,5 MVA | 131,2 % | 647 | 47 | ≈ 41 MVA |
| 2050 | sin actuar | 25 MVA | 299,9 % | 7263 | 6116 | ≈ 75 MVA |
| 2050 | refuerzo | 50 MVA | 141,0 % | 495 | 81 | ≈ 70 MVA |

Las líneas de los alimentadores no se agravan con el acoplador (≤ 82,9 % en 2030 y ≤ 73,5 % en 2050 con refuerzo), y la tensión mínima es de 0,93–0,99 pu.

**Interpretación:**
- Con criterio N-1, el trafo que queda tiene que llevar toda la subestación: unos 42 MVA en 2030 y unos 70 MVA en 2050. Ninguno de los planes lo cumple: ni los 31,5 MVA de 2030 ni los 50 MVA de 2050.
- Si se adopta N-1, **todas las alternativas** tienen que agrandar los dos trafos (a ≥ 42 MVA en 2030 y ≥ 70 MVA en 2050 con el límite del 100 %, o ≥ 35 y ≥ 59 MVA con un 120 % de emergencia). Es una **inversión común** que no depende de cómo se alivien las líneas.
- Por eso **el orden entre alternativas no cambia**: el ahorro del híbrido frente al refuerzo viene de las líneas (2030) o de la flexibilidad frente a las líneas (2050), y ese término no se ve afectado. Sí suben los costes absolutos.
- Una batería o una flexibilidad del tamaño estudiado no puede cubrir el N-1 de un trafo: en 2030 el déficit es de unos 17 MVA durante ~2900 h al año. Una flexibilidad posfallo, activada solo durante la reparación, sería otra cosa y queda como trabajo futuro.

**Pendiente:** justificar el 80 % en los cables con normativa de cables o con práctica de distribuidora, no con IEC 60076-7 (que es de transformadores). [REF: norma UNE o especificación de i-DE; el usuario tiene acceso a UNE desde la biblioteca. No se cita de memoria.]

**Texto propuesto (§5.4, limitaciones, o un párrafo nuevo en §4):** «The planning criterion used here is N-0 with an 80 % loading limit. Under an N-1 criterion for the primary substation, with one transformer out and the MV busbars coupled, the remaining unit must carry about 42 MVA in 2030 and 70 MVA in 2050, more than any of the plans provides (Table S5). The tie switches S1–S3 of the CIGRE MV feeders cannot restore a lost transformer: the power flow fails to converge in most hours and voltages fall to 0.61–0.66 p.u. An N-1 criterion would therefore require larger substation transformers in every alternative. This is a common investment that raises all costs but leaves the ranking unchanged, because the savings of the hybrid plans come from the feeders.»

### B6 — trayectoria 2026–2050: VAN y año óptimo de aplazamiento (13-11-2026)

Script `scripts/revision/b6_van.py`. Salidas en `results/revision/B6/` (`van.csv`, `disparos.csv`, `barrido_Y_*.csv`, `sensibilidad.csv`, `van.json`). Método aprobado el 13-11:
- **Trayectoria:** cargas horarias interpoladas entre los diagnósticos sin actuar de 2025, 2030 y 2050.
- **Disparo:** el primer año en que un elemento supera el 80 %, con su escalera de tamaños.
- **Batería y flexibilidad de cada año:** cotas (sequent-peak y exceso de energía), con el mismo límite efectivo que el MILP (77,5 %).
- **Contabilidad:** VAN a 2026 al 6,58 %, reposición de la batería a los 15 años, valor residual lineal en 2050 y Δ pérdidas interpoladas (B7(c)).

**Comprobación de las cotas frente a los MILP:**
- Batería de 2030: 0,287 MW / 0,711 MWh, frente a 0,236 / 0,484.
- Flexibilidad de 2050: 1989 MWh, frente a 1758.

Las dos quedan por encima del MILP. Son conservadoras, es decir, perjudican al híbrido. Con un límite del 80 % quedaban por debajo, así que el MILP queda en medio.

**Disparos (sin actuar):**

| Elemento | Primer año por encima del 80 % |
|---|---|
| L1-2 y L2-3 | 2029 |
| L3-8 | 2049 |
| T0-1 | 2026, y con 31,5 MVA en 2036 |
| T0-12 | 2034, y con 31,5 MVA en 2040 |

**VAN 2026–2050 (k€ de 2026):**

| Estrategia | VAN | Anualidad (k€/año) | Calendario |
|---|---|---|---|
| (a) Reforzar ya a 2050 | 2791 | 230,5 | todo en 2026 |
| (b) Por etapas | 2088 | 172,5 | T0-1 a 31,5 MVA (2026) y a 50 MVA (2036); T0-12 a 31,5 MVA (2034) y a 50 MVA (2040); líneas en 2029; L3-8 en 2049 |
| (c) Híbrido con batería y luego refuerzo | 2188 | 180,7 | batería de 0,19 MW / 0,35 MWh en 2029; líneas en **2030** |
| (d) Híbrido con flexibilidad (25 €/MWh) | **1649** | 136,2 | líneas aplazadas a **2050**; flexibilidad de 2,3 MWh en 2030 y de 1672 MWh como máximo |

**Sensibilidades (diferencia de VAN frente a (b)):**
- Flexibilidad a 25, 50, 75, 100 y 150 €/MWh: −439, −395, −369, −352 y −326 k€. El año óptimo de refuerzo de las líneas baja de 2050 a 2043.
- Batería que se recupera (reubica) al retirarla: −40 k€, con las líneas reforzadas en 2031.

**Avisos sobre el mensaje (importantes):**
1. **La ventaja estática del híbrido con batería en 2030 desaparece con la trayectoria.** Las líneas pasan del 82,6 % en 2030 y siguen subiendo. La batería solo aplaza el refuerzo uno o dos años, y su VAN es 100 k€ peor que el refuerzo por etapas (40 k€ mejor si se recupera la batería). El resumen, la conclusión 1 y la Tabla 3 de 2030 tienen que decir esto: el ahorro de 2030 es un ahorro de un año, no de una planificación.
2. **Lo que de verdad vale es aplazar.** Reforzar por etapas ahorra unos 700 k€ (−25 %) frente a reforzar ya a 2050.
3. **La flexibilidad es el instrumento de aplazamiento más barato, incluso cara.** En los primeros años el exceso es de pocas horas (2,3 MWh en 2030). Con 150 €/MWh sigue ahorrando 326 k€ frente al refuerzo por etapas. Esto matiza B10: en un año estático de 2050 la flexibilidad solo compite por debajo de unos 33 €/MWh, pero como herramienta de aplazamiento compite a casi cualquier precio razonable.
4. Supuestos que hay que declarar:
   - la flexibilidad está disponible desde 2029 con la misma fracción f que en 2050;
   - la batería se compra una vez, para el peor año de su periodo.

**Texto propuesto (§4, nuevo apartado «Trajectory 2026–2050»):** «Over 2026–2050, reinforcing everything now to the 2050 size costs 2.79 M€ in present value, against 2.09 M€ for reinforcement in stages, so deferral alone is worth about 25 %. A storage-based hybrid defers the feeder reinforcement by only one to two years, because the lines exceed 80 % from 2029 and keep growing; its present value (2.19 M€) is no better than staged reinforcement. Contracting demand flexibility for the lines is the cheapest way to defer: at 25 €/MWh it postpones the line works to 2050 and saves 0.44 M€ (21 %), and it still saves 0.33 M€ at 150 €/MWh, because the overloads it must cover in the early years last only a few hours.»

### B11 — acceso firme (13-11-2026) y mensaje de la contribución 3

**Acceso firme, 2030 (k€/año; el híbrido re-optimizado converge en una iteración en todos los casos):**

| MW | Nudo 5, híbrido | Nudo 5, refuerzo | Nudo 10, híbrido | Nudo 10, refuerzo | Batería (nudo 10) |
|---|---|---|---|---|---|
| 0,25 | 108,6 | **107,7** | 109,3 | **108,2** | 0,49 MW / 1,59 MWh |
| 0,50 | 155,5 | **112,2** | 157,0 | **113,3** | 0,80 / 3,19 |
| 0,75 | 243,3 | **117,3** | 247,3 | **119,1** | 1,60 / 6,38 |

**Corte entre híbrido y refuerzo:**
- Acceso firme: hacia **0,25 MW**. A 0,25 MW los dos casi empatan (+0,9 a +1,1 k€/año a favor del refuerzo).
- Acceso flexible: entre **0,75 y 1,0 MW**.

**Mensaje (contribución 3):** el acceso flexible de tipo 0 multiplica por unas tres veces el tamaño de cliente que el híbrido conecta más barato que el refuerzo (de ~0,25 a ~0,75–0,8 MW). Por encima de eso, el refuerzo es más barato y deja capacidad remanente de hasta 2 MW sin obras nuevas.

**Figura S8:** `results/revision/B11/curvas.png/.pdf`. Son cuatro paneles (firme y flexible en los nudos 5 y 10), con el eje hasta 400 k€/año, los casos no factibles marcados con ✗ y el corte con una línea de puntos.

**Texto propuesto (añadir a §4.3):** «With firm access the hybrid is cheaper only up to about 0.25 MW, because every firm megawatt must be covered by storage at all hours. Flexible access (CNMC type 0, pattern 0.1) extends this to about 0.75–0.8 MW, a threefold increase in the size of customer that can be connected more cheaply than by reinforcement.»

### R1-5 — componente reactiva fija con reducción de demanda (13-11-2026)

Script `scripts/revision/r1_5_reactiva.py`. Para el plan de flexibilidad de 2050 (hasta 2,635 MW de reducción) se recalcula la carga de cada elemento suponiendo que la reactiva de la carga baja con la activa: ΔQ = tanφ · P_flex. Es una estimación de primer orden, con P y Q del diagnóstico AC.

| Elemento | Diferencia media | Diferencia máx. en una hora | Carga máx. (modelo → ajustada) | Horas > 80 % ajustadas | Exceso máx. |
|---|---|---|---|---|---|
| L1-2 | −0,46 pp | 3,4 pp | 79,80 → 80,26 % | 6 | 0,26 pp |
| L2-3 | −0,56 pp | 3,7 pp | 80,00 → 80,42 % | 16 | 0,42 pp |
| L3-8 | −0,71 pp | 4,4 pp | 55,8 → 55,3 % | 0 | — |
| T0-1 | −0,07 pp | 0,5 pp | 68,0 → 67,5 % | 0 | — |

**Interpretación:** en media, fijar Q sobrestima la carga, es decir, es conservador. En algunas horas de poca reactiva en la línea, quitar la reactiva del cliente (tanφ hasta 0,62 en el nudo 9) invierte el flujo reactivo y aumenta |S|. En L2-3 eso supera el límite durante 16 horas al año y como mucho 0,42 puntos. Es menor que el error de linealización ya cubierto por el margen de 2,5 puntos.

**Texto propuesto (respuesta a R1-5 y §2.3):** «Freezing L^Q at the linearisation point treats contracted demand reduction as a purely active injection, as the AC validation does. If the reduction is applied at constant power factor, the reactive demand also falls. A first-order recalculation for the 2050 flexibility plan shows that this lowers the loading of the head lines by 0.5 pp on average. In hours with little reactive flow it can instead raise it by up to 0.42 pp, so line 2-3 would exceed 80 % in 16 h/yr. The effect is smaller than the linearisation error covered by the 2.5 pp margin, and it vanishes if the flexible customer keeps its reactive consumption, for example through its power-factor obligation.»

### B9 — referencias verificadas en Scopus y tabla del estado del arte (13-11-2026)

`referencias_b9.bib` (raíz del repo) tiene 11 entradas exportadas de Scopus el 13-11 y limpiadas. En la Fase 5 se fusionan con `referencias.bib`.

**EPSR (6):**
- Ziegler2024: EPSR 228, 110094;
- JannatiOskuee2024: EPSR 229, 110081;
- Jia2025: EPSR 244, 111566;
- SaldanaGonzalez2026: EPSR 252, 112376;
- Sun2026: EPSR 259, 113201;
- Mirjalili2027: EPSR 264, 113801. Scopus da 2027; comprobar el año definitivo.

**Otras (5):**
- Martinez2024: J. Energy Storage 100, 113404;
- Yi2023: IEEE TPWRS 38(3), 2485–2499;
- DeSanti2025: Applied Energy 396, 126260;
- RomeoMonterde2025: Curr. Sustain. Renew. Energy Rep. 12(1);
- Verhagen2026: Energy Policy 208, 114903.

**Descartados:**
- Muller y Cadoux (congreso IET, BT);
- Chen 2025, Deng 2027 y Ma 2025 (EPSR, pero de operación, de transporte o de FV).
- No se encontró Martínez et al. IJEPES 161 (PSO). El de J. Energy Storage 2024 es del mismo grupo (Comillas) y encaja mejor.

**Tabla 1 nueva (estado del arte).** Rellenada **solo con lo que dicen los resúmenes**. «n.c.» = no consta en el resumen; hay que confirmarlo leyendo el artículo antes de publicarlo.

| Trabajo | Red | Trayectoria / horizonte | Operación horaria | Validación AC | Pérdidas | Precio techo / valor de la flexibilidad | Acceso flexible | Capacidad remanente |
|---|---|---|---|---|---|---|---|---|
| Ziegler et al. 2024 (EPSR) | realista, escalable (Tabu) | multietapa con VAN | n.c. | n.c. | n.c. | flexibilidad a 10 €/kW·año; −15,68 % | no | no |
| Martínez et al. 2024 (JES) | real española de MT, 500 nudos | escenarios de crecimiento | n.c. | n.c. | n.c. | fracción recuperable por aplazamiento | no | no |
| Yi et al. 2023 (TPWRS) | real suiza, 55 nudos | no | escenarios | sí (AR-OPF exacto) | sí (minimiza pérdidas) | no | no | no |
| Mirjalili y Ma 2027 (EPSR) | IEEE 123 | planificación con operación | sí (horaria embebida) | n.c. (MILP) | n.c. | refuerzo frente a no-cable | no | no |
| Sun et al. 2026 (EPSR) | IEEE 33 | 40 años, multietapa estocástica | n.c. | n.c. | n.c. | valor de opción real | no | no |
| Saldaña-González et al. 2026 (EPSR) | MT, 124 nudos | escenarios de expansión | n.c. | MISOCP (relajación cónica) | n.c. | no | no | no |
| Jannati-Oskuee et al. 2024 (EPSR) | 138 nudos | robusta | n.c. | n.c. | n.c. | no | no | no |
| Jia et al. 2025 (EPSR) | IEEE 33 | no | sí | SOCP | n.c. | no | no | sí (capacidad de acogida con DR, +13,9 %) |
| De Santi et al. 2025 (AE) | sintética JRC | no | n.c. | sí (OPF AC) | n.c. | no | **sí** (generadores) | sí (generadores conectables) |
| Fang et al. [15] | — | — | n.c. | n.c. | n.c. | no | n.c. | sí (VE antes y después del BESS) |
| **Este trabajo** | CIGRE MV y la variante repartida (B3) | **2026–2050 con VAN (B6)** | **8760 h cronológicas** | **sí (sucesiva, Tabla S3)** | **sí** | **sí (€/MWh, €/MW·año)** | **sí (CNMC tipo 0, demanda)** | **sí (curvas B11)** |

**Posicionamiento (§1.3–1.4):**
1. Martínez et al. 2024 llegan, en una red real española de 500 nudos, a la misma conclusión que B6: la batería de la distribuidora solo compensa con crecimiento bajo. Citarlo como confirmación independiente.
2. Ziegler et al. 2024 son el antecedente más cercano de la flexibilidad frente al refuerzo con VAN. Su ahorro (15,68 % con flexibilidad a 10 €/kW·año) es del mismo orden que nuestro 21 %. Lo que aporta este trabajo frente a ellos:
   - año cronológico con validación AC;
   - acceso flexible regulado;
   - curvas de capacidad remanente.
3. De Santi et al. 2025, Romeo Monterde et al. 2025 y Verhagen et al. 2026 sirven de contexto regulatorio del acceso flexible, junto a la CNMC. El nuestro aplica el acceso flexible a **demanda** nueva, no a generación ni a baterías.

**Texto propuesto (§1.3, nuevo párrafo):** «Recent work has started to place flexibility and storage inside distribution expansion planning. Ziegler et al. [Ziegler2024] let load-flexibility contracts compete with transformer and line investments in a multistage plan and report 15.7 % savings. Martínez et al. [Martinez2024] find, on a real 500-bus Spanish MV network, that DSO-owned batteries are cost-efficient only for low load growth. Mirjalili and Ma [Mirjalili2027] and Sun et al. [Sun2026] co-optimise wire and non-wire options with embedded operation or real-option valuation. Flexible connection agreements are being formalised for generators and storage [DeSanti2025, RomeoMonterde2025, Verhagen2026]. None of these studies combines a chronological, AC-validated year with a regulated flexible-access product for new demand and the remaining capacity it leaves (Table 1).»

### B4 — justificación del 80 % en cables (13-11-2026)

Norma: **UNE 211435-2:2021**, «Guía para la elección de cables eléctricos para circuitos de distribución de energía eléctrica. Parte 2: Cables de tensión asignada superior a 0,6/1 kV». Comprobada por el usuario en AENORmás.
- **Apartado 4:** la sección se elige con la intensidad en régimen permanente y la temperatura máxima del conductor, que es de 90 °C con XLPE y de 105 °C con HEPR.
- **Anexo A (A.1 y A.3):** las intensidades tabuladas son para unas condiciones tipo (un solo circuito, terreno a 25 °C, 1,5 K·m/W, 1 m de profundidad). En la instalación real se multiplican por los factores de las tablas A.3 a A.7.
- **Tabla A.6:** con dos circuitos soterrados, el factor queda en torno a 0,76–0,90 según la separación.
- **Tabla A.4:** con un terreno de 2,0 K·m/W, el factor es de unos 0,93.

No se reproducen las tablas; solo se citan esos dos valores con su referencia.

**Texto propuesto (§2.2, sustituye la cita de IEC 60076-7 para los cables):** «For lines, the 80 % limit is applied to the catalogue rating of each cable. UNE 211435-2 tabulates continuous ratings for a single circuit under reference installation conditions and requires them to be multiplied by correction factors for the actual installation. Two circuits sharing a trench, as usual at the exit of a primary substation, already reduce the rating to about 0.76–0.90 of the tabulated value (Table A.6), and drier soil reduces it further (Table A.4). The 80 % limit is therefore a planning allowance for these derating factors. For transformers, the limit follows the loading guide IEC 60076-7.»

Referencia nueva para `referencias.bib`: `@misc{UNE211435_2, title = {UNE 211435-2:2021. Guía para la elección de cables eléctricos para circuitos de distribución de energía eléctrica. Parte 2: Cables de tensión asignada superior a 0,6/1 kV}, author = {{UNE}}, year = {2021}, note = {Versión corregida, noviembre 2021}}`.

### IPC — todos los costes en euros de 2025 (16-11-2026)

**Esta sección sustituye a las cifras de coste de las entradas anteriores** (B1, B5/B14, B6, B7b, B7c, B8, B9, B11, B12, B15, Tabla 3 y Tabla 5). Las entradas anteriores quedan como histórico del método; en la Fase 5 valen las cifras de aquí.

**Qué se hizo** (commits 6294c10, 31c9259, 974d6b6 y 340557a):
- **Factor:** 1,281, IPC general del INE de diciembre de 2015 a diciembre de 2025 [REF: INE, serie del IPC general; añadir a `referencias.bib`].
- **A qué se aplica** (`reinforcement.price_index` en `defaults.yaml`; se aplica una sola vez, en `config.load_scenario`):
  - los precios de la Orden IET/2660/2015 de líneas, transformadores y posiciones de AT y MT;
  - también el coste fijo de cada emplazamiento de batería, que es la posición de MT TI-102V: pasa de 98 014 a 125 556 €.
- **A qué no se aplica:** la energía y la potencia de la batería (BNEF 2025), la flexibilidad (25 €/MWh) y los precios OMIE de 2025, que ya están en euros de 2025.
- **MILP:** se repitieron los 43 casos con al menos una batería instalada.
  - 42 dan el mismo diseño, y el objetivo sube exactamente 3,63 k€/año por emplazamiento: 27 542 € × (FRC a 15 años, 0,1069, + O&M, 0,025).
  - Solo cambia `baterias_2030_anual_sin_margen` (B7b).
  - Los casos sin batería no cambian, porque un coste que solo se paga si y = 1 no altera un óptimo con y = 0.
- **Repotenciación:** se elige el cable o transformador normalizado más pequeño que cumple el límite, y esa elección no depende del precio. Por eso los `acciones.csv` se reescalaron en lugar de repetirse.
  - Comprobación: repotenciando `sin_actuar_2030_anual` sale la misma red, con una diferencia de ≤ 0,01 €.
- **Fallo corregido en B7c:** el coste del plan conocido estaba fijo en euros de 2015 (`MEJOR`). Ahora se lee de `costes.csv`.
- `coherencia.py`: 37 de 37 cifras en OK con los valores nuevos.

**Texto propuesto (§2.6 o nota de la Tabla 3):** «All costs are in 2025 euros. The unit costs of Orden IET/2660/2015 for lines, transformers and substation bays, including the MV bay that sets the fixed cost of each battery site, are updated from 2015 with the Spanish consumer price index from December 2015 to December 2025 (factor 1.281) [REF: INE]. Battery, flexibility and market prices are already 2025 values.» En la Fase 5, buscar en `main.tex` «conservative» y «2015» junto a los costes de red, y quitarlos.

#### Tabla 3 (k€/año, € de 2025, con Δ pérdidas)

| Año | Alternativa | Coste | Notas |
|---|---|---|---|
| 2030 | Refuerzo (L1-2, L2-3, T0-1 a 31,5 MVA) | 137,3 | |
| 2030 | Baterías, precio plano (nudo 10: 2,9 MW / 9,5 MWh) | 255,7 | |
| 2030 | Baterías con arbitraje (nudos 1 y 5) | 357,0 | 115,5 netos de arbitraje |
| 2030 | Híbrido (T0-1 + 0,24 MW / 0,48 MWh) | **92,5** | −32,6 % frente al refuerzo (antes −27,8 %) |
| 2030 | Híbrido con arbitraje | 96,8 | 83,2 netos |
| 2050 | Refuerzo (L1-2, L2-3, L3-8, T0-1 y T0-12 a 50 MVA) | 254,9 | |
| 2050 | Baterías / híbrido con baterías | n.f. | `costes.csv`: 9243,7 / 8994,3 (antes 8,9 M€; ahora ≈ 9,0 M€) |
| 2050 | Híbrido con flexibilidad (trafos + 1758 MWh/año) | **217,2** | −14,8 % frente al refuerzo (antes −7,8 %) |
| 2050 | Híbrido con desplazamiento del VE | 219,4 | |

#### B1 (§4.2): cambia la comparación

La frase propuesta decía «some 55 times that of reinforcement». Con el refuerzo de 2050 a 254,9 k€/año sale **unas 41 veces** (10,4 M€/año ÷ 254,9 k€/año). En el coste de la batería grande, 98 k€/emplazamiento pasan a 126 k€; la inversión de 78,7–80,2 M€ apenas cambia. [Hay que confirmar la frase de B1 al redactarla: el coste de 10,4–10,6 M€/año se estimó fuera del código.]

#### B5 / B14 (§4.4)

| B (%·h) | Refuerzo | Baterías (precio plano) | Híbrido |
|---|---|---|---|
| 0 | 137,3 | 255,7 | 92,5 |
| 10 | 107,9 (L2-3 + T0-1) | 219,0 (2,40 MW / 8,05 MWh) | 85,4 (0,15 MW / 0,20 MWh) |
| 25 | 62,8 (solo T0-1) | 187,3 | 62,8 (sin batería) |
| 50 | 62,8 | 153,7 | 62,8 |

Baterías e híbrido: coste sin Δ pérdidas de `scripts/analisis/resumen_sensibilidades.py` (`results/sensibilidades/resumen.csv`) + Δ pérdidas de `results/revision/B14/perdidas_sensibilidades.csv`. Con B = 0 reproduce la Tabla 3. Sigue valiendo el aviso de B14: con B ≤ 10 el híbrido es lo más barato y con B ≥ 25 coincide con el refuerzo de T0-1.

**Refuerzo en las sensibilidades** (k€/año: sin Δ pérdidas / Δ pérdidas / con Δ pérdidas):

| Caso | Sin Δ pérdidas | Δ pérdidas | Con Δ pérdidas |
|---|---|---|---|
| 2030, FV de terceros 3 MW | 153,6 | −15,2 | 138,4 |
| 2030, VE 100 % libre | 217,6 | −18,1 | 199,5 |
| 2050, base (B = 0 y 10) | 308,9 | −54,0 | 254,9 |
| 2050, B = 25 y 50 | 272,5 | −50,8 | 221,7 |
| 2050, C/I +60 % (ci160) | 318,9 | −77,7 | 241,2 |
| 2050, FV de terceros 9 MW | 318,9 | −64,3 | 254,6 |

El aviso 2 se mantiene: con +60 % de C/I, el refuerzo sale más barato que en el caso base (241,2 frente a 254,9) porque reduce más pérdidas.

#### B6 — VAN 2026–2050 (k€ de 2026, € de 2025)

| Estrategia | VAN | Anualidad (k€/año) | Calendario |
|---|---|---|---|
| (a) Reforzar ya a 2050 | 3663,5 | 302,6 | todo en 2026 |
| (b) Por etapas | 2758,7 | 227,8 | igual que antes |
| (c) Híbrido con batería y luego refuerzo | 2860,8 | 236,3 | batería de 0,41 MW / 1,18 MWh en 2029; líneas en **2033** (antes 2030) |
| (d) Híbrido con flexibilidad (25 €/MWh) | **2120,9** | 175,2 | líneas en 2050; flexibilidad de 2,3 MWh en 2030 y de 1671,5 MWh como máximo |

- **Reforzar por etapas** ahorra 904,8 k€ (−24,7 %) frente a reforzar ya.
- **(c) frente a (b):** +102,1 k€ (+3,7 %). El año de refuerzo de (c) apenas importa: entre 2030 y 2034 el VAN varía menos de un 0,4 % (2860,8–2872,4).
- **(d) frente a (b):** −637,8 k€ (−23,1 %; antes −439, −21 %).
- **Sensibilidades** frente a (b):
  - flexibilidad a 25, 50, 75, 100 y 150 €/MWh: −637,8, −583,3, −546,3, −520,4 y −484,3 k€; el año de refuerzo de las líneas pasa de 2050 a 2044;
  - batería recuperada: −74,7 k€ (antes −40), con las líneas en 2032.
- **El mensaje no cambia, y el IPC lo refuerza.** La batería aplaza el refuerzo unos años, pero su VAN es peor que el del refuerzo por etapas. La flexibilidad es la herramienta de aplazamiento más barata.

**Texto propuesto (sustituye al de B6):** «Over 2026–2050, reinforcing everything now to the 2050 size costs 3.66 M€ in present value, against 2.76 M€ for reinforcement in stages, so deferral alone is worth about 25 %. A storage-based hybrid defers the feeder reinforcement by about four years, because the lines exceed 80 % from 2029 and keep growing; its present value (2.86 M€) is still no better than staged reinforcement. Contracting demand flexibility for the lines is the cheapest way to defer: at 25 €/MWh it postpones the line works to 2050 and saves 0.64 M€ (23 %), and it still saves 0.48 M€ at 150 €/MWh, because the overloads it must cover in the early years last only a few hours.»

#### B7(b) — sin margen

La iteración 1 no cambia (arbitraje: 82,9 %, 1483 violaciones, nudo 8; plano: 82,0 %, 26). Cambia la fila final del arbitraje 2030:
- **Antes:** oscilaba entre los nudos 1 y 8; la mejor iteración tenía 2 emplazamientos, 80,7 % y 62 violaciones.
- **Ahora:** no converge en 8 iteraciones; la mejor tiene **1 emplazamiento (nudo 3, 2,11 MW / 6,58 MWh), 81,6 % y 238 violaciones**.

El mensaje se mantiene, y es incluso más claro: sin margen, la re-linealización no da un plan factible.

#### B7(c) — subconjuntos

| Año | Alternativa más cercana | Cota | Plan | Margen |
|---|---|---|---|---|
| 2030 | L1-2 + T0-1 | 114,5 | 92,5 | +23,8 % (antes +19,1 %) |
| 2050 | L3-8 + T0-1 + T0-12 | 227,7 | 217,2 | +4,8 % (antes +2,1 %, con «todo salvo L3-8») |

- **2030:** sin reforzar T0-1, el alivio con batería cuesta al menos 170,0 k€/año. Los subconjuntos L2-3 + T0-1 y «todo» se descartan en la criba, con cotas de 94,3 y 107,6.
- **2050:** 23 de los 32 subconjuntos son infactibles; el resultado no depende del precio. Los otros 7 están dominados (+4,8 % a +19,1 %). «Todo salvo L3-8» queda en 240,5 (+10,7 %).
- **Se retira el aviso 1** («margen pequeño, del 2 %»).

**Texto propuesto (sustituye al de B7c):** «Enumerating all 2^n reinforcement subsets confirms that the sequential hybrid is the least-cost combination. In 2030 every subset without transformer 0-1 needs at least 170 k€/yr of storage, and the cheapest subset that includes it besides the hybrid (line 1-2 and transformer 0-1) costs at least 114.5 k€/yr, 24 % more than the hybrid (92.5 k€/yr). In 2050, 23 of the 32 subsets are infeasible with the available flexibility; the closest alternative, reinforcing line 3-8 together with both transformers, costs at least 227.7 k€/yr, 4.8 % more than the hybrid (217.2 k€/yr).»

#### B8 — tasa del tercero y precio techo

| Alternativa (k€/año) | 6,58 % | 8 % | 10 % |
|---|---|---|---|
| 2030, refuerzo | 137,3 | 137,3 | 137,3 |
| 2030, baterías (precio plano) | 255,7 | 274,8 | 302,9 |
| 2030, baterías (arbitraje) | 357,0 | 377,1 | 406,8 |
| 2030, híbrido | 92,5 | 94,7 | 98,0 |
| 2050, refuerzo | 254,9 | 254,9 | 254,9 |
| 2050, flexibilidad + trafos | 217,2 | 217,2 | 217,2 |

- **2050:** p\* = (254,91 − 173,26) / 1758 = **46,5 €/MWh** con pérdidas (antes 33,3) y 60,1 sin ellas (antes 46,9).
- **2030:** techo de **75,5 k€/año** (antes 55,8). Coste del tercero 21,4 / 23,6 / 26,9 k€/año; m máx. **71,7 / 68,7 / 64,4 %**.

**Texto propuesto (sustituye al de B8):** «With a third-party discount rate of 8–10 % instead of 6.58 %, the provider's net cost rises from 21.4 to 23.6–26.9 k€/yr and the maximum margin falls from 72 % to 64–69 %; the 2030 business case remains positive.»

#### B15 — unidades y factor de captura

| Año | k€/año | €/MW·año | €/MWh |
|---|---|---|---|
| 2030 (0,236 MW; 158,3 MWh descargados) | 75,5 | 319 746 (≈ 320 €/kW·año) | 476,7 (por MWh descargado) |
| 2050 (pico de 2,635 MW; 1758 MWh) | 81,7 | 30 989 | 46,5 (por MWh reducido) |

| Captura | Tercero al 6,58 %: coste / m máx. | Tercero al 10 %: coste / m máx. | Baterías con arbitraje, neto (k€/año) |
|---|---|---|---|
| 100 % | 21,4 / 71,7 % | 26,9 / 64,4 % | 115,5 |
| 85 % | 23,4 / 69,0 % | 28,9 / 61,7 % | 151,8 |
| 70 % | 25,4 / 66,3 % | 31,0 / 59,0 % | 188,0 |

- **Aviso 1:** en el peor caso, m máx. = 59 % (antes 52 %).
- **Aviso 2 (cambia):** con previsión perfecta, la batería sola con arbitraje (115,5) es **más barata que el refuerzo (137,3)**; antes era más cara (108,3 frente a 103,6).
  - Deja de serlo si captura menos de un **91 %** del arbitraje. Cálculo: ingreso de 241,5 k€/año con captura del 100 %, el coste es lineal en la captura, y (357,0 − 137,3) / 241,5 = 0,91.
  - Con captura del 85 % cuesta 151,8.
  - §4.2 no puede decir que el arbitraje sea lo que la hace competitiva sin dar este umbral.

**Texto propuesto (sustituye al de B15):** «The 2030 ceiling of 75.5 k€/yr corresponds to about 320 €/kW·yr of storage, or 477 €/MWh discharged; in 2050 it is 46.5 €/MWh of demand reduction (31.0 k€/MW·yr). Assuming that the arbitrage captures only 70–85 % of the perfect-foresight revenue, the third party's net cost rises to 23.4–25.4 k€/yr (28.9–31.0 k€/yr at a 10 % discount rate), so the maximum margin stays above 59 %. Stand-alone storage with arbitrage would cost 115.5 k€/yr with perfect foresight, below reinforcement (137.3 k€/yr), but only while it captures more than about 91 % of that revenue; at 85 % it costs 151.8 k€/yr.»

#### B11 y Tabla 5 — curvas de conexión (2030)

**Acceso flexible (k€/año):**

| MW | Nudo 5, híbrido | Nudo 5, refuerzo | Nudo 10, híbrido | Nudo 10, refuerzo |
|---|---|---|---|---|
| 0 | 92,5 | 137,3 | 92,5 | 137,3 |
| 0,25 | **97,8** | 139,2 | **98,0** | 139,4 |
| 0,50 | **101,5** | 141,3 | **102,0** | 141,8 |
| 0,75 | **106,0** | 143,6 | **107,0** | 144,5 |
| 1,00 | 162,6 | **146,3** | 165,4 | **147,5** |
| 1,25 | 226,5 | **149,1** | 229,8 | **150,8** |
| 1,50 | 354,4 | **152,3** | 365,6 (n.f.) | **154,5** |
| 1,75 | 1057,9 (n.f.) | **155,7** | 1123,3 (n.f.) | **158,5** |
| 2,00 | 1141,5 (n.f.) | **159,4** | 1145,9 (n.f.) | **162,9** |

**Acceso firme (k€/año):**

| MW | Nudo 5, híbrido | Nudo 5, refuerzo | Nudo 10, híbrido | Nudo 10, refuerzo |
|---|---|---|---|---|
| 0,25 | **126,3** | 141,4 | **127,0** | 141,9 |
| 0,50 | 173,1 | **145,9** | 174,6 | **147,0** |
| 0,75 | 260,9 | **151,0** | 265,0 | **152,8** |

- **Cambia el corte firme.** El híbrido gana ahora a 0,25 MW (antes empataba) y pierde a 0,5 MW. El corte queda **entre 0,25 y 0,5 MW**. El flexible sigue **entre 0,75 y 1,0 MW**.
  - Interpolando linealmente, ≈ 0,34 y ≈ 0,92 MW, es decir, unas 2,7 veces. Es una interpolación, porque la batería crece a saltos; en el texto conviene dar los intervalos.
- **Tabla 5:** 1 MW flexible en el nudo 10 = **165,4 k€/año** (antes 147,7, y 130,7 en el manuscrito), con la misma batería de 0,70 MW / 2,81 MWh.
- No cambia que el refuerzo conecta hasta 2 MW sin obras nuevas; su coste extra (+1,9 a +25,6 k€/año) son las pérdidas del cliente.

**Texto propuesto (§4.3, sustituye a los de B11):** «Fig. S8 extends the hidden-capacity analysis to buses 5 and 10 in 0.25 MW steps, with the hybrid re-optimised for each new customer and the losses it causes included. Under flexible access, the hybrid remains cheaper than reinforcement up to 0.75 MW (+5 to +14 k€/yr, with essentially the same battery). From 1 MW the battery must grow to 0.7–2.6 MW and reinforcement becomes cheaper (146–155 k€/yr against 163–366 k€/yr); from 1.5–1.75 MW the hybrid is no longer feasible within the storage limits. Reinforcement, by contrast, connects up to 2 MW with no further works. With firm access the hybrid is cheaper only up to between 0.25 and 0.5 MW, because every firm megawatt must be covered by storage at all hours; flexible access (CNMC type 0, pattern 0.1) raises this threshold to between 0.75 and 1.0 MW, roughly a threefold increase. The hybrid therefore buys the cheapest plan today at the price of most of the spare capacity that reinforcement would leave.»

#### B9 (posicionamiento) y B12 (nota de la Tabla 3)

- **B9, punto 2:** «del mismo orden que nuestro 21 %» → «… que nuestro 23 %» (B6, (d) frente a (b)).
- **B12, aviso 1:** los costes que `costes.csv` asigna a los casos n.f. de 2050 son ahora 9,2 y 9,0 M€/año. Siguen sin publicarse («n.f.»).

#### B3 — segunda red (CIGRE MV repartida), resultados (16-11-2026)

`comparacion --sufijo _anual_rep`, en euros de 2025:
- **2030:** los mismos costes que en la red original. Refuerzo 137,3; baterías planas 255,7; con arbitraje 357,0; híbrido 92,5 k€/año.
  - Son las mismas actuaciones y los mismos diseños, y también la misma Δ pérdidas (−16,3 k€/año), aunque las pérdidas absolutas son mayores (1155 frente a 370 MWh/año con refuerzo).
  - El reparto solo cambia el alimentador 2 (α1 = 0, α12 = 0,254).
- **2050:**
  - **Refuerzo:** 246,5 k€/año. Añade las líneas 12-13 y 13-14, que pasan a 400 mm². La inversión es de 4,82 M€ y la Δ pérdidas de −181,6 k€/año.
  - **Híbrido con flexibilidad:** 215,7 k€/año, pero **no resuelve**. Las líneas 12-13 y 13-14 llegan al 156,7 % y al 147,4 %, con 2209 y 1955 h por encima del 80 %. La flexibilidad del escenario solo alivia el alimentador 1.
- **DECISIÓN PENDIENTE (con Txisko):** presentarlo tal cual (en la segunda red, el híbrido necesita además reforzar 12-13 y 13-14, o flexibilidad en el alimentador 2) o lanzar esa variante (MILP nuevo). No hay texto en inglés hasta decidirlo.

#### Mensaje del artículo (para hablarlo con Txisko)

El IPC hace los ahorros estáticos mayores: −32,6 % en 2030 y −14,8 % en 2050. También refuerza el aplazamiento con flexibilidad (−23 % de VAN). Pero en 2030 la batería con arbitraje y previsión perfecta pasa a ser más barata que el refuerzo, y en la red repartida de 2050 la flexibilidad del alimentador 1 no basta. B6 y B11 ya cambiaban el titular, y esto también entra en esa conversación.

### R1-6 — coste computacional y escalabilidad (16-11-2026)

**Datos:** los 40 casos con batería del lote `ipc_lote.sh` (13/14-11), en `logs/ipc_lote.log`. El tiempo de cada caso es el que pasa entre su inicio y el del siguiente. Gurobi solo se usa en la comprobación cruzada final; el solver principal es HiGHS.

**Máquina:** 13th Gen Intel(R) Core(TM) i9-13900H, 20 hilos, 30 GB de RAM. Python 3.13.15, Pyomo 6.10.1, HiGHS 1.15.1, Gurobi 13.0.3.

**Tamaño del MILP anual** (CIGRE MV, 8760 h, 7 candidatos):
- 849 794 restricciones, 727 108 variables y 7,9 millones de no nulos;
- 7 binarias, una por emplazamiento candidato;
- tras el presolve: unas 532–543 mil filas y unas 533 mil columnas;
- son unas 97 restricciones y 83 variables por hora.

**Tiempo total por caso** (linealización, MILP, comprobación con Gurobi y validación AC de 8760 h):

| Iteraciones de re-linealización | Casos | Tiempo |
|---|---|---|
| 1 | 31 | mediana 12,4 min (10,8–16,1) |
| 2 | 4 | 19,2–27,2 min |
| 10 (oscilan, B12) | 2 | 85,8–94,0 min |
| Días representativos (288 h) | 3 | 0,4–0,8 min |

- **Gurobi**, en el modelo final: 98–122 s, 5–6 nodos de ramificación y gap del 0 %.
- **Una validación AC de 8760 h** cuesta unos 42 s (dato medido en B14).
- **Memoria:** todos los lotes corrieron con un límite de 20 GB sin quedarse sin memoria. El pico registrado fue de 11,5 GB, en B7b sin margen con 8 iteraciones.

[PENDIENTE solo si el revisor pide el desglose por fases: `project_bess` no registra cuánto tardan la construcción del modelo, HiGHS y la validación AC. Habría que añadir `time.perf_counter()`.]

**Texto propuesto (§2.4 o §5.4, y respuesta a R1-6):** «Each annual case is a MILP with about 0.85 million constraints, 0.73 million continuous variables and one binary per candidate site (seven here), built from the 8760-hour linearisation. On a workstation with a 13th Gen Intel(R) Core(TM) i9-13900H processor (20 threads) and 30 GB of RAM, a case that converges in one re-linearisation iteration takes about 12 min in total (10.8–16.1 min over 31 cases), including the full-year AC validation; two iterations take 19–27 min. The MILP itself is not the bottleneck, because the number of binaries is small: Gurobi 13 solves the final model in 98–122 s with 5–6 branch-and-bound nodes. The model size grows linearly with the number of hours, monitored elements and candidate sites, so larger feeders mainly increase the cost of building the model and of the AC validation. Representative days cut the run time to under a minute, but the resulting plans are not feasible over the full year (Section 4.x). Decomposition or rolling-horizon schemes for much larger networks are left for future work.»

### B9 — tabla del estado del arte con los textos completos (16-11-2026)

Se han leído los 8 artículos de la tabla (texto completo, sin la bibliografía). **Sustituye a la tabla del 13-11**, que salía solo de los resúmenes. Falta Fang et al. [15] (arXiv 2602.21567).
- «no» = no aparece en el texto completo.
- «no especificado» = el texto no lo dice (revisado el 16-11).
- No se reproduce texto de los artículos.

| Trabajo | Red | Horizonte | Resolución temporal | Flujo de cargas / validación | Pérdidas | Valor de la flexibilidad / precio | Acceso flexible | Capacidad remanente |
|---|---|---|---|---|---|---|---|---|
| Ziegler et al. 2024 (EPSR 228) | 96 nudos (estimación del tiempo para una de 2762) | multietapa, VAN | **instantáneas de punta** («peak-load planning») | **AC, Newton-Raphson con pandapower** | no | flexibilidad contratada a 10 €/kW·año → −15,68 % | no | no (la cita como objetivo de otros trabajos) |
| Martínez et al. 2024 (JES 100) | real española de MT, 500 nudos | escenarios de crecimiento, años de aplazamiento | **día de punta** (perfiles horarios de 24 h) | flujo de cargas con MATPOWER (no dice si AC; AC por defecto) | en la carga de la subestación, no valoradas | fracción del coste de la batería recuperable por aplazamiento; batería a 40,6 €/kWh·año | no | no |
| Mirjalili y Ma 2027 (EPSR 264) | 4 nudos e IEEE 123 | 20 años | operación horaria embebida (nº de horas por año no especificado) | LinDistFlow (lineal) | aproximadas | refuerzo frente a no-cable (ESS, condensadores) | no | no |
| Sun et al. 2026 (EPSR 259) | IEEE 33 y Garver 6 | multietapa estocástica (árbol de escenarios) | periodos de tiempo (número y duración no especificados) | **DC** | no | valor de opción real | no (solo corte de demanda de VE) | no |
| Saldaña-González et al. 2026 (EPSR 252) | MT noruega, 124 nudos | escenarios de expansión de puntos de recarga | periodos horarios (perfiles de VE) | MISOCP (relajación cónica) | sí (resistivas, en el modelo) | no | no | parcial (capacidad de acogida para un mismo umbral de inversión) |
| Jannati-Oskuee et al. 2024 (EPSR 229) | 138 nudos | multietapa, robusta | horas de operación por etapa | balance de potencias y límites de tensión (no nombra el modelo de flujo) | sí (coste de pérdidas) | no | no | no |
| Jia et al. 2025 (EPSR 244) | IEEE 33 | no | escenarios | SOCP | sí (objetivo) | no | no | sí (capacidad de acogida de FV/eólica +13,87 % con controlador de flujo y DR) |
| De Santi et al. 2025 (AE 396) | urbana sintética de 20 kV, de la base de DSO europeos | no | **10 días representativos** («yearly simulation») | **OPF AC** | no | no | **sí, para generadores** (ProRata y Technical Best) | sí (generadores conectables) |
| **Este trabajo** | CIGRE MV y variante repartida (B3) | 2026–2050 con VAN (B6) | **8760 h cronológicas** | MILP linealizado + **validación AC iterativa** | **sí (valoradas a precio horario)** | **sí (precio techo en €/MWh y €/MW·año)** | **sí, para demanda (CNMC tipo 0)** | **sí (curvas B11)** |

**Qué cambia en el posicionamiento:**
1. **Ziegler** ya valida en AC con pandapower. Lo que nos diferencia de él es el año cronológico (planifica con instantáneas de punta), las pérdidas valoradas y el acceso flexible para demanda. Hay que quitar «validación AC» de nuestra lista de diferencias frente a Ziegler.
2. **De Santi** también hace una simulación anual con OPF AC, pero con 10 días representativos y para generadores. Esto refuerza B7(a): con días representativos, nuestro plan no es factible en el año completo.
3. La frase de cierre del §1.3 sigue siendo cierta tal como está: ningún trabajo combina el año cronológico completo validado en AC con un acceso flexible regulado para demanda y la capacidad remanente que deja.
4. Comparación de cifras: nuestro aplazamiento con flexibilidad ahorra un 23 % de VAN (B6, € de 2025); Ziegler, un 15,68 %.

**Texto propuesto (§1.3, sustituye al de B9):** «Recent work has started to place flexibility and storage inside distribution expansion planning. Ziegler et al. [Ziegler2024] let load-flexibility contracts compete with transformer and line investments in a multistage plan, checked with AC power flows at the peak-loading instants, and report 15.7 % savings. Martínez et al. [Martinez2024] find, on a real 500-bus Spanish MV network and its peak-demand day, that DSO-owned batteries are cost-efficient only for low load growth. Mirjalili and Ma [Mirjalili2027] and Sun et al. [Sun2026] co-optimise wire and non-wire options with embedded operation, using linearised or DC power flow, or with real-option valuation. De Santi et al. [DeSanti2025] assess flexible connection agreements for generators with an AC optimal power flow over ten representative days, and such agreements are being formalised for generators and storage [RomeoMonterde2025, Verhagen2026]. None of these studies combines a chronological, AC-validated year with a regulated flexible-access product for new demand and the remaining capacity it leaves (Table 1).»

#### B9 — fila de Fang et al. [15] (texto completo, IEEE TIA, versión aceptada; 16-11-2026)

| Trabajo | Red | Horizonte | Resolución temporal | Flujo de cargas / validación | Pérdidas | Valor de la flexibilidad / precio | Acceso flexible | Capacidad remanente |
|---|---|---|---|---|---|---|---|---|
| Fang et al. [15] (IEEE TIA 2026) | real de 240 nudos (Medio Oeste de EE. UU.), aproximada como equilibrada | no | modelos horarios; **peor caso** sacado de un año de datos de contadores (punta del 12-07 a las 13 h) | DistFlow con SOCP; **sin validación AC** (la deja como pendiente) | objetivo del modelo de diagnóstico, no valoradas | no (coste de cables, interruptores y BESS en $) | no | **umbral de penetración de VE** antes y después del BESS |

**Texto propuesto (§1.4, sustituye al de B16 sobre el solape con [15]):** «Fang et al. [15] also quantify how storage shifts the electric-vehicle hosting capacity of a feeder, as the threshold EV adoption rate at which violations appear, using a DistFlow model of the worst-case loading hour. The present work differs in three respects: the plan is optimised over the full chronological year and validated with AC power flow; storage, demand flexibility and reinforcement are compared on the same cost basis, including the change in losses; and the hosting capacity is expressed as the network cost of connecting each new customer, under firm and under the Spanish flexible-access permit (type 0), together with the remaining capacity that each plan leaves.»

### Tablas 3 y 4 generadas desde los resultados (16-11-2026)

`python scripts/revision/tablas_latex.py` escribe `results/revision/latex/tab3.tex` y `tab4.tex` con el formato del manuscrito y las cifras en € de 2025. En la Fase 5 se pegan tal cual en lugar de las tablas actuales. Antes, el script comprueba que los diseños siguen siendo los del manuscrito.
- **Numeración:** lo que en este fichero se llamaba «Tabla 5» (1 MW flexible en el nudo 10) es la **Tabla 4** (`tab:4`) del manuscrito.
- **tab:3:** batería con arbitraje −16 % neto frente al refuerzo (antes +5 %); híbrido −33 % (antes −28 %); flexibilidad 2050 −15 % (antes −8 %). Inversiones en M€ de 2025.
- **tab:4:** la fila de 2030 incluye ahora las pérdidas del cliente (B11): 165,4 / 147,5. La fila «1.0 MW firm» pasa a «—», con remisión a la Tabla S3 (B12). El pie dice que 2050 no incluye las pérdidas del cliente.
- **Hallazgo:** con 0,5 MW flexibles en 2050 el híbrido es ahora **más barato** que el refuerzo (245,5 frente a 254,9 k€/año; antes 200,8 frente a 187,2). Con 0,5 MW firmes (264,3) o 1,4 MW flexibles (322,3) gana el refuerzo. El texto de §4.3 que comenta esta tabla hay que revisarlo. Para Txisko.


### Guía de cifras del manuscrito para la Fase 5 (main.tex del 16-11-2026, € de 2025)

Copia de solo lectura del manuscrito: `bibliografia/manuscrito/overleaf_2026-11-16/main.tex` (ignorada por git). La tabla recoge todas las cifras en euros del texto, las líneas que las rodean y las frases cuyo mensaje cambia. Las tablas 3 y 4 se sustituyen enteras por `results/revision/latex/tab{3,4}.tex`.
- «=» = no cambia.

| Línea | Dice ahora | Pasa a | Fuente |
|---|---|---|---|
| 34 (resumen) | hybrid 2030 «28\% cheaper» | **33\%** | Tabla 3 |
| 34 | 2050 «(−8\%)», «less than 33 €/MWh» | **−15\%**, **46 €/MWh** (46,4) | Tabla 3, B8 |
| 34 | «storage-based plans are infeasible at any size» | frase de B1 (infactible con ciclo diario; estacional ≥ E_min) | B1 |
| 34 | «re-optimised with a single new customer of 0.5–1 MW, they become more expensive than reinforcement» | **cambia**: salvo 0,5 MW flexible en 2050, que sigue más barato (245,5 frente a 254,9) | tab:4 |
| 290 (costes) | «98 k€ per site» | **126 k€** (posición MT TI-102V, € de 2025) | IPC |
| 290 | «a replaced cable is costed as a new one, which is conservative» + Orden IET sin año | quitar «conservative» y añadir la frase del IPC (sección IPC) | IPC |
| 290 | 128 €/kWh, 75 €/kW, 25\%, 2,5\%, 33 €/MWh (degradación), 76,99 €/MWh (precio plano), 25–200 €/MWh | = | — |
| 357 (2030) | «2.4 times as much as reinforcement» | **1.9 times** (255,7 / 137,3) | Tabla 3 |
| 357 | −0,3 y 16,3 k€/año (pérdidas), 6–7 h, 83\%, 13,6 k€/año | = | — |
| 357 | «brings its net cost to within 5\% of reinforcement» | **cambia**: coste neto 115,5 k€/año, un **16\% por debajo** del refuerzo con previsión perfecta; deja de ganar con una captura < 91\% | B15 |
| 357 | «resolves for 74.8 k€/yr, 28\% less» | **92.5 k€/yr, 33\% less** | Tabla 3 |
| 359 (2050) | «costs 172.6 k€/yr, 8\% less» | **217.2 k€/yr, 15\% less** | Tabla 3 |
| 359 | 3348, 525, 94\%, 1758 MWh, 2624 h, 2,63 MW, 845/698 MWh, 54,0 y 29,9 k€/año | = | — |
| 361 | «(172.7 k€/yr)» con f = 0,5 | **217.2 k€/yr** | `results/articulo/mejoras.csv` (f50) |
| 365 (precio techo) | 2030 «55.8 k€/yr»; tercero «17.7 k€/yr» | **75.5**; **21.4** | B8, B15 |
| 365 | 2050 «33.3 €/MWh» | **46.4 €/MWh** (81.7 k€/yr) | B8 (`precio_corte.csv`) |
| 365 | «lowers the ceiling by 20\% in 2030 (from 70.0 k€/yr) and by 29\% in 2050 (from 46.9 €/MWh)» | **by 16\% in 2030 (from 89.6 k€/yr) and by 23\% in 2050 (from 60.1 €/MWh)** | `precio_corte.csv` |
| 365 | £14 000–174 000 (ENWL) | = | — |
| 386 (tab:4, 2030) | «adds 55.9 k€/yr» | **72.9 k€/yr** (con las pérdidas del cliente) | B11 |
| 386 | «battery then costs 82.0 k€/yr, above the ceiling of 55.8» | battery **85.6** k€/yr, por encima del techo de **75.5** | B11 / B8 |
| 386 | «hybrid costs 130.7 k€/yr, against 103.6» | **165.4 against 147.5** (los dos con las pérdidas del cliente) | B11 |
| 386 | «its cost is already 4.5 times that of reinforcement» (firme 1 MW) | **quitar la cifra** (no convergido; B12, Tabla S3) | B12 |
| 388 (tab:4, 2050) | «adds 28–105 k€/yr, against a saving of 14.6 k€/yr … more than 584 MWh/yr … cancels the saving» | **28–105 k€/yr, against a saving of 37.7 k€/yr: more than 1508 MWh/yr cancels it**; el de 0,5 MW flexible (+1132 MWh) ya no lo cancela | Tabla 3, tab:4 |
| 388 | techo «from 33.3 to 20.2, 16.1 and 9.8 €/MWh» | **from 46.4 to** criterio mixto 28.3 / 22.4 / 13.7 o criterio propio 26.7 / 20.1 / 12.3 €/MWh (ver la nota de tab:4) | B8, `mejoras.csv` |
| 411 (§4.4) | «costs without the change in losses» | pasar a la base con pérdidas (B14) o mantener: decidir | B14 |
| 411 | B = 25: «50.0 k€/yr» | **64.0** (sin pérdidas) / **62.8** (con pérdidas) | B14 |
| 411 | B = 50 2050: «186.6 against 212.7» | **226.7 against 272.5** (sin pérdidas) / **198.3 against 221.7** (con pérdidas) | B14, `precio_corte.csv` (derivado, ver nota) |
| 411 | techo «from 33.3 to 27.1 €/MWh» | **from 46.4 to 38.3** (sin pérdidas: 60.1 → 51.1) | `precio_corte.py` |
| 411 | VE libre «42\% more (169.9 k€/yr)» | 42\% = (**217.6**, sin pérdidas) | `resumen_sensibilidades` |
| 411 | margen en todos los elementos +4\%; C/I +60\% +3\% | = (266,3 / 256,1; 318,9 / 308,9) | `resumen_sensibilidades` |
| 411 | «At 50 €/MWh … reinforcement is the cheaper plan in 2050» | cierto solo **con pérdidas** (techo 46,4 < 50); sin pérdidas el híbrido sigue ganando (291,1 frente a 308,9) → coherente si §4.4 pasa a la base con pérdidas | B14, `resumen_flex` |
| 419 (§5.1) | «cheaper only below 33.3 €/MWh» | **46.4 €/MWh** | B8 |
| 449 (conclusión 1) | «costs 28\% less»; «2.4 times» | **33\%**; **1.9 times** | Tabla 3 |
| 449 (conclusión 2) | «infeasible at any size»; «by 8\%»; «33.3 €/MWh» | frase de B1; **15\%**; **46.4 €/MWh** | B1, Tabla 3, B8 |
| 451 (conclusión 3) | «lowers the ceiling price by 20–29\%, to 55.8 k€/yr … and 33.3 €/MWh» | **16–23\%**, **75.5 k€/yr** y **46.4 €/MWh** | B8 |
| 451 (conclusión 4) | «re-optimised with a single new customer of 0.5–1 MW, they become more expensive than reinforcement» | **cambia** como en el resumen (excepción: 0,5 MW flexible en 2050) | tab:4 |

**Nota 46,4 frente a 46,5:** `precio_corte.csv`, calculado con todos los decimales, da 46,4 €/MWh (81,7 k€/año / 1758 MWh). Usar 46,4 en todo el texto. Revisar la referencia 46,5 de `b14_b8_costes.py` y de `coherencia.py`.

**tab:4 de 2050 (criterio de pérdidas, a decidir con Txisko):**
- Las cifras actuales (245,5 / 264,3 / 322,3) aplican la Δ pérdidas del caso base (−29,9). Con la Δ pérdidas propia de cada caso, como en 2030, salen 249,9 / 272,8 / 330,6 (`mejoras.csv`). La línea 388 cambia así:
  - criterio mixto: «adds 28–105 k€/yr», techos 28,3 / 22,4 / 13,7 €/MWh, «more than 1508 MWh/yr»;
  - criterio propio, el recomendado por coherencia con 2030: «adds 33–113 k€/yr», techos **26,7 / 20,1 / 12,3 €/MWh** ((254,9 − 203,2 − Δp) / Q).
- En los dos casos, 0,5 MW flexible sigue más barato que el refuerzo (249,9 < 254,9), así que el cambio del resumen y de la conclusión 4 se mantiene.

**Nota B = 50 (2050):**
- El híbrido con B = 50 no tiene fila de coste en `perdidas_sensibilidades.csv`; su coste se deduce del techo de `precio_corte.csv`.
- Red sin flexibilidad = refuerzo − techo × Q = 272,48 − 89,6 = 182,9 k€/año. Con pérdidas sale lo mismo: 221,68 − 67,2 + 28,38 = 182,9.
- Flexibilidad a 25 €/MWh: 1754 MWh × 25 €/MWh = 43,9 k€/año.
- Híbrido = 182,9 + 43,9 = **226,7** sin pérdidas; 226,7 − 28,4 = **198,3** con pérdidas.

**Comprobación del 46,4:** `coherencia.py` y `b14_b8_costes.py` comparan con 46,5 ± 0,06, así que el valor real (≈ 46,44) pasa. No hace falta tocar código; el texto lleva 46,4.


### Textos de sustitución para la Fase 5 (frases cuyo mensaje cambia, € de 2025)

Complementa la guía de cifras.
- Los textos en inglés están listos para pegar en Overleaf.
- [B1] = poner la frase de B1 (sección B1 de este fichero).
- [TXISKO] = depende de una decisión pendiente.

**Resumen (línea 34), desde «In 2030, reinforcing…» hasta el final**
> In 2030, reinforcing one transformer and adding a 0.24 MW / 0.48 MWh battery is 33\% cheaper than full reinforcement. In 2050, congestion becomes energy-driven: [B1], and only transformer reinforcement plus 1758 MWh/yr of demand reduction undercuts reinforcement (\ensuremath{-}15\%), provided that flexibility costs less than 46 \euro{}/MWh. Under the new Spanish pattern-based flexible access, hosting capacity for new demand rises up to 3.2-fold where a transformer binds. The cheaper hybrid plans, however, consume the capacity downstream of the relieved lines: re-optimised with a single new customer of 0.5–1 MW, they lose their advantage over reinforcement, except for a 0.5 MW flexible customer in 2050, which keeps a margin of about 2\%.

- «about 2%» con el criterio propio de pérdidas (249,9 frente a 254,9). Con el criterio mixto sería «about 4%» (245,5). [TXISKO]

**Línea 357 (2030), primera y tercera frases**
> In 2030, a battery alone costs 1.9 times as much as reinforcement.

> Operated for arbitrage by a third party, the battery grows and moves to the substation busbar. Its arbitrage revenue (241.5 k\euro{}/yr) brings its net cost to 115.5 k\euro{}/yr, 16\% below reinforcement, but this revenue rests on perfect price foresight: the plan stops beating reinforcement if it captures less than 91\% of it.

> … which a 0.24 MW / 0.48 MWh battery at bus 10 resolves for 92.5 k\euro{}/yr, 33\% less than reinforcement.

**Línea 359 (2050)**
> At 25 \euro{}/MWh this hybrid costs 217.2 k\euro{}/yr, 15\% less than reinforcement.

- Hay que revisar la frase siguiente («The advantage is smaller than in 2030…»): ahora es 15 % frente a 33 %, así que sigue siendo cierta.

**Línea 365 (precio techo)**
> In 2030 the avoided work is the reinforcement of lines 1-2 and 2-3, and the ceiling price is 75.5 k\euro{}/yr for the battery service. A third-party battery that stacks arbitrage covers its own cost with 21.4 k\euro{}/yr, so a wide negotiation window exists. […ENWL igual…] In 2050 the avoided work is the reinforcement of lines 1-2, 2-3 and 3-8, and the ceiling price is 46.4 \euro{}/MWh of reduction. Including losses lowers the ceiling by 16\% in 2030 (from 89.6 k\euro{}/yr) and by 23\% in 2050 (from 60.1 \euro{}/MWh), so ignoring them would overvalue flexibility.

**Línea 386 (tab:4, 2030)**
> In 2030, a 1 MW flexible customer at bus 10 requires the battery to grow from 0.24 MW / 0.48 MWh to 0.70 MW / 2.81 MWh, which adds 72.9 k\euro{}/yr, including the losses caused by the customer. The battery then costs 85.6 k\euro{}/yr, above the ceiling price of 75.5 k\euro{}/yr, and the hybrid costs 165.4 k\euro{}/yr, against 147.5 k\euro{}/yr for reinforcement, which connects the customer without further works. A firm customer of the same power needs at least 4.0 MW / 16.0 MWh; the iterations stall with the lines at 80.7--80.9\%, so this plan is not validated (Table S3).

- Se quita la cifra «4.5 times» (B12).

**Línea 388 (tab:4, 2050), con el criterio propio de pérdidas [TXISKO]**
> In 2050, the hybrid connects the customer by contracting more reduction from the existing customers, mainly at buses 8--11. At 25 \euro{}/MWh, including the losses caused by the customer, this adds 33--113 k\euro{}/yr, against a saving of 37.7 k\euro{}/yr without the customer. Only the 0.5 MW flexible customer keeps the hybrid cheaper than reinforcement (249.9 against 254.9 k\euro{}/yr); a 0.5 MW firm or a 1.4 MW flexible customer cancels the saving. The ceiling price falls from 46.4 \euro{}/MWh to 26.7, 20.1 and 12.3 \euro{}/MWh with a 0.5 MW flexible, a 0.5 MW firm and a 1.4 MW flexible customer, respectively.

- Con este criterio desaparece la última frase actual («These comparisons leave out the losses caused by the new customer…»), porque las pérdidas ya están incluidas.
- Si Txisko prefiere el criterio mixto, el texto sería: «adds 28--105 k\euro{}/yr … more than 1508 MWh/yr … 28.3, 22.4 and 13.7 \euro{}/MWh». En ese caso la última frase actual se mantiene.

**Conclusión 2 (línea 449)**
> Flexibility cannot replace reinforcement when congestion is sustained. In 2050, energy-shifting resources fail on up to 125 days per element, and [B1], as a simple daily energy test predicts before any optimisation. Only demand reduction combined with transformer reinforcement is cheaper than full reinforcement, by 15\%, and only while it costs less than 46.4 \euro{}/MWh, well below British tender prices. It requires customers able to cut 30--50\% of their demand in the critical hours; EV charging shift covers at most 31\% of the need.

- Hay que confirmar con las cifras de ENWL que 46 €/MWh sigue estando «well below British tender prices». [REF]
- El dato de «30–50 %» viene de los cálculos en € de 2015. El volumen de flexibilidad no depende del precio, pero conviene confirmarlo.

**Conclusión 3 (línea 451)**
> Network losses matter for the value of flexibility. Including them lowers the ceiling price by 16--23\%, to 75.5 k\euro{}/yr for the 2030 battery service and 46.4 \euro{}/MWh for the 2050 demand reduction.

**Conclusión 4 (línea 451)**: misma idea que el final del resumen (lose their advantage … except for a 0.5 MW flexible customer in 2050).


### M1 — Tamaño de la batería del híbrido de 2030 y margen de linealización (respuesta a una pregunta previsible del revisor)

**Hechos:**
- **Medido con `scripts/revision/lin_vs_ac_2030.py`** (commit 23e89e7), en las 6 h con congestión de 2030 (14, 15, 16 y 20 de enero, a las 20–21 h):
  - la restricción activa es la de la línea 2-3;
  - lineal − AC = 0,05–0,09 puntos, y ≤ 0,14 en la línea 1-2, siempre del lado conservador.
- **Con δ_e = 2,5 puntos** (escenario base, línea 183 del manuscrito), el límite lineal es del 77,5 %. La batería sale de 0,24 MW / 0,48 MWh y deja las líneas en el 77,4 % AC.
- **Sin margen** (`results/2030/sensibilidades/baterias_hibrido_2030_anual_sin_margen`, ya calculado), la batería sale de **0,11 MW / 0,16 MWh**. Converge en 1 iteración, con un AC máximo del 79,999 % y 0 violaciones.
- **Lectura:** en el híbrido de 2030 es el margen, no el error de linealización, lo que duplica la batería. El margen de 2,5 puntos se fijó por el error observado con baterías grandes (batería sola, del orden de 3 MW, ~2 puntos). Con 0,24 MW, el error es 30 veces menor.
- **Coste** (`scripts/revision/m1_coste_sin_margen.py`, con las fórmulas de `cost_table`): sin margen, el híbrido cuesta **84,2 k€/año (−39 % frente al refuerzo)**, frente a 92,5 (−33 %). Δ batería −8,28, Δ degradación −0,02 y Δ pérdidas +0,01 k€/año. El techo de 2030 (75,5 k€/año) no cambia.

**Texto propuesto (línea 183, después de «The margin is applied identically to every alternative.»):**
> The margin is conservative where the flexibility needed is small. In the 2030 hybrid plan the linear model overestimates the loading of the binding line by less than 0.15 points in the six congested hours, so the margin, not the linearisation error, sets the battery size: without it, the battery falls to 0.11 MW / 0.16 MWh and the AC loading peaks at 80.0\%. The margin was kept so that all plans are compared under the same criterion.

**Opcional (§4.4, sensibilidades):**
> Without the linearisation margin, the 2030 hybrid needs a 0.11 MW / 0.16 MWh battery and its cost falls to 84.2 k\euro{}/yr (39\% below reinforcement, against 33\% with the margin).



### M2 — Frases de refuerzo que vienen del Artículo 2 (candidatas: antes de usarlas, comprobar las cifras con `results/articulo2/`)

- **§4.2 o discusión, sobre la congestión de 2030:**
> In 2030 the residual congestion after reinforcing transformer 0-1 lasts only six hours per year (winter weekday evenings), so the ceiling price of 75.5 k\euro{}/yr is worth about 216 \euro{} per kWh of service: flexibility is valued by the work it avoids, not by the energy it shifts.
- **Sobre el apilamiento del arbitraje** (cifras del LP del Art. 2, con la batería de B):
> Providing the network service costs the third party about 0.03 k\euro{}/yr of foregone arbitrage (0.15\% of its net cost), because congestion hours coincide with evening price peaks. Arbitrage alone, however, covers only 8.3 of the 29.6 k\euro{}/yr of capital and O\&M, so without the DSO payment the battery would not be built.
- **Comprobación cruzada:** 8,3 k€/año = 13,56 de arbitraje − 5,22 de degradación (`costes.csv`, `baterias_hibrido_arbitraje`). Cuadra con el Artículo 1.

### M3 — Sensibilidad al coste fijo del emplazamiento (aritmética sobre `costes.csv`, sin MILP)

**Supuestos:**
- Posición de MT de 125 556 € (€ de 2025) × (FRC15 0,1069 + O&M 0,025) = **16,56 k€/año por emplazamiento**.
- Se resta (1 − f) × n.º de emplazamientos × 16,56 al coste anual, manteniendo el diseño fijo.
- Con un coste fijo menor, el MILP podría elegir otro diseño, que solo podría salir más barato. Por eso las cifras de f < 1 son un límite superior del coste.
- El refuerzo y el techo de 75,5 k€/año no cambian.

| Plan 2030 (k€/año; frente al refuerzo 137,3) | f = 100 % | f = 50 % | f = 0 % |
|---|---|---|---|
| Híbrido (1 emplazamiento) | 92.5 (−33 %) | 84.2 (−39 %) | 75.9 (−45 %) |
| Híbrido con arbitraje, neto | 83.2 (−39 %) | 74.9 (−45 %) | 66.7 (−51 %) |
| Batería sola (1 emplazamiento) | 255.7 (+86 %) | 247.5 (+80 %) | 239.2 (+74 %) |
| Batería con arbitraje, neto (2 emplazamientos) | 115.5 (−16 %) | 99.0 (−28 %) | 82.4 (−40 %) |

**Lectura:**
- El coste fijo del emplazamiento juega **en contra** de la flexibilidad. Suponer el 100 % es conservador y el orden entre alternativas no cambia.
- Sí cambia el margen: si la batería se conectara a una posición que ya existe, el híbrido ahorraría un 45 %.
- Lo que más se mueve es el arbitraje, porque usa 2 emplazamientos. Esto se suma a su dependencia del año de precios (B13).

**Texto propuesto (§4.4):**
> The fixed cost of the MV bay (126 k\euro{} per site, 16.6 k\euro{}/yr) is a large share of the cost of the small 2030 battery. Halving it, or removing it where an existing bay can be used, lowers the cost of the hybrid to 84.2 and 75.9 k\euro{}/yr (39\% and 45\% below reinforcement), so the base case is conservative for flexibility.


### B13 — Robustez frente al año de datos y a la semilla del VE (€ de 2025)

**Qué se ha hecho:**
- `a24`: carga (REE), precio (OMIE) e irradiancia (Euskalmet) de 2024, con el 29-02 quitado y la irradiancia reubicada en las posiciones horarias de 2025.
- `s1` y `s2`: perfiles del VE con las semillas Monte Carlo 1 y 2; el artículo usa la 42.
- Para cada variante: repotenciación + 4 MILP + `comparacion --sufijo _anual_<tag>`.
- Lote `scripts/revision/b13_lote.sh`, 0 fallos, terminado el 16-11 a las 18:00.
- Resultados en `results/comparacion_anual_{a24,s1,s2}/costes.csv`.

**Resultados (k€/año):**

| Alternativa | Base 2025 (semilla 42) | a24 | s1 | s2 |
|---|---|---|---|---|
| 2030 refuerzo | 137.3 | 139.0 | 137.3 | 137.3 |
| 2030 batería sola | 255.7 (nudo 10, 2.9 MW / 9.5 MWh) | 260.5 (**nudo 5**, 2.7 MW / 9.8 MWh) | 254.8 (nudo 10) | 254.4 (nudo 10) |
| 2030 batería con arbitraje, bruto / neto | 357.0 / **115.5** | 348.3 / **188.1** | 355.7 / 115.2 | 355.2 / 115.0 |
| 2030 híbrido | 92.5 (−33 %; 0.24 MW / 0.48 MWh) | 93.0 (−33 %; 0.25 / 0.50) | 92.4 (−33 %) | 92.7 (−33 %; 0.24 / 0.49) |
| 2050 refuerzo | 254.9 | 261.0 | 255.0 | 255.0 |
| 2050 híbrido flex | 217.2 (−15 %; 1758 MWh) | 215.6 (−17 %; 1476 MWh) | 217.3 (−15 %; 1757 MWh) | 217.2 (−15 %; 1751 MWh) |
| 2050 precio techo (€/MWh, con pérdidas) | 46.4 | 55.7 | 46.5 | 46.6 |

- El precio techo se calcula como (refuerzo − (híbrido − coste de la flexibilidad)) / Q.
- Los diseños del refuerzo son iguales en todas las variantes.
- Sin actuar: 86 / 92 / 85 elemento-hora en 2030 y 10424 / 9460 / 10449 en 2050.

**Lectura:**
1. **Semilla del VE (s1 y s2):** efecto despreciable. Todos los costes varían menos del 0,7 % (el máximo, −0,5 %, es el de la batería sola con s2), los diseños son los mismos y el precio techo de 2050 queda en 46,4–46,6 €/MWh.
2. **Año 2024:**
   - El refuerzo y el híbrido de 2030 varían menos del 1,5 %, con el mismo diseño, y el ahorro del híbrido se mantiene en el −33 %.
   - En 2050 el híbrido necesita un 16 % menos de flexibilidad y el ahorro sube al −17 %. El precio techo sube a 55,7 €/MWh, así que la conclusión de 2050 es conservadora con los datos de 2025.
3. **Arbitraje:**
   - Es lo único que cambia el mensaje. Con los precios de 2024, el ingreso por arbitraje baja de 241,5 a 160,2 k€/año (el 66 % del de 2025).
   - El coste neto pasa a 188,1 k€/año, un 35 % por encima del refuerzo.
   - Esto confirma el umbral de captura del 91 %: el resultado del arbitraje depende del año de precios y no es robusto.
4. **Ubicación de la batería sola en 2030:** pasa del nudo 10 al nudo 5 con datos de 2024. El coste varía poco (+1,9 %).

**Texto propuesto (§4.4, sensibilidades; o material suplementario, Table S-B13):**
> The results are robust to the data year and to the stochastic EV profiles. With 2024 demand, solar and price data, the costs of reinforcement and of the 2030 hybrid change by less than 1.5\% and their designs are unchanged; the 2030 hybrid remains 33\% cheaper than reinforcement. In 2050 the hybrid needs 16\% less demand reduction (1476 MWh/yr), its saving rises to 17\% and its ceiling price to 55.7 \euro{}/MWh, so the 2025 figures are conservative. Two further Monte Carlo seeds for the EV profiles change every cost by less than 0.7\%. The exception is arbitrage: with 2024 prices its revenue falls to 160.2 k\euro{}/yr, two thirds of the 2025 value, and the net cost of the arbitrage battery rises to 188.1 k\euro{}/yr, 35\% above reinforcement. This confirms that the arbitrage case rests on the price year as well as on perfect foresight.

- Para Txisko: el resultado del arbitraje refuerza la decisión de presentarlo como un caso con condiciones (umbral del 91 %), no como una alternativa.

**M3, actualización (16-11, re-optimización `*_2030_anual_sitio0`, `scripts/revision/m3_lote.sh`):** con coste fijo del emplazamiento 0, el MILP elige **el mismo diseño**.
- Híbrido: 0,236 MW / 0,484 MWh en el nudo 10.
- Arbitraje: nudo 1 con 3,22 MW / 8,48 MWh y nudo 5 con 0,16 MW / 0,58 MWh.

Las cifras de la tabla M3 son, por tanto, **exactas** para el híbrido (75,9 k€/año, −45 %) y para el arbitraje (82,4 k€/año neto, −40 %). La batería sola no se ha re-optimizado y sus cifras siguen siendo una cota. El tamaño de la batería lo fija la red (y el margen, M1), no el coste del emplazamiento. En el texto propuesto de M3 se puede añadir: «re-optimising with a zero site cost leaves the battery design unchanged».


### B6 (rehecho con la poda) — trayectoria 2026–2050 con flexibilidad realista

**Cambios en `scripts/revision/b6_van.py`** (parche de la poda, 17-11):
- **Poda:** las líneas salen de los `acciones.csv` podados, así que la 3-8 no se refuerza nunca.
- **Interacción:** con la 2-3 reforzada, la carga de la 1-2 se escala por F12, la relación AC entre refuerzo y sin actuar: 0,967 en 2030 y 0,959 en 2050.
- **Pérdidas** del refuerzo podado, sacadas de `comparacion_anual`.
- **Estrategias nuevas:**
  - (e): flexibilidad limitada al 14 % de la demanda de cada nudo y hora, la cota optimista del potencial social;
  - (e7): igual, con el 7 % del caso central.
  - Las dos sin tolerancia en la comprobación horaria. La (d) conserva la tolerancia de 0,1 MW.
- Resultados antiguos en `results/revision/PODA/antes/B6`.

**Resultados** (VAN 2026–2050, k€):

| Estrategia | Antes | Ahora | Frente a (b) | Año en que se refuerza la 2-3 |
|---|---|---|---|---|
| (a) reforzar ya | 3663.5 | 3503.5 | +28 % | 2026 |
| (b) por etapas | 2758.7 | **2740.0** | — | 2029 (disparo); la 1-2, más tarde |
| (c) batería y luego refuerzo | 2860.8 (Y = 2033) | 2871.6 | +5 % | 2030 |
| (d) flexibilidad sin tope (cota) | 2120.9 | 2115.4 | **−23 %** | después de 2050 |
| (e) flexibilidad social, 14 % | — | **2470.9** | **−10 %** | **2035** |
| (e7) flexibilidad social, 7 % | — | **2702.9** | **−1 %** | **2030** |

**Otros datos:**
- Disparos: las líneas en 2029 y los trafos en 2034 y 2036.
- Flexibilidad social disponible en punta: 0,54 MW en 2030 y 0,90 MW en 2050 (cota del 14 %).
- La batería mínima de 2030 por sequent-peak sale de 0,29 MW, frente a los 0,24 del MILP. Es conservadora: las series `sin_actuar` llevan el trafo sin reforzar, con la 2-3 al 83,0 % frente al 82,3 %.

**Lectura:**
- Con flexibilidad sin límite, la (d) aplazaría las líneas más allá de 2050, con un VAN un 23 % menor. Ese es el valor del aplazamiento **si la flexibilidad existiera**.
- Con el potencial social, la 2-3 solo se aplaza hasta **2035 con la cota optimista** (VAN −10 %) y hasta **2030 con el caso central** (−1 %, un año).
- Coincide con el companion study (Artículo 2, `claude/nota_art1_trayectoria_b6_2026-11-17.md`). Allí sale 2030–2031, con fiabilidad del proveedor y ofertas por categoría.
- La batería de un tercero ya no compensa como puente (+5 %).

**Texto propuesto** (§4.x, trayectoria; sustituye la frase de la estrategia (d)):
> Over 2026--2050, staged reinforcement has a present cost of 2.74 M\euro{}. Unlimited demand reduction at 25 \euro{}/MWh would defer the line works beyond 2050 and cut the present cost by 23\%. This is the value of deferral if the flexibility existed, not a plan the DSO can rely on. With demand reduction limited to the socially available potential (Section~\ref{sec:4-2}), line 2-3 can only be deferred to 2035 under an optimistic 14\% bound (present cost $-$10\%) and to 2030, one year after it first overloads, under the central 7\% estimate ($-$1\%), in line with a companion study that adds provider reliability~[REF companion]. A third-party battery used as a bridge does not pay off ($+$5\%).

- Las líneas de la tabla de B6 del manuscrito (si la hay) se sustituyen por esta tabla.
- En la conclusión que habla del aplazamiento, cambiar «defers the lines to 2050» por la frase de las estrategias (d) y (e).


### B3b — Volumen de reducción de demanda en 2050 frente al potencial social

**Hechos:**
- **Tope del escenario `flex_hibrido_2050_anual_p25`:**
  - `max_mw: 2.0` por nudo y hora, en los nudos 3–11. Es un supuesto sin fuente (el YAML dice «hipótesis, pendiente del tutor»).
  - `max_share_of_load: 1.0`: la reducción puede llegar al 100 % de la demanda del nudo.
  - En la práctica el volumen no tiene tope.
- **Necesidad:** punta de 2,63 MW (1758 MWh/año). Es el **52 %** de la demanda aguas abajo de las líneas 1-2 y 2-3 en punta (≈ 5,0 MW a las 20 h del 15-01: residencial 3,39, C/I 0,72 y recarga libre del VE 0,89).
- **Potencial social** (nota `claude/nota_art1_flexibilidad_2050_volumen_2026-11-17.md`):
  - comercial ≈ 11 % (Gils 2014, Tabla 6 × Gils 2016, Tabla 6);
  - residencial ≈ 5 % [provisional: confirmar la fuente];
  - participación del VE: 10 % en un programa real y 51 % en la encuesta (Hu et al. 2025).
  - Total: **≈ 0,70 MW (14 %)** en la cota optimista y **≈ 0,34 MW (7 %)** con el VE central. Ni con todo el VE y el potencial teórico comercial se llega a 2,6 MW (≈ 1,4 MW).
- **Sensibilidad b′** (`flex_hibrido_2050_anual_p25_cabecera_s14`; cabecera y trafos reforzados, flexibilidad ≤ 14 %): sale **0 MWh de flexibilidad, 0 violaciones y una carga máxima del 79,97 %**.
  - La línea 3-8 no hace falta ni con flexibilidad ni sin ella.
  - Esto llevó a la **poda del refuerzo** (`claude/nota_poda_refuerzo_2026-11-17.md`), con el refuerzo de 2050 en 240,5 k€/año, sin la 3-8.
  - La primera prueba, sobre la red B50 con el trafo 0-12 a 40 MVA, se conserva en `…_red_B50_trafo40`.
- **Por tanto, el valor de la flexibilidad en 2050 está en evitar las líneas 1-2 y 2-3.**
  - Eso exige 2,63 MW de reducción en punta.
  - El potencial social da como mucho 0,9 MW en punta (cota del 14 %, B6) y ≈ 0,35–0,7 MW en el caso central.
  - **Con flexibilidad realista, el plan de 2050 es el refuerzo** (240,5 k€/año). No hace falta otro MILP: no cabe por aritmética.
- **B6** (rehecho, commit 296bf45): con el potencial social, la 2-3 se aplaza hasta 2035 (14 %) o hasta 2030 (7 %). La estrategia (d), sin tope, queda como cota.

**Bibliografía que hay que añadir** (claves propuestas; comprobar los datos completos en `bibliografia/articulos/`):
- `Gils2014` (*Energy* 67);
- `Gils2016` (*Applied Energy* 162);
- `Hu2025` (*Environ. Res. Lett.* 20, 124067).

**Texto propuesto:**

1. **Metodología** (donde se define la reducción de demanda, junto a la Ec. del coste de la flexibilidad):
> Demand reduction is bounded only by the bus demand and by 2 MW per bus and hour; no participation limit is imposed. The optimal volume is therefore the one the network needs, and the results measure the value of flexibility, not its availability. Section~\ref{sec:4-2} compares that volume with the potential reported in the literature.

2. **Resultados 2050** (línea 359, después de «…mainly at buses 11 (845 MWh) and 10 (698 MWh).»):
> This volume is optimistic. The 2.63 MW peak is 52\% of the demand downstream of lines 1-2 and 2-3 at the critical hour (about 5.0 MW, of which 0.9 MW is uncontrolled EV charging), whereas the socially acceptable potential reported in the literature is about 14\% of that demand: 11\% of commercial load~\cite{Gils2014,Gils2016}, 5\% of residential load [REF] and half of EV charging under survey-based participation~\cite{Hu2025}, or about 7\% with the 10\% participation observed in a real programme. The 2050 hybrid should thus be read as an upper bound on the value of demand reduction rather than as a plan the DSO can count on. With demand reduction limited to 14\% of each bus's demand (at most 0.9 MW at the peak), the head lines cannot be relieved, and reinforcement (240.5 k\euro{}/yr) remains the 2050 plan.

3. **Conclusión 2** (línea 449), en lugar de «It requires customers able to cut 30--50\% of their demand in the critical hours»:
> It requires customers able to cut 30--50\% of their demand in the critical hours, about four times the potential that the literature finds available (7--14\%), so it is an upper bound on what flexibility is worth, not a forecast of what it can deliver.

- Comprobar que el «30–50 %» de la conclusión cuadra con el 52 % agregado. El 30–50 % es por cliente en los nudos 10–11; el 52 % es el agregado aguas abajo.
- Las cifras de 2050 de este texto ya incluyen la poda: el refuerzo cuesta 240,5 y el híbrido sale un 10 % más barato.


### B9b — Cinco trabajos más para el estado del arte y la discusión (propuestos por el chat del Artículo 2, leídos el 17-11)

- Los PDF los subió el usuario a este chat.
- **Ninguno está en el `.bib`.** El `Martinez2024` que ya se cita es *J. Energy Storage* 100, 113404 (baterías distribuidas); el de abajo es otro artículo del mismo grupo.
- Las filas usan columnas genéricas. Hay que adaptarlas a las de la tabla B9 al pasarlas a Overleaf.

| Clave | Red | Recurso y método | Hallazgo útil para nosotros |
|---|---|---|---|
| `Martinez2024b` | MT real de i-DE, 500 nudos (datos confidenciales) | Flexibilidad explícita comprada en mercado frente a refuerzos candidatos; PSO binario (inversión) + LP (compra de flexibilidad por nudo); escenario de demanda punta | Planes que combinan flexibilidad y refuerzo. **Umbral de 71 €/kW·año** a partir del cual conviene reforzar. La flexibilidad disponible se barre entre el 0 y el 50 % de la demanda de cada nudo. Coste de referencia de 41 €/MWh × 57 h (licitaciones británicas). |
| `Valarezo2025` | Red de distribución de prueba, días representativos | Co-optimización de inversión, **reconfiguración** y flexibilidad de terceros (CAPEX + OPEX) | Con crecimiento moderado **basta la reconfiguración**. Con más flexibilidad disponible se aplaza o sustituye el refuerzo. La reconfiguración cambia qué proveedores pueden prestar el servicio (elegibilidad geográfica). |
| `Lustenberger2024` | Distribución con cargas flexibles (VE) | Herramienta de la distribuidora: coste plurianual de los servicios de limitación de capacidad con realimentación de precios de un mercado local de flexibilidad, con incertidumbre | **El coste crece rápido con el número de cargas flexibles; por encima de un umbral conviene reforzar.** |
| `Messias2025` | Marco general (E-REDES, Portugal) | Planificación con flexibilidad como «capacidad virtual»; **valor contrafactual** (refuerzo evitado) para los mercados de flexibilidad | Respalda la definición de nuestro precio techo (Ec. 8) como valor contrafactual. El servicio de alivio no es lineal con la capacidad nodal de los recursos. |
| `vanderHolst2024` | BT neerlandesa con FV y VE | Contratos de limitación de capacidad y de redespacho de los códigos de red neerlandeses; presupuesto de la distribuidora; SOCP binivel | Combinar los dos contratos es lo más barato. Si los parámetros del contrato están mal elegidos, los precios del mercado diario e intradiario pueden impedir gestionar la congestión. Es análogo al acceso flexible por patrones español. |

**Entradas del `.bib`** (comprobar el formato con el resto):
```bibtex
@article{Martinez2024b,
  author  = {Mart\'inez, Miguel and Mateo, Carlos and G\'omez, Tom\'as and Alonso, Beatriz and Fr\'ias, Pablo},
  title   = {A hybrid particle swarm optimization approach for explicit flexibility procurement in distribution network planning},
  journal = {International Journal of Electrical Power \& Energy Systems}, volume = {161}, pages = {110215}, year = {2024},
  doi     = {10.1016/j.ijepes.2024.110215}}
@article{Valarezo2025,
  author  = {Valarezo, Orlando and G\'omez, Tom\'as and Chaves-\'Avila, Jos\'e Pablo and Alcarruz, Cristian and Mancarella, Pierluigi},
  title   = {Co-optimizing network investment, reconfiguration, and third-party flexibility for congestion management in active distribution networks},
  journal = {International Journal of Electrical Power \& Energy Systems}, volume = {172}, pages = {111094}, year = {2025},
  doi     = {10.1016/j.ijepes.2025.111094}}
@article{Lustenberger2024,
  author  = {Lustenberger, Michael and Bellizio, Federica and Cai, Hanmin and Heer, Philipp and Ziras, Charalampos},
  title   = {Introducing price feedback of local flexibility markets into distribution network planning},
  journal = {Electric Power Systems Research}, volume = {236}, pages = {110686}, year = {2024},
  doi     = {10.1016/j.epsr.2024.110686}}
@article{Messias2025,
  author  = {Messias, Ricardo and Carvalho, Pedro M. S. and Sousa, Jorge},
  title   = {Hybrid distribution network planning to incorporate virtual capacity from distributed flexibility resources},
  journal = {Utilities Policy}, volume = {93}, pages = {101892}, year = {2025},
  doi     = {10.1016/j.jup.2025.101892}}
@article{vanderHolst2024,
  author  = {van der Holst, Bart and Verhoeven, Gijs and Nguyen, Phuong H. and Morren, Johan and Kok, Koen},
  title   = {The activation of congestion service contracts for budget-constrained congestion management},
  journal = {Electric Power Systems Research}, volume = {235}, pages = {110664}, year = {2024},
  doi     = {10.1016/j.epsr.2024.110664}}
```

**Texto propuesto:**

1. **Estado del arte** (después de la frase de `Martinez2024`, línea 94):
> The same group later treated market-based flexibility as an explicit alternative to candidate reinforcements on a real 500-bus Spanish MV network and found a cost threshold of 71 \euro{}/kW$\cdot$yr above which reinforcement is preferred~\cite{Martinez2024b}. Valarezo et al.~\cite{Valarezo2025} add network reconfiguration and show that it alone may suffice under moderate growth, while Lustenberger et al.~\cite{Lustenberger2024} find that the cost of capacity-limitation services rises quickly with the number of flexible loads, so that reinforcement becomes preferable beyond a threshold. Messias et al.~\cite{Messias2025} value flexibility counterfactually, as the network capacity it replaces, and van der Holst et al.~\cite{vanderHolst2024} formalise the capacity-restriction contracts of the Dutch grid codes.

   [Verificar la frase de la brecha que viene después: ninguno de estos trabajos valida en AC las 8760 h ni separa la congestión de punta de la de energía con un test diario. Comprobar que es cierto para Valarezo, que usa días representativos.]

2. **Discusión del precio techo** (§4.3 o §5):
> Expressed per unit of peak relief, our ceiling prices are about 195 \euro{}/kW$\cdot$yr for the 2030 battery service (46.1 k\euro{}/yr for 0.24 MW) and 26 \euro{}/kW$\cdot$yr for the 2050 demand reduction (67.2 k\euro{}/yr for 2.63 MW), bracketing the 71 \euro{}/kW$\cdot$yr threshold found on a real Spanish network~\cite{Martinez2024b}. A short, localised congestion makes flexibility valuable per kW; a sustained one makes it cheap per kW but requires a volume that the customers cannot provide (Section~\ref{sec:4-2}), consistent with~\cite{Lustenberger2024}.

   - Cuentas: 46,1 / 0,236 = 195; 67,2 / 2,63 = 25,6. Las dos cifras del techo están en `precio_corte.csv`, ya con la poda.
   - Martínez barre la disponibilidad hasta el 50 % de la demanda de cada nudo. Nuestra necesidad de 2050 (52 % agregado) queda en el extremo de su barrido.

3. **Trabajo futuro** (§5 o conclusiones):
> Network reconfiguration, which may defer reinforcement under moderate growth~\cite{Valarezo2025} and which the CIGRE network allows through its tie switches (used here only for the N-1 check, Section~\ref{sec:B4}), is left for future work.

4. **Acceso flexible por patrones** (sección de capacidad de acogida, opcional):
> Pattern-based access is akin to the capacity-restriction contracts introduced in the Netherlands~\cite{vanderHolst2024}, whose effectiveness depends on how the contracted parameters are set.


## GUÍA DE CIFRAS v2 — con la poda del refuerzo (17-11-2026, € de 2025)

**Sustituye** a la «Guía de cifras del manuscrito» (16-11) y a los «Textos de sustitución» (16-11). Donde haya conflicto, las cifras de B13, M1, M3 y B14 de este fichero también quedan sustituidas por las de aquí.
- Todas las cifras están comprobadas con `coherencia.py` (45/45, commit 39e7fe3), salvo las marcadas [PENDIENTE].
- Las tablas 3 y 4 se sustituyen enteras por `results/revision/latex/tab{3,4}.tex`, regeneradas el 17-11. **Revisar la tab:4 de 2050:** ver [P-T4].
- Copia del manuscrito: `bibliografia/manuscrito/overleaf_2026-11-16/main.tex`.

### 0. Frases nuevas de metodología (poda), obligatorias
**Sección del refuerzo** (donde se describe la repotenciación, junto a la línea 290):
> Each iteration replaces every overloaded element at once. Because reinforcing a line changes the currents in the others, a final pruning step reverts each reinforced line, one at a time and from the most to the least expensive, and keeps the original line if the AC power flow still meets the 80\% limit over the whole year. The reinforcement plan is therefore minimal: in 2030 only line 2-3 and transformer 0-1 are reinforced, and in 2050 line 3-8 is not needed once the head lines are reinforced.

**Resultados o sensibilidades** (después de la Tabla 3, o en §4.4):
> The two pruned lines sit at the limit (line 1-2 at 79.8\% in 2030 and line 3-8 at 79.97\% in 2050). With the 2024 data or other EV profile seeds, line 3-8 is needed in 2050; reinforcement then costs 255.0--261.0 k\euro{}/yr and the saving of the hybrid plan rises to 15--17\%. The base-case figures are thus the conservative end for flexibility.

### 1. Tabla de cifras

| Línea | Dice ahora | Pasa a | Fuente |
|---|---|---|---|
| 34 (resumen) | «28\% cheaper» (2030) | **14\%** | Tabla 3 |
| 34 | «(−8\%)», «less than 33 €/MWh» | **−10\%**, **38 €/MWh** | Tabla 3, B8 |
| 34 | «storage-based plans are infeasible at any size» | frase de B1 | B1 |
| 34 | última frase (cliente de 0,5–1 MW) | ver §2, resumen [P-T4] | tab:4 |
| 290 | «98 k€ per site» | **126 k€** (€ de 2025) + frase del IPC | IPC |
| 290 | «which is conservative» | quitar; añadir la frase de la poda (§0) | poda |
| 357 | «2.4 times as much as reinforcement» | **2.4 times** (255,7 / 107,9). No cambia el número, pero ahora frente a 107,9 | Tabla 3 |
| 357 | «larger cables and transformer save 16.3 k€/yr» | **10.8 k€/yr** (2-3 + T0-1) | Tabla 3 |
| 357 | «net cost to within 5\% of reinforcement» | **cambia**: neto 115,5, **un 7\% por encima** del refuerzo **incluso con previsión perfecta**; 188,1 con los precios de 2024 | Tabla 3, B13 |
| 357 | «74.8 k€/yr, 28\% less» | **92.5 k€/yr, 14\% less** | Tabla 3 |
| 357 | «revenue (13.6 k€/yr)» | = | — |
| 359 | «172.6 k€/yr, 8\% less» | **217.2 k€/yr, 10\% less** | Tabla 3 |
| 359 | «reinforcing the lines saves 54.0 k€/yr in losses, against 29.9» | **52.3** frente a 29,9 | Tabla 3 |
| 359 | detrás de «…buses 11 (845 MWh) and 10 (698 MWh).» | añadir el texto 2 de B3b (volumen frente al potencial social) | B3b |
| 361 | f = 0,5 «(172.7 k€/yr)» | **217.2** | `mejoras.csv` |
| 365 | techo 2030 «55.8 k€/yr»; tercero «17.7» | **46.1 k€/yr**; **21.4** | B8 |
| 365 | 2050 «33.3 €/MWh» | **38.3 €/MWh** | B8 |
| 365 | «lowers the ceiling by 20\% (from 70.0) and 29\% (from 46.9)» | **by 16\% in 2030 (from 54.7 k€/yr) and by 25\% in 2050 (from 51.0 €/MWh)** | B8 |
| 365 | ENWL £14 000–174 000 | = (46,1 k€ cae dentro) | — |
| 386 | «adds 55.9 k€/yr» | **72.9** (con las pérdidas del cliente) | B11 |
| 386 | «battery then costs 82.0, above the ceiling of 55.8» | **85.6, above the ceiling of 46.1** | B11, B8 |
| 386 | «hybrid costs 130.7 against 103.6» | **165.4 against 147.5** | B11 |
| 386 | «4.5 times» (firme) | quitar (B12) | B12 |
| 388 | todo el párrafo de 2050 | [P-T4] | tab:4 |
| 411 | B = 25: «50.0 k€/yr» | **62.8** (con pérdidas). Con B = 10 sale ahora lo mismo: la poda quita la 2-3 | B14 |
| 411 | «In 2050, B = 50 removes line 3-8 … 186.6 against 212.7 … from 33.3 to 27.1» | **cambia**: con la poda la base ya no lleva la 3-8. B = 50 solo deja el T0-12 en 40 MVA: refuerzo 221.7 frente a 240.5; híbrido 198.3; el techo no cambia (38.3) | B14 |
| 411 | VE libre «42\% more (169.9)» | **85\% more (199.5 k€/yr, with losses)** | B14 |
| 411 | «margin to all elements raises the battery cost by 4\%» | = (266,3 / 256,1) | — |
| 411 | «C/I +60\% raises the reinforcement cost by 3\%» | **barely changes it (241.2 against 240.5, with losses)**: la carga extra también ahorra más pérdidas. Sin pérdidas, +9 % | B14 |
| 411 | «At 50 €/MWh … reinforcement is the cheaper plan in 2050» | = (techo 38,3 < 50; 261,2 frente a 240,5) | B8 |
| 419 | «cheaper only below 33.3 €/MWh» | **38.3 €/MWh** | B8 |
| 449 (concl. 1) | «28\%», «2.4 times» | **14\%**, **2.4 times** | Tabla 3 |
| 449 (concl. 2) | «by 8\%», «33.3 €/MWh», «30–50\%» | **10\%**, **38.3 €/MWh** + texto 3 de B3b | B3b |
| 451 (concl. 3) | «20–29\%, to 55.8 k€/yr … and 33.3 €/MWh» | **16–25\%, to 46.1 k€/yr … and 38.3 €/MWh** | B8 |
| 451 (concl. 4) | «become more expensive than reinforcement» | 2030: cierto desde 1 MW flexible (165,4 frente a 147,5); por debajo (0,25–0,5 MW flexibles) el híbrido sigue ganando (98–102 frente a 110–114); 2050: [P-T4] | B11 |

### 2. Entradas ya escritas que cambian con la poda
- **Arbitraje** (textos de sustitución, línea 357): **ya no hay umbral de captura**, porque no gana al refuerzo ni con el 100 %.
  > Operated for arbitrage by a third party, the battery grows and moves to the substation busbar; even with perfect price foresight its arbitrage revenue (241.5 k\euro{}/yr) leaves a net cost of 115.5 k\euro{}/yr, 7\% above reinforcement, and with 2024 prices the revenue falls to 160.2 k\euro{}/yr.
- **B13:**
  - 2030 robusto: el híbrido sale entre −14 y −15 % en todas las variantes.
  - 2050: ahorro de −10 % (base, sin 3-8) a −15 % (s1, s2) y −17 % (a24, con 3-8); techo de 38,3 a 55,7 €/MWh.
  - Hay que sustituir en el texto de B13 «todos los costes varían < 0,7 %» por «en 2030 < 1,5 %; en 2050 la variación la marca la necesidad de la línea 3-8 (±16 k€/año)».
- **M1:** sin margen, el híbrido cuesta 84,2 k€/año: **−22 %** frente a 107,9 (antes −39 %).
- **M3:**
  - coste fijo del emplazamiento 0: híbrido 75,9 (**−30 %**) y arbitraje neto 82,4 (**−24 %**);
  - con el 50 %: 84,2 (−22 %) y 99,0 (−8 %).
  - **Con el emplazamiento gratis, el arbitraje sí ganaría al refuerzo.**
- **M2:** «≈ 216 €/kWh» pasa a **≈ 132 €/kWh** (46,1 k€ / 0,35 MWh).
- **B9b, B3b y B6:** ya escritos con las cifras podadas.
- **B7c:** el híbrido sigue siendo el mejor. El margen mínimo frente a los subconjuntos es **27,0 %** en 2030 y **7,4 %** en 2050 (antes 23,8 y 4,8).
  - Hay que matizar el supuesto «radial»: *«the excess of an element barely changes when others are reinforced; the interaction between lines in series is captured by the pruning step»*.
- **B4:** N-1 de 2030 sin T0-1, con el T0-12 al **168,0 %** (antes 167,6); 2050 sin cambio (141,0 %).
- **B15** (unidades del techo): 2030 → 195 €/kW·año y 291 €/MWh descargado; 2050 → 25,5 €/kW·año.

### 3. Pendientes
- **[P-T4] tab:4 de 2050 y conclusión 4.** La referencia de refuerzo con el cliente nuevo de 2050 era el refuerzo completo (254,9), que conectaba al cliente sin más obras. Con la poda, el refuerzo sin cliente cuesta 240,5, y con un cliente de 0,5–1,4 MW en el nudo 10 es probable que la 3-8 vuelva a hacer falta.
  - Hacen falta 3 repotenciaciones de 2050 con cliente, como `b11_refuerzo.py` en 2030: unos 4 min cada una, sin MILP.
  - Con ellas se recalculan las filas de 2050 de la tab:4 (híbrido 249,9 / 272,8 / 330,6 con las pérdidas propias), el párrafo de la línea 388 y la conclusión 4.
- **B1** (frase de la infactibilidad del almacenamiento) en el resumen y en la conclusión 2.
- **[REF]:** 5 % residencial; companion study; claves `Gils2014`, `Gils2016` y `Hu2025`; las cinco de B9b.


### [P-T4] resuelto — tab:4 de 2050 con su referencia de refuerzo podada (17-11)

**Qué se ha hecho:**
- `scripts/revision/tab4_2050_refuerzo.py`: para cada cliente nuevo de la tab:4 de 2050, sin actuar 2050 + el cliente, repotenciación con poda y diagnóstico AC.
- Coste = anualidad + O&M + Δ pérdidas frente a sin actuar 2050, igual que la Tabla 3 y el criterio propio de pérdidas del híbrido.
- Resultados en `results/revision/B11/tab4_2050_refuerzo.csv`.

| Cliente (nudo 10) | Obras del refuerzo | Refuerzo (k€/año) | Híbrido re-optimizado | Híbrido frente a refuerzo | Techo (€/MWh) |
|---|---|---|---|---|---|
| ninguno | 1-2, 2-3, T0-1, T0-12 | 240.5 | 217.2 | −10 % | 38.3 |
| 0,5 MW flexible | 1-2, 2-3, T0-1, T0-12 | 248.0 | 249.9 | **+0,7 %** | 24.3 |
| 0,5 MW firme | **+ 3-8** | 257.4 | 272.8 | +6 % | 20.8 |
| 1,4 MW flexible | 1-2, 2-3, T0-1, T0-12 (mayor inversión: 302,8) | 250.5 | 330.6 | +32 % | 11.6 |

- El techo con cliente es (refuerzo − (híbrido − 25 €/MWh × Q)) / Q, con Q = 2890, 3642 y 5960 MWh/año.
- **Un solo cliente nuevo hace que el refuerzo cueste lo mismo o menos que el híbrido.** El refuerzo absorbe al cliente con poco coste extra (+7,5 a +16,9 k€/año). Al híbrido le cuesta 32,7–113,4 k€/año más de flexibilidad.
- **Cae el «hallazgo» del 16-11** (0,5 MW flexible seguía siendo más barato): con la poda, la referencia sin cliente es más baja y con el cliente queda en un empate técnico.
- El de 0,5 MW firme necesita la 3-8, por la carga nocturna aguas abajo de la 3-8.
- 2030 (B11, sin cambios con la poda): con 1 MW flexible, el híbrido cuesta 165,4 frente a 147,5. Con 0,25–0,5 MW flexibles el híbrido sigue ganando (98–102 frente a 110–114).

**Hay que revisar `results/revision/latex/tab4.tex`:** sus filas de 2050 tienen que comparar con el refuerzo **con el cliente** de esta tabla (248,0 / 257,4 / 250,5), no con 254,9 ni con 240,5. Si `tablas_latex.py` no lo hace, corregir las tres celdas a mano en Overleaf.

**Texto propuesto:**

1. **Línea 388** (sustituye todo el párrafo de 2050):
> In 2050, the hybrid connects the customer by contracting more reduction from the existing customers, mainly at buses 8--11, which adds 33--113 k\euro{}/yr at 25 \euro{}/MWh, including the losses caused by the customer. Reinforcement absorbs the same customer for 7--17 k\euro{}/yr (line 3-8 is needed again for a 0.5 MW firm customer). The saving of 23.3 k\euro{}/yr without the customer is lost in every case: the hybrid ties with reinforcement for a 0.5 MW flexible customer (249.9 against 248.0 k\euro{}/yr) and costs 6\% and 32\% more for a 0.5 MW firm and a 1.4 MW flexible customer. The ceiling price falls from 38.3 \euro{}/MWh to 24.3, 20.8 and 11.6 \euro{}/MWh, respectively.

2. **Resumen, última frase, y conclusión 4:**
> The cheaper hybrid plans, however, consume the capacity downstream of the relieved lines: re-optimised with a single new customer of 0.5--1 MW, they lose their advantage over reinforcement in both years, except for small flexible customers (up to 0.5 MW) in 2030.

- Con esto queda resuelto el [P-T4] de la Guía v2, §3.
- En la tabla de la Guía v2 (§1), las filas 388, 34 (última frase) y 451 (concl. 4) pasan a usar este texto.
