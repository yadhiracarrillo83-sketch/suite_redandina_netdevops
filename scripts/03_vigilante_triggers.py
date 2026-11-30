#!/usr/bin/env python3
"""
FASE 4 - Script 03: vigilante de red con triggers y manejo de excepciones.

Trigger 1: detecta interfaces down/administratively down y ejecuta no shutdown.
Trigger 2: verifica 4 vecinos OSPF FULL en RTR-CORE-HUARAZ.
Toda novedad se registra con fecha y hora en logs/auditoria_noc.log.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime

from netmiko import NetmikoAuthenticationException, NetmikoTimeoutException

from config_redandina import (
    BASE_DIR,
    LOG_FILE,
    MODO_SIMULACION,
    ROUTERS,
    asegurar_directorios,
    conectar,
    escribir_log,
    validar_credenciales,
)

INTERFACES_VIGILADAS = {
    "FastEthernet0/1",
    "Loopback10",
    "Loopback20",
    "Loopback30",
}


def parsear_interfaces_brief(salida: str) -> list[dict]:
    """Convierte show ip interface brief en una lista de diccionarios."""
    filas: list[dict] = []
    for linea in salida.splitlines():
        partes = linea.split()
        if not partes or partes[0] == "Interface":
            continue
        if not partes[0].startswith(("FastEthernet", "GigabitEthernet", "Loopback")):
            continue
        if "administratively down" in linea:
            estado, protocolo = "administratively down", "down"
        else:
            estado, protocolo = partes[-2], partes[-1]
        filas.append(
            {
                "interfaz": partes[0],
                "ip": partes[1],
                "estado": estado,
                "protocolo": protocolo,
            }
        )
    return filas


def reparar_interfaz(conexion, hostname: str, interfaz: str, estado: str) -> bool:
    """Dispara no shutdown y confirma el nuevo estado."""
    print(f"   [TRIGGER 1] {hostname} {interfaz} en estado {estado} -> no shutdown")
    escribir_log(
        f"Trigger 1: {hostname} {interfaz} en estado {estado}; ejecutando no shutdown",
        "REPARACION",
    )
    conexion.send_config_set([f"interface {interfaz}", "no shutdown", "exit"])
    salida = conexion.send_command("show ip interface brief")
    fila = next((f for f in parsear_interfaces_brief(salida) if f["interfaz"] == interfaz), None)
    if fila and fila["estado"] == "up":
        print(f"   [OK] {hostname} {interfaz} levanto correctamente (up/up)")
        escribir_log(f"Reparacion exitosa: {hostname} {interfaz} ahora up/up", "REPARACION")
        return True
    print(f"   [ALERTA] {hostname} {interfaz} sigue caida tras no shutdown")
    escribir_log(
        f"Reparacion incompleta: {hostname} {interfaz} continua sin levantar",
        "ALERTA",
    )
    return False


def auditar_interfaces(router: dict) -> tuple[int, int]:
    """Trigger 1. Devuelve (interfaces revisadas, reparaciones)."""
    revisadas = 0
    reparaciones = 0
    conexion = conectar(router)
    try:
        salida = conexion.send_command("show ip interface brief")
        filas = parsear_interfaces_brief(salida)
        for fila in filas:
            if fila["interfaz"] not in INTERFACES_VIGILADAS:
                continue
            if fila["ip"] == "unassigned":
                continue
            revisadas += 1
            if fila["estado"] != "up" or fila["protocolo"] != "up":
                if reparar_interfaz(conexion, router["hostname"], fila["interfaz"], fila["estado"]):
                    reparaciones += 1
        if revisadas:
            print(f"   {router['hostname']}: {revisadas} interfaces auditadas, "
                  f"{reparaciones} reparadas")
    finally:
        conexion.disconnect()
    return revisadas, reparaciones


def auditar_ospf(router: dict) -> int:
    """Trigger 2. Devuelve la cantidad de vecinos OSPF en estado FULL."""
    conexion = conectar(router)
    try:
        salida = conexion.send_command("show ip ospf neighbor")
    finally:
        conexion.disconnect()
    vecinos = [linea for linea in salida.splitlines() if "FULL" in linea.upper()]
    print(f"   Vecindad OSPF en {router['hostname']}: {len(vecinos)} vecinos FULL")
    if len(vecinos) < 4:
        print(f"   [ALERTA CRITICA] {router['hostname']} tiene {len(vecinos)}/4 vecinos OSPF")
        escribir_log(
            f"Trigger 2: ALERTA CRITICA, {router['hostname']} solo tiene "
            f"{len(vecinos)}/4 vecinos OSPF FULL",
            "ALERTA",
        )
    else:
        print(f"   [OK] Vecindad OSPF completa en {router['hostname']} (4/4)")
        escribir_log(f"Trigger 2: vecindad OSPF completa en {router['hostname']} (4/4)")
    return len(vecinos)


def ejecutar_ronda(numero: int, total: int) -> tuple[int, int, int]:
    print("\n" + "=" * 68)
    print(f" RONDA {numero}/{total} - {datetime.now():%Y-%m-%d %H:%M:%S}")
    print("=" * 68)
    escribir_log(f"Ronda {numero}/{total} de auditoria iniciada")
    revisadas = reparaciones = inalcanzables = 0

    for router in ROUTERS:
        print(f"\n-> Auditando {router['hostname']} ({router['ip_gestion']})")
        try:
            r, rep = auditar_interfaces(router)
            revisadas += r
            reparaciones += rep
        except (NetmikoTimeoutException, NetmikoAuthenticationException) as error:
            inalcanzables += 1
            print(f"   [ALERTA] {router['hostname']} inalcanzable: {error}")
            escribir_log(
                f"Router inalcanzable: {router['hostname']} ({router['ip_gestion']}): {error}",
                "ALERTA",
            )
        except Exception as error:  # noqa: BLE001 - el vigilante continua
            inalcanzables += 1
            print(f"   [ALERTA] Error auditando {router['hostname']}: {error}")
            escribir_log(f"Error auditando {router['hostname']}: {error}", "ALERTA")

    print("\n-> Trigger 2: verificando vecindad OSPF del core")
    try:
        auditar_ospf(ROUTERS[0])
    except (NetmikoTimeoutException, NetmikoAuthenticationException) as error:
        print(f"   [ALERTA CRITICA] Core inalcanzable: {error}")
        escribir_log(
            f"Trigger 2: no se pudo consultar {ROUTERS[0]['hostname']}: {error}",
            "ALERTA",
        )
    except Exception as error:  # noqa: BLE001
        print(f"   [ALERTA] Error en Trigger 2: {error}")
        escribir_log(f"Error en Trigger 2: {error}", "ALERTA")

    print(f"\nResumen ronda {numero}: {revisadas} interfaces, "
          f"{reparaciones} reparaciones, {inalcanzables} routers inalcanzables")
    escribir_log(
        f"Ronda {numero} finalizada: {revisadas} interfaces auditadas, "
        f"{reparaciones} reparadas, {inalcanzables} inalcanzables"
    )
    return revisadas, reparaciones, inalcanzables


def main() -> int:
    parser = argparse.ArgumentParser(description="Vigilante Red-Andina (Fase 4)")
    parser.add_argument("--rondas", type=int, default=3, help="numero de rondas (default 3)")
    parser.add_argument("--intervalo", type=int, default=15, help="segundos entre rondas (default 15)")
    parser.add_argument(
        "--simular-fallas",
        action="store_true",
        help="apaga Loopback20 de Caraz y el router de Yungay antes de auditar",
    )
    parser.add_argument(
        "--restaurar",
        action="store_true",
        help="restaura todos los routers simulados antes de auditar",
    )
    args = parser.parse_args()

    print("=" * 68)
    print(" RED-ANDINA TELECOM - VIGILANTE DE RED (FASE 4 / SCRIPT 03)")
    print("=" * 68)
    print(f" Modo      : {'SIMULACION LOCAL' if MODO_SIMULACION else 'SSH REAL (GNS3)'}")
    print(f" Rondas    : {args.rondas} | Intervalo: {args.intervalo}s")
    asegurar_directorios()
    validar_credenciales()

    if MODO_SIMULACION:
        from simulador_ios import aplicar_fallas_simuladas, restaurar_simulacion

        if args.restaurar:
            restaurar_simulacion(BASE_DIR, ROUTERS)
            print("\n[SETUP] Entorno simulado restaurado (todos los routers arriba).")
            escribir_log("Entorno simulado restaurado por el operador")
        if args.simular_fallas:
            fallas = aplicar_fallas_simuladas(BASE_DIR, ROUTERS)
            print("\n[SETUP] Fallas simuladas inyectadas:")
            for falla in fallas:
                print(f"   - {falla}")
            escribir_log("Fallas simuladas inyectadas para prueba de estres")

    escribir_log("Vigilante NOC iniciado")
    total_revisadas = total_reparaciones = total_inalcanzables = 0
    for numero in range(1, args.rondas + 1):
        revisadas, reparaciones, inalcanzables = ejecutar_ronda(numero, args.rondas)
        total_revisadas += revisadas
        total_reparaciones += reparaciones
        total_inalcanzables += inalcanzables
        if numero < args.rondas and args.intervalo > 0:
            print(f"\nEsperando {args.intervalo}s antes de la siguiente ronda...")
            time.sleep(args.intervalo)

    print("\n" + "-" * 68)
    print(f" TOTAL: {total_revisadas} interfaces auditadas, "
          f"{total_reparaciones} reparaciones, {total_inalcanzables} caidas detectadas")
    print(f" Bitacora: {LOG_FILE}")
    print("-" * 68)
    escribir_log(
        f"Vigilante finalizado: {total_revisadas} interfaces, "
        f"{total_reparaciones} reparaciones, {total_inalcanzables} inalcanzables"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
