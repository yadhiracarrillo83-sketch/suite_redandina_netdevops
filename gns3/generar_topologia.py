#!/usr/bin/env python3
"""Genera el diagrama de la topologia GNS3 (PNG) para el informe."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
SALIDA = BASE_DIR / "gns3" / "topologia_redandina.png"

ANCHO, ALTO = 1800, 1180
FONDO = "#f4f7fb"
AZUL = "#0b2d4d"
AZUL_CLARO = "#1f6fb2"
NARANJA = "#e67e22"
VERDE = "#1e8449"
GRIS = "#5d6d7e"
TEXTO = "#1b2631"
BLANCO = "#ffffff"

ROUTERS = [
    ("RTR-CORE-HUARAZ", "192.168.1.1", "Huaraz", "Core", True),
    ("RTR-SUC-CARAZ", "192.168.1.2", "Caraz", "Sucursal", False),
    ("RTR-SUC-CARHUAZ", "192.168.1.3", "Carhuaz", "Sucursal", False),
    ("RTR-SUC-YUNGAY", "192.168.1.4", "Yungay", "Sucursal", False),
    ("RTR-SUC-CHIMBOTE", "192.168.1.5", "Chimbote", "Sucursal", False),
]


def fuente(nombre: str, tam: int) -> ImageFont.FreeTypeFont:
    rutas = [
        Path("C:/Windows/Fonts") / nombre,
        Path("/usr/share/fonts/truetype/dejavu") / nombre,
    ]
    for ruta in rutas:
        if ruta.exists():
            return ImageFont.truetype(str(ruta), tam)
    return ImageFont.load_default()


def caja(draw: ImageDraw.ImageDraw, xy, relleno, borde, radio=14, ancho_borde=3) -> None:
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle((x1 + 4, y1 + 6, x2 + 4, y2 + 6), radius=radio, fill="#d5dde5")
    draw.rounded_rectangle(xy, radius=radio, fill=relleno, outline=borde, width=ancho_borde)


def centrar(draw, texto, cx, y, fnt, color=TEXTO) -> None:
    ancho = draw.textlength(texto, font=fnt)
    draw.text((cx - ancho / 2, y), texto, font=fnt, fill=color)


def main() -> int:
    img = Image.new("RGB", (ANCHO, ALTO), FONDO)
    draw = ImageDraw.Draw(img)
    f_titulo = fuente("arialbd.ttf", 44)
    f_sub = fuente("arial.ttf", 22)
    f_host = fuente("arialbd.ttf", 21)
    f_ip = fuente("consola.ttf", 19)
    f_chico = fuente("arial.ttf", 17)
    f_tabla = fuente("consola.ttf", 17)
    f_tabla_b = fuente("arialbd.ttf", 17)

    draw.rectangle((0, 0, ANCHO, 108), fill=AZUL)
    draw.text((70, 24), "RED-ANDINA TELECOM  |  TOPOLOGIA GNS3 - REGION ANCASH", font=f_titulo, fill=BLANCO)
    draw.text((72, 76), "1 router core + 4 sucursales provinciales  -  switch LAN 192.168.1.0/24  -  OSPF 1 / area 0", font=f_sub, fill="#bcd7ee")

    # Routers
    ancho_r, alto_r = 268, 132
    margen = (ANCHO - ancho_r * 5) // 6
    posiciones = []
    for i, (hostname, ip, sede, rol, es_core) in enumerate(ROUTERS):
        x1 = margen + i * (ancho_r + margen)
        y1 = 160
        x2, y2 = x1 + ancho_r, y1 + alto_r
        posiciones.append(((x1 + x2) // 2, y2))
        borde = NARANJA if es_core else AZUL_CLARO
        caja(draw, (x1, y1, x2, y2), BLANCO, borde, 16, 4)
        draw.rectangle((x1, y1, x2, y1 + 9), fill=borde)
        centrar(draw, hostname, (x1 + x2) // 2, y1 + 26, f_host, AZUL)
        centrar(draw, ip + "/24", (x1 + x2) // 2, y1 + 56, f_ip, GRIS)
        centrar(draw, f"Sede {sede}", (x1 + x2) // 2, y1 + 84, f_chico, TEXTO)
        etiqueta = "CORE" if es_core else "SUCURSAL"
        centro = (x1 + x2) // 2
        tw = draw.textlength(etiqueta, font=f_chico)
        draw.rounded_rectangle((centro - tw / 2 - 10, y2 - 32, centro + tw / 2 + 10, y2 - 10), radius=8, fill="#fdf2e3" if es_core else "#eaf2fb")
        centrar(draw, etiqueta, centro, y2 - 29, f_chico, NARANJA if es_core else AZUL_CLARO)

    # Switch
    sw_y1, sw_y2 = 470, 545
    caja(draw, (250, sw_y1, 1550, sw_y2), "#2c3e50", "#1b2631", 12, 2)
    centrar(draw, "SWITCH ETHERNET  -  LAN DE GESTION 192.168.1.0/24", 900, sw_y1 + 18, f_host, BLANCO)
    centrar(draw, "Fa0/1 de los 5 routers  +  eth0 del nodo de automatizacion  +  nodo NAT", 900, sw_y1 + 47, f_chico, "#d5dbdb")

    for cx, y2 in posiciones:
        draw.line((cx, y2, cx, sw_y1), fill=VERDE, width=4)
        draw.ellipse((cx - 6, sw_y1 - 6, cx + 6, sw_y1 + 6), fill=VERDE)

    # Contenedor y NAT
    caja(draw, (110, 650, 460, 790), BLANCO, VERDE, 16, 3)
    centrar(draw, "NODO-AUTOMATIZACION", 285, 668, f_host, VERDE)
    centrar(draw, "Contenedor Linux", 285, 700, f_chico, TEXTO)
    centrar(draw, "eth0: 192.168.1.100/24", 285, 730, f_ip, GRIS)
    centrar(draw, "Python + Netmiko", 285, 758, f_chico, GRIS)
    draw.line((460, 720, 560, 545), fill=VERDE, width=4)

    caja(draw, (1340, 650, 1690, 790), BLANCO, NARANJA, 16, 3)
    centrar(draw, "NODO NAT", 1515, 668, f_host, NARANJA)
    centrar(draw, "Salida a Internet", 1515, 700, f_chico, TEXTO)
    centrar(draw, "Gateway del contenedor", 1515, 730, f_ip, GRIS)
    centrar(draw, "(ajustar segun GNS3)", 1515, 758, f_chico, GRIS)
    draw.line((1340, 720, 1240, 545), fill=NARANJA, width=4)

    # Tabla de direccionamiento
    tabla_y = 856
    draw.rounded_rectangle((70, tabla_y, 1730, 1145), radius=14, fill=BLANCO, outline="#c9d6e2", width=2)
    draw.text((95, tabla_y + 16), "DIRECCIONAMIENTO DE GESTION Y LOOPBACKS (/32)", font=f_host, fill=AZUL)
    columnas = [95, 430, 690, 930, 1180, 1430]
    cabecera = ["Router", "Gestion", "Loopback10", "Loopback20", "Loopback30", "Sede"]
    fila_y = tabla_y + 62
    for x, texto in zip(columnas, cabecera):
        draw.text((x, fila_y), texto, font=f_tabla_b, fill=AZUL_CLARO)
    draw.line((95, fila_y + 30, 1705, fila_y + 30), fill="#c9d6e2", width=2)
    for i, (hostname, ip, sede, rol, es_core) in enumerate(ROUTERS):
        prefijo = i + 1
        y = fila_y + 42 + i * 40
        fila = [
            hostname,
            ip + "/24",
            f"10.{prefijo}.10.1",
            f"10.{prefijo}.20.1",
            f"10.{prefijo}.30.1",
            sede,
        ]
        for x, texto in zip(columnas, fila):
            draw.text((x, y), texto, font=f_tabla, fill=TEXTO)
        if i < 4:
            draw.line((95, y + 32, 1705, y + 32), fill="#e5edf5", width=1)

    img.save(SALIDA, "PNG")
    print(f"Diagrama generado: {SALIDA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
