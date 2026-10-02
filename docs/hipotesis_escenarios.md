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
| Factor de escala de la carga | 0,90 | \[Hipótesis\], elegido por barrido |
| Punta de demanda de la red | ≈ 40,3 MW (20 h) | \[Resultado\] |
| FV existente | 1 MW (0,5 MW en nudos 5 y 10) | \[Hipótesis\] acordada con el tutor |
| Regulación de tomas | ±9 × 1,5 %, banda 1,01–1,04 p.u. | \[Hipótesis\] |
| Límites | V ±7 %, carga ≤ 100 % | Criterio acordado |
| Trafo más cargado | 90,0 % (trafo 0-1, 20 h) | \[Resultado\] |
| Línea más cargada | 82,0 % (línea 2-3, 20 h) | \[Resultado\] |
| Tensión mínima | 0,955 p.u. | \[Resultado\] |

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
- En la red: energía de recarga diaria = **14,5 % de la energía residencial** del mismo día, ≈ 81 MWh/día con el perfil actual (≈ 13.000 VE equivalentes) (D5).
- Reparto: 80 % recarga en el hogar (nudos con carga residencial) y 20 % en el trabajo (nudos comercial/industrial). La carga rápida en corredores se excluye (D6).
- Perfil: 60 % recarga libre al llegar a casa y 40 % desplazada al periodo valle de la tarifa 2.0TD (00–08 h) (D7).

**Fotovoltaica**

- FV total en la red: **20 MW** (+19 MW sobre el escenario base), proporcional al objetivo de 19 GW de autoconsumo del PNIEC y al peso de esta red en la punta nacional (D8).
- Ubicación: en proporción a la carga de cada nudo, como autoconsumo en cubiertas (D9).
- Perfil: pvlib con cielo despejado, igual que en el escenario base.

Con estos valores, la punta de la tarde crecería en torno a un 20 %. Con el trafo 0-1 al 90 % en el escenario base, es esperable una sobrecarga del trafo; la simulación lo confirmará o no (sección 11).

## 5. Escenario 2050 (sensibilidad de largo plazo)

2050 se implementa con el mismo código, pero como **escenario exploratorio**, no como base de dimensionado. No hay objetivos oficiales cuantificados por sector para esta red a 2050: la Estrategia a Largo Plazo (ELP 2050) fija direcciones (neutralidad climática, 52 % de electrificación de la energía final, 81 % en residencial y 91 % en servicios), no cifras de demanda por hogar.

Su valor para el TFG es mostrar hacia dónde evolucionan los problemas: si las actuaciones que resuelven 2030 siguen sirviendo o se quedan cortas.

**Crecimiento de la demanda**

- Residencial: **+17,7 %**. Hogares según el INE hasta 2039 y constantes después; consumo por hogar constante (D1). El efecto de electrificar la calefacción queda como sensibilidad: falta un dato oficial de partida.
- Comercial/industrial: **+60 %**. La misma tendencia de REE extrapolada 25 años (D2). Es la cifra más incierta del estudio.

**Vehículo eléctrico**

- Penetración: **80 % del parque de turismos** (D3). Combina la prohibición europea de venta de turismos de combustión desde 2035 con la renovación del parque, de algo menos del 4 % al año.
- En la red: energía de recarga = **71 % de la energía residencial**, ≈ 440 MWh/día (≈ 71.000 VE equivalentes) (D5).
- Perfil: 30 % recarga libre y 70 % gestionada en valle (D7), por la generalización esperada de la recarga inteligente.

**Fotovoltaica**

- FV total: **≈ 60 MW, provisional** (D8). Sale de una proyección de 230 GW solares en España para 2050 (DNV, fuente sectorial, no oficial), con el 25 % distribuido como en el PNIEC 2030. Debe sustituirse por el dato de TYNDP 2024 (escenario Distributed Energy) antes de presentar resultados.
- 60 MW superan la capacidad de los dos trafos (2 × 25 MVA): en 2050 cabe esperar flujo inverso hacia 110 kV a mediodía.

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
| Energía de recarga en la red (MWh/día) | — | ≈ 81 | ≈ 440 | D5 |
| Nº de VE equivalentes en la red | — | ≈ 13.000 | ≈ 71.000 | D5 |
| Reparto hogar / trabajo | — | 80 / 20 % | 80 / 20 % | D6 |
| Recarga libre / en valle | — | 60 / 40 % | 30 / 70 % | D7 |
| FV existente (MW) | 1 | 1 | 1 | Base |
| Nueva FV (MW) | — | 19 | ≈ 59 | D8 |
| FV total (MW) | 1 | 20 | ≈ 60 | D8 |
| FV total / punta base (40,3 MW) | 2 % | 50 % | ≈ 150 % | D8 |
| Día de simulación | verano (21 jun) | verano (21 jun) | verano (21 jun) | D10 |
| Límites | V ±7 %, ≤ 100 % | igual | igual | Base |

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

- **DECISIÓN:** 2030: 60 % libre y 40 % en valle. 2050: 30 % libre y 70 % en valle.
- **FUENTE:** CLNR (punta de recarga doméstica hacia las 20 h); JRC82307 (perfiles a partir de encuestas de movilidad que incluyen España); tarifa 2.0TD (valle de 00 a 08 h en días laborables).
- **INTERPRETACIÓN:** quien recarga sin control empieza al llegar a casa; quien responde a la tarifa espera al valle.
- **HIPÓTESIS PARA EL MODELO:** el perfil se genera con un script reproducible (semilla fija). La llegada a casa sigue una normal de media 19 h y desviación 2 h, a 7,4 kW. La recarga en valle empieza a las 00 h, y la del trabajo hacia las 9 h.
- **JUSTIFICACIÓN:** no es una carga constante, y cada parámetro está a la vista y puede cambiarse.
- **LIMITACIONES:** los porcentajes libre/valle son hipótesis. El 100 % libre es el peor caso y se estudiará como sensibilidad.

### D8. Potencia fotovoltaica

- **DECISIÓN:** 20 MW en 2030; unos 60 MW en 2050 (provisional).
- **FUENTE:** PNIEC (19 GW de autoconsumo en 2030); UNEF (8.137 MW a finales de 2024); REE (punta de 38.272 MW); DNV (230 GW solares en 2050).
- **INTERPRETACIÓN:** la punta de la red (40,3 MW) es el 0,105 % de la punta nacional. 19 GW × 0,105 % = 20 MW. En 2050: 230 GW × 25 % distribuido × 0,105 % ≈ 60 MW.
- **HIPÓTESIS PARA EL MODELO:** la FV distribuida de la red es proporcional a su peso en la demanda nacional. Solo cuenta el autoconsumo; la FV en suelo se conecta en otros niveles.
- **JUSTIFICACIÓN:** escala el objetivo oficial a la red sin elegir un número arbitrario.
- **LIMITACIONES:** con el mismo criterio, la red tendría hoy 8,6 MW de FV, no el 1 MW del escenario base. La cifra de 2050 debe sustituirse por la de TYNDP.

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

## 9. Limitaciones e incertidumbres

La mayor incertidumbre no está en las fuentes, sino en trasladar cifras nacionales a una red concreta y, además, de prueba.

1. **Red de prueba.** La CIGRE concentra cerca del 90 % de la carga en las barras de la subestación. Los resultados mostrarán sobre todo problemas en los trafos. Con la red real, el reparto entre trafos y líneas cambiará.
2. **Perfiles sin fuente.** El perfil base actual está escrito a mano. Hasta sustituirlo por perfiles de REE, las formas horarias no tienen respaldo.
3. **Incoherencia en la FV de partida.** El escenario base tiene 1 MW, pero con el criterio de D8 le corresponderían unos 8,6 MW. Conviene decidir con el tutor si se mantiene.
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
| Escenarios | `escenario_2_2030.yaml` y `escenario_2_2050.yaml`, ambos con `perfil_cargado.csv`. Los valores calculados quedan escritos en el YAML para poder revisarlos. |
| Simulación | Flujo de cargas AC hora a hora con regulación de tomas (`run_control`). No hace falta OPF: el escenario 2 diagnostica la red sin actuar sobre ella. |

**Problemas que se buscarán**, en las 24 horas y en especial en la hora de punta de demanda y en la de máxima FV:

- sobrecarga de trafos (> 100 %) y de líneas (> 100 % de `max_i_ka`);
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

Pendiente: el escenario 2 todavía no se ha simulado. Aquí se registrarán los \[Resultado\] de 2030 y 2050, con la fecha y la versión del código de cada simulación.

Para que el escenario 2 justifique planificar la red, debe mostrar al menos una violación de límites (carga o tensión) con las hipótesis centrales, y explicarse por su causa (punta con VE o exceso de FV). Si no aparece ninguna, se indicará así y se valorarán alternativas: el segundo día, la sensibilidad de recarga 100 % libre o el horizonte 2050.

## 12. Cambios realizados respecto a hipótesis anteriores

| Fecha | Cambio | Motivo |
| --- | --- | --- |
| 2026-10-02 | Hipótesis del escenario 2 (2030 y 2050) propuestas en este documento | Respuesta del tutor sobre horizontes, fuentes y día |
| 2026-10-02 | Escenario base: `load_scaling` 0,90, 1 MW de FV, regulación de tomas, límites ±7 % | Acordado con el tutor; factor elegido por barrido |
| 2026-10-02 | Perfil de demanda separado por categoría (residencial, comercial\_industrial) | Sustituye al factor único para todas las cargas |

2026-10-02: se aplaza el día laborable de invierno; el escenario 2 se simula de momento con el día de verano del escenario base (21 de junio).
