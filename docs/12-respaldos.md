# Respaldos

FNM guarda todo en una sola base de datos: el inventario, los nombres que pusiste, el historial y los ajustes. Si la tarjeta SD de la Raspberry Pi falla, sin un respaldo en otra máquina se pierde todo.

## Respaldo diario en la Pi

Desde la 0.6, el instalador activa un respaldo diario (`fnm-backup.timer`):

- Se hace a las **03:15** (con hasta 15 minutos de margen al azar). Si la Pi estaba apagada a esa hora, se hace en cuanto arranca.
- Se guarda en **`/var/backups/fnm/fnm-backup-FECHA.tar.gz`**.
- Se conservan los **14 más recientes**; los anteriores se borran.
- Contiene la base de datos y un manifiesto con la versión. **No contiene `secrets.json`** (token de Telegram, contraseñas de SMTP, MQTT y router): si restauras en una Pi nueva, vuelve a escribirlos en Ajustes.
- Cada archivo se escribe con un nombre oculto y se renombra al terminar, así que nada copia nunca un respaldo a medias.

Comandos útiles:

| Comando | Para qué |
|---|---|
| `systemctl list-timers fnm-backup.timer` | Cuándo será el próximo respaldo |
| `sudo systemctl start fnm-backup` | Hacer uno ahora |
| `journalctl -u fnm-backup -n 20` | Ver cómo fueron los últimos |
| `sudo systemctl edit fnm-backup` | Cambiar cuántos se guardan: `[Service]` y `Environment=FNM_BACKUP_KEEP=30` |
| `sudo fnmctl restore /var/backups/fnm/fnm-backup-FECHA.tar.gz` | Restaurar uno |

Un respaldo que solo está en la Pi no protege de que falle la tarjeta SD. Para eso hay que copiarlo a otra máquina.

## Copiarlos a un NAS

El NAS **recoge** los respaldos de la Pi por SSH. La Pi no comparte ninguna carpeta y no guarda ninguna contraseña del NAS.

En la Pi existe el usuario `fnm-backup`, que solo puede entrar con las claves que autorices. Cada clave queda limitada a **leer `/var/backups/fnm` con rsync** (`rrsync -ro`): no puede abrir una terminal, escribir, borrar, salir de esa carpeta ni reenviar puertos.

### 1. Instala el copiador en el NAS

`deploy/nas/docker-compose.yml` es una app de Docker pequeña (Alpine con rsync y ssh) que:
- la primera vez crea su propia clave SSH y la muestra en su registro;
- cada noche a las **04:00** copia los respaldos nuevos de la Pi a una carpeta del NAS;
- borra del NAS los de más de **90 días** (`KEEP_DAYS`).

Antes de instalarla, revisa en el archivo:
- `FNM_HOST`: la IP de la Pi. Conviene reservarla en el DHCP del router para que no cambie.
- `TZ`: tu zona horaria.
- Los dos volúmenes: la carpeta donde quieres los respaldos (`/backups`) y otra para la clave (`/config`).

**ZimaOS / CasaOS:**
1. En el escritorio, **+** junto a «Aplicaciones» › *Instalar una aplicación personalizada* › icono de importar (arriba a la derecha) › pestaña *Docker Compose*. Pega el contenido del archivo y pulsa *Enviar*.
2. ZimaOS junta en una sola línea el *Comando de contenedor*, y el script deja de funcionar. Sustituye ese campo por el contenido de `deploy/nas/zimaos-command.txt`: es el mismo script en una línea.
3. Revisa los volúmenes y las variables de entorno, y pulsa *Instalar*.
4. Para ver la clave: menú **⋮** de la app › *Configuración* › icono de terminal › pestaña *Registros*.

Las carpetas de ZimaOS están en `/media/<disco>/…`. Por ejemplo, la carpeta `Main-Storage/06_Backups` de la app Archivos es `/media/Main-Storage/06_Backups`. ZimaOS puede mover el volumen de la clave a `/DATA/AppData/fnm-backup-copy/config`, y no pasa nada.

**Otros NAS o Linux con Docker:** `docker compose -f deploy/nas/docker-compose.yml up -d`.

### 2. Autoriza su clave en la Pi

Busca en el registro de la app la línea que empieza por `ssh-ed25519` y, en la Pi:

```bash
sudo fnm-backup-access add "ssh-ed25519 AAAA... fnm-nas"
```

Luego reinicia la app del NAS para que copie en ese momento. Su registro debe decir `copied; newest: fnm-backup-…`.

### 3. Comprueba que funciona

**Ajustes › Respaldos** en la web muestra:
- el último respaldo, cuántos hay guardados y si alguno falló (con el error);
- la última vez que otro equipo copió los respaldos y desde qué dirección.

Cada vez que el NAS termina una copia, la Pi lo apunta en `/var/lib/fnm-backup-state/last-pull.json`. Lo hace el comando al que queda limitada la clave (`/usr/local/lib/fnm/backup-pull`), que es el único que puede ejecutar.

**Avisos.** Una vez por hora, FNM comprueba los respaldos y avisa por Telegram o correo si:
- el último respaldo **falló**;
- el respaldo se **atrasó**: no hay ninguno de las últimas 36 horas;
- **dejaron de copiarse**: ningún equipo los copia desde hace 48 horas (solo si alguno los copió alguna vez).

Avisa una vez por problema y vuelve a avisar solo si se arregla y luego reaparece. Este aviso no se puede desactivar en Notificaciones: perder los respaldos sin saberlo es justo lo que se quiere evitar.

También:
- En la Pi, `sudo fnm-backup-access status` muestra las claves autorizadas, los últimos respaldos y el próximo.
- Si el registro de la app del NAS dice `COPY FAILED`, normalmente la Pi está apagada, cambió de IP o la clave no está autorizada.

Para retirar el acceso: `sudo fnm-backup-access remove`.

## Recuperación automática

Si al instalar o actualizar FNM encuentra su base de datos **dañada**, no se detiene. Guarda el archivo dañado aparte (`/var/lib/fnm/fnm.db.damaged-FECHA`) y pone en su lugar el respaldo sano más reciente. Busca primero en el que `fnm-update` hace justo antes de actualizar (`/var/lib/fnm/backups`) y después en los diarios (`/var/backups/fnm`). Lo dice en pantalla, lo apunta en **Actividad** como «Datos recuperados de un respaldo» y avisa por Telegram o correo aunque ese aviso no esté marcado. Lo ocurrido después de ese respaldo no está.

Si no hay ningún respaldo sano, no cambia nada y pide restaurar uno a mano con `sudo fnmctl restore ARCHIVO`.

## Restaurar desde el NAS

1. Copia el respaldo que quieras a la Pi, por ejemplo con `scp` o una memoria USB.
2. `sudo fnmctl restore fnm-backup-FECHA.tar.gz`. Para los servicios, comprueba el archivo y los vuelve a arrancar.
3. Vuelve a escribir en Ajustes las contraseñas y el token de Telegram (los respaldos diarios no los incluyen).

Si es una Pi nueva, instala FNM primero con `install.sh` y después restaura.

## En Docker

En la imagen de Docker no hay temporizador: los datos están en `./fnm-data` en la máquina donde corre el contenedor, y lo normal es que esa carpeta ya esté en el NAS o en sus copias. Para un respaldo puntual: `docker compose exec fnm fnmctl backup`.
