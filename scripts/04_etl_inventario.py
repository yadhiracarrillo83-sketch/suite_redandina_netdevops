#!/usr/bin/env python3
"""
FASE 5 - Script 04: ETL del inventario regional (XML -> JSON).

Lee datos/inventario_regional.xml, valida que cada router declare exactamente
3 loopbacks y genera datos/inventario_regional.json con indent=4.
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime

from config_redandina import DATOS_DIR, asegurar_directorios, escribir_log

CAMPOS = ["hostname", "ip_gestion", "sede", "modelo", "total_loopbacks"]


def leer_inventario(ruta) -> list[dict]:
    """Extrae y valida las fichas tecnicas del XML."""
    arbol = ET.parse(ruta)
    raiz = arbol.getroot()
    if raiz.tag != "inventario_regional":
        raise ValueError(f"Raiz XML inesperada: <{raiz.tag}>")

    routers: list[dict] = []
    errores: list[str] = []
    vistos: set[str] = set()
    for numero, nodo in enumerate(raiz.findall("router"), start=1):
        ficha = {campo: (nodo.findtext(campo) or "").strip() for campo in CAMPOS}
        hostname = ficha["hostname"] or f"router #{numero}"
        faltantes = [campo for campo in CAMPOS if not ficha[campo]]
        if faltantes:
            detalle = ", ".join(faltantes)
            errores.append(f"{hostname}: campos vacios -> {detalle}")
        if hostname in vistos:
            errores.append(f"{hostname}: hostname duplicado")
        vistos.add(hostname)
        try:
            total = int(ficha["total_loopbacks"])
        except ValueError:
            errores.append(f"{hostname}: total_loopbacks no es numerico")
            total = 0
        if total != 3:
            errores.append(f"{hostname}: declara {total} loopbacks (se exigen 3)")
        ficha["total_loopbacks"] = total
        routers.append(ficha)

    if errores:
        raise ValueError("; ".join(errores))
    if not routers:
        raise ValueError("El XML no contiene nodos <router>")
    return routers


def main() -> int:
    print("=" * 68)
    print(" RED-ANDINA TELECOM - ETL DE INVENTARIO (FASE 5 / SCRIPT 04)")
    print("=" * 68)
    asegurar_directorios()
    ruta_xml = DATOS_DIR / "inventario_regional.xml"
    ruta_json = DATOS_DIR / "inventario_regional.json"
    print(f" Origen : {ruta_xml}")
    print(f" Destino: {ruta_json}")

    if not ruta_xml.exists():
        print(f" [ERROR] No existe {ruta_xml}")
        escribir_log(f"ETL fallido: no existe {ruta_xml}", "ERROR")
        return 1

    try:
        routers = leer_inventario(ruta_xml)
    except (ET.ParseError, ValueError) as error:
        print(f" [ERROR] Validacion XML: {error}")
        escribir_log(f"ETL fallido en validacion XML: {error}", "ERROR")
        return 1

    salida = {
        "fuente": ruta_xml.name,
        "fecha_generacion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_routers": len(routers),
        "total_loopbacks": sum(r["total_loopbacks"] for r in routers),
        "routers": routers,
    }
    ruta_json.write_text(
        json.dumps(salida, indent=4, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    for router in routers:
        print(f"   + {router['hostname']:<20} {router['ip_gestion']:<14} "
              f"{router['sede']:<10} {router['modelo']:<12} "
              f"loopbacks={router['total_loopbacks']}")
    print("\n" + "-" * 68)
    print(f" VALIDACION: {len(routers)} routers, "
          f"{salida['total_loopbacks']} loopbacks declaradas (3 por router) OK")
    print(f" JSON generado: {ruta_json}")
    print("-" * 68)
    escribir_log(
        f"ETL OK: {len(routers)} routers y {salida['total_loopbacks']} loopbacks "
        f"convertidos a {ruta_json.name}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
