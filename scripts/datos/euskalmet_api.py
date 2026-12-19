"""Cliente mínimo de la API de Euskalmet (Open Data Euskadi).

Autenticación: JWT firmado con RS256 usando la CLAVE PRIVADA de la API key.
La clave pública no sirve para firmar; solo la usa Euskalmet para verificar.

Uso:
    export EUSKALMET_PRIVATE_KEY=ruta/a/privateKey.pem
    export EUSKALMET_EMAIL=tu_correo_registrado@ejemplo.com
    python euskalmet_api.py /euskalmet/<ruta-copiada-de-la-documentacion>

La ruta se copia de la documentación (apartado Stations > Station / Readings)
en https://opendata.euskadi.eus/api-euskalmet/
"""

import json
import os
import sys
import time

import jwt  # pip install pyjwt cryptography
import requests

BASE_URL = "https://api.euskadi.eus"  # producción (la documentación usa el sandbox)


def make_token(private_key_path: str, email: str, validity_s: int = 3600) -> str:
    with open(private_key_path, "rb") as f:
        private_key = f.read()
    now = int(time.time())
    payload = {
        "aud": "met01.apikey",
        "iss": "TFG_BESS",
        "exp": now + validity_s,
        "version": "1.0.0",
        "iat": now,
        "email": email,
    }
    return jwt.encode(payload, private_key, algorithm="RS256")


def get(path: str, token: str):
    url = BASE_URL + path
    r = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=60)
    r.raise_for_status()
    return r.json()


if __name__ == "__main__":
    # Uso: python euskalmet_api.py <ruta> [fichero_salida.json]
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    key_path = os.environ["EUSKALMET_PRIVATE_KEY"]
    email = os.environ["EUSKALMET_EMAIL"]
    token = make_token(key_path, email)
    data = get(sys.argv[1], token)
    if len(sys.argv) == 3:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        n = len(data) if isinstance(data, list) else 1
        print(f"Guardado en {sys.argv[2]} ({n} elementos)")
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False)[:5000])
