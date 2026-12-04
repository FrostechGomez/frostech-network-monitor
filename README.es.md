# Frostech Network Monitor (FNM)

[English](README.md) · **Español**

Descubre, inventaría y vigila los dispositivos de tu red local desde una Raspberry Pi. Autohospedado, gratuito y de código abierto (MIT).

- 🔍 Descubrimiento IPv4 con `arp-scan`, periódico y manual
- 🗂️ Inventario: nombre, categoría, propietario, icono, notas, historial de IP y de eventos
- 🛡️ Dile a FNM qué aparatos reconoces: Por revisar · Reconocido · No reconocido
- 📈 Dashboard con métricas reales, gráficas, modo claro/oscuro, español/inglés
- 🏷️ Identificación automática: nombres de host, escucha de DHCP, página web, servicios anunciados (mDNS/UPnP), modelo y categoría; pantalla «Identificar» con «Buscar desconectando»; nombres desde el router (OpenWrt, MikroTik, Fritz!Box, UniFi); fusión de los duplicados que crean las MAC privadas
- 🏠 Integración opcional con Home Assistant por MQTT (rastreadores de presencia y sensores)
- 🔔 Notificaciones opcionales por Telegram (con botones: es mío, no lo reconozco, renombrar, detalles, ignorar) y correo SMTP
- 🔒 Login obligatorio, sin contraseña por defecto, escáner aislado con privilegios mínimos
- 🪶 Pensado para Raspberry Pi 3B (1 GB): sin Node.js en la Pi ni CDNs. También como contenedor Docker para NAS y servidores Linux ([guía](docs/11-docker.md))

> **FNM no es un IDS, firewall ni NAC.** No bloquea ni expulsa dispositivos. Marcar un dispositivo como “no reconocido” es una anotación, no un control de acceso. Lee [las limitaciones](docs/09-limitaciones.md).

> 📘 **¿Primera vez?** Sigue el [manual paso a paso](MANUAL.md): está pensado para cualquier persona, sin conocimientos técnicos.

## Requisitos
- Raspberry Pi 3B o superior (4 y 5 compatibles) con **Raspberry Pi OS** Bookworm o posterior, mejor de 64 bits (probado en Debian 13 Trixie con Python 3.13). El de 32 bits también sirve, en una Pi 2 o más nueva, con el instalador de un solo comando
- Conexión por **cable Ethernet** a la red que quieres vigilar
- microSD de 16 GB o más

> Las cifras de rendimiento en Pi 3B están pendientes de validación en hardware real (ver [criterios](docs/07-criterios-aceptacion.md)).

## Instalación
### Lo más fácil: la imagen de microSD
1. Descarga `fnm-X.Y.Z-raspios-lite-arm64.img.xz` de la [última release](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest). Es Raspberry Pi OS Lite de 64 bits oficial con FNM ya instalado.
2. En [Raspberry Pi Imager](https://www.raspberrypi.com/software/) elige **Usar personalizado**, selecciona ese archivo y, cuando lo pregunte, edita la personalización: nombre del equipo (por ejemplo `fnm`), usuario y contraseña, **activa SSH**.
3. Pon la tarjeta en la Pi, conecta el **cable de red** y enciéndela. En un par de minutos abre `http://fnm.local:6767`.
4. Introduce el **código de configuración** para crear tu cuenta: `sudo fnmctl setup-code` por SSH, en la pantalla de inicio de sesión de la Pi si tiene monitor, o en `FNM-SETUP.txt` en la partición `bootfs` de la tarjeta. Cada tarjeta genera el suyo.

Todos los detalles en la [guía de la imagen](docs/16-imagen-microsd.md).

### Desde el código (5 pasos)
1. Conéctate a tu Raspberry Pi por SSH:
   ```bash
   ssh usuario@raspberrypi.local
   ```
2. Instala git:
   ```bash
   sudo apt update && sudo apt install -y git
   ```
3. Descarga FNM:
   ```bash
   git clone https://github.com/FrostechGomez/frostech-network-monitor.git
   ```
4. Ejecuta el instalador:
   ```bash
   cd frostech-network-monitor && sudo ./install.sh
   ```
5. Abre la dirección que muestra el instalador (por ejemplo `http://192.168.1.50:6767`) e introduce el **código de configuración** que aparece en pantalla para crear tu usuario.

¿Perdiste el código? `sudo fnmctl setup-code`

### Primeros pasos
1. En **Ajustes → Red y escaneo** confirma la interfaz (normalmente automática).
2. El primer escaneo hace un **primer inventario**: registra todo lo que hay sin enviarte una alerta por cada dispositivo.
3. Ve a **Identificar**: verás qué cree FNM que es cada dispositivo. Aprueba lo que reconozcas y usa «Buscar desconectando» para los que no sepas cuál es.
4. (Opcional) Configura Telegram: crea un bot con [@BotFather](https://t.me/BotFather), pega el token en **Ajustes → Notificaciones**, envía `/start` a tu bot, copia tu chat ID en el campo de chats autorizados y pulsa **Probar**.

### En un Raspberry Pi OS, Debian o Ubuntu que ya tienes: un solo comando
Conéctate al equipo (por ejemplo `ssh usuario@raspberrypi.local`) y pega:
```bash
curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash
```
Descarga el paquete `.deb` de la última versión, comprueba su firma, lo instala y al final muestra la dirección (`http://…:6767`) y el **código de configuración**. Si lo vuelves a ejecutar, actualiza FNM.

También puedes descargar el `.deb` de tu equipo (arm64 o amd64) en la [última release](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest) e instalarlo con `sudo apt install ./frostech-network-monitor_X.Y.Z_arm64.deb`.
Se actualiza igual, con `sudo fnm-update`. Detalles en la [guía del paquete](docs/15-paquete-deb.md).

### Con Docker (NAS o servidor Linux)
```bash
mkdir fnm && cd fnm
curl -fsSLO https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/docker-compose.yml
docker compose up -d
docker compose exec fnm fnmctl setup-code
```
Necesita Linux y red del host. Detalles, seguridad y actualización en la [guía de Docker](docs/11-docker.md).

## HTTPS
Por defecto la web va por HTTP dentro de tu red. Para cifrarla, pon delante Caddy (u otro proxy inverso) con HTTPS: lo explica la [guía de HTTPS](docs/14-https.md), con certificado propio o con tu dominio y Let's Encrypt, sin abrir puertos en el router.

## Actualizar
```bash
sudo fnm-update            # instala la última versión publicada, si es más nueva
sudo fnm-update --check    # solo dice si hay una nueva
```
Descarga la versión de GitHub, comprueba que está firmada con la clave de FNM y que cada archivo es el firmado ([releases firmadas](docs/13-releases.md)), hace un respaldo y conserva la configuración y los datos. Para volver a una anterior: `sudo fnm-update --version vX.Y.Z`; las anteriores a la 0.7.0 no están firmadas y piden además `--allow-unsigned`.

¿Tienes la 0.5.0 o una anterior? `fnm-update` llegó en la 0.6.0, así que esa vez actualiza dentro de la carpeta de FNM con `git pull && sudo ./update.sh`. Para instalar el código de una carpeta (por ejemplo, una rama en pruebas): `sudo ./update.sh` dentro de ella.

FNM incluye su propia base de fabricantes del IEEE, que se renueva con cada versión. Para actualizarla antes: `sudo fnmctl oui update`.

## Respaldo y restauración
FNM hace un respaldo cada día a las 03:15 en `/var/backups/fnm` y guarda los 14 últimos. Para tener copia fuera de la Pi, un NAS puede recogerlos cada noche con una clave de solo lectura: lo explica la [guía de respaldos](docs/12-respaldos.md).
```bash
sudo fnmctl backup                      # uno ahora → /var/lib/fnm/backups/fnm-backup-FECHA.tar.gz (sin secretos)
sudo fnmctl backup --include-secrets    # incluye token de Telegram y contraseña SMTP
sudo fnmctl restore /ruta/fnm-backup.tar.gz
```

## Desinstalar
```bash
sudo ./uninstall.sh            # conserva tus datos
sudo ./uninstall.sh --purge    # borra también inventario y configuración
```
Si instalaste con el paquete: `sudo apt remove frostech-network-monitor` (conserva los datos) o `sudo apt purge frostech-network-monitor` (los borra).

## Comandos útiles
| Comando | Para qué |
|---|---|
| `sudo systemctl status fnm-web fnm-scanner fnm-names fnm-dhcp` | Estado de los servicios |
| `sudo journalctl -u fnm-names -f` | Registro del servicio de nombres de host |
| `sudo journalctl -u fnm-scanner -f` | Registro del escáner en vivo |
| `sudo fnmctl reset-password admin` | Restablecer la contraseña |
| `sudo nano /etc/fnm/fnm.toml` | Puerto, simulación (requiere reiniciar servicios) |

## Modo simulación
Para probar la interfaz sin red real: `sudo ./install.sh --simulation`, o en un ordenador de desarrollo:
```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
FNM_DATA_DIR=.dev-data .venv/bin/fnmctl dev --history-days 7
```
Todos los datos simulados son **ficticios** (IPs `192.0.2.0/24` de documentación, fabricantes con prefijo `[SIM]`) y la interfaz muestra un aviso permanente.

## Documentación
- [**Manual paso a paso**](MANUAL.md)
- [Investigación y viabilidad](docs/01-investigacion.md) · [PRD](docs/02-prd.md) · [Diseño técnico](docs/03-diseno-tecnico.md)
- [API](docs/04-api.md) · [Seguridad y modelo de amenazas](docs/05-seguridad.md) · [Interfaz](docs/06-interfaz.md)
- [Criterios de aceptación](docs/07-criterios-aceptacion.md) · [Roadmap](docs/08-roadmap.md) · [Limitaciones](docs/09-limitaciones.md) · [Rendimiento](docs/10-rendimiento.md) · [Docker](docs/11-docker.md) · [Respaldos](docs/12-respaldos.md) · [Releases firmadas](docs/13-releases.md) · [HTTPS](docs/14-https.md) · [Paquete .deb](docs/15-paquete-deb.md) · [Imagen de microSD](docs/16-imagen-microsd.md)

## Licencia
MIT © Frostech. Ver [LICENSE](LICENSE).
