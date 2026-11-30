#!/usr/bin/env python3
"""
FASE 3 - Script 02: respaldo masivo de configuracion y tabla de rutas.

Genera 10 archivos en backups/: running_<HOST>_<ANIO>.txt y
rutas_<HOST>_<ANIO>.txt para los 5 routers.
"""
from __future__ import annotations

import sys
from datetime import datetime

from netmiko import NetmikoAuthenticationException, NetmikoTimeoutException

from config_redandina import (
    BACKUPS_DIR,
    MODO_SIMULACION,
    ROUTERS,
    asegurar_directorios,
    conectar,
    escribir_log,
    nombre_archivo_backup,
    validar_credenciales,
)


def respaldar_router(router: dict, anio: int) -> list[str]:
    """Extrae running-config y show ip route, y guarda los 2 archivos."""
    print(f"\n[{ROUTERS.index(router) + 1}/{len(ROUTERS)}] {router['hostname']} "
          f"({router['ip_gestion']})")
    archivos: list[str] = []
    conexion = conectar(router)
    try:
        configuracion = conexion.send_command("show running-config", read_timeout=60)
        rutas = conexion.send_command("show ip route", read_timeout=60)
    finally:
        conexion.disconnect()

    ruta_running = BACKUPS_DIR / nombre_archivo_backup(router, "running", anio)
    ruta_rutas = BACKUPS_DIR / nombre_archivo_backup(router, "rutas", anio)
    ruta_running.write_text(configuracion.rstrip() + "\n", encoding="utf-8")
    ruta_rutas.write_text(rutas.rstrip() + "\n", encoding="utf-8")
    archivos.extend([str(ruta_running), str(ruta_rutas)])
    print(f"   + {ruta_running.name}  ({len(configuracion.splitlines())} lineas)")
    print(f"   + {ruta_rutas.name}  ({len(rutas.splitlines())} lineas)")
    escribir_log(
        f"Backup OK {router['hostname']}: {ruta_running.name} y {ruta_rutas.name}"
    )
    return archivos


def main() -> int:
    print("=" * 68)
    print(" RED-ANDINA TELECOM - RESPALDO MASIVO (FASE 3 / SCRIPT 02)")
    print("=" * 68)
    asegurar_directorios()
    validar_credenciales()
    anio = datetime.now().year
    print(f" Fecha de respaldo: {datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f" Destino          : {BACKUPS_DIR}")
    print(f" Modo             : {'SIMULACION LOCAL' if MODO_SIMULACION else 'SSH REAL (GNS3)'}")
    escribir_log(f"Inicio de respaldo masivo (anio {anio})")

    generados: list[str] = []
    fallidos = 0
    for router in ROUTERS:
        try:
            generados.extend(respaldar_router(router, anio))
        except (NetmikoTimeoutException, NetmikoAuthenticationException) as error:
            fallidos += 1
            print(f"   [ERROR] {router['hostname']} inalcanzable: {error}")
            escribir_log(
                f"Backup FALLIDO en {router['hostname']} ({router['ip_gestion']}): {error}",
                "ERROR",
            )
        except Exception as error:  # noqa: BLE001 - se reporta y se continua
            fallidos += 1
            print(f"   [ERROR] {router['hostname']}: {error}")
            escribir_log(f"Backup FALLIDO en {router['hostname']}: {error}", "ERROR")

    print("\n" + "-" * 68)
    print(f" RESULTADO: {len(generados)} archivos generados "
          f"({len(ROUTERS) - fallidos}/{len(ROUTERS)} routers)")
    print(f" Carpeta: {BACKUPS_DIR}")
    print("-" * 68)
    escribir_log(f"Fin de respaldo: {len(generados)} archivos generados")
    return 0 if len(generados) == 10 else 1


if __name__ == "__main__":
    sys.exit(main())
