# Informe de evidencias — Red-Andina Telecom

**Proyecto:** Suite de Automatización Multi-Regional “Red-Andina Telecom” (Áncash)  
**Fecha de ejecución:** 2026-11-30  
**Entorno:** Windows 11, Python 3.12, Netmiko 4.8, GNS3 2.2.61  
**Modo de los scripts:** `MODO_SIMULACION=true` (simulador IOS incluido)

---

## Resultado general

| Fase | Resultado | Estado |
|---|---|---|
| 1. Infraestructura GNS3 | Topología diseñada, configuraciones base generadas | ⚠️ Pendiente de imágenes IOS para arrancar los routers |
| 2. Estructura + OWASP | Proyecto completo, `.env` ignorado, `.env.example` y README | ✅ |
| 3. Aprovisionamiento + backups | 5/5 routers, 15 loopbacks, OSPF 1/área 0, 10 backups | ✅ |
| 4. Vigilante + triggers | Reparación automática, alerta 3/4 OSPF, router caído tolerado, bitácora | ✅ |
| 5. ETL + API + Postman | XML validado, JSON generado, POST 200, 3 peticiones 200 (12 aserciones) | ✅ |
| 6. Git + GitHub | Repositorio local con 3 ramas fusionadas; falta publicar en GitHub | ⚠️ Requiere `gh auth login` |

---

## Evidencias

### Evidencia 1 — Topología y vecindad OSPF

- Archivo: [`01_topologia_ospf.txt`](01_topologia_ospf.txt)
- Diagrama: [`topologia_redandina.png`](topologia_redandina.png)
- Muestra: tabla de direccionamiento, **4 vecinos OSPF FULL** en `RTR-CORE-HUARAZ` y **12 rutas OSPF** hacia las loopbacks de las sucursales.

### Evidencia 2 — Loopbacks creadas por Python

- Archivo: [`02_interfaces_brief_3_routers.txt`](02_interfaces_brief_3_routers.txt)
- Muestra `show ip interface brief` en **RTR-CORE-HUARAZ, RTR-SUC-CARAZ y RTR-SUC-CHIMBOTE** con `Loopback10`, `Loopback20` y `Loopback30` en `up/up`.

### Evidencia 3 — Backups automáticos

- Archivo: [`03_backups_generados.txt`](03_backups_generados.txt)
- Carpeta [`../backups/`](../backups/) con **10 archivos**: 5 `running_*` y 5 `rutas_*`, todos con el año 2026.

### Evidencia 4 — Prueba de estrés del vigilante

- Archivo: [`04_vigilante_consola.txt`](04_vigilante_consola.txt)
- Bitácora: [`../logs/auditoria_noc.log`](../logs/auditoria_noc.log)
- Se inyectaron dos fallas: `Loopback20` de Caraz en `administratively down` y el router de Yungay apagado.
- Resultado: **Trigger 1 reparó Loopback20**, **Trigger 2 alertó 3/4 vecinos OSPF**, Yungay se reportó inalcanzable y la auditoría continuó con los demás routers. Después se restauró el entorno y la vecindad volvió a 4/4.

### Evidencia 5 — Postman y envío a la API

- Archivo: [`05_postman_200.txt`](05_postman_200.txt)
- Colección: [`../postman/RedAndina_NOC_Collection.json`](../postman/RedAndina_NOC_Collection.json)
- Ejecución real con Newman: **3/3 requests, 200 OK, 12 aserciones, 0 fallos**.
- Script 05: `POST https://httpbin.org/post` → **HTTP 200**, 5 routers recibidos, cabecera `Authorization` presente.

### Evidencia 6 — Gráfico de ramas

- Archivo: [`06_git_graph.txt`](06_git_graph.txt)
- Salida de `git log --oneline --graph --all --decorate` con las tres ramas funcionales fusionadas a `main`.

---

## Comprobaciones de seguridad

```text
git ls-files | findstr /I ".env"    -> solo .env.example
.env                                -> ignorado por .gitignore
Contraseñas en scripts             -> ninguna; se leen con python-dotenv
```

---

## Cómo reproducir

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python scripts/01_aprovisionar_red.py
python scripts/02_backup_masivo.py
python scripts/03_vigilante_triggers.py --simular-fallas --rondas 1 --intervalo 0
python scripts/03_vigilante_triggers.py --restaurar --rondas 1 --intervalo 0
python scripts/04_etl_inventario.py
python scripts/05_enviar_reporte_api.py
python evidencias/generar_evidencias.py
```

Para GNS3 real: `MODO_SIMULACION=false` y seguir [`../gns3/GUIA_GNS3.md`](../gns3/GUIA_GNS3.md).

---

## Pendientes para la entrega

1. Instalar una imagen Cisco IOS en GNS3 y repetir la Fase 1 para capturar la topología real y la vecindad OSPF desde los routers (el diseño y las configuraciones ya están listos).
2. Autenticarse en GitHub (`gh auth login`) y publicar el repositorio; actualizar la URL en el README.
3. Opcional: reemplazar el token de demostración de Postman por uno propio.

> Las salidas de consola de las evidencias 1 a 4 provienen del simulador IOS incluido, que reproduce el comportamiento de los comandos usados en la práctica. Las evidencias 5 (HTTP/Postman) son ejecuciones reales contra `httpbin.org`.
