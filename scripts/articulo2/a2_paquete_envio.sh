#!/usr/bin/env bash
# Artículo 2 · SEGAN · carpeta de envío para Editorial Manager.
# Editorial Manager aplana las carpetas: las figuras van a la raíz y se quita "figuras/" de \includegraphics.
# Uso (desde la raíz del repo, entorno tex):  bash scripts/articulo2/a2_paquete_envio.sh
set -eu
P=paper/articulo2; E=envio_segan
rm -rf "$E" "$E.zip"; mkdir -p "$E"
cp "$P"/main.tex "$P"/s1_s2_intro.tex "$P"/s3_method.tex "$P"/s4_case.tex "$P"/s5_results.tex \
   "$P"/s6_discussion.tex "$P"/s8_conclusions.tex "$P"/articulo2_refs_segan.bib "$P"/highlights.txt "$E"/
for f in "$P"/figuras/*.pdf "$P"/figuras/*.png; do [ -e "$f" ] && cp "$f" "$E"/; done
sed -i 's#{figuras/#{#g' "$E"/*.tex

echo "== 1) figuras que pide el texto"
for g in $(grep -ho 'includegraphics\(\[[^]]*\]\)\?{[^}]*}' "$E"/s*.tex "$E"/main.tex | sed 's/.*{\(.*\)}/\1/' | sort -u); do
  ls "$E/$g".* >/dev/null 2>&1 && echo "  OK    $g" || echo "  FALTA $g"
done

echo "== 2) compilación (main.bbl incluido para Editorial Manager)"
( cd "$E" && tectonic --keep-intermediates --keep-logs main.tex >/dev/null 2>&1 ) || echo "  FALLO al compilar"
echo "  indefinidas: $(grep -c 'undefined' "$E"/main.log || true)"
( cd "$P" && tectonic supplementary.tex >/dev/null 2>&1 ) && cp "$P"/supplementary.pdf "$E"/
( cd "$E" && rm -f *.aux *.log *.blg *.out *.toc *.xdv )

echo "== 3) marcas pendientes (\\todo) que verá el editor"
grep -n '\\todo{' "$E"/*.tex | grep -v newcommand | cut -c1-120 || echo "  ninguna"

echo "== 4) highlights (≤ 85 caracteres)"
awk '{ printf "  %3d %s\n", length($0), (length($0) > 85 ? "DEMASIADO LARGO" : "ok") }' "$E"/highlights.txt

zip -qr "$E.zip" "$E" && echo "== listo: $E.zip ($(du -h "$E.zip" | cut -f1))" && ls "$E"
