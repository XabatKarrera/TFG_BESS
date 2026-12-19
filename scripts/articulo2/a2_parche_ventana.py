"""Artículo 2 · SEGAN · parche «ventana adaptable» (--ventana-adaptable, sufijo _va) para a2_trayectoria_v2.py.
Ventana del año t = meses × horas del día (× laborables) con necesidad en la previsión alta (ε = +δ), nunca menor
que la estándar (dic–feb, 19–22 h, 198 h). Costes por hora de disponibilidad (SRAD, 2 × SRAD) × H_t/198.
Escribe results/articulo2/ventana{suf}.csv. Idempotente.
"""
from pathlib import Path

F = Path("scripts/articulo2/a2_trayectoria_v2.py")
s = F.read_text()
if "--ventana-adaptable" in s:
    print("Ya aplicado; no hago nada.")
    raise SystemExit(0)

CAMBIOS = [
    ("CV_AGREGADO = 0.15\n",
     "CV_AGREGADO = 0.15\n\n\n"
     "def ventana_adaptable(Vup: np.ndarray, idx: pd.DatetimeIndex) -> np.ndarray:\n"
     "    \"\"\"Meses × horas del día (× laborables) que contienen todas las horas con necesidad de la previsión alta.\"\"\"\n"
     "    h = Vup > 1e-9\n"
     "    if not h.any():\n"
     "        return np.zeros(len(Vup), dtype=bool)\n"
     "    lab = np.asarray(idx.dayofweek < 5)\n"
     "    w = np.asarray(idx.month.isin(sorted(set(idx.month[h]))) & idx.hour.isin(sorted(set(idx.hour[h]))))\n"
     "    if not (h & ~lab).any():\n"
     "        w &= lab\n"
     "    return w\n"),
    ('    ap.add_argument("--dos-carteras", action="store_true", help="compara cartera con y sin batería (sufijo _2c)")\n',
     '    ap.add_argument("--dos-carteras", action="store_true", help="compara cartera con y sin batería (sufijo _2c)")\n'
     '    ap.add_argument("--ventana-adaptable", action="store_true",\n'
     '                    help="la ventana de cada año cubre la necesidad de la previsión alta (sufijo _va)")\n'),
    ('("_2c" if a.dos_carteras else "")',
     '("_2c" if a.dos_carteras else "") + ("_va" if a.ventana_adaptable else "")'),
    ("    nh, L25, W = necesidad_horaria(a.necesidad, a.limite, anios)\n",
     "    nh, L25, W = necesidad_horaria(a.necesidad, a.limite, anios)\n"
     "    IDX = pd.DatetimeIndex(pd.read_parquet(CB.AC).index)\n"
     "    if len(IDX) != len(W):\n"
     "        sys.exit(f\"Calendario: {len(IDX)} horas frente a {len(W)} de la ventana\")\n"
     "    ventanas = []\n"),
    ("        d.p_ve = float(ve.p_min_H_mw.sum())\n",
     "        d.p_ve = float(ve.p_min_H_mw.sum())\n"
     "        Wt = W\n"
     "        if a.ventana_adaptable:\n"
     "            Vup = perturbar(nh[t], L25, a.delta, a.limite)\n"
     "            Wt = W | ventana_adaptable(Vup, IDX)\n"
     "            MC.K_SRAD = S.SRAD_EUR_MW_H * int(Wt.sum()) / 1e3\n"
     "            vt = {\"anio\": t, \"horas\": int(Wt.sum()), \"meses\": \" \".join(map(str, sorted(set(IDX.month[Wt])))),\n"
     "                  \"horas_dia\": \" \".join(map(str, sorted(set(IDX.hour[Wt])))),\n"
     "                  \"solo_laborables\": bool(not (Wt & ~np.asarray(IDX.dayofweek < 5)).any()),\n"
     "                  \"K_SRAD_keur_mw\": round(MC.K_SRAD, 3)}\n"
     "            ventanas.append(vt)\n"
     "            print(f\"  ventana {t}: {vt}\")\n"),
    ("            ev = eventos(Vh, W)\n", "            ev = eventos(Vh, Wt)\n"),
    ('    L.round(5).to_csv(OUT / f"tray2{suf}_sorteos.csv", index=False)\n',
     '    L.round(5).to_csv(OUT / f"tray2{suf}_sorteos.csv", index=False)\n'
     '    if ventanas:\n'
     '        pd.DataFrame(ventanas).to_csv(OUT / f"ventana{suf}.csv", index=False)\n'),
]
for viejo, nuevo in CAMBIOS:
    n = s.count(viejo)
    if n != 1:
        raise SystemExit(f"ABORTO: el texto aparece {n} veces (debe ser 1): {viejo[:70]!r}")
    s = s.replace(viejo, nuevo)
F.with_suffix(".py.antes_va").write_text(F.read_text())
F.write_text(s)
print(f"Parche aplicado a {F} (copia en {F.with_suffix('.py.antes_va')}).")
