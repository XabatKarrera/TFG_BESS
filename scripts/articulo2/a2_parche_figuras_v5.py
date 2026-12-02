"""Artículo 2 · SEGAN · figuras v5: casos con ventana adaptable (zona 1 _va, zona 2 _va_ws) y años de aplazamiento
frente a la referencia sin mercado (T0). Cambia a2_figuras.py, a2_vf.py y a2_graphical_abstract.py.
Fig. 4b: zonas 1 y 2 (y zona 2 + batería), banda de 4 semillas n = 2000 en la zona 1.
Fig. 5 y resumen gráfico: etiqueta = año del refuerzo ('33 = 2033), que no depende de T0(p). Idempotente; *.antes_v5.
"""
from pathlib import Path
D = Path("scripts/articulo2")
GLOBAL = [("tray2_2c_ac_th1_agrresve_uno_n2000", "tray2_2c_va_ac_th1_agrresve_uno_n2000"),
          ("tray2_ac_th0.667_agrresve_uno", "tray2_2c_va_ac_th0.667_agrresve_uno_n2000"),
          ("tray2_z2_2c_ac_n2000", "tray2_z2_2c_va_ws_ac_n2000"),
          ("tray2_2c_ac_n2000", "tray2_2c_va_ac_n2000")]
PARCHES = {
    "a2_figuras.py": [
        ("MM = 1 / 25.4\n", "MM = 1 / 25.4\nZ1C, Z2C = \"tray2_2c_va_ac_n2000\", \"tray2_z2_2c_va_ws_ac_n2000\"   # v5\n"),
        ('    sem = [curva(c) for c in ("tray2_ac", "tray2_ac_s2027", "tray2_ac_s2028", "tray2_ac_s2029")\n',
         '    sem = [curva(c) for c in (Z1C, "tray2_2c_va_ac_s2027_n2000", "tray2_2c_va_ac_s2028_n2000",\n'
         '                              "tray2_2c_va_ac_s2029_n2000")\n'),
        ('''    bx.fill_between(S.p_min, S["min"], S["max"], step="mid", color=C["b"], alpha=0.18, lw=0,
                    label="Range over 4 seeds (n = 400)")
    bx.step(cen.p_min, cen.anios_aplazamiento, where="mid", color=C["b"], label="Zone 1, n = 2000")
    bx.plot(cen.p_min, cen.anios_aplazamiento, "o", color=C["b"])
    bx.set_xlabel("Required reliability $p_{min}$")
    bx.set_ylabel("Years of deferral (from 2029)")
    bx.set_ylim(0, 6.2)
    bx.set_title("(b) Reliability–deferral curve, zone 1", loc="left")
    bx.legend(frameon=False, loc="lower left")
''', '''    bx.fill_between(S.p_min, S["min"], S["max"], step="mid", color=C["b"], alpha=0.18, lw=0,
                    label=f"Zone 1, range over {len(sem)} seeds")
    c2, c2b = curva(Z2C), curva(Z2C, True)
    for cv, col, ls, mk, lab, dy in ((cen, C["b"], "-", "o", "Zone 1", 0.0), (c2, C["o"], "-", "s", "Zone 2", 0.0),
                                     (c2b, C["o"], "--", "s", "Zone 2 + battery", 0.08)):
        bx.step(cv.p_min, cv.anios_aplazamiento + dy, where="mid", color=col, ls=ls, label=lab)
        bx.plot(cv.p_min, cv.anios_aplazamiento + dy, mk, color=col, mfc="white" if ls == "--" else col)
    bx.set_xlabel("Required reliability $p_{min}$")
    bx.set_ylabel("Years of deferral (vs. no market)")
    bx.set_ylim(0, 7.6)
    bx.set_title("(b) Reliability–deferral curve", loc="left")
    bx.legend(frameon=False, loc="upper right", fontsize=6)
'''),
        ('                   cen[["p_min", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_n2000"),\n',
         '                   cen[["p_min", "T0", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_z1"),\n'
         '                   c2[["p_min", "T0", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_z2"),\n'
         '                   c2b[["p_min", "T0", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_z2_bat"),\n'),
        ("                x, y, t = r.p_min_conjunta, r.beneficio_med_keur, int(r.anios_aplazamiento)\n",
         "                x, y, t = r.p_min_conjunta, r.beneficio_med_keur, int(r.T_plan) + 1   # año del refuerzo\n"),
        ("                ax.annotate(str(t), (x, y),", "                ax.annotate(f\"\\u2019{t % 100:02d}\", (x, y),"),
        ('    axs[0].set_ylabel("Expected benefit of best plan (k€, NPV 2026)")\n',
         '    axs[0].set_ylabel("Expected benefit of best plan (k€, NPV 2026)")\n'
         '    axs[1].text(0.98, 0.98, "labels: reinforcement year", transform=axs[1].transAxes, ha="right", va="top",\n'
         '                fontsize=5.5, color="#555555")\n'),
    ],
    "a2_graphical_abstract.py": [
        ("        t = int(r.anios_aplazamiento)\n", "        t = int(r.T_plan) + 1                                         # año del refuerzo\n"),
        ('            ax.annotate(f"{t} y",', '            ax.annotate(f"\\u2019{t % 100:02d}",'),
        ('    ax.set_ylabel("Expected benefit (k€)")\n',
         '    ax.set_ylabel("Expected benefit (k€)")\n'
         '    ax.text(0.02, 0.98, "labels: reinforcement year", transform=ax.transAxes, ha="left", va="top",\n'
         '            fontsize=5.5, color=TXT2)\n'),
    ],
    "a2_vf.py": [
        ('CASOS = {"z1": ["tray2_ac_n2000", "tray2_2c_ac_n2000"], "z2": ["tray2_z2_ac_n2000", "tray2_z2_2c_ac_n2000"]}\n',
         'CASOS = {"z1": ["tray2_2c_va_ac_n2000"], "z2": ["tray2_z2_2c_va_ws_ac_n2000"]}   # v5\n'),
    ],
}
for nombre, cambios in PARCHES.items():
    F = D / nombre
    s = F.read_text()
    if "_va_" in s:
        print(f"{nombre}: ya aplicado"); continue
    for viejo, nuevo in cambios:
        n = s.count(viejo)
        if n != 1:
            raise SystemExit(f"ABORTO en {nombre}: el texto aparece {n} veces (debe ser 1): {viejo[:70]!r}")
        s = s.replace(viejo, nuevo)
    if nombre != "a2_vf.py":
        for viejo, nuevo in GLOBAL:
            s = s.replace(viejo, nuevo)
    F.with_suffix(".py.antes_v5").write_text(F.read_text())
    F.write_text(s)
    print(f"{nombre}: parche aplicado")
