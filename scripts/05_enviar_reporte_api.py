#!/usr/bin/env python3
"""
FASE 5 - Script 05: envio del inventario JSON a la API con Bearer Token.

Lee datos/inventario_regional.json y lo publica por HTTP POST en API_URL
(https://httpbin.org/post). El token se toma de API_TOKEN en .env.
"""
from __future__ import annotations

import json
import sys

import requests

from config_redandina import (
    API_TOKEN,
    API_URL,
    DATOS_DIR,
    asegurar_directorios,
    escribir_log,
)


def construir_authorization(token: str) -> str:
    """Normaliza el token a un esquema Bearer valido."""
    token = token.strip()
    if not token:
        raise ValueError("API_TOKEN esta vacio en .env")
    if token.lower().startswith("bearer "):
        return token
    return f"Bearer {token}"


def main() -> int:
    print("=" * 68)
    print(" RED-ANDINA TELECOM - ENVIO DE REPORTE A API (FASE 5 / SCRIPT 05)")
    print("=" * 68)
    asegurar_directorios()
    ruta_json = DATOS_DIR / "inventario_regional.json"
    print(f" Inventario: {ruta_json}")
    print(f" Endpoint  : {API_URL}")

    if not ruta_json.exists():
        print(f" [ERROR] No existe {ruta_json}; ejecuta primero 04_etl_inventario.py")
        escribir_log(f"Envio API fallido: no existe {ruta_json}", "ERROR")
        return 1

    try:
        inventario = json.loads(ruta_json.read_text(encoding="utf-8"))
        authorization = construir_authorization(API_TOKEN)
    except (json.JSONDecodeError, ValueError) as error:
        print(f" [ERROR] {error}")
        escribir_log(f"Envio API fallido: {error}", "ERROR")
        return 1

    headers = {
        "Authorization": authorization,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    print(f" Routers   : {inventario.get('total_routers', '?')}")
    print(f" Token     : Bearer ****{authorization[-6:]}")
    print("\n Enviando POST...")
    try:
        respuesta = requests.post(API_URL, json=inventario, headers=headers, timeout=30)
        respuesta.raise_for_status()
    except requests.RequestException as error:
        print(f" [ERROR] Fallo la peticion HTTP: {error}")
        escribir_log(f"Envio API fallido hacia {API_URL}: {error}", "ERROR")
        return 1

    print(f" [OK] HTTP {respuesta.status_code} {respuesta.reason}")
    print(f" Content-Type: {respuesta.headers.get('Content-Type', 'n/d')}")
    try:
        eco = respuesta.json()
        print(f" httpbin url : {eco.get('url', 'n/d')}")
        print(f" Authorization recibido: {eco.get('headers', {}).get('Authorization', 'n/d')}")
        print(f" Routers recibidos: {len(eco.get('json', {}).get('routers', []))}")
    except ValueError:
        print(f" Respuesta: {respuesta.text[:300]}")

    escribir_log(
        f"Envio API OK: HTTP {respuesta.status_code} a {API_URL} con "
        f"{inventario.get('total_routers', 0)} routers"
    )
    print("\n" + "-" * 68)
    print(" Reporte enviado correctamente (200 OK).")
    print("-" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
