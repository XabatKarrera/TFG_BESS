# Revisión EPSR — registro de cambios

Criterio (09-11-2026): primero todo el código; `main.tex` no se toca hasta la Fase 5. Cada cambio de texto se apunta aquí con su ID y se aplica de una vez al final (con versión marcada por `latexdiff`). Las cifras nuevas solo salen de `results/revision/<ID>/`.

## Seguimiento

| ID | Estado | Archivo / sección | Commit |
|---|---|---|---|
| B2 / R1-2 | Hecho: código correcto y comprobado; texto para la Fase 5 | `tests/test_objetivo_flex.py`; Ec. (1), §2.3, nomenclatura | 9b93f72 |
| B1 / R1-1 / R3-2 | Hecho: mensaje cambiado (aprobado 09-11) y comprobado con el MILP | `energia_acumulada.py`, tests; `results/revision/B1/` | a6761d0 |
| B3 / R2-1 / R3-5 | Pendiente (decisión: segunda red) | | |
| B4 / R2-2 | Pendiente | | |
| B5 / R2-3 | Pendiente | | |
| B6 | Pendiente | | |
| B7 / R1-3 / R3-4 | Pendiente | | |
| B8 | Pendiente | | |
| B9 / R3-1 / R3-3 / R3-6 | Pendiente | | |
| B10 / R2-4 / R2-5 | Pendiente | | |
| B11 / R3-5 | Pendiente | | |
| B12 / R1-4 | Pendiente | | |
| B13 / R2-6 | Pendiente | | |
| B14 | Pendiente | | |
| B15 | Pendiente | | |
| B16 | Referencias y nomenclatura preparadas; Fig. 1 pendiente del fichero fuente | `referencias.bib`, nomenclatura, Ec. (4) | — |
| R1-5 | Pendiente | | |
| R1-6 | Pendiente | | |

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
