# Catálogos de datos para la fase 8

## cables_mt.csv

Cables candidatos para repotenciar las líneas de MT (20 kV): HEPRZ1 12/20 kV con conductor de
aluminio, secciones normalizadas por Iberdrola (i-DE, distribuidora de la zona de Bilbao).

| Columna | Origen |
| --- | --- |
| `r_ohm_per_km` | Resistencia en alterna a 105 ºC. Ficha pública Prysmian *VULPREN Class HEPRZ1 AL 12/20 kV* (cable según Iberdrola NI 56.43.01). |
| `x_ohm_per_km`, `c_nf_per_km` | Reactancia a 50 Hz y capacidad (µF/km × 1000). Misma ficha. |
| `max_i_ka` | Intensidad admisible bajo tubo enterrado. Misma ficha; la norma de referencia es UNE 211435-2:2021, tabla A.2 (condiciones tipo del anexo A.1). |
| `capex_eur_per_km`, `om_eur_per_km_year`, `codigo_ti` | Valores unitarios de referencia de la Orden IET/2660/2015, anexo I (líneas subterráneas 24 kV ≥ U > 17,5 kV, simple circuito). |

Ficha: https://es.prysmian.com/sites/es.prysmian.com/files/media/products/Vulpren-Class-HEPRZ1-AL-Fca-MAY26.pdf

Las normas UNE solo se citan; su contenido no se reproduce en este repositorio (licencia AENOR).
Justificación completa: decisiones D11, D12, D14 y D15 de docs/hipotesis_escenarios.md.
