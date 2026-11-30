#!/usr/bin/env python3
"""Genera las evidencias de consola de las fases 1 a 3 y consolida Postman.

Requiere haber ejecutado 01, 02 y 03 (modo simulacion) para que el estado de
los routers tenga las loopbacks y los respaldos existan.
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from config_redandina import BACKUPS_DIR, ROUTERS, conectar  # noqa: E402

EVID = BASE_DIR / "evidencias"


def show(router: dict, comando: str) -> str:
    conexion = conectar(router)
    try:
        return conexion.send_command(comando)
    finally:
        conexion.disconnect()


def evidencia_topologia_ospf() -> None:
    lineas = [
        "RED-ANDINA TELECOM - EVIDENCIA 1",
        "Topologia GNS3 (diseno) + tabla de vecindad OSPF en RTR-CORE-HUARAZ",
        f"Generado: {datetime.now():%Y-%m-%d %H:%M:%S}",
        "",
        "Topologia en estrella: 5 routers + nodo de automatizacion + NAT",
        "Ver diagrama: topologia_redandina.png",
        "",
        "| Router | Fa0/1 | Loopback10 | Loopback20 | Loopback30 |",
        "|---|---|---|---|---|",
    ]
    for i, router in enumerate(ROUTERS, start=1):
        lineas.append(
            f"| {router['hostname']} | {router['ip_gestion']}/24 | "
            f"10.{i}.10.1/32 | 10.{i}.20.1/32 | 10.{i}.30.1/32 |"
        )
    lineas.extend(["", "$ RTR-CORE-HUARAZ# show ip ospf neighbor", ""])
    lineas.append(show(ROUTERS[0], "show ip ospf neighbor"))
    rutas = show(ROUTERS[0], "show ip route")
    ospf = [linea for linea in rutas.splitlines() if linea.startswith("O ")]
    lineas.extend(["", f"Rutas OSPF aprendidas en el core: {len(ospf)}", ""])
    lineas.append("$ RTR-CORE-HUARAZ# show ip route | include ^O")
    lineas.extend(ospf)
    (EVID / "01_topologia_ospf.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("Generado 01_topologia_ospf.txt")


def evidencia_interfaces() -> None:
    lineas = [
        "RED-ANDINA TELECOM - EVIDENCIA 2",
        "show ip interface brief en 3 routers: Loopback10/20/30 creadas por Python",
        f"Generado: {datetime.now():%Y-%m-%d %H:%M:%S}",
    ]
    for router in (ROUTERS[0], ROUTERS[1], ROUTERS[4]):
        lineas.extend(["", f"$ {router['hostname']}# show ip interface brief", ""])
        lineas.append(show(router, "show ip interface brief"))
    (EVID / "02_interfaces_brief_3_routers.txt").write_text(
        "\n".join(lineas) + "\n", encoding="utf-8"
    )
    print("Generado 02_interfaces_brief_3_routers.txt")


def evidencia_backups() -> None:
    archivos = sorted(BACKUPS_DIR.glob("*.txt"))
    lineas = [
        "RED-ANDINA TELECOM - EVIDENCIA 3",
        f"Carpeta backups/ con {len(archivos)} archivos generados automaticamente",
        f"Generado: {datetime.now():%Y-%m-%d %H:%M:%S}",
        "",
        "$ ls -lh backups/",
        f"{'Archivo':<42} {'Bytes':>8}",
        "-" * 52,
    ]
    for archivo in archivos:
        lineas.append(f"{archivo.name:<42} {archivo.stat().st_size:>8}")
    lineas.extend(["", "-" * 52, f"TOTAL: {len(archivos)} archivos", ""])
    muestra = BACKUPS_DIR / f"running_{ROUTERS[0]['hostname']}_{datetime.now().year}.txt"
    lineas.extend([f"$ head -n 34 {muestra.name}", ""])
    lineas.extend(muestra.read_text(encoding="utf-8").splitlines()[:34])
    (EVID / "03_backups_generados.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("Generado 03_backups_generados.txt")


def consolidar_postman() -> None:
    partes = [
        "RED-ANDINA TELECOM - EVIDENCIA 5",
        "Coleccion RedAndina_NOC_Collection ejecutada con Newman (3 peticiones, 200 OK)",
        f"Generado: {datetime.now():%Y-%m-%d %H:%M:%S}",
        "",
        "=== EJECUCION DE LA COLECCION POSTMAN ===",
        (EVID / "05_newman_run.txt").read_text(encoding="utf-8").strip(),
        "",
        "=== EJECUCION DEL SCRIPT 05 (envio real a httpbin.org) ===",
        (EVID / "05_envio_api.txt").read_text(encoding="utf-8").strip(),
    ]
    (EVID / "05_postman_200.txt").write_text("\n".join(partes) + "\n", encoding="utf-8")
    print("Generado 05_postman_200.txt")


def main() -> int:
    EVID.mkdir(exist_ok=True)
    origen = BASE_DIR / "gns3" / "topologia_redandina.png"
    if origen.exists():
        shutil.copy2(origen, EVID / "topologia_redandina.png")
    evidencia_topologia_ospf()
    evidencia_interfaces()
    evidencia_backups()
    consolidar_postman()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
