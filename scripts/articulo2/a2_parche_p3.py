"""Parche p3 (idempotente):
  1) a2_trayectoria_v2.py: --dos-carteras (sufijo _2c). Compara la cartera con batería y sin ella y se queda con
     la que cumple el objetivo de entrega al menor pago (si ninguna lo cumple, la de mayor P(entrega)).
  2) a2_trayectoria_v2.py, regla: m_VAN solo con los años desde la primera necesidad de cada sorteo.
  3) a2_plazo_fallo_v2.py: R_t, pagos y fallos solo cuentan desde la primera necesidad de cada sorteo.
"""
from pathlib import Path

D = Path("scripts/articulo2")


def parchear(ruta, cambios, marca):
    s = ruta.read_text()
    if marca in s:
        print(f"{ruta.name}: ya parcheado ({marca})")
        return
    for viejo, _ in cambios:
        if viejo not in s:
            raise SystemExit(f"{ruta.name}: NO encuentro\n---\n{viejo}\n---\nNo cambio nada.")
    for viejo, nuevo in cambios:
        s = s.replace(viejo, nuevo, 1)
    ruta.write_text(s)
    print(f"{ruta.name}: parcheado ({marca})")


TR = D / "a2_trayectoria_v2.py"
parchear(TR, [
    ("def procurar(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo):\n",
     "def _procurar1(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo):\n"),
    ("def bateria2(d: MC.Datos,",
     'DOS_CARTERAS = False\n\n\n'
     'def procurar(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo):\n'
     '    """Con --dos-carteras compara la cartera con batería y sin ella (la batería va al final de of, así que\n'
     '    los números aleatorios comunes de las demás ofertas no cambian) y se queda con la que cumple el objetivo\n'
     '    de entrega al menor pago; si ninguna lo cumple, con la de mayor P(entrega)."""\n'
     '    r1 = _procurar1(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo)\n'
     '    if not DOS_CARTERAS or not any(o.tipo == "BAT" for o in of):\n'
     '        return r1\n'
     '    r0 = _procurar1([o for o in of if o.tipo != "BAT"], V, techo, regla, ev, U, a_bat, dur_bat, objetivo)\n'
     '\n'
     '    def clave(r):\n'
     '        ok, pg, pe = r[0], r[1], r[2]\n'
     '        cumple = bool(ok) and pe == pe and pe >= objetivo\n'
     '        return (cumple, bool(ok), -pg if cumple else (pe if pe == pe else -1.0))\n'
     '    return max([r0, r1], key=clave)\n\n\n'
     'def bateria2(d: MC.Datos,'),
    ('    ap.add_argument("--zona",',
     '    ap.add_argument("--dos-carteras", action="store_true", help="compara cartera con y sin batería (sufijo _2c)")\n'
     '    ap.add_argument("--zona",'),
    ("    global ZONA\n    ZONA = a.zona\n",
     "    global ZONA, DOS_CARTERAS\n    ZONA = a.zona\n    DOS_CARTERAS = a.dos_carteras\n"),
    ('    suf = (("_z2" if a.zona == "z2" else "") + f"_{a.necesidad}"',
     '    suf = (("_z2" if a.zona == "z2" else "") + ("_2c" if a.dos_carteras else "") + f"_{a.necesidad}"'),
], "DOS_CARTERAS = False")

parchear(TR, [
    ('        pago = g.pivot(index="sorteo", columns="anio", values="pago_keur").astype(float).fillna(0.0)\n'
     '        anios = cub.columns\n',
     '        pago = g.pivot(index="sorteo", columns="anio", values="pago_keur").astype(float).fillna(0.0)\n'
     '        anios = cub.columns\n'
     '        post = (g.pivot(index="sorteo", columns="anio", values="V_mw").fillna(0.0) > 1e-6).cummax(axis=1)\n'),
    ('                ahorro = float(((R[yrs] - pago.loc[i, yrs]) * df[yrs]).sum())\n'
     '                res.append((len(yrs), ahorro, float((plat * df[yrs]).sum())))\n'
     '            r = pd.DataFrame(res, columns=["anios", "ahorro", "cplat"])\n'
     '            m = r.ahorro / valor if valor and valor > 0 else r.ahorro * np.nan\n',
     '                ok = post.loc[i, yrs].to_numpy(float)          # solo años desde la primera necesidad\n'
     '                ahorro = float(((R[yrs] - pago.loc[i, yrs]) * df[yrs] * ok).sum())\n'
     '                vi = float((R[plan] * df[plan] * post.loc[i, plan].to_numpy(float)).sum()) if len(plan) else np.nan\n'
     '                res.append((len(yrs), ahorro, float((plat * df[yrs] * ok).sum()), vi))\n'
     '            r = pd.DataFrame(res, columns=["anios", "ahorro", "cplat", "valor_i"])\n'
     '            m = (r.ahorro / r.valor_i).where(r.valor_i > 0)\n'),
], "valor_i")

PF = D / "a2_plazo_fallo_v2.py"
parchear(PF, [
    ("    return res, cub, pago, En[cub.columns]\n",
     '    post = (g.pivot(index="sorteo", columns="anio", values="V_mw").fillna(0.0) > 1e-6).cummax(axis=1)\n'
     "    return res, cub, pago, En[cub.columns], post[cub.columns]\n"),
    ("def evaluar(res, cub, pago, En, R: pd.Series,", "def evaluar(res, cub, pago, En, Post, R: pd.Series,"),
    ("    phi = np.where(C, 0.0, np.where(~S, 1.0, frac))\n",
     "    PO = Post[plan].to_numpy(bool)                  # antes de la primera necesidad: ni valor ni pagos ni fallos\n"
     "    C = C | ~PO\n"
     "    phi = np.where(C, 0.0, np.where(~S, 1.0, frac))\n"),
    ("    flujo = (Rv[None, :] - np.where(S, P, 0.0) - fallo) * dfv[None, :]\n",
     "    flujo = (Rv[None, :] - np.where(S, P, 0.0) - fallo) * dfv[None, :] * PO\n"),
], "Post[plan]")
