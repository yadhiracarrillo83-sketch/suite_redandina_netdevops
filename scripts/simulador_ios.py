"""
Simulador didactico de un router Cisco IOS para la suite Red-Andina.

Permite ejecutar los 5 scripts y generar todas las evidencias cuando no se
dispone de imagenes IOS en GNS3. NO sustituye al router real: implementa solo
los comandos show usados por la practica y guarda el estado en .sim/estado.json.
Se activa con MODO_SIMULACION=true en .env.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from netmiko import NetmikoTimeoutException

STATE_RELATIVE = Path(".sim") / "estado.json"


def _estado_vacio() -> dict:
    return {"routers": {}, "creado": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}


def ruta_estado(base_dir: Path) -> Path:
    return Path(base_dir) / STATE_RELATIVE


def cargar_estado(base_dir: Path) -> dict:
    ruta = ruta_estado(base_dir)
    if not ruta.exists():
        return _estado_vacio()
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return _estado_vacio()


def guardar_estado(base_dir: Path, estado: dict) -> None:
    ruta = ruta_estado(base_dir)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(estado, indent=2, ensure_ascii=False), encoding="utf-8")


def _router_base(router: dict) -> dict:
    return {
        "hostname": router["hostname"],
        "ip_gestion": router["ip_gestion"],
        "sede": router["sede"],
        "rol": router.get("rol", "Sucursal"),
        "offline": False,
        "interfaces": {
            "FastEthernet0/1": {
                "ip": router["ip_gestion"],
                "mascara": "255.255.255.0",
                "descripcion": "Enlace de gestion - Red-Andina",
                "admin": "up",
                "proto": "up",
            }
        },
        "ospf": {"proceso": 1, "router_id": router["loopbacks"][0]["ip"], "redes": []},
    }


def asegurar_estado(base_dir: Path, routers: list[dict]) -> dict:
    estado = cargar_estado(base_dir)
    cambiado = False
    for router in routers:
        if router["hostname"] not in estado["routers"]:
            estado["routers"][router["hostname"]] = _router_base(router)
            cambiado = True
    if cambiado:
        guardar_estado(base_dir, estado)
    return estado


def _crear_loopbacks(router_state: dict, router_cfg: dict) -> None:
    for loopback in router_cfg["loopbacks"]:
        router_state["interfaces"].setdefault(
            loopback["nombre"],
            {
                "ip": loopback["ip"],
                "mascara": loopback["mascara"],
                "descripcion": loopback["descripcion"],
                "admin": "up",
                "proto": "up",
            },
        )


def aplicar_fallas_simuladas(base_dir: Path, routers: list[dict]) -> list[str]:
    """Deja Loopback20 de Caraz apagada y el router de Yungay inalcanzable."""
    estado = asegurar_estado(base_dir, routers)
    for router in routers:
        _crear_loopbacks(estado["routers"][router["hostname"]], router)
    caraz = estado["routers"]["RTR-SUC-CARAZ"]
    caraz["interfaces"]["Loopback20"]["admin"] = "down"
    caraz["interfaces"]["Loopback20"]["proto"] = "down"
    estado["routers"]["RTR-SUC-YUNGAY"]["offline"] = True
    estado["routers"]["RTR-SUC-YUNGAY"]["interfaces"]["FastEthernet0/1"]["proto"] = "down"
    guardar_estado(base_dir, estado)
    return [
        "RTR-SUC-CARAZ Loopback20 -> administratively down",
        "RTR-SUC-YUNGAY -> apagado (SSH inalcanzable)",
    ]


def restaurar_simulacion(base_dir: Path, routers: list[dict]) -> None:
    estado = asegurar_estado(base_dir, routers)
    for router in routers:
        router_state = estado["routers"][router["hostname"]]
        router_state["offline"] = False
        for interfaz in router_state["interfaces"].values():
            interfaz["admin"] = "up"
            interfaz["proto"] = "up"
    guardar_estado(base_dir, estado)


def reiniciar_simulacion(base_dir: Path) -> None:
    ruta = ruta_estado(base_dir)
    if ruta.exists():
        ruta.unlink()


class SimulatedIOS:
    """API minima compatible con el uso que la suite hace de Netmiko."""

    def __init__(self, router: dict, base_dir: Path):
        self.router = router
        self.base_dir = Path(base_dir)
        self.hostname = router["hostname"]
        self.estado = asegurar_estado(self.base_dir, [router])
        self.router_state = self.estado["routers"][self.hostname]
        if self.router_state.get("offline"):
            raise NetmikoTimeoutException(
                f"TCP connection to device failed. Host {router['ip_gestion']} "
                f"({self.hostname}) is unreachable (simulacion)."
            )

    # -- contexto ---------------------------------------------------------
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.disconnect()
        return False

    def disconnect(self) -> None:
        return None

    def enable(self) -> str:
        return ""

    def find_prompt(self) -> str:
        return f"{self.router_state['hostname']}#"

    # -- utilidades internas ---------------------------------------------
    def _guardar(self) -> None:
        guardar_estado(self.base_dir, self.estado)

    def _interfaces_ordenadas(self) -> list[tuple[str, dict]]:
        def clave(item):
            nombre = item[0]
            return (0 if nombre.startswith("FastEthernet") else 1, nombre)

        return sorted(self.router_state["interfaces"].items(), key=clave)

    def _router_id(self) -> str:
        return self.router_state["ospf"].get("router_id") or self.router_state["ip_gestion"]

    def _vecinos(self) -> list[dict]:
        """Devuelve los vecinos OSPF FULL visibles desde este router."""
        if not self.router_state["ospf"].get("redes"):
            return []
        vecinos = []
        for hostname, otro in self.estado["routers"].items():
            if hostname == self.hostname or otro.get("offline"):
                continue
            if not otro.get("ospf", {}).get("redes"):
                continue
            router_id = otro["ospf"].get("router_id") or otro["ip_gestion"]
            if self.router_state["rol"] == "Core" or otro["rol"] == "Core":
                vecinos.append(
                    {
                        "router_id": router_id,
                        "ip": otro["ip_gestion"],
                        "interfaz": "FastEthernet0/1",
                    }
                )
        return vecinos

    # -- comandos show ----------------------------------------------------
    def _show_ip_interface_brief(self) -> str:
        lineas = [
            "Interface              IP-Address      OK? Method Status                Protocol",
        ]
        for nombre, datos in self._interfaces_ordenadas():
            ip = datos.get("ip") or "unassigned"
            metodo = "manual" if nombre.startswith("Loopback") else "NVRAM"
            if datos.get("admin") == "down":
                estado, protocolo = "administratively down", "down"
            else:
                estado = "up"
                protocolo = datos.get("proto", "up")
            lineas.append(
                f"{nombre:<22} {ip:<15} YES {metodo:<6} {estado:<21} {protocolo}"
            )
        return "\n".join(lineas)

    def _show_ip_ospf_neighbor(self) -> str:
        vecinos = self._vecinos()
        lineas = [
            "Neighbor ID     Pri   State           Dead Time   Address         Interface",
        ]
        for i, vecino in enumerate(vecinos):
            estado = "FULL/DR" if i == 0 else "FULL/BDR"
            lineas.append(
                f"{vecino['router_id']:<16}{1:<6}{estado:<16}"
                f"00:00:3{i}     {vecino['ip']:<16}{vecino['interfaz']}"
            )
        return "\n".join(lineas)

    def _show_running_config(self) -> str:
        hostname = self.router_state["hostname"]
        ip_gestion = self.router_state["ip_gestion"]
        lineas = [
            "Building configuration...",
            "",
            f"Current configuration : {1800 + len(self.router_state['interfaces']) * 120} bytes",
            "!",
            f"! Last configuration change at {datetime.now():%H:%M:%S} UTC {datetime.now():%a %b %d %Y}",
            "!",
            "version 15.2",
            "service timestamps debug datetime msec",
            "service timestamps log datetime msec",
            "no service password-encryption",
            "!",
            f"hostname {hostname}",
            "!",
            "boot-start-marker",
            "boot-end-marker",
            "!",
            "enable secret 5 $1$mERr$9cTjUIEqNGurQiFU.ZeBm.",
            "username admin privilege 15 secret 5 $1$mERr$9cTjUIEqNGurQiFU.ZeBm.",
            "!",
            "no aaa new-model",
            "!",
            "ip domain-name redandina.local",
            "ip ssh version 2",
            "!",
            "interface FastEthernet0/0",
            " no ip address",
            " shutdown",
            " duplex auto",
            " speed auto",
            "!",
            "interface FastEthernet0/1",
            " description Enlace de gestion - Red-Andina",
            f" ip address {ip_gestion} 255.255.255.0",
            " duplex auto",
            " speed auto",
            "!",
        ]
        for nombre, datos in self._interfaces_ordenadas():
            if nombre == "FastEthernet0/1":
                continue
            lineas.extend([f"interface {nombre}"])
            if datos.get("descripcion"):
                lineas.append(f" description {datos['descripcion']}")
            if datos.get("ip"):
                lineas.append(f" ip address {datos['ip']} {datos.get('mascara', '255.255.255.255')}")
            if datos.get("admin") == "down":
                lineas.append(" shutdown")
            lineas.append("!")
        if self.router_state["ospf"].get("redes"):
            lineas.extend(["router ospf 1", f" router-id {self._router_id()}"])
            for red in self.router_state["ospf"]["redes"]:
                lineas.append(f" network {red} area 0")
            lineas.append("!")
        lineas.extend(
            [
                "ip classless",
                "!",
                "line con 0",
                "line vty 0 4",
                " login local",
                " transport input ssh",
                "!",
                "end",
            ]
        )
        return "\n".join(lineas)

    def _show_ip_route(self) -> str:
        lineas = [
            "Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP",
            "       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area",
            "       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2",
            "       E1 - OSPF external type 1, E2 - OSPF external type 2",
            "       i - IS-IS, su - IS-IS summary, L1 - IS-IS level-1, L2 - IS-IS level-2",
            "       ia - IS-IS inter area, * - candidate default, U - per-user static route",
            "       o - ODR, P - periodic downloaded static route, H - NHRP, l - LISP",
            "       + - replicated route, % - next hop override",
            "",
            "Gateway of last resort is not set",
            "",
        ]
        loopbacks = [
            (nombre, datos)
            for nombre, datos in self._interfaces_ordenadas()
            if nombre.startswith("Loopback") and datos.get("ip")
        ]
        total_loopbacks = sum(
            len(
                [
                    n
                    for n in otro["interfaces"]
                    if n.startswith("Loopback") and otro["interfaces"][n].get("ip")
                ]
            )
            for otro in self.estado["routers"].values()
        )
        if total_loopbacks:
            lineas.append(f"     10.0.0.0/8 is variably subnetted, {total_loopbacks + 2} subnets, 2 masks")
        for nombre, datos in loopbacks:
            ip = datos["ip"]
            lineas.append(f"C       {ip}/32 is directly connected, {nombre}")
        for hostname, otro in self.estado["routers"].items():
            if hostname == self.hostname or otro.get("offline"):
                continue
            if not otro.get("ospf", {}).get("redes"):
                continue
            for nombre, datos in otro["interfaces"].items():
                if nombre.startswith("Loopback") and datos.get("ip"):
                    lineas.append(
                        f"O       {datos['ip']}/32 [110/2] via {otro['ip_gestion']}, "
                        f"00:12:33, FastEthernet0/1"
                    )
        lineas.extend(
            [
                "     192.168.1.0/24 is variably subnetted, 2 subnets, 2 masks",
                f"C       192.168.1.0/24 is directly connected, FastEthernet0/1",
                f"L       {self.router_state['ip_gestion']}/32 is directly connected, FastEthernet0/1",
            ]
        )
        return "\n".join(lineas)

    def _show_version(self) -> str:
        return "\n".join(
            [
                "Cisco IOS Software, C2900 Software (C2900-UNIVERSALK9-M), Version 15.2(4)M7, RELEASE SOFTWARE (fc2)",
                "Technical Support: http://www.cisco.com/techsupport",
                "Copyright (c) 1986-2026 by Cisco Systems, Inc.",
                "Compiled Thu 08-Nov-26 12:00 by prod_rel_team",
                "",
                f"{self.router_state['hostname']} uptime is 3 hours, 12 minutes",
                "System returned to ROM by reload",
                "System image file is \"flash0:/c2900-universalk9-mz.SPA.152-4.M7.bin\"",
                "",
                "cisco CISCO2911/K9 (revision 1.0) with 491520K/32768K bytes of memory.",
                "Processor board ID FTX1524ABCDE",
                "3 Gigabit Ethernet interfaces",
                "1 terminal line",
                "DRAM configuration is 64 bits wide with parity enabled.",
                "255K bytes of non-volatile configuration memory.",
                "Configuration register is 0x2102",
            ]
        )

    # -- API estilo Netmiko -----------------------------------------------
    def send_command(self, comando: str, **kwargs) -> str:
        cmd = comando.strip()
        bajo = cmd.lower()
        if bajo.startswith("show ip interface brief"):
            return self._show_ip_interface_brief()
        if bajo.startswith("show ip ospf neighbor"):
            return self._show_ip_ospf_neighbor()
        if bajo.startswith("show running-config") or bajo.startswith("show run"):
            return self._show_running_config()
        if bajo.startswith("show ip route"):
            return self._show_ip_route()
        if bajo.startswith("show version"):
            return self._show_version()
        if bajo.startswith("write memory") or bajo.startswith("copy running-config startup-config"):
            return "Building configuration...\n[OK]"
        return f"% Invalid input detected at '^' marker. ({cmd})"

    def send_config_set(self, comandos: list[str], **kwargs) -> str:
        salida: list[str] = []
        modo = "exec"
        interfaz_actual: str | None = None
        for comando in comandos:
            cmd = comando.strip()
            bajo = cmd.lower()
            salida.append(cmd)
            if bajo == "configure terminal" or bajo == "conf t":
                modo = "config"
                salida.append("Enter configuration commands, one per line.  End with CNTL/Z.")
            elif bajo.startswith("hostname "):
                self.router_state["hostname"] = cmd.split(maxsplit=1)[1]
            elif bajo.startswith("interface "):
                interfaz_actual = cmd.split(maxsplit=1)[1]
                self.router_state["interfaces"].setdefault(
                    interfaz_actual,
                    {
                        "ip": "",
                        "mascara": "",
                        "descripcion": "",
                        "admin": "up",
                        "proto": "up",
                    },
                )
                modo = "interface"
            elif modo == "interface" and interfaz_actual:
                datos = self.router_state["interfaces"][interfaz_actual]
                if bajo.startswith("ip address "):
                    partes = cmd.split()
                    if len(partes) >= 4:
                        datos["ip"] = partes[2]
                        datos["mascara"] = partes[3]
                elif bajo.startswith("description "):
                    datos["descripcion"] = cmd.split(maxsplit=1)[1]
                elif bajo == "shutdown":
                    datos["admin"] = "down"
                    datos["proto"] = "down"
                elif bajo == "no shutdown":
                    datos["admin"] = "up"
                    datos["proto"] = "up"
                elif bajo == "exit":
                    modo = "config"
                    interfaz_actual = None
            elif bajo.startswith("router ospf "):
                modo = "router"
                self.router_state["ospf"]["proceso"] = int(cmd.split()[-1])
            elif modo == "router" and bajo.startswith("network "):
                partes = cmd.split()
                if len(partes) >= 5:
                    red = f"{partes[1]} {partes[2]}"
                    if red not in self.router_state["ospf"]["redes"]:
                        self.router_state["ospf"]["redes"].append(red)
                elif len(partes) >= 4:
                    red = f"{partes[1]} {partes[2]}"
                    if red not in self.router_state["ospf"]["redes"]:
                        self.router_state["ospf"]["redes"].append(red)
            elif modo == "router" and bajo.startswith("router-id "):
                self.router_state["ospf"]["router_id"] = cmd.split(maxsplit=1)[1]
            elif bajo == "exit":
                modo = "config" if modo in {"interface", "router"} else "exec"
                interfaz_actual = None
            elif bajo == "end":
                modo = "exec"
            elif bajo == "write memory":
                salida.append("Building configuration...")
                salida.append("[OK]")
        self._guardar()
        return "\n".join(salida)
