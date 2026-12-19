"""Busca las estaciones de Euskalmet cercanas a Bilbao y lista sus sensores.

Uso (desde la raíz del repo, con EUSKALMET_PRIVATE_KEY y EUSKALMET_EMAIL exportadas):
    python scripts/datos/euskalmet_estaciones_bilbao.py

Lee data/euskalmet/estaciones.json (listado de /euskalmet/stations), toma la
versión más reciente de cada estación, filtra por distancia a Bilbao y guarda
el resultado en data/euskalmet/estaciones_bilbao.json. Al final pide la
descripción de cada tipo de sensor encontrado para identificar el de irradiación.
"""

import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from euskalmet_api import get, make_token  # noqa: E402

BILBAO_LAT, BILBAO_LON = 43.26, -2.93
RADIO_KM = 20.0
ENTRADA = Path("data/euskalmet/estaciones.json")
SALIDA = Path("data/euskalmet/estaciones_bilbao.json")


def distancia_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def main():
    token = make_token(os.environ["EUSKALMET_PRIVATE_KEY"], os.environ["EUSKALMET_EMAIL"])
    listado = json.loads(ENTRADA.read_text(encoding="utf-8"))

    # Última versión de cada estación
    ultima = {}
    for e in listado:
        sid = e["stationId"]
        if sid not in ultima or e["snapshotDate"] > ultima[sid]["snapshotDate"]:
            ultima[sid] = e
    print(f"{len(ultima)} estaciones distintas; consultando detalles...")

    cercanas = []
    for sid, e in sorted(ultima.items()):
        try:
            d = get("/" + e["key"], token)
        except Exception as exc:  # noqa: BLE001
            print(f"  {sid}: error {exc}")
            continue
        pos = d.get("position", {}).get("position", {}).get("GOOGLE")
        if not pos:
            continue
        dist = distancia_km(BILBAO_LAT, BILBAO_LON, pos["y"], pos["x"])
        if dist > RADIO_KM:
            continue
        sensores = sorted({s["sensorKey"].split("/")[-1] for s in d.get("sensors", [])})
        cercanas.append({
            "stationId": sid,
            "nombre": d["name"]["SPANISH"],
            "municipio": d.get("municipality", {}).get("SPANISH"),
            "tipo": d.get("stationType"),
            "lat": pos["y"],
            "lon": pos["x"],
            "altitud": d.get("altitude"),
            "dist_km": round(dist, 1),
            "snapshot": d.get("snapshotDate"),
            "sensores": sensores,
        })

    cercanas.sort(key=lambda c: c["dist_km"])
    SALIDA.write_text(json.dumps(cercanas, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\n{len(cercanas)} estaciones a menos de {RADIO_KM:.0f} km de Bilbao:\n")
    for c in cercanas:
        print(f"{c['stationId']:6} {c['dist_km']:5.1f} km  {c['tipo'] or '':14} "
              f"{c['nombre']} ({c['municipio']})  sensores: {', '.join(c['sensores'])}")

    # Descripción de cada tipo de sensor (para encontrar el de irradiación)
    codigos = sorted({s for c in cercanas for s in c["sensores"]})
    print("\nTipos de sensor encontrados:")
    for cod in codigos:
        try:
            s = get(f"/euskalmet/sensors/{cod}", token)
            nombre = s.get("name", {}).get("SPANISH") if isinstance(s.get("name"), dict) else s.get("name")
            print(f"  {cod}: {nombre or json.dumps(s, ensure_ascii=False)[:200]}")
        except Exception as exc:  # noqa: BLE001
            print(f"  {cod}: sin descripción ({exc})")


if __name__ == "__main__":
    main()
