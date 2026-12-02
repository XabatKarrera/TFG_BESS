"""Artículo 2 · SEGAN · parche «años de aplazamiento frente a la referencia sin mercado» (30-11-2026).
T0(p) = último año t con P(sin necesidad en ningún año <= t) >= p (p = 0: algún sorteo sin necesidad).
Años de aplazamiento = T_plan − T0(p) (mínimo 0). Antes: T_plan − 2028.
a2_curva_fiabilidad.py: «estricto» = cubre_estricto (sin eventos fuera); el antiguo («cubre») se llama «ventana».
a2_plazo_fallo_v2.py: años del óptimo sin exigencia -> anios_plan (= T_plan − 2028). a2_vf.py: T* = T_plan.
Idempotente; copias *.antes_t0.
"""
from pathlib import Path
D = Path("scripts/articulo2")
PARCHES = {
    "a2_curva_fiabilidad.py": [
        ("P_MIN = np.round(np.arange(0.70, 0.951, 0.05), 2)\n",
         "P_MIN = np.round(np.arange(0.70, 0.951, 0.05), 2)\n\n\n"
         "def sin_necesidad(L: pd.DataFrame) -> pd.Series:\n"
         "    \"\"\"P(ningún año <= t con necesidad), sobre los sorteos (V no depende de batería ni regla).\"\"\"\n"
         "    g = L[(L.con_bateria == L.con_bateria.iloc[0]) & (L.regla == L.regla.iloc[0])]\n"
         "    v = g.pivot(index=\"sorteo\", columns=\"anio\", values=\"V_mw\").fillna(0.0) > 1e-6\n"
         "    return (~v.cummax(axis=1)).mean()\n\n\n"
         "def t0_sin_mercado(sin: pd.Series, p: float) -> int:\n"
         "    \"\"\"Último año en que la distribuidora sin mercado no necesita aún el refuerzo con fiabilidad p.\"\"\"\n"
         "    ok = (sin >= max(p, 1e-9)).cumprod().astype(bool)\n"
         "    return int(sin.index[ok.values].max()) if ok.any() else V2.A0 - 1\n"),
        ('        if "cubre_tol" not in L:\n', '        if "cubre_tol" not in L or "cubre_estricto" not in L:\n'),
        ('        for crit, col in (("estricto", "cubre"), ("tolerante_1_evento", "cubre_tol")):\n',
         '        for crit, col in (("estricto", "cubre_estricto"), ("ventana", "cubre"), ("tolerante_1_evento", "cubre_tol")):\n'),
        ("        df[\"anios_aplazamiento\"] = df.T_plan - (V2.A0 - 1)\n",
         "        sin = sin_necesidad(L)\n"
         "        print(f\"{caso} · P(sin necesidad hasta t):\", \" \".join(f\"{t}:{x:.3f}\" for t, x in sin.items()))\n"
         "        df[\"T0\"] = df.p_min.map(lambda p: t0_sin_mercado(sin, float(p)))\n"
         "        df[\"anios_aplazamiento\"] = (df.T_plan - df.T0).clip(lower=0)\n"),
        ('        cols = ["criterio_cobertura", "p_min", "con_bateria", "regla", "T_plan", "anios_aplazamiento",\n',
         '        cols = ["criterio_cobertura", "p_min", "con_bateria", "regla", "T0", "T_plan", "anios_aplazamiento",\n'),
    ],
    "a2_plazo_fallo_v2.py": [
        ("import a2_trayectoria_v2 as V2  # noqa: E402\n",
         "import a2_trayectoria_v2 as V2  # noqa: E402\n"
         "from a2_curva_fiabilidad import sin_necesidad, t0_sin_mercado  # noqa: E402\n"),
        ('"T_plan": T, "anios_aplazamiento": 0,', '"T_plan": T, "anios_plan": 0,'),
        ('"T_plan": T, "anios_aplazamiento": k,', '"T_plan": T, "anios_plan": k,'),
        ("        E = energias(Ls, modo, lim)\n", "        E = energias(Ls, modo, lim)\n        sin = sin_necesidad(Ls)\n"),
        ("                ok = g[g.p_conjunta_T >= p]\n",
         "                ok = g[g.p_conjunta_T >= p]\n                t0 = t0_sin_mercado(sin, p)\n"),
        ('"anios_aplazamiento": int(r.anios_aplazamiento),',
         '"T0": t0, "anios_aplazamiento": max(int(r.T_plan) - t0, 0),'),
        ('"politica", "plazo", "T_plan", "anios_aplazamiento",\n',
         '"politica", "plazo", "T_plan", "anios_plan",\n'),
    ],
    "a2_vf.py": [
        ("                Ts = 2028 + int(r.anios_aplazamiento)\n", "                Ts = int(r.T_plan)\n"),
    ],
}
for nombre, cambios in PARCHES.items():
    F = D / nombre
    s = F.read_text()
    if "t0_sin_mercado" in s or "Ts = int(r.T_plan)" in s:
        print(f"{nombre}: ya aplicado"); continue
    for viejo, nuevo in cambios:
        n = s.count(viejo)
        if n != 1:
            raise SystemExit(f"ABORTO en {nombre}: el texto aparece {n} veces (debe ser 1): {viejo[:70]!r}")
        s = s.replace(viejo, nuevo)
    F.with_suffix(".py.antes_t0").write_text(F.read_text())
    F.write_text(s)
    print(f"{nombre}: parche aplicado")
