# Instalar con el paquete .deb

Cada release trae un paquete `.deb` para Debian, Raspberry Pi OS y Ubuntu: `frostech-network-monitor_X.Y.Z_arm64.deb` (Raspberry Pi con sistema de 64 bits y otros ARM), `..._armhf.deb` (Raspberry Pi OS de 32 bits en una Pi 2, 3, 4 o 5) y `..._amd64.deb` (PC, mini PC, máquina virtual). Hace lo mismo que `install.sh`, pero sin clonar el código y **sin descargar nada al instalar**: FNM y todas sus dependencias de Python van dentro del paquete.

Necesita Python 3.11 o más nuevo, como `install.sh`: Debian 12 o 13, Raspberry Pi OS Bookworm o más nuevo, Ubuntu 24.04 o más nuevo.

## Instalar con un solo comando

Conéctate al equipo por SSH y pega:

```bash
curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash
```

El instalador ([`get.sh`](../get.sh)) busca la última release, descarga el `.deb` de tu arquitectura, **comprueba su firma** con la clave de [`release-signers`](../deploy/release-signers) (va escrita dentro del script), lo instala sin llenar la pantalla de mensajes y al final muestra en grande la dirección y el código de configuración. Si algo falla, dice qué pasó y deja el registro completo en `/tmp`. Si FNM ya está instalado, lo actualiza con `fnm-update`.

Funciona en Debian 12 y 13, Raspberry Pi OS Bookworm o más nuevo y Ubuntu 24.04 o más nuevo, de 64 bits (arm64 o amd64) o Raspberry Pi OS de 32 bits (armhf, en una Pi 2 o más nueva), con systemd.

## Instalar a mano

1. En la [página de la última release](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest), descarga el `.deb` de tu arquitectura. Si no sabes cuál es: `dpkg --print-architecture`.
2. Instálalo con `apt`, que trae también `arp-scan` y lo demás que haga falta:
   ```bash
   sudo apt install ./frostech-network-monitor_X.Y.Z_arm64.deb
   ```
3. Al terminar muestra la dirección y el **código de configuración**. ¿Lo perdiste? `sudo fnmctl setup-code`.

Opcional: comprobar la firma antes de instalar. Descarga también el `.deb.sig` y [`release-signers`](../deploy/release-signers), y:

```bash
ssh-keygen -Y verify -f release-signers -I fnm-release -n fnm-release \
  -s frostech-network-monitor_X.Y.Z_arm64.deb.sig < frostech-network-monitor_X.Y.Z_arm64.deb
```

Debe decir `Good "fnm-release" signature`.

## Actualizar

```bash
sudo fnm-update
```

Si FNM se instaló con el paquete, `fnm-update` descarga el `.deb` de la nueva release, comprueba su firma con la clave ya instalada, que sea FNM, de esa versión y de esta arquitectura, hace un respaldo y lo instala con `apt`. La configuración y los datos se conservan. También sirve instalar a mano el `.deb` nuevo con `sudo apt install ./...deb`.

## Desinstalar

```bash
sudo apt remove frostech-network-monitor   # conserva inventario, ajustes, secretos y respaldos
sudo apt purge frostech-network-monitor    # los borra también, con los usuarios del servicio
```

`./uninstall.sh` no se usa con el paquete: lo indica y no hace nada.

## Si ya instalaste con install.sh

Instala el `.deb` encima. Usa las mismas rutas (`/opt/fnm`, `/etc/fnm`, `/var/lib/fnm`), así que conserva la configuración, el inventario, los secretos, los respaldos y las claves del NAS. Las copias de los servicios que dejó `install.sh` en `/etc/systemd/system` se quitan para que manden las del paquete; si alguna la habías cambiado, queda guardada como `*.fnm-old`. Desde entonces se actualiza con `fnm-update` como paquete, e `install.sh` se niega a instalar encima.

## Qué instala

| Ruta | Qué es |
|---|---|
| `/opt/fnm/wheels` | FNM y sus dependencias para Python 3.11 a 3.14 |
| `/opt/fnm/venv` | Entorno de Python que crea el paquete al instalarse, a partir de `wheels` |
| `/usr/lib/systemd/system/fnm-*` | Los servicios y el temporizador del respaldo diario |
| `/usr/local/bin/fnmctl`, `/usr/local/sbin/fnm-update`, `/usr/local/sbin/fnm-backup-access`, `/usr/local/lib/fnm` | Los mismos comandos que con `install.sh` |
| `/etc/fnm/fnm.toml` | Se crea solo si no existe; el paquete nunca lo sobrescribe |

Las rutas son las de `install.sh` a propósito: así se puede pasar de uno a otro, y las claves que un NAS ya usa para copiar los respaldos siguen valiendo.

**Si actualizas Debian** a una versión con otro Python (por ejemplo, de Bookworm a Trixie), el entorno de `/opt/fnm/venv` deja de servir. Rehazlo con:

```bash
sudo dpkg-reconfigure frostech-network-monitor
```

Si el paquete no trae dependencias para ese Python, las descarga en ese momento.

## Construir el paquete

```bash
scripts/build-deb.sh                 # arm64, amd64 y armhf en ./dist
scripts/build-deb.sh --arch arm64    # solo una
```

Necesita `dpkg-deb` o, si no está (en un Mac, por ejemplo), Docker: entonces se construye dentro de un contenedor de Debian. Descarga las dependencias de PyPI. Para una release no hace falta ejecutarlo a mano: `scripts/sign-release.sh` construye los paquetes desde la etiqueta ya comprobada y los firma (ver [releases firmadas](13-releases.md)).
