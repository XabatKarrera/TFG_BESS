# Artículo 2 · SEGAN · paquete del manuscrito (02-12-2026)

Descomprimir en la raíz del repo (~/proyectos/tfg-bess). Sustituye los .tex del manuscrito por la última versión.

## Contenido
- main.tex: elsarticle, portada, resumen, keywords, \input de las secciones y declaraciones.
- s1_s2_intro, s3_method, s4_case, s5_results, s6_discussion (§6 y §7), s8_conclusions.
- supplementary.tex: S1–S10, compila aparte.
- highlights.txt: se sube como fichero aparte.
- articulo2_refs_segan.bib: revistas abreviadas según ISO 4 / LTWA.
- scripts/articulo2/coherencia_art2.py (80 comprobaciones) y a2_check_bib.py (DOI contra Crossref).

## Antes de descomprimir
El main.tex que había en paper/articulo2 es otro, con claves EU2019_944 y fig1_method. Apártalo:
    cd ~/proyectos/tfg-bess/paper/articulo2 && mkdir -p archivo
    mv main.tex archivo/main_anterior.tex; mv s0_s8_abstract_conclusions.tex archivo/ 2>/dev/null

## Después
    cd ~/proyectos/tfg-bess && unzip -o ~/Descargas/articulo2_segan_2026-12-02.zip
    cp results/articulo2/figuras/fig{2,3,4,5,6,7}.pdf results/articulo2/figuras/graphical_abstract.pdf paper/articulo2/figuras/
    cd paper/articulo2 && conda activate tex
    tectonic main.tex 2>&1 | grep -i "error\|undefined\|not found" | head -n 30
    tectonic supplementary.tex 2>&1 | grep -i "error\|undefined\|not found" | head -n 30
    cd ~/proyectos/tfg-bess && conda activate bess-research
    python scripts/articulo2/coherencia_art2.py --tex paper/articulo2 | head -n 5
    python scripts/articulo2/a2_check_bib.py
