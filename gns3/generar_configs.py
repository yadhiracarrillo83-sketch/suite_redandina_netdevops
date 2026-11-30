#!/usr/bin/env python3
"""Genera las configuraciones base de la Fase 1 leyendo los secretos de .env.

Las salidas se escriben en gns3/configs_generados/, carpeta ignorada por Git
porque contiene la clave admin en texto plano (nunca debe publicarse).
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from config_redandina import ROUTERS, SSH_SECRET, SSH_USER  # noqa: E402

SALIDA = BASE_DIR / "gns3" / "configs_generados"

PLANTILLA_ROUTER = """! ============================================================
! Red-Andina Telecom - Fase 1 - {hostname} ({sede})
! Generado desde .env. NO versionar este archivo.
! Pegar en la consola del router y esperar el prompt #.
! ============================================================
enable
configure terminal
hostname {hostname}
enable secret {secreto}
no ip domain-lookup
ip domain-name redandina.local
crypto key generate rsa modulus 1024
username {usuario} privilege 15 secret {secreto}
ip ssh version 2
ip ssh time-out 60
ip ssh authentication-retries 3
line vty 0 4
 login local
 transport input ssh
 exec-timeout 10 0
 exit
interface FastEthernet0/1
 description LAN de gestion - Red-Andina
 ip address {ip} 255.255.255.0
 no shutdown
 exit
end
write memory
"""

PLANTILLA_CONTENEDOR = """#!/bin/bash
# Nodo de automatizacion Red-Andina (contenedor Linux de GNS3).
# Ajusta la puerta de enlace al valor del nodo NAT antes de ejecutar.
set -e

ip addr flush dev eth0
ip addr add 192.168.1.100/24 dev eth0
ip link set eth0 up
ip route replace default via 192.168.1.254
echo "nameserver 8.8.8.8" > /etc/resolv.conf

apt-get update
apt-get install -y python3 python3-pip iputils-ping openssh-client sshpass
pip3 install netmiko requests python-dotenv

echo "== Prueba de conectividad con las 5 IPs de gestion =="
for ip in 192.168.1.1 192.168.1.2 192.168.1.3 192.168.1.4 192.168.1.5; do
    ping -c 2 "$ip"
done

echo "== Prueba SSH (pide la clave de admin una sola vez) =="
read -rsp "Clave SSH de admin: " SSHPASS
echo
export SSHPASS
for ip in 192.168.1.1 192.168.1.2 192.168.1.3 192.168.1.4 192.168.1.5; do
    echo "--- $ip"
    sshpass -e ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 \
        admin@"$ip" "show ip interface brief"
done
"""


def main() -> int:
    if not SSH_SECRET:
        print("ERROR: SSH_SECRET/SSH_PASS vacio en .env")
        return 1
    SALIDA.mkdir(parents=True, exist_ok=True)
    for router in ROUTERS:
        contenido = PLANTILLA_ROUTER.format(
            hostname=router["hostname"],
            sede=router["sede"],
            usuario=SSH_USER,
            secreto=SSH_SECRET,
            ip=router["ip_gestion"],
        )
        ruta = SALIDA / f"{router['hostname']}.cfg"
        ruta.write_text(contenido, encoding="utf-8")
        print(f"Generado {ruta.relative_to(BASE_DIR)}")
    ruta_contenedor = SALIDA / "nodo_automatizacion.sh"
    ruta_contenedor.write_text(PLANTILLA_CONTENEDOR, encoding="utf-8", newline="\n")
    print(f"Generado {ruta_contenedor.relative_to(BASE_DIR)}")
    print("\nRecuerda: configs_generados/ esta en .gitignore (contiene la clave).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
