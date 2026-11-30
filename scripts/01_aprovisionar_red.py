#!/usr/bin/env python3
"""
FASE 3 - Script 01: aprovisionamiento masivo de Loopbacks y OSPF.

Recorre secuencialmente los 5 routers (192.168.1.1 a 192.168.1.5), crea
Loopback10/20/30 con su IP y descripcion, y publica las redes en OSPF 1 area 0.
Las credenciales se leen de .env mediante config_redandina.py.
"""
from __future__ import annotations

import sys

from netmiko import NetmikoAuthenticationException, NetmikoTimeoutException

from config_redandina import (
    MODO_SIMULACION,
    ROUTERS,
    asegurar_directorios,
    conectar,
    construir_comandos_aprovisionamiento,
    escribir_log,
    validar_credenciales,
)


def aprovisionar_router(router: dict) -> bool:
    """Configura un router. Devuelve True si el aprovisionamiento fue exitoso."""
    print(f"\n[{ROUTERS.index(router) + 1}/{len(ROUTERS)}] {router['hostname']} "
          f"({router['ip_gestion']}) - Sede {router['sede']}")
    comandos = construir_comandos_aprovisionamiento(router)
    try:
        conexion = conectar(router)
        try:
            salida = conexion.send_config_set(comandos)
            if salida:
                print("   Comandos aplicados correctamente.")
            for loopback in router["loopbacks"]:
                print(f"   + {loopback['nombre']:<11} {loopback['ip']:<12} "
                      f"{loopback['descripcion']}")
            print("   + OSPF 1 / area 0: red 192.168.1.0 0.0.0.255 y Loopbacks")
        finally:
            conexion.disconnect()
        escribir_log(
            f"Aprovisionamiento OK en {router['hostname']} ({router['ip_gestion']}): "
            "3 Loopbacks + OSPF area 0",
        )
        return True
    except NetmikoTimeoutException as error:
        print(f"   [ERROR] {router['hostname']} inalcanzable: {error}")
        escribir_log(
            f"Aprovisionamiento FALLIDO: {router['hostname']} ({router['ip_gestion']}) "
            f"no responde por SSH: {error}",
            "ERROR",
        )
    except NetmikoAuthenticationException as error:
        print(f"   [ERROR] Autenticacion rechazada en {router['hostname']}: {error}")
        escribir_log(
            f"Autenticacion rechazada en {router['hostname']}: {error}", "ERROR"
        )
    except Exception as error:  # noqa: BLE001 - se reporta y se continua
        print(f"   [ERROR] {router['hostname']}: {error}")
        escribir_log(f"Error aprovisionando {router['hostname']}: {error}", "ERROR")
    return False


def main() -> int:
    print("=" * 68)
    print(" RED-ANDINA TELECOM - APROVISIONAMIENTO MASIVO (FASE 3 / SCRIPT 01)")
    print("=" * 68)
    print(f" Routers objetivo : {len(ROUTERS)}")
    print(f" Modo             : {'SIMULACION LOCAL' if MODO_SIMULACION else 'SSH REAL (GNS3)'}")
    asegurar_directorios()
    validar_credenciales()
    escribir_log(
        f"Inicio de aprovisionamiento masivo en modo "
        f"{'simulacion' if MODO_SIMULACION else 'SSH real'}"
    )

    exitosos = 0
    for router in ROUTERS:
        if aprovisionar_router(router):
            exitosos += 1

    print("\n" + "-" * 68)
    print(f" RESULTADO: {exitosos}/{len(ROUTERS)} routers aprovisionados")
    print(f" Loopbacks creadas: {exitosos * 3} de {len(ROUTERS) * 3}")
    print("-" * 68)
    escribir_log(
        f"Fin de aprovisionamiento: {exitosos}/{len(ROUTERS)} routers OK, "
        f"{exitosos * 3} Loopbacks configuradas",
        "INFO" if exitosos == len(ROUTERS) else "ERROR",
    )
    return 0 if exitosos == len(ROUTERS) else 1


if __name__ == "__main__":
    sys.exit(main())
