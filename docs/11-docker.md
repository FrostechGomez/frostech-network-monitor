# FNM con Docker

Además de la instalación en Raspberry Pi con systemd, FNM se puede ejecutar como un contenedor en cualquier máquina Linux de tu red: un NAS (Synology, QNAP, ZimaOS, Unraid), un servidor con Proxmox o un mini PC. La imagen es la misma para `amd64` y `arm64`.

## Requisitos

- **Linux con Docker** (Docker Engine 20.10 o posterior, con el plugin `docker compose`).
- La máquina debe estar **conectada por cable a la red que quieres vigilar**, igual que la Pi.
- **Red del host** (`network_mode: host`). El escaneo ARP y la escucha de DHCP usan difusiones de la red local, y esas difusiones no atraviesan la red puente de Docker. Por eso FNM **no funciona en Docker Desktop para Mac o Windows**: ahí el contenedor vive en una máquina virtual sin acceso a tu red. Sí funciona el modo simulación.

## Instalación

La imagen está publicada en `ghcr.io/frostechgomez/frostech-network-monitor` (pública, sin iniciar sesión), así que solo hace falta el `docker-compose.yml`.

1. Crea una carpeta para FNM y descarga en ella el `docker-compose.yml`:
   ```bash
   mkdir fnm && cd fnm
   curl -fsSLO https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/docker-compose.yml
   ```
   En un NAS con interfaz web (ZimaOS, CasaOS, Synology Container Manager, Portainer…) también puedes pegar su contenido como una aplicación o *stack* nuevo.
2. Revisa `docker-compose.yml`: tu zona horaria (`TZ`) y el puerto (`FNM_PORT`, 8080 por defecto).
3. Descarga la imagen y arranca:
   ```bash
   docker compose pull
   docker compose up -d
   ```
4. Muestra el código de configuración de un solo uso:
   ```bash
   docker compose exec fnm fnmctl setup-code
   ```
5. Abre `http://IP-de-la-máquina:8080` y crea tu usuario con ese código.

`latest` es la última versión publicada. Para quedarte en una concreta, cambia `latest` por su número en `image:` (por ejemplo `0.7.0`, o `0.7` para recibir solo sus correcciones).

Para compilar la imagen tú mismo desde el código: `git clone` del repositorio y `docker compose up -d --build` dentro de la carpeta.

## En ZimaOS o CasaOS

Probado en un NAS con ZimaOS: FNM vio los dispositivos de la red, oyó el DHCP y encontró nombres igual que en la Pi.

1. En el panel, pulsa **+** › **Instalar una aplicación personalizada** y, arriba a la derecha, el icono de **importar**. Pega el contenido de `docker-compose.yml` en la pestaña **Docker Compose** y pulsa **Enviar**.
2. En **Volúmenes**, usa una ruta completa en lugar de `./fnm-data`, por ejemplo `/DATA/AppData/fnm/data`: así sabes dónde quedan los datos. En **Web UI** pon el puerto de FNM (8080, o el que pongas en `FNM_PORT`).
3. Pulsa **Instalar**.

El formulario solo muestra la red, `NET_RAW`, las variables y los volúmenes, pero ZimaOS conserva el resto de la protección del `docker-compose.yml` (`cap_drop: ALL`, `read_only`, `tmpfs`, `no-new-privileges`).

**Código de configuración:** ZimaOS no da terminal a las aplicaciones. En **Files** abre la carpeta de datos (en ZimaOS-HD › AppData › fnm › data), elige el archivo `setup-code` y pulsa **Descargar**. El código está dentro.

**Al desinstalar,** ZimaOS no borra la carpeta de datos. Bórrala en Files si ya no la quieres.

## Actualizar

```bash
docker compose pull
docker compose up -d
```

Si la compilaste desde el código: `git pull && docker compose up -d --build`.

Los datos están en `./fnm-data` y se conservan. La base de datos se migra sola al arrancar.

## Comandos útiles

| Comando | Para qué |
|---|---|
| `docker compose logs -f` | Registro de los cuatro servicios |
| `docker compose exec fnm fnmctl backup` | Respaldo en `./fnm-data/backups` |
| `docker compose exec fnm fnmctl reset-password USUARIO` | Restablecer una contraseña |
| `docker compose exec fnm fnmctl oui update` | Actualizar la base de fabricantes del IEEE |
| `docker compose down` | Parar FNM (los datos se conservan) |

## Probarlo sin red real

Descomenta `FNM_SIMULATION: "true"` en `docker-compose.yml`. Todos los dispositivos y datos serán ficticios y la interfaz lo indicará siempre. En Docker Desktop (Mac o Windows) quita `network_mode: host` y añade `ports: ["8080:8080"]`.

## Configuración

Los ajustes del día a día (red, escaneo, avisos, Home Assistant, router) se cambian en la web, igual que en la Pi. Lo que se fija al arrancar va en variables de entorno:

| Variable | Por defecto | Para qué |
|---|---|---|
| `FNM_PORT` | `8080` | Puerto de la web |
| `FNM_HOST` | `0.0.0.0` | Dirección en la que escucha la web |
| `FNM_SIMULATION` | `false` | Datos ficticios, sin escanear |
| `FNM_DATA_DIR` | `/data` | Carpeta de datos dentro del contenedor |
| `FNM_COOKIE_SECURE` | `false` | `true` si se entra por HTTPS a través de un proxy inverso ([guía de HTTPS](14-https.md)) |
| `FNM_TRUSTED_PROXIES` | — | IPs o redes de los proxies inversos cuyo `X-Forwarded-For` se cree, separadas por comas |
| `TZ` | UTC | Zona horaria de las horas en los avisos |

Para el resto (por ejemplo, el fichero de leases DHCP) monta un `fnm.toml` en `/config/fnm.toml`, con el mismo formato que `config.example.toml`.

## Seguridad

- El contenedor tiene **solo `NET_RAW`**, que necesitan el escáner y la escucha de DHCP. El resto de capacidades se eliminan (`cap_drop: ALL`).
- `no-new-privileges`, sistema de archivos **de solo lectura** salvo `/data` y `/tmp` en memoria.
- En la Pi cada servicio tiene su propio usuario: la web no puede escanear y el escáner no puede leer los secretos. En el contenedor los cuatro procesos comparten usuario y capacidades. El aislamiento entre ellos es menor, pero el contenedor en conjunto sigue sin poder hacer más que escanear y escuchar la red.
- Como en la Pi: **no abras el puerto 8080 en tu router**. FNM está pensado solo para tu red local.

## Cómo funciona por dentro

La imagen arranca `fnm-container`, un pequeño supervisor (`fnm/container.py`) que:
- primero migra la base de datos;
- arranca `fnm-web`, `fnm-scanner`, `fnm-names` y `fnm-dhcp`;
- reinicia el que se caiga, con una espera que va creciendo;
- los para a todos con `docker stop`.

La comprobación de salud del contenedor llama a `/api/health`.

La imagen se compila para `amd64` y `arm64` en GitHub Actions (`.github/workflows/docker.yml`). Las ramas y los pull requests solo la compilan. Se publica únicamente cuando se crea una etiqueta de versión (`v*`), como `X.Y.Z`, `X.Y` y `latest`. A diferencia de las releases para la Pi, la imagen todavía no va firmada (ver [13 · Releases firmadas](13-releases.md)).
