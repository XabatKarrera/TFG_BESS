"""Parche: --limite en a2_trayectoria.py (robustez del Apéndice B: límite efectivo del MILP del Artículo 1,
≈ 77,4 %, en lugar del 80 % AC). Las salidas llevan el sufijo _lim<valor> y no pisan el caso central.
Uso desde la raíz del repo:  python parche_limite.py   (luego se puede borrar)"""
from pathlib import Path

p = Path("scripts/articulo2/a2_trayectoria.py"); s = p.read_text()
pares = [
('''    ap.add_argument("--un-agregador", action="store_true", help="como en a2_montecarlo.py")
    args = ap.parse_args()
    global SALIDA, SALIDA_S''',
'''    ap.add_argument("--un-agregador", action="store_true", help="como en a2_montecarlo.py")
    ap.add_argument("--limite", type=float, default=None,
                    help="límite de carga en %% (por defecto el de a2_curva_oferta_bateria, 80 %%); p. ej. 77.4")
    args = ap.parse_args()
    global SALIDA, SALIDA_S
    if args.limite is not None and args.limite != CB.LIMITE_PCT:
        CB.LIMITE_PCT = args.limite
        suf_l = f"_lim{args.limite:g}"
        SALIDA, SALIDA_S = (x.with_name(x.stem + suf_l + x.suffix) for x in (SALIDA, SALIDA_S))
        print(f"Sensibilidad: límite de carga del {args.limite:g} % · sufijo {suf_l}")'''),
]
for a, b in pares:
    if b in s:
        print("ya aplicado"); break
    assert a in s, "No encuentro el bloque esperado en a2_trayectoria.py"
    s = s.replace(a, b, 1)
else:
    p.write_text(s); print("OK scripts/articulo2/a2_trayectoria.py")
