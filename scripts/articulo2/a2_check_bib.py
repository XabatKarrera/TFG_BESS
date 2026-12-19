"""Artículo 2 · SEGAN · Fase 7: comprobación de la bibliografía contra Crossref (necesita internet; no cambia nada).

Para cada entrada citada en los .tex:
  · con DOI: consulta https://api.crossref.org/works/<doi> y compara año, volumen, páginas/número de artículo,
    primer autor y título (similitud) con el .bib;
  · @article sin DOI: busca por título en Crossref y propone el DOI más parecido (o dice que no hay).
Resultado: OK / REVISAR (con el motivo) / SIN-DOI / ERROR, en pantalla y en results/articulo2/check_bib.csv.
Uso: python scripts/articulo2/a2_check_bib.py [--bib paper/articulo2/articulo2_refs_segan.bib] [--tex paper/articulo2]
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

UA = {"User-Agent": "TFG-BESS-articulo2/1.0 (mailto:franciscojavier.asensio@ehu.eus)"}


def crossref(url: str) -> dict | None:
    for intento in range(4):                                           # 429: esperar y reintentar
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)["message"]
        except urllib.error.HTTPError as e:
            if e.code == 429 and intento < 3:
                time.sleep(5 * (intento + 1)); continue
            return {"_error": f"HTTPError {e.code}"}
        except Exception as e:                                         # sin red, etc.
            return {"_error": f"{type(e).__name__}: {e}"}


def campos(entrada: str) -> dict:
    out = {}
    for m in re.finditer(r"(\w+)\s*=\s*\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", entrada):
        out[m.group(1).lower()] = re.sub(r"\s+", " ", m.group(2)).strip()
    return out


def limpio(t: str) -> str:
    t = re.sub(r"\\[\'`^\"~=.]", "", t or "")                        # acentos de LaTeX: Mart{\'\i}nez -> Martinez
    t = re.sub(r"\\[a-zA-Z]+|[{}\\$]", "", t.replace("\\i", "i"))
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()   # Martínez -> Martinez
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t.lower()).split())


def sim(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, limpio(a), limpio(b)).ratio()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bib", default="paper/articulo2/articulo2_refs_segan.bib")
    ap.add_argument("--tex", default="paper/articulo2")
    a = ap.parse_args()
    tex = " ".join(f.read_text(encoding="utf-8") for f in Path(a.tex).glob("*.tex"))
    citas = {k.strip() for g in re.findall(r"\\cite(?:\[[^]]*\])?\{([^}]*)\}", tex) for k in g.split(",")}
    bib = Path(a.bib).read_text(encoding="utf-8")
    filas = []
    for e in re.split(r"\n(?=@)", bib):
        m = re.match(r"@(\w+)\{([^,]+),", e)
        if not m or m.group(2) not in citas:
            continue
        tipo, clave, f = m.group(1).lower(), m.group(2), campos(e)
        fila = {"clave": clave, "tipo": tipo, "doi": f.get("doi", ""), "estado": "", "motivo": "", "crossref": ""}
        if f.get("doi"):
            r = crossref("https://api.crossref.org/works/" + urllib.parse.quote(f["doi"]))
            if "_error" in r:
                fila.update(estado="ERROR", motivo=r["_error"])
            else:
                motivos = []
                anio = (r.get("published-print") or r.get("published-online") or r.get("issued") or {}).get("date-parts", [[None]])[0][0]
                vol, pag = r.get("volume", ""), r.get("page") or r.get("article-number", "")
                autor = (r.get("author") or [{}])[0].get("family", "")
                titulo = (r.get("title") or [""])[0]
                if f.get("year") and anio and str(anio) != f["year"]:
                    motivos.append(f"año {f['year']} ≠ {anio}")
                if f.get("volume") and vol and vol != f["volume"]:
                    motivos.append(f"volumen {f['volume']} ≠ {vol}")
                pb = f.get("pages", "").replace("--", "-")
                if pb and pag and pb != pag.replace("--", "-"):
                    motivos.append(f"páginas {pb} ≠ {pag}")
                if autor and limpio(autor) not in limpio(f.get("author", "")):
                    motivos.append(f"primer autor «{autor}» no está en author")
                if sim(f.get("title", ""), titulo) < 0.85:
                    motivos.append(f"título distinto (similitud {sim(f.get('title', ''), titulo):.2f})")
                fila.update(estado="REVISAR" if motivos else "OK", motivo="; ".join(motivos),
                            crossref=f"{autor} {anio} {(r.get('container-title') or [''])[0]} {vol}, {pag}: {titulo[:70]}")
            time.sleep(1.0)
        elif tipo == "article":
            q = urllib.parse.quote(re.sub(r"[{}\\]", "", f.get("title", "")))
            r = crossref(f"https://api.crossref.org/works?query.bibliographic={q}&rows=1&select=DOI,title,container-title,issued")
            if "_error" in r:
                fila.update(estado="ERROR", motivo=r["_error"])
            else:
                it = (r.get("items") or [{}])[0]
                s = sim(f.get("title", ""), (it.get("title") or [""])[0])
                fila.update(estado="SIN-DOI", motivo=(f"candidato {it.get('DOI')} (similitud {s:.2f})" if s >= 0.85
                                                     else "Crossref no tiene un DOI que encaje"),
                            crossref=(it.get("title") or [""])[0][:80])
            time.sleep(1.0)
        else:
            fila.update(estado="NO-ARTICULO", motivo="literatura gris: comprobar URL y fecha de acceso a mano")
        filas.append(fila)
    df = pd.DataFrame(filas).sort_values(["estado", "clave"])
    out = Path("results/articulo2/check_bib.csv")
    df.to_csv(out, index=False)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_colwidth", 110)
    print(df.estado.value_counts().to_string())
    print(df[df.estado.isin(["REVISAR", "SIN-DOI", "ERROR"])][["clave", "estado", "motivo", "crossref"]].to_string(index=False))
    print(f"\n{len(citas)} claves citadas; escrito {out}")


if __name__ == "__main__":
    main()
