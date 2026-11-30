"""
Configuracion central de la Suite Red-Andina Telecom - Region Ancash.

Aqui viven los datos de los 5 routers (lista de diccionarios), la carga
segura de credenciales desde .env y la fabrica de conexiones Netmiko.
Ninguna contrasena se escribe en el codigo: todas provienen de .env.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
load_dotenv(ENV_FILE)

SSH_USER = os.getenv("SSH_USER", "admin")
SSH_PASS = os.getenv("SSH_PASS", "")
SSH_SECRET = os.getenv("SSH_SECRET", "") or SSH_PASS
SSH_PORT = int(os.getenv("SSH_PORT", "22"))
API_TOKEN = os.getenv("API_TOKEN", "")
API_URL = os.getenv("API_URL", "https://httpbin.org/post").strip()
MODO_SIMULACION = os.getenv("MODO_SIMULACION", "true").strip().lower() in {
    "1", "true", "yes", "si", "sí",
}

BACKUPS_DIR = BASE_DIR / "backups"
DATOS_DIR = BASE_DIR / "datos"
LOGS_DIR = BASE_DIR / "logs"
LOG_FILE = LOGS_DIR / "auditoria_noc.log"


def _loopbacks(prefijo: int, sede: str) -> list[dict]:
    """Devuelve las 3 loopbacks /32 de una sede (Gestion, Clientes, Servicios)."""
    return [
        {
            "nombre": "Loopback10",
            "ip": f"10.{prefijo}.10.1",
            "mascara": "255.255.255.255",
            "descripcion": f"Gestion - Sede {sede}",
        },
        {
            "nombre": "Loopback20",
            "ip": f"10.{prefijo}.20.1",
            "mascara": "255.255.255.255",
            "descripcion": f"Clientes - Sede {sede}",
        },
        {
            "nombre": "Loopback30",
            "ip": f"10.{prefijo}.30.1",
            "mascara": "255.255.255.255",
            "descripcion": f"Servicios - Sede {sede}",
        },
    ]


ROUTERS: list[dict] = [
    {
        "hostname": "RTR-CORE-HUARAZ",
        "ip_gestion": "192.168.1.1",
        "sede": "Huaraz",
        "modelo": "Cisco 2911",
        "rol": "Core",
        "loopbacks": _loopbacks(1, "Huaraz"),
    },
    {
        "hostname": "RTR-SUC-CARAZ",
        "ip_gestion": "192.168.1.2",
        "sede": "Caraz",
        "modelo": "Cisco 2911",
        "rol": "Sucursal",
        "loopbacks": _loopbacks(2, "Caraz"),
    },
    {
        "hostname": "RTR-SUC-CARHUAZ",
        "ip_gestion": "192.168.1.3",
        "sede": "Carhuaz",
        "modelo": "Cisco 2911",
        "rol": "Sucursal",
        "loopbacks": _loopbacks(3, "Carhuaz"),
    },
    {
        "hostname": "RTR-SUC-YUNGAY",
        "ip_gestion": "192.168.1.4",
        "sede": "Yungay",
        "modelo": "Cisco 2911",
        "rol": "Sucursal",
        "loopbacks": _loopbacks(4, "Yungay"),
    },
    {
        "hostname": "RTR-SUC-CHIMBOTE",
        "ip_gestion": "192.168.1.5",
        "sede": "Chimbote",
        "modelo": "Cisco 2911",
        "rol": "Sucursal",
        "loopbacks": _loopbacks(5, "Chimbote"),
    },
]

for _router in ROUTERS:
    _router["redes_ospf"] = ["192.168.1.0 0.0.0.255"] + [
        f"{_lb['ip']} 0.0.0.0" for _lb in _router["loopbacks"]
    ]


def asegurar_directorios() -> None:
    """Crea las carpetas de trabajo si no existen."""
    for carpeta in (BACKUPS_DIR, DATOS_DIR, LOGS_DIR):
        carpeta.mkdir(parents=True, exist_ok=True)


def validar_credenciales() -> None:
    """Evita ejecutar sin secretos y sin variables obligatorias."""
    faltantes = [
        nombre
        for nombre, valor in (("SSH_USER", SSH_USER), ("SSH_PASS", SSH_PASS))
        if not valor
    ]
    if faltantes:
        raise SystemExit(
            "Faltan variables en .env: " + ", ".join(faltantes)
            + ". Copia .env.example a .env y completa los valores.",
        )


def escribir_log(mensaje: str, nivel: str = "INFO") -> str:
    """Escribe una linea con marca de tiempo en logs/auditoria_noc.log."""
    asegurar_directorios()
    linea = f"{datetime.now():%Y-%m-%d %H:%M:%S} [{nivel}] {mensaje}"
    with LOG_FILE.open("a", encoding="utf-8") as archivo:
        archivo.write(linea + "\n")
    print(linea)
    return linea


def conectar(router: dict, timeout: int = 10):
    """Abre una sesion SSH Netmiko o el simulador local de IOS."""
    if MODO_SIMULACION:
        from simulador_ios import SimulatedIOS

        return SimulatedIOS(router=router, base_dir=BASE_DIR)

    from netmiko import ConnectHandler

    return ConnectHandler(
        device_type="cisco_ios",
        host=router["ip_gestion"],
        username=SSH_USER,
        password=SSH_PASS,
        secret=SSH_SECRET,
        port=SSH_PORT,
        timeout=timeout,
        conn_timeout=timeout,
        fast_cli=False,
        ssh_strict=False,
    )


def nombre_archivo_backup(router: dict, tipo: str, anio: int | None = None) -> str:
    """Construye el nombre pedido: running_HOST_2026.txt / rutas_HOST_2026.txt."""
    anio = anio or datetime.now().year
    return f"{tipo}_{router['hostname']}_{anio}.txt"


def construir_comandos_aprovisionamiento(router: dict) -> list[str]:
    """Genera la lista de comandos IOS (Loopbacks + OSPF) para un router."""
    comandos = ["configure terminal"]
    for loopback in router["loopbacks"]:
        comandos.extend(
            [
                f"interface {loopback['nombre']}",
                f"description {loopback['descripcion']}",
                f"ip address {loopback['ip']} {loopback['mascara']}",
                "no shutdown",
                "exit",
            ]
        )
    comandos.extend(["router ospf 1", f"router-id {router['loopbacks'][0]['ip']}"])
    for red in router["redes_ospf"]:
        comandos.append(f"network {red} area 0")
    comandos.extend(["exit", "end", "write memory"])
    return comandos

