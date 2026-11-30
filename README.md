# Suite de Automatización Multi-Regional — Red-Andina Telecom (Áncash)

Proyecto final de automatización NetDevOps para la red troncal de **Red-Andina Telecom** en la región Áncash. La suite administra **5 routers Cisco IOS** (1 core + 4 sucursales) desde un nodo Linux de automatización, usando **Python + Netmiko**, y cubre aprovisionamiento masivo, respaldos, monitoreo con triggers, ETL XML/JSON, consumo de APIs y control de versiones con Git.

> **Modo de ejecución local:** el proyecto incluye un simulador IOS didáctico (`scripts/simulador_ios.py`) para poder ejecutar y evidenciar los 5 scripts sin imágenes Cisco. Para atacar los routers reales de GNS3 basta con poner `MODO_SIMULACION=false` en `.env`.

---

## 1. Topología

```mermaid
graph TB
    NAT(("NAT / Internet")) --- SW["Switch LAN 192.168.1.0/24"]
    AUTO["Nodo-Automatizacion\n192.168.1.100/24"] --- SW
    SW --- CORE["RTR-CORE-HUARAZ\n192.168.1.1"]
    SW --- CARAZ["RTR-SUC-CARAZ\n192.168.1.2"]
    SW --- CARHUAZ["RTR-SUC-CARHUAZ\n192.168.1.3"]
    SW --- YUNGAY["RTR-SUC-YUNGAY\n192.168.1.4"]
    SW --- CHIMBOTE["RTR-SUC-CHIMBOTE\n192.168.1.5"]
```

Topología en estrella sobre un switch Ethernet (o dos switches interconectados). Los 5 routers tienen su `FastEthernet0/1` en la LAN de gestión `192.168.1.0/24`; el contenedor Linux usa `eth0 = 192.168.1.100/24` y el nodo NAT provee salida a Internet para instalar dependencias.

### Direccionamiento

| Dispositivo | Interfaz | IP de gestión | Loopback10 (Gestión) | Loopback20 (Clientes) | Loopback30 (Servicios) |
|---|---|---|---|---|---|
| RTR-CORE-HUARAZ | Fa0/1 | 192.168.1.1/24 | 10.1.10.1/32 | 10.1.20.1/32 | 10.1.30.1/32 |
| RTR-SUC-CARAZ | Fa0/1 | 192.168.1.2/24 | 10.2.10.1/32 | 10.2.20.1/32 | 10.2.30.1/32 |
| RTR-SUC-CARHUAZ | Fa0/1 | 192.168.1.3/24 | 10.3.10.1/32 | 10.3.20.1/32 | 10.3.30.1/32 |
| RTR-SUC-YUNGAY | Fa0/1 | 192.168.1.4/24 | 10.4.10.1/32 | 10.4.20.1/32 | 10.4.30.1/32 |
| RTR-SUC-CHIMBOTE | Fa0/1 | 192.168.1.5/24 | 10.5.10.1/32 | 10.5.20.1/32 | 10.5.30.1/32 |
| Nodo-Automatizacion | eth0 | 192.168.1.100/24 | — | — | — |

Todas las loopbacks se anuncian por **OSPF proceso 1, área 0**, junto con la red de gestión `192.168.1.0 0.0.0.255`.

---

## 2. Estructura del proyecto

```text
suite_redandina_netdevops/
├── backups/                     # 10 respaldos generados por 02_backup_masivo.py
├── datos/
│   ├── inventario_regional.xml  # inventario técnico de entrada (5 routers)
│   └── inventario_regional.json # salida limpia del ETL (04)
├── evidencias/                  # consola, respuestas HTTP y gráfico de Git
├── gns3/                        # diagrama, plantillas de configuración y guía
├── logs/
│   └── auditoria_noc.log        # bitácora con marca de tiempo (03)
├── postman/
│   ├── RedAndina_NOC_Collection.json
│   └── RedAndina_NOC_Environment.json
├── scripts/
│   ├── config_redandina.py      # datos, .env y fábrica de conexiones
│   ├── simulador_ios.py         # simulador local (solo modo demo)
│   ├── 01_aprovisionar_red.py
│   ├── 02_backup_masivo.py
│   ├── 03_vigilante_triggers.py
│   ├── 04_etl_inventario.py
│   └── 05_enviar_reporte_api.py
├── run.cmd                      # lanzador de Python para Windows
├── .env                         # secretos locales (IGNORADO por Git)
├── .env.example                 # plantilla sin valores reales
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 3. Requisitos e instalación

- Python 3.10 o superior (probado con Python 3.12).
- Git 2.30 o superior.
- GNS3 2.2 con 5 routers Cisco IOS y un contenedor Linux (para el modo real).

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / contenedor
source .venv/bin/activate

pip install -r requirements.txt
```

> En Windows, si `python` no está en PATH o abre Microsoft Store, usa el lanzador incluido:
>
> ```powershell
> .\run.cmd scripts\01_aprovisionar_red.py
> ```
>
> `run.cmd` busca `.venv`, una instalación de Python 3.12/3.11 o el lanzador `py`.

En el contenedor Linux de GNS3 también se puede instalar directo:

```bash
apt update && apt install -y python3-pip
pip3 install netmiko requests python-dotenv
```

---

## 4. Configuración segura (OWASP)

1. Copia la plantilla y completa los valores **solo en tu equipo**:

   ```bash
   copy .env.example .env      # Windows
   cp .env.example .env        # Linux
   ```

2. `.env` contiene `SSH_USER`, `SSH_PASS`, `SSH_SECRET`, `SSH_PORT`, `API_TOKEN`, `API_URL` y `MODO_SIMULACION`.
3. `.gitignore` bloquea `.env`, `__pycache__/`, entornos virtuales, `*.log` temporales (excepto la bitácora) y el estado del simulador. **Ningún script contiene contraseñas en el código**: todas se leen con `python-dotenv`.
4. `.env.example` replica los nombres de las variables con valores de relleno, nunca los reales.

Verificación rápida antes de publicar:

```bash
git status --ignored
git ls-files | findstr /I ".env"   # solo debe aparecer .env.example
```

---

## 5. Ejecución

Los scripts se ejecutan desde la raíz del proyecto (para que encuentren `.env`, `backups/`, `datos/` y `logs/`).

### 5.1 Aprovisionamiento masivo — `01_aprovisionar_red.py`

Crea las 15 loopbacks (3 por router) con sus descripciones y configura OSPF 1/área 0 en los 5 routers.

```bash
python scripts/01_aprovisionar_red.py
```

### 5.2 Respaldo masivo — `02_backup_masivo.py`

Extrae `show running-config` y `show ip route` y genera **10 archivos** en `backups/` con el año en el nombre:

```text
backups/running_RTR-CORE-HUARAZ_2026.txt
backups/rutas_RTR-CORE-HUARAZ_2026.txt
... (8 archivos más, uno por router y tipo)
```

```bash
python scripts/02_backup_masivo.py
```

### 5.3 Vigilante con triggers — `03_vigilante_triggers.py`

- **Trigger 1:** detecta `down` / `administratively down` en Fa0/1 y Loopback10/20/30 y ejecuta `no shutdown`.
- **Trigger 2:** exige **4 vecinos OSPF FULL** en `RTR-CORE-HUARAZ`; si hay menos, emite alerta crítica.
- **try/except:** si uno o dos routers no responden, reporta el hostname y continúa con el resto.
- **Bitácora:** cada evento queda en `logs/auditoria_noc.log` con formato `YYYY-MM-DD HH:MM:SS`.

```bash
# 3 rondas cada 15 s (comportamiento pedido)
python scripts/03_vigilante_triggers.py

# Prueba de estrés en modo simulación (apaga Loopback20 de Caraz y Yungay)
python scripts/03_vigilante_triggers.py --simular-fallas --rondas 1 --intervalo 0

# Restaurar el entorno simulado
python scripts/03_vigilante_triggers.py --restaurar --rondas 1 --intervalo 0
```

En GNS3 real, la prueba de estrés se hace apagando `Loopback20` en un router y apagando otro router desde la GUI.

### 5.4 ETL del inventario — `04_etl_inventario.py`

Lee el XML, valida 3 loopbacks por router y escribe `datos/inventario_regional.json` con `indent=4`.

```bash
python scripts/04_etl_inventario.py
```

### 5.5 Envío a la API — `05_enviar_reporte_api.py`

Publica el JSON en `https://httpbin.org/post` con la cabecera `Authorization: Bearer <API_TOKEN>`.

```bash
python scripts/05_enviar_reporte_api.py
```

---

## 6. Postman

Importa en Postman:

1. `postman/RedAndina_NOC_Collection.json`
2. `postman/RedAndina_NOC_Environment.json`

La colección **RedAndina_NOC_Collection** contiene 3 peticiones con tests automáticos de `200 OK` y de cabecera Bearer:

| # | Método | Endpoint | Cuerpo |
|---|---|---|---|
| 1 | GET | `{{base_url}}/get?sede=Huaraz&router=RTR-CORE-HUARAZ` | — |
| 2 | POST | `{{base_url}}/post` | `inventario_regional.json` (raw JSON) |
| 3 | PUT | `{{base_url}}/put` | `{"interfaz":"Loopback10","estado":"ACTIVO"}` |

Selecciona el environment **RedAndina_NOC_Environment**, asigna a `api_token` el valor de `API_TOKEN` de tu `.env` y ejecuta la colección completa. Las 3 respuestas deben ser **200 OK**. El environment versionado no contiene el token real y las evidencias lo muestran redactado.

---

## 7. Flujo Git y GitHub

El repositorio se construyó con `main` como línea base y tres ramas funcionales fusionadas con `--no-ff`:

```text
main
 ├── feature/aprovisionamiento-backups  → 01, 02 y los 10 backups
 ├── feature/triggers-monitoreo          → 03 y logs/auditoria_noc.log
 └── feature/api-datos                   → 04, 05, XML/JSON y Postman
```

```bash
git log --oneline --graph --all --decorate
```

La salida real está en `evidencias/06_git_graph.txt`. El repositorio está publicado en:

**https://github.com/yadhiracarrillo83-sketch/suite_redandina_netdevops**

Para replicar la publicación desde cero:

```bash
gh auth login
gh repo create suite_redandina_netdevops --public --source=. --remote=origin --push
git push origin --all
```

El último comando publica también las tres ramas para que se vean en **Insights → Network**.

---

## 8. Evidencias

| Evidencia | Archivo |
|---|---|
| 1. Topología + vecindad OSPF | `evidencias/01_topologia_ospf.txt`, `evidencias/topologia_redandina.png` |
| 2. `show ip interface brief` en 3 routers | `evidencias/02_interfaces_brief_3_routers.txt` |
| 3. Carpeta `backups/` y contenido | `evidencias/03_backups_generados.txt` |
| 4. Prueba de estrés del vigilante | `evidencias/04_vigilante_consola.txt` + `logs/auditoria_noc.log` |
| 5. Postman 200 OK y script 05 | `evidencias/05_postman_200.txt` |
| 6. Gráfico de ramas | `evidencias/06_git_graph.txt` |

---

## 9. GNS3

La guía paso a paso está en [`gns3/GUIA_GNS3.md`](gns3/GUIA_GNS3.md). Incluye el diagrama, las plantillas de configuración base (SSHv2, RSA 1024, admin/15) y los comandos de verificación. Las imágenes Cisco IOS **no se incluyen** por licencia: deben instalarse en GNS3 antes de importar los routers.

---

## 10. Seguridad aplicada

| Riesgo OWASP | Mitigación |
|---|---|
| A01 Control de acceso | Usuario `admin` privilegio 15, SSHv2 únicamente en VTY, `login local`. |
| A02 Fallos criptográficos | Secretos fuera del código, RSA 1024, `.env` ignorado. |
| A05 Configuración incorrecta | `.gitignore`, `.env.example`, `transport input ssh`, `no service password-encryption` revisado. |
| A06 Componentes vulnerables | Dependencias fijadas en `requirements.txt`. |
| A09 Registro y monitoreo | Bitácora con timestamp en `logs/auditoria_noc.log`. |

---

## 11. Limitaciones del entorno local

- No hay imágenes Cisco IOS instaladas en GNS3 en este equipo, por lo que la topología real no puede arrancar. El proyecto GNS3 queda documentado y con plantillas listas para cuando se agreguen las imágenes.
- El modo simulación reproduce las salidas de IOS (`show ip interface brief`, `show ip ospf neighbor`, `show running-config`, `show ip route`) y mantiene estado en `.sim/estado.json`; no sustituye la validación en routers reales.
- El repositorio está publicado con la cuenta `yadhiracarrillo83-sketch`; `gh` quedó autenticado en este equipo.

---

**Repositorio GitHub:** https://github.com/yadhiracarrillo83-sketch/suite_redandina_netdevops

**Curso:** Automatización de Redes — Examen Final 2026
