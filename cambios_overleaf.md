# Revisión EPSR — registro de cambios

Criterio (09-11-2026): primero todo el código; `main.tex` no se toca hasta la Fase 5. Cada cambio de texto se apunta aquí con su ID y se aplica de una vez al final (con versión marcada por `latexdiff`). Las cifras nuevas solo salen de `results/revision/<ID>/`.

## Seguimiento

| ID | Estado | Archivo / sección | Commit |
|---|---|---|---|
| B2 / R1-2 | Hecho: código correcto y comprobado; texto para la Fase 5 | `tests/test_objetivo_flex.py`; Ec. (1), §2.3, nomenclatura | 9b93f72 |
| B1 / R1-1 / R3-2 | Pendiente | | |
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
| B16 | Pendiente | | |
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
