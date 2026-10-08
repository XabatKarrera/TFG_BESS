# Hipótesis y justificación de escenarios – TFG

Oct 2, 2026 · @Xabat

## 1. Objetivo del documento

Este documento fija y justifica las hipótesis del escenario 2 (red futura sin actuaciones) para los horizontes 2030 y 2050, de forma trasladable a la memoria del TFG. Cada valor indica de dónde sale y qué parte es decisión propia.

Se distinguen siempre cuatro tipos de información:

- **\[Fuente\]**: dato publicado por un organismo (PNIEC, REE, INE, IEA, ENTSO-E, JRC...).
- **\[Interpretación\]**: cómo se relaciona ese dato con una red de media tensión.
- **\[Hipótesis\]**: valor adoptado para el modelo cuando no existe un dato directamente aplicable.
- **\[Resultado\]**: valor obtenido por simulación con pandapower (sección 11).

Regla de trabajo: el escenario 2 no se diseña para que la red falle. Se construye con valores plausibles y después se comprueba si aparecen problemas. Si no aparecen, se indica y se proponen alternativas metodológicas, sin forzar la demanda.

## 2. Descripción de la red y escenario base

La red es provisionalmente la CIGRE MV de pandapower (110/20 kV, 15 nudos, 15 líneas, 2 trafos de 25 MVA). Se sustituirá por la red real de la distribuidora cuando lleguen los datos.

Una característica de la CIGRE condiciona todo el estudio: las cargas R1, CI1 (nudo 1) y R12, CI12 (nudo 12) están en las barras de MT de la subestación. Representan otros alimentadores no modelados y suman cerca del 90 % de la demanda. Toda carga o generación que se reparta en proporción a la demanda caerá mayoritariamente allí y afectará sobre todo a los trafos, no a las líneas.

| Parámetro del escenario base | Valor | Tipo |
| --- | --- | --- |
| Factor de escala de la carga | 0,80 | \[Hipótesis\], elegido por barrido para no superar el 80 % |
| Punta de demanda de la red | ≈ 35,9 MW (20 h) | \[Resultado\] |
| FV existente | 1 MW (0,5 MW en nudos 5 y 10) | \[Hipótesis\] acordada con el tutor |
| Regulación de tomas | ±9 × 1,5 %, banda 1,01–1,04 p.u. | \[Hipótesis\] |
| Límites | V ±7 %, carga ≤ 80 % | Criterio acordado con el tutor |
| Trafo más cargado | 79,4 % (trafo 0-1, 20 h) | \[Resultado\] |
| Línea más cargada | 71,7 % (20 h) | \[Resultado\] |
| Tensión mínima | 0,968 p.u. | \[Resultado\] |

**Criterio de carga.** Por indicación del tutor, el límite de carga de líneas y trafos es el **80 %** de su capacidad nominal (`max_i_ka` en líneas, `sn_mva` en trafos), no el 100 %. El 20 % restante se reserva como margen de operación e incertidumbre, porque los perfiles de demanda y generación son previsiones. Si un elemento supera el 80 %, se estudian la repotenciación o las baterías. Para que el escenario base quede en torno a ese límite, el factor de escala se ha reducido de 0,90 a 0,80 con el mismo barrido.

El escenario base cumple todos los límites durante las 24 h y se toma como punto de partida.

## 3. Perfiles de demanda y día de simulación

Se mantienen exactamente dos perfiles, como indicó el tutor. Las magnitudes de cada horizonte (crecimiento, VE, FV) no van en los perfiles, sino en el fichero de escenario.

- **Perfil base** (`perfil_base.csv`): forma horaria de cada categoría de carga (residencial, comercial\_industrial) en la situación actual.
- **Perfil cargado** (`perfil_cargado.csv`): las mismas formas más las columnas de recarga de VE (`ve_hogar`, `ve_trabajo`). Lo usan 2030 y 2050; cambian solo los factores que el escenario aplica sobre él.

Así 2030 y 2050 no necesitan perfiles propios: se diferencian en el crecimiento por categoría, la energía de recarga y la potencia FV.

**Día de simulación.** \[Hipótesis\] De momento se simula el mismo día de verano que el escenario base (21 de junio); el día laborable de invierno queda como paso posterior, por decisión propia. \[Fuente\] La punta peninsular de 2024 se registró el 9 de enero a las 20:56, con 38.272 MW ([REE, avance 2024](https://www.energias-renovables.com/panorama/espaa-exporta-mas-electricidad-que-la-que-20241219)). \[Interpretación\] En invierno coinciden la punta residencial de la tarde, la recarga de VE al llegar a casa y la menor producción FV: es el día más exigente para sobrecargas y subtensiones.

Ese día no muestra bien los problemas de exceso de FV (sobretensión y flujo inverso a mediodía). Por eso se propone añadir, como siguiente paso, un segundo día: festivo de primavera con cielo despejado (demanda baja y FV alta).

**Preparación para 8760 h.** El código ya valida que cada perfil tenga tantas filas como `horizon_hours / timestep_hours`, y pvlib calcula la FV para cualquier fecha. Pasar a un año es cambiar `horizon_hours: 8760` y aportar perfiles de 8760 filas. El coste es de tiempo de cálculo (≈ 8760 flujos con regulación de tomas), no de arquitectura.

**Aviso.** El perfil base actual es provisional y sin fuente (forma de día de verano escrita a mano). Para el día de invierno conviene sustituir la curva residencial por los perfiles iniciales de consumo que publica REE y volver a validar el escenario base con ese día.

## 4. Escenario 2030 (escenario 2 principal)

2030 es el escenario 2 de referencia: es el horizonte habitual de planificación de inversiones en distribución y el único con objetivos oficiales cuantificados (PNIEC 2023-2030). Año de referencia de "actual": 2025.

**Crecimiento de la demanda** (sin VE, que se modela aparte)

- Residencial: **+6,0 %**. Crecimiento del número de hogares según la proyección del INE, con consumo por hogar constante (D1).
- Comercial/industrial: **+10 %**. Extrapolación de la tendencia reciente de demanda nacional de REE, ≈ 1,9 %/año (D2).
- No se aplica el +34 % del PNIEC a las cargas: incluye electrolizadores, gran industria en alta tensión y el propio VE, que no están en esta red o ya se modelan por separado.

**Vehículo eléctrico**

- Penetración: **17,4 % del parque de turismos** (≈ 4,65 millones de turismos eléctricos), derivada del objetivo PNIEC de 5,5 millones de VE (D3).
- Consumo: **12.500 km/año × 0,18 kWh/km ≈ 2.250 kWh/año por VE** (≈ 6,2 kWh/día) (D4).
- En la red: energía de recarga diaria = **14,5 % de la energía residencial** del mismo día, ≈ 72 MWh/día con el perfil actual (≈ 11.600 VE equivalentes) (D5).
- Reparto: 80 % recarga en el hogar (nudos con carga residencial) y 20 % en el trabajo (nudos comercial/industrial). La carga rápida en corredores se excluye (D6).
- Perfil: 60 % recarga libre al llegar a casa y 40 % desplazada al periodo valle de la tarifa 2.0TD (00–08 h) (D7).

**Fotovoltaica**

- FV total en la red: **17,8 MW** (+16,8 MW sobre el escenario base), proporcional al objetivo de 19 GW de autoconsumo del PNIEC y al peso de esta red en la punta nacional (D8).
- Ubicación: en proporción a la carga de cada nudo, como autoconsumo en cubiertas (D9).
- Perfil: pvlib con cielo despejado, igual que en el escenario base.

Con estos valores, la punta de la subestación pasa de 35,9 a 42,4 MW (+18 %). Con el trafo 0-1 al 79,4 % en el escenario base, el límite del 80 % se supera; los resultados están en la sección 11.

## 5. Escenario 2050 (sensibilidad de largo plazo)

2050 se implementa con el mismo código, pero como **escenario exploratorio**, no como base de dimensionado. No hay objetivos oficiales cuantificados por sector para esta red a 2050: la Estrategia a Largo Plazo (ELP 2050) fija direcciones (neutralidad climática, 52 % de electrificación de la energía final, 81 % en residencial y 91 % en servicios), no cifras de demanda por hogar.

Su valor para el TFG es mostrar hacia dónde evolucionan los problemas: si las actuaciones que resuelven 2030 siguen sirviendo o se quedan cortas.

**Crecimiento de la demanda**

- Residencial: **+17,7 %**. Hogares según el INE hasta 2039 y constantes después; consumo por hogar constante (D1). El efecto de electrificar la calefacción queda como sensibilidad: falta un dato oficial de partida.
- Comercial/industrial: **+60 %**. La misma tendencia de REE extrapolada 25 años (D2). Es la cifra más incierta del estudio.

**Vehículo eléctrico**

- Penetración: **80 % del parque de turismos** (D3). Combina la prohibición europea de venta de turismos de combustión desde 2035 con la renovación del parque, de algo menos del 4 % al año.
- En la red: energía de recarga = **71 % de la energía residencial**, ≈ 389 MWh/día (≈ 63.000 VE equivalentes) (D5).
- Perfil: 30 % recarga libre y 70 % gestionada en valle (D7), por la generalización esperada de la recarga inteligente.

**Fotovoltaica**

- FV total: **≈ 53,9 MW, provisional** (D8). Sale de una proyección de 230 GW solares en España para 2050 (DNV, fuente sectorial, no oficial), con el 25 % distribuido como en el PNIEC 2030. Debe sustituirse por el dato de TYNDP 2024 (escenario Distributed Energy) antes de presentar resultados.
- 53,9 MW superan la capacidad de los dos trafos (2 × 25 MVA): en 2050 cabe esperar flujo inverso hacia 110 kV a mediodía.

## 6. Fuentes utilizadas

Las cinco fuentes que propuso el tutor se han consultado, pero no todas dan cifras para España aplicables directamente. La tabla dice qué se ha tomado de cada una.

| Fuente | Qué aporta | Uso en el estudio |
| --- | --- | --- |
| [PNIEC 2023-2030, MITECO](https://www.miteco.gob.es/es/prensa/ultimas-noticias/2024/septiembre/el-gobierno-aprueba-la-actualizacion-del-plan-nacional-integrado.html) | Demanda 2030 +34 % sobre 2019 (358 TWh); 5,5 millones de VE; 76 GW FV, de ellos 19 GW de autoconsumo | VE 2030, FV 2030 |
| [BOE-A-2025-6596 (MOVES III)](https://boe.es/boe/dias/2025/04/01/pdfs/BOE-A-2025-6596.pdf) | Los 5,5 millones de VE incluyen turismos, furgonetas, autobuses y motos | Separar turismos |
| [ELP 2050, MITECO](https://www.miteco.gob.es/content/dam/miteco/es/cambio-climatico/planes-y-estrategias/ELP_2050.pdf) | Electrificación de la energía final del 26 % al 52 %; residencial 81 %, servicios 91 % | Marco cualitativo 2050 |
| [REE, sistema eléctrico 2025](https://www.ree.es/en/press-office/news/press-release/2026/03/the-spanish-electricity-system-in-2025-electricity-demand-generation-and-installed-power-capacity-increase) | Demanda 2025: 256.086 GWh (+2,8 %); casi 50 GW de FV | Tendencia de demanda |
| [REE, avance 2024](https://www.energias-renovables.com/panorama/espaa-exporta-mas-electricidad-que-la-que-20241219) | Demanda 2024 +1 %; punta 38.272 MW el 9 de enero a las 20:56 | Día de invierno, escala de la red |
| [INE, Proyección de Hogares 2024-2039](https://ine.es/dyngs/Prensa/PROH20242039.htm) | 23,0 millones de hogares en 2039 (+19,1 % sobre 2024) | Crecimiento residencial |
| [UNEF vía pv magazine](https://www.pv-magazine.com/2025/10/08/spain-installs-7-2-gw-of-solar-in-2024-amid-rooftop-slowdown/) | Autoconsumo instalado a finales de 2024: 8.137 MW | FV distribuida actual |
| [ACEA vía Europa Press](https://www.bolsamania.com/noticias/ultimas/economiamotor--solo-el-23-de-los-coches-que-circulaban-por-europa-en-2024-eran-100-electricos-segun-acea--21505407.html) | 26,47 millones de turismos en España (2024) | Parque de turismos |
| [Ideauto/DGT vía Interempresas](https://www.interempresas.net/Estaciones-servicio/589346-La-edad-media-de-los-turismos-en-Espana-alcanza-los-14-5-anos.html) | 31,3 millones de vehículos en total (2024) | Peso de los turismos |
| [DGT (datos ITV) vía motor.es](https://www.motor.es/noticias/coche-electrico-dgt-mas-km-anuales-gasolina-diesel-2024100092.html) | km/año: gasolina 11.425, diésel 13.796, eléctrico 20.460 | Kilometraje anual |
| [IDAE, consumo residencial](https://www.xatakahome.com/iluminacion-y-energia/comparar-tu-consumo-luz-media-espana-tu-vecindario-asi-puedes-hacerlo) | 3.487 kWh/año por hogar | Relación VE/residencial |
| [IEA, Global EV Outlook 2025](https://www.iea.org/reports/global-ev-outlook-2025/outlook-for-electric-mobility) | Europa: cuota de ventas de VE cercana al 60 % en 2030 (STEPS) | Contraste del objetivo PNIEC |
| [JRC, perfiles de carga de VE (JRC82307)](https://publications.jrc.ec.europa.eu/repository/handle/JRC82307) | Perfiles de recarga a partir de encuestas de movilidad, incluida España | Forma del perfil de VE |
| [Durham University, proyecto CLNR](https://durham-repository.worktribe.com/OutputFile/1631097) | Recarga doméstica medida: punta hacia las 20 h | Forma del perfil de VE |
| [JRC POTEnCIA](https://joint-research-centre.ec.europa.eu/what-we-do/scientific-tools-and-databases/potencia-policy-oriented-tool-energy-and-climate-change-impact-assessment/potencia-scenarios_en) | Escenario CETO 2025 con demanda por sector y país (catálogo de datos JRC) | **Pendiente**: descargar datos de España |
| [ENTSO-E/ENTSOG TYNDP 2024](https://open-tyndp.readthedocs.io/en/latest/scenarios/) | Escenarios NT+ (2030, 2040) y DE/GA (hasta 2050) | **Pendiente**: FV y demanda de España en 2050 |
| [DNV, Energy Transition Outlook](https://cdn.elperiodicodelaenergia.com/2024/12/674ecc400bbce05e3b4ca0c2.pdf) | 230 GW solares en España en 2050 (fuente sectorial) | FV 2050 provisional |

Varias cifras se han tomado de notas de prensa o medios que citan al organismo de origen. Antes de entregar la memoria, conviene enlazar cada una al documento original (REE, IDAE, DGT, UNEF).

## 7. Tabla de hipótesis

Los valores de la red marcados con ≈ se calculan con el perfil base actual y cambiarán al pasar al día de invierno.

| Parámetro | Actual (2025) | 2030 | 2050 | Ref. |
| --- | --: | --: | --: | --- |
| Crecimiento residencial (sin VE) | 1,00 | 1,060 | 1,177 | D1 |
| Crecimiento comercial/industrial | 1,00 | 1,10 | 1,60 | D2 |
| Hogares en España (millones) | 19,5 | 20,7 | 23,0 | D1 |
| VE, % del parque de turismos | ≈ 1,3 % | 17,4 % | 80 % | D3 |
| Energía por VE (kWh/año) | 2.250 | 2.250 | 2.250 | D4 |
| Energía VE / energía residencial | ≈ 1 % | 14,5 % | 71 % | D5 |
| Energía de recarga en la red (MWh/día) | — | ≈ 72 | ≈ 389 | D5 |
| Nº de VE equivalentes en la red | — | ≈ 11.600 | ≈ 63.000 | D5 |
| Reparto hogar / trabajo | — | 80 / 20 % | 80 / 20 % | D6 |
| Recarga libre / en valle | — | 60 / 40 % (temporizador) | 30 / 70 % (gestionada 00–08 h) | D7 |
| FV existente (MW) | 1 | 1 | 1 | Base |
| Nueva FV (MW) | — | 16,8 | ≈ 52,9 | D8 |
| FV total (MW) | 1 | 17,8 | ≈ 53,9 | D8 |
| FV total / punta base (35,9 MW) | 3 % | 50 % | ≈ 150 % | D8 |
| Día de simulación | verano (21 jun) | verano (21 jun) | verano (21 jun) | D10 |
| Límites | V ±7 %, carga ≤ 80 % | igual | igual | Tutor |

El 1,3 % actual es la cuota de turismos 100 % eléctricos de 2025 (ANFAC/DGT); los híbridos enchufables no se cuentan.

## 8. Justificación de cada hipótesis

### D1. Crecimiento de la demanda residencial

- **DECISIÓN:** factor 1,060 en 2030 y 1,177 en 2050 sobre las cargas residenciales.
- **FUENTE:** INE, Proyección de Hogares 2024-2039.
- **DATO ORIGINAL:** los hogares pasarían de unos 19,3 millones (1 de enero de 2024) a 23,0 millones en 2039, un +19,1 %.
- **INTERPRETACIÓN:** equivale a un 1,17 %/año. De 2025 a 2030 son +6,0 %; de 2025 a 2039, +17,7 %.
- **HIPÓTESIS PARA EL MODELO:** consumo eléctrico por hogar constante. Después de 2039, hogares constantes.
- **JUSTIFICACIÓN:** el número de hogares es el motor demográfico de la demanda residencial y tiene una proyección oficial. La electrificación de la calefacción sube el consumo por hogar y la eficiencia (objetivo PNIEC del 43 %) lo baja; sin un dato que cuantifique el saldo, se supone que se compensan.
- **LIMITACIONES:** el efecto neto de bombas de calor y rehabilitación puede ser positivo, sobre todo hacia 2050 (ELP: 81 % de electrificación residencial). Se analizará como sensibilidad, por ejemplo +20 % en 2050.

### D2. Crecimiento de la demanda comercial/industrial

- **DECISIÓN:** factor 1,10 en 2030 y 1,60 en 2050.
- **FUENTE:** REE, demanda nacional 2024 (+1 %) y 2025 (+2,8 %, 256.086 GWh).
- **DATO ORIGINAL:** dos años consecutivos de crecimiento de la demanda nacional.
- **INTERPRETACIÓN:** media de 1,9 %/año. Aplicada 5 años da +9,9 %; 25 años, +60 %.
- **HIPÓTESIS PARA EL MODELO:** las cargas comercial/industrial de MT crecen al ritmo de la demanda nacional reciente.
- **JUSTIFICACIÓN:** el +34 % del PNIEC no es aplicable a esta red, porque incluye electrolizadores (12 GW) y gran industria conectados en alta tensión, además del VE. La tendencia observada es el dato oficial más cercano disponible.
- **LIMITACIONES:** dos años es una base corta. La extrapolación a 2050 es muy incierta. Debe contrastarse con la demanda de servicios e industria de España en JRC POTEnCIA (escenario CETO 2025).

### D3. Penetración del vehículo eléctrico

- **DECISIÓN:** 17,4 % de los turismos en 2030 y 80 % en 2050.
- **FUENTE:** PNIEC 2023-2030 y BOE-A-2025-6596; ACEA (26,47 millones de turismos) e Ideauto/DGT (31,3 millones de vehículos), datos de 2024; Reglamento (UE) 2023/851 para 2035.
- **DATO ORIGINAL:** 5,5 millones de VE en 2030, contando turismos, furgonetas, autobuses y motos.
- **INTERPRETACIÓN:** los turismos son el 84,6 % del parque; 0,846 × 5,5 ≈ 4,65 millones de turismos eléctricos sobre unos 26,8 millones = 17,4 %.
- **HIPÓTESIS PARA EL MODELO:** 2030 = objetivo PNIEC. 2050 = 80 %: desde 2035 solo se venden turismos de cero emisiones y, con cerca de 1 millón de matriculaciones al año, en 2050 las cohortes posteriores a 2035 ya son unos 16 de 26,8 millones (≈ 60 %); a eso se suman los VE comprados entre 2025 y 2034 que sigan en circulación.
- **JUSTIFICACIÓN:** el escenario 2 usa los objetivos oficiales, coherentes con la FV del PNIEC. La IEA prevé para Europa una cuota de ventas eléctricas cercana al 60 % en 2030, compatible con un objetivo ambicioso.
- **LIMITACIONES:** el objetivo PNIEC se considera difícil de alcanzar al ritmo actual (1,3 % del parque en 2025). Se recomienda una sensibilidad con la tendencia, en torno al 6 %.

### D4. Energía por vehículo

- **DECISIÓN:** 2.250 kWh/año por VE (≈ 6,2 kWh/día).
- **FUENTE:** DGT (datos ITV hasta junio de 2023): gasolina 11.425 km/año, diésel 13.796 km/año, eléctrico 20.460 km/año.
- **INTERPRETACIÓN:** la media ponderada del parque convencional (52,4 % diésel, 39,2 % gasolina) da unos 12.800 km/año. La cifra de los eléctricos actuales refleja flotas y usuarios intensivos, no al conductor medio que se electrificará.
- **HIPÓTESIS PARA EL MODELO:** 12.500 km/año × 0,18 kWh/km, medido en el enchufe, incluyendo pérdidas de carga.
- **JUSTIFICACIÓN:** valor del conductor medio, que es quien representa la penetración masiva.
- **LIMITACIONES:** los 0,18 kWh/km son una hipótesis (consumo típico de 0,15 a 0,17 kWh/km más un 10 % de pérdidas). En invierno el consumo real es mayor.

### D5. Traslado del VE a la red

- **DECISIÓN:** energía diaria de recarga = 14,5 % (2030) o 71 % (2050) de la energía residencial del mismo día.
- **FUENTE:** IDAE, 3.487 kWh/año por hogar; INE, hogares; D3 y D4.
- **DATO ORIGINAL:** en 2030 hay 0,225 VE por hogar; en 2050, 1,10 (80 % de 1,37 turismos por hogar).
- **INTERPRETACIÓN:** 0,225 × 2.250 = 505 kWh/año por hogar, el 14,5 % de 3.487 kWh. En 2050: 1,10 × 2.250 = 2.470 kWh, el 71 %.
- **HIPÓTESIS PARA EL MODELO:** la red tiene la misma proporción de VE por hogar que la media nacional.
- **JUSTIFICACIÓN:** el método no necesita saber cuántos hogares tiene la red. Usa una proporción de energías que ya está implícita en las cargas residenciales.
- **LIMITACIONES:** en zonas urbanas densas la tasa de turismos por hogar es menor que la media; en las periféricas, mayor.

### D6. Reparto de la recarga

- **DECISIÓN:** 80 % en el hogar y 20 % en el trabajo; sin carga rápida.
- **FUENTE:** ninguna cifra oficial para España. \[Hipótesis\].
- **INTERPRETACIÓN:** la recarga doméstica domina en los estudios medidos (CLNR, JRC). La carga rápida en corredores se conecta con acometidas propias, normalmente fuera de esta red.
- **HIPÓTESIS PARA EL MODELO:** `ve_hogar` en los nudos residenciales y `ve_trabajo` en los comercial/industrial, en proporción a su carga.
- **JUSTIFICACIÓN:** aproxima dónde aparcan los vehículos de noche y de día.
- **LIMITACIONES:** en España muchas viviendas no tienen aparcamiento propio. Sensibilidades: 100/0 % (peor caso en la punta) y 60/40 %.

### D7. Perfil horario de recarga

- **DECISIÓN:** 2030: 60 % libre y 40 % en valle. 2050: 30 % libre y 70 % gestionada, repartida en todo el valle (00–08 h).
- **FUENTE:** CLNR (punta de recarga doméstica hacia las 20 h); JRC82307 (perfiles a partir de encuestas de movilidad que incluyen España); tarifa 2.0TD (valle de 00 a 08 h en días laborables).
- **INTERPRETACIÓN:** quien recarga sin control empieza al llegar a casa; quien responde a la tarifa espera al valle.
- **HIPÓTESIS PARA EL MODELO:** el perfil se genera con un script reproducible (semilla fija). La llegada a casa sigue una normal de media 19 h y desviación 2 h, a 7,4 kW. La recarga en valle empieza a las 00 h, y la del trabajo hacia las 9 h.
- **JUSTIFICACIÓN:** no es una carga constante, y cada parámetro está a la vista y puede cambiarse.
- **LIMITACIONES:** los porcentajes libre/valle son hipótesis. El 100 % libre es el peor caso y se estudiará como sensibilidad.

### D8. Potencia fotovoltaica

- **DECISIÓN:** 17,8 MW en 2030; unos 53,9 MW en 2050 (provisional).
- **FUENTE:** PNIEC (19 GW de autoconsumo en 2030); UNEF (8.137 MW a finales de 2024); REE (punta de 38.272 MW); DNV (230 GW solares en 2050).
- **INTERPRETACIÓN:** la punta de la red (35,9 MW, con load\_scaling 0,80) es el 0,094 % de la punta nacional. 19 GW × 0,094 % ≈ 17,8 MW. En 2050: 230 GW × 25 % distribuido × 0,094 % ≈ 53,9 MW.
- **HIPÓTESIS PARA EL MODELO:** la FV distribuida de la red es proporcional a su peso en la demanda nacional. Solo cuenta el autoconsumo; la FV en suelo se conecta en otros niveles.
- **JUSTIFICACIÓN:** escala el objetivo oficial a la red sin elegir un número arbitrario.
- **LIMITACIONES:** con el mismo criterio, la red tendría hoy 7,6 MW de FV, no el 1 MW del escenario base. La cifra de 2050 debe sustituirse por la de TYNDP.

### D9. Ubicación de la nueva FV

- **DECISIÓN:** en proporción a la carga de cada nudo.
- **FUENTE:** \[Hipótesis\].
- **INTERPRETACIÓN:** el autoconsumo se instala en las cubiertas de los consumidores.
- **HIPÓTESIS PARA EL MODELO:** sgen `type=PV` en cada nudo con carga, repartiendo el total en proporción a la potencia de referencia de sus cargas.
- **JUSTIFICACIÓN:** es el criterio más neutro sin datos de cubiertas.
- **LIMITACIONES:** en la CIGRE, cerca del 90 % caerá en las barras de los nudos 1 y 12. Como sensibilidad, repartir solo a lo largo de los alimentadores para ver el efecto en tensiones y líneas.

### D10. Horizontes y día de simulación

- **DECISIÓN:** 2030 como escenario 2 principal y 2050 como sensibilidad; de momento, el día de verano del escenario base (21 de junio).
- **FUENTE:** PNIEC (cifras para 2030); ELP 2050 (solo cualitativo); REE (punta en enero).
- **INTERPRETACIÓN:** solo 2030 tiene objetivos oficiales cuantificados. La punta del sistema es invernal y de tarde.
- **HIPÓTESIS PARA EL MODELO:** el mismo código para ambos horizontes; un día de 24 h ampliable a 8760 h.
- **JUSTIFICACIÓN:** el dimensionado se apoya en el horizonte con datos; 2050 indica si las soluciones son robustas.
- **LIMITACIONES:** un solo día no recoge los problemas de exceso de FV. Hace falta el segundo día (sección 3).

### D11. Coste de las líneas de MT (repotenciación)

- **DECISIÓN:** valores unitarios de referencia (VUR) de inversión de la Orden IET/2660/2015 para el nivel 24 kV ≥ U > 17,5 kV, que corresponde a la red de 20 kV.
- **FUENTE:** [Orden IET/2660/2015](https://www.boe.es/eli/es/o/2015/12/11/iet2660/con), anexo I (territorio peninsular).
- **DATO ORIGINAL:** líneas subterráneas de simple circuito: 118.212 €/km (sección ≤ 200 mm², TI-18VX), 131.347 €/km (200–300 mm², TI-18VY) y 144.482 €/km (> 300 mm², TI-18VZ). Operación y mantenimiento: 1.227, 1.363 y 1.499 €/km·año. Líneas aéreas de simple circuito: 58.518, 65.020 y 71.522 €/km (TI-9VX, VY y VZ: ≤ 56, 56–110 y > 110 mm²).
- **INTERPRETACIÓN:** las líneas de la CIGRE son cables (`type = cs`), es decir, subterráneas. Repotenciar es sustituir el cable por otro de mayor sección en la misma traza.
- **HIPÓTESIS PARA EL MODELO:** coste de cada línea repotenciada = VUR de la sección elegida × `length_km`. No se suma O&M adicional, porque la línea nueva sustituye a la existente.
- **JUSTIFICACIÓN:** son los valores oficiales con los que el regulador retribuye las inversiones de las distribuidoras en España.
- **LIMITACIONES:** son precios de 2015, fijados para el periodo 2016–2019 y prorrogados en 2020–2025. La CNMC está revisando los valores para 2026–2031. Valorar la sustitución como una línea nueva es conservador, porque parte de la obra civil podría reutilizarse. La sección concreta y su intensidad admisible se tomarán en la fase 8 del catálogo de una distribuidora.

### D12. Coste del transformador AT/MT

- **DECISIÓN:** VUR de la Orden IET/2660/2015 para trafos en subestación de 110/20 kV y sus posiciones.
- **FUENTE:** Orden IET/2660/2015, anexo I.
- **DATO ORIGINAL:** trafo en subestación con primario de 145–72,5 kV y secundario 24 ≥ U > 17,5 kV (TI-163V): 16.139 €/MVA de inversión y 434 €/MVA·año de O&M. Posición convencional de intemperie 123 ≥ U > 72,5 kV (TI-92V): 378.163 €. Posición blindada de MT de 24 kV (TI-102V): 98.014 €.
- **INTERPRETACIÓN:** sustituir un trafo de 25 MVA por uno de 40 MVA costaría 40 × 16.139 = 645.560 €. Añadir un trafo nuevo exige además una posición de AT y otra de MT.
- **HIPÓTESIS PARA EL MODELO:** sustitución en la misma posición = solo la máquina nueva. Trafo adicional = máquina + 1 posición AT + 1 posición MT.
- **LIMITACIONES:** las mismas que D11, por ser precios de 2015.

### D13. Coste de las baterías

- **DECISIÓN:** 128 €/kWh para la energía, 75 €/kW para la potencia, y un coste fijo por emplazamiento (posición de MT más ingeniería y obra).
- **FUENTE:** BloombergNEF, *Energy Storage Systems Cost Survey 2025*, según [Energy-Storage.news](https://www.energy-storage.news/?p=92133).
- **DATO ORIGINAL:** precio medio de un sistema llave en mano en 2025: 117 $/kWh en el mundo y 177 $/kWh en Europa; a escala global, 124 $/kWh para 2 h y 110 $/kWh para 4 h. No incluye ingeniería y construcción (EPC) ni conexión a red. Previsión para Europa en 2035 (4 h): 101 $/kWh.
- **INTERPRETACIÓN:** los dos precios por duración permiten separar la parte de energía de la de potencia: c\_E + c\_P/2 = 124 y c\_E + c\_P/4 = 110, de donde c\_P = 56 $/kW y c\_E = 96 $/kWh. Escalando a Europa (177/117 = 1,51) salen ≈ 145 $/kWh y ≈ 85 $/kW. Con 1 € = 1,13 $ quedan ≈ 128 €/kWh y ≈ 75 €/kW.
- **HIPÓTESIS PARA EL MODELO:** `capex_energy_eur_per_mwh` = 128.000, `capex_power_eur_per_mw` = 75.000 y `capex_fixed_eur_per_site` = 98.014 € (posición de MT, D12), con un +25 % sobre el precio llave en mano por EPC. Sustituyen a los valores de ejemplo que hay hoy en `defaults.yaml` (250.000 €/MWh, 120.000 €/MW y 50.000 € por emplazamiento).
- **JUSTIFICACIÓN:** es la referencia sectorial más reciente y separa energía y potencia, igual que el modelo de optimización.
- **LIMITACIONES:** BNEF es una fuente privada (aquí, citada por un medio especializado). Escalar a Europa supone la misma proporción energía/potencia que la media global. El tipo de cambio y el +25 % de EPC son hipótesis: estudiar como sensibilidad 0–50 % y comprobar el cambio con el BCE. La vida útil de 15 años de `defaults.yaml` sigue siendo una hipótesis.

### D14. Comparación económica

- **DECISIÓN:** comparar el coste anualizado de cada solución con el factor de recuperación del capital, FRC = r / (1 − (1 + r)^−n), usando la tasa de descuento de `defaults.yaml` (r = 5 %) y la vida útil de cada activo.
- **FUENTE:** Orden IET/2660/2015, anexo V (vida útil regulatoria): líneas aéreas y subterráneas, 40 años; subestaciones (posiciones y máquinas), 40 años; equipos relacionados con las *smart grids*, 12 años. Las baterías no figuran en el anexo.
- **DATO ORIGINAL:** con r = 5 %, FRC(40 años) = 0,0583 y FRC(15 años) = 0,0963.
- **INTERPRETACIÓN:** sustituir un trafo por otro de 40 MVA (645.560 €) cuesta ≈ 37.600 €/año. Una batería con la misma inversión costaría ≈ 62.200 €/año, porque se amortiza en 15 años y no en 40.
- **HIPÓTESIS PARA EL MODELO:** 40 años para líneas, trafos y posiciones (dato regulatorio); 15 años para baterías (hipótesis de `defaults.yaml`, a contrastar con la garantía de ciclos del fabricante). A cada coste anualizado se suma la O&M anual de D11 y D12.
- **JUSTIFICACIÓN:** anualizar permite comparar inversiones con vidas útiles distintas en la misma unidad (€/año).
- **LIMITACIONES:** la tasa del 5 % es un valor de ejemplo de `defaults.yaml`; podría usarse la tasa de retribución financiera de la distribución que fija la CNMC. El coste de degradación por MWh descargado (`defaults.yaml`) también es un valor de ejemplo y debe revisarse.

### D15. Cables candidatos para la repotenciación

- **DECISIÓN:** repotenciar con cable HEPRZ1 12/20 kV de aluminio de 150, 240 o 400 mm², las secciones normalizadas por Iberdrola (i-DE es la distribuidora de la zona de Bilbao).
- **FUENTE:** ficha técnica Prysmian *VULPREN Class HEPRZ1 AL 12/20 kV* ([PDF](https://es.prysmian.com/sites/es.prysmian.com/files/media/products/Vulpren-Class-HEPRZ1-AL-Fca-MAY26.pdf)), construida según la norma Iberdrola NI 56.43.01. Las intensidades admisibles se han comprobado en la propia norma UNE 211435-2:2021, tabla A.2 (cables HEPR con conductor de aluminio; consultada en AENORmás a través de la UPV/EHU), y coinciden con la ficha. La ITC-LAT 06 del RLAT (RD 223/2008) remite a esa tabla. Proyectos de i-DE en Bizkaia (Mungia, Plentzia) usan HEPRZ1 12/20 kV de 240 mm².
- **DATO ORIGINAL:** intensidad máxima admisible (directamente enterrado y bajo tubo) para 150, 240 y 400 mm² según UNE 211435-2:2021, tabla A.2, en sus condiciones tipo de instalación (anexo A.1); resistencia, reactancia y capacidad de secuencia directa según la ficha técnica citada. Los valores concretos se consultan en esas fuentes y se cargan en el modelo; no se reproducen aquí.

* **INTERPRETACIÓN:** las líneas de la CIGRE (0,501 Ω/km, 145 A) equivalen aproximadamente al cable de 50 mm² de la misma ficha (145 A enterrado). Pasar a 240 mm² multiplica la intensidad admisible por unas 2,4.
* **HIPÓTESIS PARA EL MODELO:** `max_i_ka` = intensidad **bajo tubo enterrado**, porque la red urbana de i-DE va entubada. `r_ohm_per_km` = resistencia en alterna a **105 ºC**, el peor caso para la caída de tensión y las pérdidas cerca del límite térmico. `x_ohm_per_km` = reactancia a 50 Hz. `c_nf_per_km` = capacidad × 1000. Coste según D11: 150 mm² → TI-18VX (118.212 €/km), 240 mm² → TI-18VY (131.347 €/km), 400 mm² → TI-18VZ (144.482 €/km).
* **JUSTIFICACIÓN:** son cables normalizados por la distribuidora de la zona, con intensidades del reglamento y parámetros de un fabricante que cumple su norma.
* **LIMITACIONES:** las intensidades corresponden a unas condiciones de instalación tipo; agrupar varios circuitos en zanja o un terreno más resistivo las reduciría (coeficientes de corrección de la ITC-LAT 06). La resistencia a 105 ºC sobrestima ligeramente las pérdidas con carga baja. La resistencia, la reactancia y la capacidad son de un fabricante concreto, porque la norma NI de i-DE no es pública. Sensibilidades posibles con los factores de corrección de la UNE 211435-2: resistividad térmica del terreno distinta de la tipo, por ejemplo terreno húmedo como en Bizkaia (tabla A.4), y agrupamiento de varios circuitos, como a la salida de una subestación (tabla A.6).

### D16. Método de repotenciación (escenario 3)

- **DECISIÓN:** refuerzo iterativo hasta que ninguna línea ni trafo supere el 80 %. Cada línea por encima del límite se sustituye por el cable más pequeño del catálogo (D15) que la deja por debajo; cada trafo, por la potencia normalizada más pequeña que lo deja por debajo. Tras cada cambio se repite el diagnóstico, porque se redistribuyen corrientes y pérdidas.
- **FUENTE:** catálogo de cables (D15); costes y vida útil (D11, D12, D14); potencias de trafo: \[Hipótesis\] serie habitual de trafos AT/MT de 25, 31,5, 40, 50 y 63 MVA.
- **INTERPRETACIÓN:** es el refuerzo mínimo que cumple el criterio del tutor en el horizonte analizado.
- **HIPÓTESIS PARA EL MODELO:** sustitución en la misma traza (líneas) o en la misma posición (trafos), sin trafos adicionales ni cambios de topología; el trafo nuevo conserva la tensión de cortocircuito en %. Implementado en `repotenciacion.py`; la red reforzada se guarda como una red más (`networks/cigre_mv_refuerzo_<año>`).
- **JUSTIFICACIÓN:** método reproducible y de mínimo coste, con elementos normalizados.
- **LIMITACIONES:** dimensiona para un solo horizonte, sin considerar que lo instalado en 2030 pueda quedarse corto en 2050; actúa solo por carga, no por tensión; un único día; no evalúa la seguridad N-1.

### D17. Método de baterías (escenario 4)

- **DECISIÓN:** optimización MILP (Pyomo + HiGHS) de ubicación, tamaño y operación horaria de las baterías sobre una red linealizada, con validación en flujo AC y re-linealización hasta cumplir el límite de carga del 80 %.
- **FUENTE:** costes de D13 y D14; límites acordados con el tutor (V ±7 %, carga ≤ 80 %); el método es propio.
- **INTERPRETACIÓN:** el MILP no admite el flujo AC; se aproxima la red por sensibilidades (dV/dP, carga/dP) calculadas con flujos AC por diferencias centradas, hora a hora.
- **HIPÓTESIS PARA EL MODELO:**
  1. **Tomas congeladas.** El punto de operación de cada hora se resuelve con regulación de tomas; las perturbaciones ±0,5 MW, con la toma fija en ese valor. Si no, un escalón de toma (1,5 %) se colaría en la sensibilidad.
  2. **Carga con signo.** Se linealiza la parte activa de la carga, L\_P = L · P/S, y se limita |L\_P| ≤ √(80² − L\_Q²). El % de carga de pandapower (|I|) no sirve cuando la batería invierte el flujo: llegaba a errar 160 puntos.
  3. **Márgenes** frente al error de linealización: 0,003 p.u. en tensión y 1 punto de carga (el modelo apunta al 79 %).
  4. **Dos fases.** A: emplazamientos libres, re-linealizando alrededor de la operación obtenida. B: si los emplazamientos oscilan, se fijan los de la mejor iteración y solo se ajustan tamaño y operación.
  5. **Violaciones estructurales.** Si el propio modelo lineal necesita holgura en el límite de carga, el problema no es de linealización sino de tamaño o número de emplazamientos, y el bucle se detiene.
  6. **Candidatos y límites.** Nudos 1, 3, 5, 8, 10, 12 y 14. 2030: 2 emplazamientos, 5 MW / 20 MWh cada uno. 2050: 3 emplazamientos, 30 MW / 120 MWh, para medir la batería necesaria. Duración E/P de 1 a 4 h, rendimiento 0,95 en carga y descarga, SOC 10–90 % e igual al empezar y al acabar el día.
- **JUSTIFICACIÓN:** es la formulación habitual para ubicar baterías con decisiones binarias; la validación AC comprueba que la solución cumple en la red real.
- **LIMITACIONES:** la solución es óptima para el modelo lineal, no para el AC. Un solo día. La operación se optimiza con previsión perfecta y con el precio de ejemplo (`precio_ejemplo_24h.csv`), por lo que la batería también hace arbitraje: queda pendiente repetirlo con precio plano (D18).

### D18. Coste para el operador de red y arbitraje

- **DECISIÓN:** las alternativas se comparan por su coste anual equivalente para el operador de la red: inversión anualizada (D14) + O&M + degradación + Δ pérdidas de red. El arbitraje de las baterías se calcula aparte y no entra en ese total.
- **FUENTE:** [Directiva (UE) 2019/944](https://eur-lex.europa.eu/legal-content/ES/TXT/HTML/?uri=CELEX:32019L0944), art. 36: los gestores de redes de distribución no deben poseer, desarrollar, gestionar ni explotar instalaciones de almacenamiento. Excepción: componentes de red plenamente integrados, no usados para balance ni congestiones, con aprobación del regulador. Pendiente: leer las demás excepciones del apartado 2.
- **INTERPRETACIÓN:** una distribuidora no puede ingresar por comprar barato y vender caro con la batería. Ese ingreso solo existiría si la batería la explota un tercero.
- **HIPÓTESIS PARA EL MODELO:** Δ energía = coste de la energía comprada a la red de AT menos el del escenario sin actuar = Δ pérdidas de red + arbitraje. Las pérdidas de red se valoran al precio de cada hora; el arbitraje es el resto e incluye las pérdidas de conversión de la batería. Las cantidades del día se multiplican por 365. Implementado en `comparacion.py`.
- **JUSTIFICACIÓN:** la pregunta del TFG es qué le cuesta a la red evitar el refuerzo; mezclar el arbitraje daría a las baterías un ingreso que la distribuidora no puede tener.
- **LIMITACIONES:** el precio es de ejemplo y un día × 365 exagera el arbitraje (en 2030, 825 k€/año). El total con arbitraje se da solo como sensibilidad. La operación de la batería todavía se optimiza con ese precio (D17).

## 9. Limitaciones e incertidumbres

La mayor incertidumbre no está en las fuentes, sino en trasladar cifras nacionales a una red concreta y, además, de prueba.

1. **Red de prueba.** La CIGRE concentra cerca del 90 % de la carga en las barras de la subestación. Los resultados mostrarán sobre todo problemas en los trafos. Con la red real, el reparto entre trafos y líneas cambiará.
2. **Perfiles sin fuente.** El perfil base actual está escrito a mano. Hasta sustituirlo por perfiles de REE, las formas horarias no tienen respaldo.
3. **Incoherencia en la FV de partida.** El escenario base tiene 1 MW, pero con el criterio de D8 le corresponderían unos 7,6 MW. Conviene decidir con el tutor si se mantiene.
4. **Objetivos frente a tendencia.** Las cifras del PNIEC son objetivos de política; el ritmo actual de VE y de autoconsumo va por detrás. Por eso hay que estudiar al menos una sensibilidad de tendencia.
5. **2050 es exploratorio.** La demanda comercial/industrial (+60 %) y la FV (≈ 60 MW, fuente no oficial) pueden variar mucho. Los datos de TYNDP 2024 y JRC POTEnCIA para España quedan pendientes de descarga.
6. **Modelo cuasi-estático.** Cada hora es un flujo de cargas independiente: no se modelan la dinámica de las tomas, los desequilibrios entre fases ni la red de baja tensión.
7. **Simultaneidad.** La forma del perfil de VE es agregada; en una red pequeña la simultaneidad real puede ser mayor y empeorar la punta.

## 10. Decisiones de modelización en pandapower

Cada hipótesis se traslada al modelo como un parámetro visible en el YAML del escenario. Un script reproducible las convierte en cargas, generadores y perfiles.

| Hipótesis | Cómo entra en pandapower |
| --- | --- |
| Crecimiento (D1, D2) | Nueva clave `demand_growth: {residencial: 1.06, comercial_industrial: 1.10}`. Multiplica `p_ref_mw` y `q_ref_mvar` de cada carga según su `categoria`. |
| VE (D5, D6) | Cargas nuevas con `categoria` `ve_hogar` o `ve_trabajo`, en los nudos residenciales o comercial/industrial, en proporción a su carga. `p_ref_mw` = energía diaria / suma del perfil normalizado. cos φ = 1. |
| Perfil VE (D7) | Columnas `ve_hogar` y `ve_trabajo` de `perfil_cargado.csv`, generadas por `scripts/perfil_ve.py` con semilla fija. |
| FV (D8, D9) | sgen `type=PV` por nudo, repartiendo el total en proporción a la carga. Sigue `pv_factor` de pvlib. |
| Escenarios | `sin_actuar_2030.yaml` y `sin_actuar_2050.yaml`, ambos con `perfil_cargado.csv`. Los valores calculados quedan escritos en el YAML para poder revisarlos. |
| Simulación | Flujo de cargas AC hora a hora con regulación de tomas (`run_control`). No hace falta OPF: el escenario 2 diagnostica la red sin actuar sobre ella. |

**Problemas que se buscarán**, en las 24 horas y en especial en la hora de punta de demanda y en la de máxima FV:

- sobrecarga de trafos (> 80 %) y de líneas (> 80 % de `max_i_ka`);
- tensiones fuera de 0,93–1,07 p.u., solo en nudos de MT (el de 110 kV tiene la tensión fija);
- **flujo inverso** en los trafos (P negativa en el lado de AT) y en cada línea;
- toma del regulador en su tope (−9 o +9), señal de que la regulación ya no basta;
- pérdidas de energía del día y su relación con la demanda.

**Resultados que se guardarán**, por hora: tensión de cada nudo; corriente, % de carga, P y Q de cada línea; % de carga y P en AT de cada trafo; posición de la toma; demanda, FV y VE totales; pérdidas. Más un resumen por elemento con su máximo, la hora y las horas en violación.

**Gráficas propuestas**

1. Curva del día: demanda por categoría + VE apilados, FV y carga neta en la subestación (base, 2030 y 2050).
2. Carga máxima de cada línea y trafo, en barras, con la línea del 100 % (tres escenarios).
3. Tensión mínima y máxima por nudo de MT, con la banda de ±7 %.
4. Mapa de calor hora × elemento del % de carga.
5. Potencia en el trafo a lo largo del día, para ver el flujo inverso a mediodía.
6. Posición de la toma por hora.
7. Pérdidas por hora y del día.

**Propuesta de estructura para la memoria del TFG:** un capítulo "Definición de escenarios" con subapartados de metodología de escalado (de lo nacional a la red), demanda, VE, FV,&#32;

|  |  |  |
| --- | --- | --- |
|  |  |  |
|  |  |  |

día de simulación y tabla resumen. Las fichas D1–D10 pueden ir a un anexo de hipótesis.

## 11. Resultados obtenidos

&#91;Resultado\] Diagnóstico del 5 de octubre de 2026 (rama `feature/escenario-2`, día de verano, flujo AC con regulación de tomas), con el **límite de carga del 80 %** y `load_scaling` = 0,80. Sustituye a los resultados anteriores, calculados con el 100 % y 0,90.

| Indicador | Base | 2030 | 2050 |
| --- | --: | --: | --: |
| Trafo 0-1, carga máxima | 79,4 % (20 h) | **94,2 %** (20 h) | **130,4 %** (6 h) |
| Trafo 0-1, horas > 80 % | 0 | 3 | 15 |
| Trafo 0-12, carga máxima | < 80 % | < 80 % | **107,6 %** (6 h; 12 h > 80 %) |
| Líneas 1-2 y 2-3, carga máxima | 71,7 % | **85,6 % y 86,1 %** (20 h; 2 h > 80 %) | **123,0 % y 123,2 %** (6 h; 14 h > 80 %) |
| Tensión mínima MT | 0,968 p.u. | 0,954 p.u. | 0,937 p.u. |
| Tensión máxima MT | 1,026 p.u. | 1,025 p.u. | 1,026 p.u. |
| Punta en la subestación | 35,9 MW (20 h) | 42,4 MW (20 h) | 59,3 MW (6 h) |
| Flujo inverso en la subestación | no | no | 4 h (máx. 6,7 MW, 14 h) |
| Toma en su tope | no | no | no |
| Energía demandada (de ella VE) | 619,6 MWh (0) | 734,4 MWh (71,5) | 1.183,2 MWh (388,5) |
| Energía FV | 6,7 MWh | 119,6 MWh | 362,0 MWh |
| Pérdidas | 1,92 MWh (0,31 %) | 2,17 MWh (0,30 %) | 5,48 MWh (0,46 %) |

- **2030 justifica planificar la red.** Con el límite del 80 %, en la punta de la tarde (19–21 h) se superan el trafo 0-1 (3 h, hasta 94,2 %) y las dos líneas de cabecera del alimentador 1 (2 h, hasta 86 %). Las tensiones quedan dentro de la banda y no hay flujo inverso.
- **Consecuencia para el escenario 3:** con el criterio del 80 %, en 2030 ya hay líneas por encima del límite, así que la repotenciación de líneas tiene objeto en ese horizonte. El trafo 0-1 también lo supera y hay que resolverlo (refuerzo del trafo o baterías).
- **2050 muestra un problema estructural.** Los dos trafos y las líneas de cabecera superan el 80 % durante buena parte del día; la hora peor es las 6 h, porque la recarga gestionada llena el valle sin tener en cuenta la red. Con la carga base reducida ya no aparecen subtensiones (mínimo 0,937 p.u.). A mediodía hay un flujo inverso moderado hacia AT.
- **Ningún escenario muestra sobretensiones:** la nueva FV se concentra en las barras de la subestación (limitación de D9).

**Escenario 3: red repotenciada (fase 8, método D16)**

| Indicador | 2030 | 2050 |
| --- | --: | --: |
| Líneas 1-2 y 2-3 (2,82 y 4,42 km) | 145 A → HEPRZ1 1×150 Al | 145 A → HEPRZ1 1×150 Al |
| Trafo 0-1 | 25 → 31,5 MVA | 25 → 50 MVA |
| Trafo 0-12 | sin cambio | 25 → 40 MVA |
| Inversión en líneas | 855.855 € | 855.855 € |
| Inversión en trafos | 508.378 € | 1.452.510 € |
| **Inversión total** | **1.364.233 €** | **2.308.365 €** |
| Coste anual equivalente (40 años, 5 %, con O&M) | 102.059 €/año | 182.471 €/año |
| Carga máxima tras el refuerzo (línea / trafo) | 46,9 % / 79,1 % | 67,0 % / 66,6 % |
| Tensión MT | 0,988–1,025 p.u. | 0,973–1,025 p.u. |
| Pérdidas del día | 1,39 MWh (0,19 %) | 3,03 MWh (0,26 %) |
| Flujo inverso en la subestación | no | 4 h (máx. 6,8 MW), dentro de la capacidad |

- **El refuerzo cumple el criterio del 80 %** en ambos horizontes, y además mejora las tensiones y reduce las pérdidas.
- **Reparto del coste en 2030:** 63 % líneas y 37 % trafo. Si el escenario 3 se limitara a repotenciar líneas, el trafo 0-1 seguiría por encima del 80 % (94,2 %).
- **Planificación por etapas:** los cables de 150 mm² de 2030 siguen bastando en 2050 (67 %), pero el trafo de 31,5 MVA no: habría que sustituirlo de nuevo por uno de 50 MVA. Instalar 50 MVA ya en 2030 costaría 806.950 € en lugar de 508.378 € (+298.572 €) y evitaría la segunda sustitución. Es una decisión de planificación para comentar con el tutor.
- El flujo inverso de 2050 no es una violación: el trafo lo soporta. Se mantiene como dato para el escenario 4.

**Escenario 4: baterías (fase 9, método D17)**

&#91;Resultado\] Ejecución del 5 de octubre de 2026 (rama `feature/baterias`). En 2030 las baterías cumplen el 80 % en todas las horas; en 2050 no, ni con tres emplazamientos de hasta 30 MW / 120 MWh.

| Horizonte | Baterías instaladas | Línea máx. | Trafo máx. | Horas con sobrecarga | Iteraciones |
| --- | --- | --: | --: | --: | --- |
| 2030 | Nudo 1: 5,0 MW / 13,9 MWh; nudo 5: 4,3 MW / 13,2 MWh | 79,5 % | 79,1 % | 0 | 4 de fase A + 1 de fase B |
| 2050 | Nudo 1: 30,0 MW / 120,0 MWh; nudo 3: 16,3 MW / 65,3 MWh; nudo 12: 25,3 MW / 101,2 MWh | 87,5 % | 105,4 % | 14 | 1 (violación estructural) |

- **Papel de cada batería en 2030:** la del nudo 1 (barra de MT) alivia el trafo 0-1; la del nudo 5, aguas abajo de las líneas 1-2 y 2-3, alivia esas líneas. La del nudo 1 queda en el límite de 5 MW.
- **Por qué 2050 no se resuelve:** el trafo 0-1 supera el 80 % durante 15 h. La batería solo puede recargar en las otras 9 h y, al recargar, vuelve a acercar el trafo al límite. La del nudo 1 queda en sus dos límites (30 MW y 120 MWh).
- **Efectos secundarios:** las baterías suben las pérdidas de 2030 de 2,17 a 2,81 MWh/día; en 2050 eliminan las 4 h de flujo inverso, porque absorben la FV del mediodía.
- **Validación:** error lineal de tensión 0,007 p.u. (2030) tras la fase B; el balance de energía con `simulate_bess` cuadra (1e-16) y HiGHS y Gurobi dan el mismo objetivo.

**Comparación: refuerzo frente a baterías (fase 10, D18)**

&#91;Resultado\] En 2030 las dos alternativas cumplen el límite del 80 %, pero las baterías cuestan a la red unas 9 veces más que el refuerzo (656 frente a 73 k€/año). En 2050 el refuerzo cumple y las baterías no, con un coste 56 veces mayor. Datos de `results/comparacion/costes.csv` y `tecnico.csv`.

| Alternativa | Inversión | Coste para la red | Con arbitraje (sensibilidad) | Línea / trafo máx. | Pérdidas | ¿Cumple el 80 %? |
| --- | --: | --: | --: | --: | --: | --- |
| Refuerzo 2030 | 1,36 M€ | 73 k€/año | 73 k€/año | 46,9 % / 79,1 % | 1,39 MWh/día | Sí |
| Baterías 2030 | 5,40 M€ | 656 k€/año | −169 k€/año | 79,5 % / 79,1 % | 2,81 MWh/día | Sí |
| Refuerzo 2050 | 2,31 M€ | 104 k€/año | 104 k€/año | 67,0 % / 66,6 % | 3,03 MWh/día | Sí |
| Baterías 2050 | 52,84 M€ | 5.793 k€/año | 1.901 k€/año | 87,5 % / 105,4 % | 4,80 MWh/día | No (14 h) |

Sin actuar: 2,17 MWh/día de pérdidas en 2030 y 5,48 en 2050.

- **Desglose de las baterías de 2030:** 521 k€/año de inversión anualizada (15 años) y 136 k€/año de degradación; las pérdidas de red apenas cambian su coste (−1 k€/año), porque las pérdidas extra caen en horas baratas.
- **Umbral de competitividad:** solo la degradación (136 k€/año) ya supera todo el coste del refuerzo (73 k€/año). Para igualarlo, las baterías de 2030 tendrían que costar unos 0,76 M€ en vez de 5,4 M€, unos 28 €/kWh.
- **Arbitraje:** con el precio de ejemplo, el arbitraje haría las baterías de 2030 "rentables" (−169 k€/año). No es un ingreso al que pueda acceder la distribuidora (D18) y depende de un precio inventado × 365.
- **Pendiente:** repetir el escenario 4 con precio plano, para que la batería actúe solo contra la congestión (menos ciclos y degradación); sensibilidades del coste de baterías (D13) y del día de invierno.
- **Figuras:** `results/comparacion/figuras/` (01 curva del día · 02 carga máxima · 03 tensiones · 04 mapa de calor · 05 potencia en trafos · 06 tomas · 07 pérdidas · 08 costes).

## 12. Cambios realizados respecto a hipótesis anteriores

| Fecha | Cambio | Motivo |
| --- | --- | --- |
| 2026-10-02 | Hipótesis del escenario 2 (2030 y 2050) propuestas en este documento | Respuesta del tutor sobre horizontes, fuentes y día |
| 2026-10-02 | Escenario base: `load_scaling` 0,90, 1 MW de FV, regulación de tomas, límites ±7 % | Acordado con el tutor; factor elegido por barrido |
| 2026-10-02 | Perfil de demanda separado por categoría (residencial, comercial\_industrial) | Sustituye al factor único para todas las cargas |

2026-10-02: se aplaza el día laborable de invierno; el escenario 2 se simula de momento con el día de verano del escenario base (21 de junio).

2026-10-02: en 2050 la recarga en valle pasa de temporizadores que arrancan a las 00 h a recarga gestionada repartida en 00–08 h (perfil `ve_hogar_gestionada`). Con temporizadores, la recarga sumaba 142 MW a las 00 h y el flujo de cargas no convergía; además, no reflejaba la hipótesis D7 de recarga gestionada.

2026-10-05: criterio del tutor — límite de carga del 80 % (antes 100 %) para líneas y trafos, con un 20 % de margen de operación e incertidumbre. Para que el caso base quede en torno al 80 %, `load_scaling` pasa de 0,90 a 0,80 (trafo 0-1 al 79,4 %). Con ese factor se recalculan la FV del escenario 2 (D8: 17,8 y ≈ 53,9 MW), la energía de recarga y los resultados de la sección 11. La demo del código conserva el 100 % como caso de referencia.

2026-10-05: fase 8 — método de repotenciación (D16) y resultados del escenario 3 para 2030 y 2050 (sección 11).

2026-10-05: fase 9 — método de baterías (D17): tomas congeladas en la linealización, carga de ramas con signo, margen de carga de 1 punto y bucle en dos fases. Costes de baterías de D13 en `defaults.yaml` (la demo conserva los de ejemplo). Resultados del escenario 4 para 2030 y 2050 (sección 11).

2026-10-05: fase 10 — comparación de escenarios con coste para el operador de red y el arbitraje por separado (D18); tablas y figuras en `results/comparacion/` (sección 11).
