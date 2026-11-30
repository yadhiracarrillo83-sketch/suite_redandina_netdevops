# Guía de despliegue en GNS3 — Red-Andina Ancash

Esta guía reconstruye la Fase 1 del examen: 5 routers Cisco IOS, un contenedor Linux de automatización, un switch Ethernet y un nodo NAT.

> **Estado de este equipo:** GNS3 2.2.61 está instalado, pero **no hay imágenes Cisco IOS** en `C:\Users\<usuario>\GNS3\images`. Las imágenes son propietarias y no se pueden incluir en el repositorio. Instala una imagen IOS legal (por ejemplo `c7200-adventerprisek9-mz.152-4.M7.bin` o `c3725-adventerprisek9-mz.124-15.T14.bin`) antes de crear los routers.

## 1. Material del proyecto

| Archivo | Uso |
|---|---|
| `topologia_redandina.png` | Diagrama de la topología y tabla de direccionamiento. |
| `generar_configs.py` | Genera las configuraciones base desde `.env` (hostname, RSA, admin, SSHv2, Fa0/1). |
| `configs_generados/*.cfg` | Salida del generador; se pega en la consola de cada router. **No se versiona** porque contiene la clave. |
| `configs_generados/nodo_automatizacion.sh` | Prepara `eth0`, instala dependencias y prueba ping/SSH a los 5 routers. |

Genera las configuraciones antes de empezar:

```bash
python gns3/generar_configs.py
```

## 2. Crear los routers

1. Abre GNS3 → **Edit → Preferences → Dynamips → IOS routers → New**.
2. Selecciona la imagen IOS y marca **“This is an IOS image”**.
3. Plataforma: `c7200` (o `c3725`). RAM sugerida: 256 MB; NVRAM: 128 MB.
4. Nombre de plantilla: `Cisco IOS 15.2` (o el que corresponda).
5. Repite el alta una sola vez: la plantilla se reutiliza para los 5 routers.

## 3. Armar la topología

1. Crea un proyecto nuevo llamado **REDANDINA_ANCASH**.
2. Arrastra 5 routers desde la plantilla y renómbralos:

   | Router | Fa0/1 | Loopback10 | Loopback20 | Loopback30 |
   |---|---|---|---|---|
   | RTR-CORE-HUARAZ | 192.168.1.1/24 | 10.1.10.1/32 | 10.1.20.1/32 | 10.1.30.1/32 |
   | RTR-SUC-CARAZ | 192.168.1.2/24 | 10.2.10.1/32 | 10.2.20.1/32 | 10.2.30.1/32 |
   | RTR-SUC-CARHUAZ | 192.168.1.3/24 | 10.3.10.1/32 | 10.3.20.1/32 | 10.3.30.1/32 |
   | RTR-SUC-YUNGAY | 192.168.1.4/24 | 10.4.10.1/32 | 10.4.20.1/32 | 10.4.30.1/32 |
   | RTR-SUC-CHIMBOTE | 192.168.1.5/24 | 10.5.10.1/32 | 10.5.20.1/32 | 10.5.30.1/32 |

3. Agrega un **Ethernet switch** (o dos switches unidos por un enlace trunk).
4. Conecta `Fa0/1` de cada router a un puerto del switch.
5. Agrega el contenedor Docker **Python-Go-Perl-PHP-1** y conecta su `eth0` al switch.
6. Agrega un **NAT node** y conéctalo al switch (es la salida a Internet del contenedor).
7. Arranca todos los nodos.

La topología queda en estrella, tal como muestra `topologia_redandina.png`.

## 4. Configurar los 5 routers

Para cada router:

1. Abre su consola. Si arranca en `rommon`, ejecuta `confreg 0x2102` y `reset`.
2. Pega el contenido de `configs_generados/RTR-....cfg`.
3. Espera el mensaje de generación de llaves RSA y responde `yes` si pregunta por reemplazar llaves.
4. Verifica:

```cisco
show ip interface brief
show ip ssh
show running-config | include hostname|domain-name|username|ssh|transport
show crypto key mypubkey rsa
```

La configuración base hace exactamente lo que pide la Fase 1:

- `hostname` por sede y `ip domain-name redandina.local`.
- `crypto key generate rsa modulus 1024`.
- Usuario `admin` privilegio 15 con `secret` leído de `.env` (nunca escrito en el script).
- `ip ssh version 2` y VTY 0-4 con `login local` + `transport input ssh` (sin Telnet).
- `FastEthernet0/1` con la IP de gestión y `no shutdown`.

## 5. Configurar el contenedor de automatización

En la consola del contenedor:

```bash
bash /ruta/nodo_automatizacion.sh
```

El script:

1. Asigna `192.168.1.100/24` a `eth0` y levanta la interfaz.
2. Configura la puerta de enlace del nodo NAT (`ip route replace default via ...`).
3. Instala `netmiko`, `requests` y `python-dotenv`.
4. Hace `ping` a `192.168.1.1` … `192.168.1.5`.
5. Prueba SSH a las 5 IPs con `sshpass` (pide la clave una sola vez).

> Ajusta la IP del gateway: en GNS3, el nodo NAT puede usar la puerta de enlace de VMnet8 o entregar DHCP. Comprueba con `ip route` y cambia `192.168.1.254` por la IP real del NAT. Si el NAT entrega DHCP en `192.168.1.0/24`, fija igualmente el `.100` del contenedor y evita que otro nodo use esa IP.

Comprobaciones desde el contenedor:

```bash
ip addr show eth0
ip route
ping -c 3 192.168.1.1
for ip in 1 2 3 4 5; do ssh -o StrictHostKeyChecking=no admin@192.168.1.$ip "show ip interface brief"; done
```

## 6. Ejecutar la suite contra GNS3 real

1. Copia el proyecto al contenedor (por ejemplo con `scp` o un repositorio Git).
2. Crea `.env` dentro del proyecto con los valores reales y `MODO_SIMULACION=false`.
3. Instala dependencias: `pip3 install -r requirements.txt`.
4. Ejecuta en orden:

```bash
python3 scripts/01_aprovisionar_red.py
python3 scripts/02_backup_masivo.py
python3 scripts/03_vigilante_triggers.py --rondas 3 --intervalo 15
python3 scripts/04_etl_inventario.py
python3 scripts/05_enviar_reporte_api.py
```

## 7. Evidencias de la Fase 1

Con los routers arriba, captura:

```cisco
! En RTR-CORE-HUARAZ
show ip ospf neighbor

! En al menos 3 routers
show ip interface brief

! En el contenedor
ping -c 3 192.168.1.1
ssh admin@192.168.1.1 "show ip ssh"
```

La vecindad debe mostrar **4 vecinos FULL** en el core. Las loopbacks deben aparecer `up/up` con las IP de la tabla.

## 8. Solución de problemas

| Síntoma | Causa probable | Acción |
|---|---|---|
| El router no arranca | Imagen IOS incompatible o idle-pc alto | Prueba otra imagen; configura `idle-pc` en Dynamips. |
| `% Connection refused` al SSH | RSA no generado o VTY sin `transport input ssh` | Revisa `show ip ssh` y la configuración de `line vty`. |
| Loopbacks sin vecino OSPF | `network` con wildcard incorrecto | Debe ser `network 10.X.10.1 0.0.0.0 area 0`. |
| Contenedor sin Internet | Gateway del NAT incorrecto | Ajusta `ip route` con la IP real del nodo NAT. |
| El script no conecta | `MODO_SIMULACION=true` o `.env` mal copiado | Pon `false` y revisa `SSH_USER`/`SSH_PASS`. |
