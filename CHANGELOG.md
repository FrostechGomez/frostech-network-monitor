# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versionado [SemVer](https://semver.org/lang/es/).

## [Unreleased]

## [1.1.0] - 2026-12-04
### Changed
- **FNM habla como quien la usa.** Pensado para alguien sin conocimientos técnicos, a partir de lo que se veía en una red real de 34 aparatos:
  - **Nombres que se reconocen.** Un aparato sin nombre propio se llama por lo que parece y su marca: «Cámara Dahua» en vez de «Zhejiang Dahua Technology Co., Ltd.», «Domótica Midea» en vez de «GD Midea Air-Conditioning Equipment Co.,Ltd.». Los nombres de red que parecen números de serie ceden ante ese nombre. Lo mismo en Telegram, correo y Home Assistant.
  - **«¿Lo reconoces?»** Los botones dicen **Es mío** y **No lo reconozco**; los estados, *Por revisar*, *Reconocido* y *No reconocido*. «Seguro» pasa a «Casi seguro» (no quería decir «sin peligro») y «Aprobar los seguros» a «Marcar como míos los casi seguros».
  - **Revisar uno a uno** en Identificar: un aparato cada vez, una pregunta y tres respuestas (Sí, es mío · No lo reconozco · Después), con nombre opcional. En la lista, el campo de nombre aparece con «Ponerle nombre» en vez de estar siempre a la vista.
  - **Resumen empieza con una frase** («20 aparatos esperan que los revises» → Revisar ahora, o «Todo en orden»); las cifras van debajo.
  - **Sin IP ni MAC en la primera capa.** Están en «Datos técnicos» de la ficha y en «Ver pistas». En Dispositivos desaparece la columna MAC (se sigue pudiendo buscar por MAC).
  - **Actividad sin el ruido de los móviles:** tres o más idas y venidas de un aparato en un día se juntan en una línea («Entró y salió 7 veces · 05:47–08:43»). También en «Últimos movimientos» y en la ficha.
  - **Errores en palabras.** «URLError: timed out» pasa a «No hubo respuesta de Telegram. Comprueba que la Pi tiene internet y vuelve a probar», con el detalle técnico plegado. Un canal activado al que le falta el token, el chat ID, el servidor o los destinatarios lo dice.
  - **Ficha en tres capas:** lo básico arriba; avisos, Home Assistant, notas, fusionar y eliminar en «Más opciones».
  - **Ajustes:** cuatro secciones a la vista (Notificaciones, Presencia, Respaldos, Cuenta) y el resto en «Avanzado».
  - Sin jerga en los eventos: «Se fue», «Volvió», «Primer inventario terminado», «Dos aparatos usan la misma dirección».
- `GET /api/events` incluye `device_category` para poder nombrar el aparato.


## [1.0.4] - 2026-12-03
### Changed
- **Interfaz rediseñada para que se lea mejor.** Cada pantalla responde a una pregunta y lo demás se ha movido a donde tiene sentido:
  - **Resumen:** una franja con las cuatro cifras que importan, «Desde tu última visita», «Últimos movimientos» (solo llegadas, salidas y cambios de IP) y los primeros pendientes de identificar. La lista de categorías pasa al filtro de Dispositivos, la tarjeta del motor de escaneo queda al pie del menú y la gráfica de llegadas y salidas pasa a Actividad.
  - **Ficha de aparato:** primero «Qué sabemos», después «Editar» y los historiales; las pistas técnicas, juntas en una columna. El selector de iconos se abre con un botón.
  - **Identificar:** una fila por aparato; las pistas técnicas se ven con «Ver pistas».
  - **Actividad:** eventos agrupados por día y filtro «Aparatos / Sistema / Todo» (por defecto, aparatos).
  - **Ajustes:** el menú se agrupa en Avisos, Conexiones y Sistema, y cada sección explica para qué sirve. Se abre en Notificaciones.
  - Letra Inter incluida en la app (no necesita internet), una escala fija de tamaños y muchos menos iconos.
- `GET /api/events` acepta hasta 24 tipos en `type`.


## [1.0.3] - 2026-12-03
### Added
- **Raspberry Pi OS de 32 bits.** Cada release trae también un paquete `armhf`, así que el instalador de un solo comando funciona en una Pi 2, 3, 4 o 5 con el sistema de 32 bits que ya tiene, sin regrabar la tarjeta. Una Pi 1 o Zero (ARMv6) sigue sin poder usarlo y el instalador lo dice.

### Changed
- **Manual más corto.** Dos opciones con 3 y 4 pasos, una acción por paso y una tabla de problemas frecuentes.
- **El instalador habla también en español.** Los pasos, el resumen final con la dirección y el código, y los errores salen en español e inglés. Si el sistema es demasiado antiguo, dice que hay que grabar la imagen de FNM. Espera más a que arranque la web, porque una Pi 3 tarda.

## [1.0.2] - 2026-12-03
### Added
- **Manual paso a paso** ([MANUAL.md](MANUAL.md)) para cualquier persona: grabar la tarjeta o añadir FNM a una Pi que ya funciona, conectarse por SSH, crear la cuenta, Telegram, actualizar, respaldos y qué hacer si algo falla.
- **Recuperación automática de datos dañados.** Si al instalar o actualizar la base de datos está dañada, FNM guarda el archivo dañado aparte, pone en su lugar el respaldo sano más reciente (el de antes de actualizar o uno diario) y termina la actualización. Lo apunta en Actividad y avisa siempre por Telegram o correo. Antes la actualización se detenía con `database disk image is malformed` y había que restaurar a mano. Puede pasar si se restauró un respaldo con la 1.0.0 sin detener FNM.

### Fixed
- `fnmctl restore` con un archivo que no existe o no es un respaldo dice «not a valid FNM backup» en vez de mostrar un error de Python.

## [1.0.1] - 2026-12-03
### Added
- **Instalador de un solo comando** para un Raspberry Pi OS, Debian o Ubuntu que ya tienes: `curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash`. Descarga el `.deb` de la última versión, comprueba su firma, lo instala sin ruido y al final muestra la dirección y el código de configuración. Si FNM ya está instalado, lo actualiza.

### Fixed
- `sudo fnmctl restore` ya no pide detener los servicios a mano: los detiene (también `fnm-dhcp`), restaura y los vuelve a arrancar, y conserva el código de salida si la restauración falla.

### Changed
- **La web de FNM usa por defecto el puerto 6767** en lugar del 8080, en todas las formas de instalar (imagen, paquete, código y Docker): `http://IP-o-nombre:6767`. El 8080 lo usan muchos otros programas y equipos, y así la dirección de FNM es siempre la misma. Las instalaciones que ya existen **conservan su puerto** al actualizar, porque cambiarlo rompería marcadores y proxies (como Caddy); para pasar a 6767, cambia `port` en `/etc/fnm/fnm.toml` (o `FNM_PORT` en Docker) y reinicia `fnm-web`.

## [1.0.0] - 2026-12-02
La 1.0: FNM se instala grabando una microSD. La imagen es Raspberry Pi OS Lite de 64 bits oficial con FNM ya instalado; cada tarjeta genera su propio código de configuración en el primer arranque. Con esto se completa el roadmap de la 1.0: releases firmadas, guía de HTTPS, paquete `.deb` e imagen.

**Para actualizar:** `sudo fnm-update`, desde la 0.8.0 o cualquier instalación con el paquete o con `install.sh` desde la 0.7.0. Desde la 0.5.0 o una anterior: `git pull && sudo ./update.sh` en la carpeta de FNM.

### Added
- **Imagen de microSD** `fnm-X.Y.Z-raspios-lite-arm64.img.xz`, firmada: se graba con Raspberry Pi Imager (usuario, SSH, Wi-Fi y nombre como siempre) y FNM queda funcionando al encender. Guía en `docs/16-imagen-microsd.md`.
- En la imagen, mientras no hay cuenta, la pantalla de inicio de sesión de la Pi y el archivo `FNM-SETUP.txt` de la partición `bootfs` muestran la dirección y el código de configuración; desaparecen al crear la cuenta.
- `scripts/build-image.sh` construye la imagen desde la última Raspberry Pi OS Lite arm64 oficial (comprobando su SHA-256) y el paquete arm64; `FNM_IMAGE=1 scripts/sign-release.sh` la construye desde la etiqueta y la firma.

### Changed
- READMEs: la imagen de microSD es la primera forma de instalar; después el paquete `.deb`, el código y Docker.

## [0.8.0] - 2026-12-02
El paquete `.deb`: instalar FNM en una Pi o en cualquier Debian/Ubuntu de 64 bits con un solo archivo, sin clonar el código ni descargar nada más, y actualizarlo con `fnm-update` comprobando su firma. Validado en una Raspberry Pi 5, instalado encima de `install.sh` con HTTPS y copia al NAS.

**Para actualizar:**
- **Instalado con `install.sh`:** `sudo fnm-update`, como siempre (sigue actualizando desde el código). Para pasar al paquete, descarga el `.deb` de esta release e instálalo encima: `sudo apt install ./frostech-network-monitor_0.8.0_arm64.deb`. Conserva configuración, datos y claves del NAS.
- **Desde la 0.5.0 o una anterior:** `git pull && sudo ./update.sh` en la carpeta de FNM.
### Added
- **Paquete `.deb`** para arm64 y amd64 (`sudo apt install ./frostech-network-monitor_X.Y.Z_arm64.deb`): FNM y sus dependencias para Python 3.11 a 3.14 van dentro, así que instalar no descarga nada. Usa las mismas rutas que `install.sh`, de modo que se puede instalar encima conservando configuración, datos y claves del NAS. `apt remove` conserva los datos y `apt purge` los borra. Guía en `docs/15-paquete-deb.md`. Probado en una Raspberry Pi 5 instalándolo encima de `install.sh`, con HTTPS y copia al NAS.
- `fnm-update` actualiza también las instalaciones hechas con el paquete: descarga el `.deb` de la release, comprueba su firma, que sea FNM de esa versión y arquitectura, hace un respaldo y lo instala con `apt`.
- `scripts/build-deb.sh` construye los paquetes (con Docker si no hay `dpkg-deb`), y `scripts/sign-release.sh` los construye desde la etiqueta comprobada, los firma y los adjunta a la release.

### Changed
- Al instalar el paquete, si FNM escucha solo en `127.0.0.1` (detrás de un proxy con HTTPS), el mensaje final indica entrar por el proxy en vez de dar una dirección `http://…:8080` que no responde desde la red.
- `install.sh` y `uninstall.sh` se niegan a actuar si FNM está instalado con el paquete, e indican el comando correcto.
- La imagen Docker es pública en GHCR (`ghcr.io/frostechgomez/frostech-network-monitor`, desde la 0.7.0): para instalar o actualizar con Docker basta con el `docker-compose.yml` y `docker compose pull && docker compose up -d`, sin descargar el código ni compilar. Guía de Docker y READMEs actualizados.
- Guía de Docker: cómo instalar FNM en ZimaOS o CasaOS (importar el `docker-compose.yml`, rutas completas, código de configuración desde Files). Probado en un NAS con ZimaOS y la red del host.

## [0.7.0] - 2026-12-02
Releases firmadas y HTTPS: los dos primeros pasos hacia la 1.0. La firma se probó con la clave real sobre el archivo de GitHub y `fnm-update` completo en Debian 13; la guía de HTTPS, con Caddy 2.6 en Debian 13 (la opción con dominio propio aún no se ha probado con un dominio real).

**Para actualizar:**
- **Desde la 0.6.0:** `sudo fnm-update`. Esta vez la firma no se comprueba, porque lo hace el `fnm-update` de la 0.6.0; desde aquí, todas.
- **Desde la 0.5.0 o una anterior:** `git pull && sudo ./update.sh` en la carpeta de FNM.

### Added
- **Releases firmadas.** Cada release lleva `fnm-X.Y.Z.manifest`, con el SHA-256 de todos sus archivos, firmado con la clave de firma de FNM (OpenSSH, Ed25519), que no está en GitHub. `sudo fnm-update` comprueba la firma con las claves instaladas en `/usr/local/lib/fnm/release-signers` y que los archivos descargados son exactamente los firmados. Si no, no instala nada. Las releases sin firma (anteriores a la 0.7.0) solo se instalan con `--allow-unsigned`. `scripts/sign-release.sh` firma una release y adjunta el manifiesto. Guía en `docs/13-releases.md`.
- El instalador instala `openssh-client` (para `ssh-keygen`), el comprobador de releases y la lista de claves de firma.
- **Guía de HTTPS** (`docs/14-https.md`): Caddy delante de FNM, con su propia autoridad de certificación o con un dominio propio y Let's Encrypt por DNS, sin abrir puertos. Probada con Caddy 2.6 en Debian 13.
- `trusted_proxies` acepta también redes (`172.18.0.0/16`), y en Docker se puede fijar con `FNM_TRUSTED_PROXIES`.

### Security
- Detrás de un proxy de confianza, la IP del cliente se tomaba de la primera entrada de `X-Forwarded-For`, que escribe el propio cliente: podía inventarse una IP en cada intento y saltarse el límite de intentos de inicio de sesión. Ahora se lee de derecha a izquierda y se toma la primera que no es un proxy de confianza. Sin `trusted_proxies` (lo predeterminado) no había problema.

## [0.6.0] - 2026-12-02
Respaldos que no dependen de acordarse y actualizar con un comando. Completa el hito 0.6, cuya imagen Docker y historial de conexión ya salieron en la 0.5.0. Probada en una Raspberry Pi 5 con una red real y un NAS con ZimaOS que copia los respaldos; la imagen Docker en un NAS aún no se ha probado con equipos reales.

**Para actualizar desde la 0.5.0**, `fnm-update` aún no existe: una última vez, `git pull && sudo ./update.sh` en la carpeta de FNM. Desde aquí, las siguientes se instalan con `sudo fnm-update`.

### Added
- Respaldo diario: `fnm-backup.timer` hace un respaldo cada día a las 03:15 (o al arrancar, si la Pi estaba apagada) en `/var/backups/fnm` y conserva los 14 más recientes. Sin secretos. El instalador lo activa.
- Copia en un NAS: `sudo fnm-backup-access add "<clave>"` autoriza una clave SSH que solo puede leer esa carpeta con rsync, sin terminal ni reenvío de puertos. La clave ejecuta `/usr/local/lib/fnm/backup-pull` (`rrsync -ro`), que apunta cada copia terminada en `/var/lib/fnm-backup-state/last-pull.json`. `deploy/nas/docker-compose.yml` (y su comando en una línea para ZimaOS, `deploy/nas/zimaos-command.txt`) es una app para el NAS (ZimaOS, CasaOS, Synology…) que crea su clave y copia los respaldos cada noche, guardándolos 90 días. Guía en `docs/12-respaldos.md`.
- Ajustes › **Respaldos**: el último respaldo diario, cuántos hay guardados, el error si alguno falló y la última vez que otro equipo (el NAS) los copió y desde qué dirección. API `GET /api/backups`; `GET /api/settings` incluye `backups`.
- Aviso **«Problema con los respaldos»** (Telegram y correo, siempre activo): una comprobación cada hora en `fnm-web` avisa si el último respaldo falló, si no hay ninguno de las últimas 36 h o si ningún equipo los copia desde hace 48 h. Avisa una vez por problema. También aparece en Actividad.
- `sudo fnm-update`: actualiza a la última versión publicada desde cualquier carpeta, sin copiar el código a mano. Pregunta a GitHub cuál es la última, descarga ese archivo por HTTPS y comprueba que tiene el instalador de FNM, la versión esperada y solo archivos y carpetas dentro de una sola carpeta. Después ejecuta su `update.sh`, que hace un respaldo primero. `--check` solo avisa; `--version vX.Y.Z` instala esa versión (también para volver atrás). Solo este comando se conecta a GitHub; los servicios nunca.
- `fnmctl backup --dir CARPETA --keep N`. Los respaldos se escriben con un nombre oculto y se renombran al terminar, así que nada copia nunca uno a medias. `fnmctl backup` guarda el resultado de cada respaldo (o su error) para la página de Respaldos.

## [0.5.0] - 2026-12-02
Saber qué es cada dispositivo. Incluye también parte del hito 0.6 (imagen Docker). Probada en una Raspberry Pi 5 con una red real; los clientes del router y la imagen Docker en un NAS aún no se han probado con equipos reales.
### Added
- Base de fabricantes propia, generada a partir de los registros del IEEE (MA-L, MA-M, MA-S e IAB, 58 513 prefijos) e incluida en el paquete. El escáner la usa en lugar del fichero de `arp-scan`, que en Raspberry Pi OS es de 2024 y no reconocía muchos aparatos recientes. Los fabricantes de los dispositivos ya registrados se corrigen en el siguiente escaneo.
- `fnmctl oui` (estado), `fnmctl oui update` (descarga los registros del IEEE en el directorio de datos; se aplica sin reiniciar) y `fnmctl oui lookup MAC…`. `scripts/update_oui.py` regenera la base incluida antes de cada versión.
- Reglas de categoría por fabricante: Fiberhome → router; Govee (Intellirocks) y Midea → domótica.
- Escucha pasiva de DHCP: nuevo servicio `fnm-dhcp` (usuario `fnm-scan`, solo `CAP_NET_RAW`, sin tráfico IP, nunca envía nada) que oye la petición que cada dispositivo difunde al conectarse y guarda el nombre que anuncia y su sistema (Android con versión, Windows, Apple, Linux, PlayStation, Nintendo), también con MAC privada. El nombre se aplica al crear el dispositivo, así que el aviso de dispositivo nuevo ya dice qué es y muestra el sistema. Ficha con «Sistema» y «Pistas de DHCP»; Ajustes › Identificación con el interruptor «Escuchar DHCP» (`dhcp_listen`, activado) y el estado del servicio. El sistema también sirve para la categoría automática (Android → móvil, Windows → ordenador, consolas), como la pista más débil.
- Esquema v4: `devices.os` y tabla `dhcp_clients`.
- Página web del dispositivo: con la identificación activada, `fnm-names` lee el título (o el nombre de la ventana de acceso) y el servidor de la página de administración de cada dispositivo (puertos 80, 443 u 8080, una sola petición, solo a su IP). Sirve para la categoría automática (routers, cámaras, impresoras, NAS, switches, puntos de acceso, enchufes, servidores) y, si el dispositivo no tiene nombre, como nombre en la interfaz y en los avisos. La ficha muestra «Página web» con un enlace. Esquema v5: `devices.web_title`, `web_server`, `web_port`.
- Un nombre genérico («iPhone», «android»…) ya no sustituye a uno más concreto de otra fuente: «iPhone-de-Ana» por mDNS gana a «iPhone» por DHCP.
- Pantalla «Identificar» (antes «Pendientes», ahora en `#/identify`; `#/pending` redirige): cada dispositivo por revisar con todas sus pistas juntas (nombres por fuente, modelo, página web, servicios, fabricante, sistema, MAC privada) y lo que FNM cree que es, con su seguridad (Seguro, Probable, Pista, Sin pistas). Dos grupos, «Sé lo que son» y «Necesito tu ayuda»; casillas para aprobar varios a la vez (con el nombre escrito, si lo hay) y «Aprobar los seguros».
- «Buscar desconectando»: FNM recuerda qué dispositivos respondieron, escanea seguido mientras la búsqueda está abierta y dice cuál dejó de responder al desenchufarlo (o cuál apareció al encenderlo), con cuántos escaneos lleva sin responder. «Es este» lleva a su fila para ponerle nombre. API `GET /api/identify` y `/api/identify/watch`.
- El aviso de dispositivo nuevo (Telegram y correo) dice qué es probablemente y por qué, justo debajo del nombre: «Probablemente: impresora · HP Inc. (seguro)», «Por qué: porque anuncia IPP». Si no hay pistas lo dice («un móvil, tableta u ordenador (usa MAC privada)») y remite a «Buscar desconectando». Para tener esas pistas, todos los avisos de dispositivo nuevo esperan ahora hasta 90 s, o hasta que `fnm-names` haya consultado el dispositivo; antes solo esperaban los de MAC privada.
- Clientes del router (opcional, desactivado por defecto): Ajustes › Router lee cada pocos minutos la lista de clientes de OpenWrt, MikroTik (RouterOS 7), Fritz!Box o UniFi, solo en lectura y solo en la red local. El nombre que pusiste a cada dispositivo en el router (o el que el dispositivo le envió) pasa a ser su nombre, por delante de las demás fuentes, y la conexión (Wi-Fi o cable, SSID) aparece en la ficha y como pista en «Identificar». Botón «Probar», estado de la última lectura y contraseña en el fichero de secretos. API `POST /api/router/test`; el detalle del dispositivo incluye `router`.
- Esquema v6: tabla `router_clients` y fuente de nombre `router` (la tabla `device_names` se reconstruye conservando los nombres).
- Historial de conexiones: cada dispositivo guarda cuándo estuvo en la red (un tramo desde que aparece o vuelve hasta su última respuesta antes de desconectarse). La ficha muestra una barra de 24 h por cada uno de los últimos 7 o 30 días, el porcentaje de tiempo conectado, desde cuándo está conectado (o cuándo se le vio por última vez) y los últimos tramos con su duración. API `GET /api/devices/{id}/connections`. Esquema v7: tabla `connections`, reconstruida al actualizar a partir de los eventos de presencia que aún se conservan.
- Imagen Docker (`Dockerfile`, `docker-compose.yml`) para NAS y servidores Linux, `amd64` y `arm64`: red del host, solo `NET_RAW`, sistema de archivos de solo lectura y datos en `./fnm-data`. Un supervisor propio (`fnm-container`) arranca y vigila los cuatro servicios. Guía en `docs/11-docker.md`. GitHub Actions compila la imagen en cada rama y la publica en GHCR solo con una etiqueta de versión; también pasa las pruebas con Python 3.11 y 3.13.
- La categoría automática se recalcula cuando cambia el fabricante de un dispositivo y, una vez, cada vez que arranca `fnm-names`.

## [0.4.0] - 2026-12-02
Incluye también el hito 0.3 (nombres de host, «Desde tu última visita», `fnmctl bench`), que no se publicó como versión propia. Probada en una Raspberry Pi 5 con una red real.

### Added
- Resumen: bloque «Desde tu última visita» con dispositivos nuevos, desaparecidos, cambios de IP y reclasificaciones hechas por otros (Telegram) desde la visita anterior, y botón «Marcar como revisado». API `GET /api/changes` y `POST /api/changes/ack`.
- Nombres de host: nuevo servicio `fnm-names` (sin capacidades, solo tráfico LAN) que descubre nombres por mDNS, NetBIOS, DNS inverso y, si la Pi es el servidor DHCP, por su fichero de leases (dnsmasq/Pi-hole, ISC, Kea; ruta en `[names] dhcp_leases`). Se muestran en Dispositivos, Detalle («Nombres descubiertos»), búsqueda, notificaciones y exportación CSV/JSON (`hostname`, `hostname_source`). Configurable en Ajustes › Nombres de host; activado por defecto. Nunca retrasa el escaneo ARP.
- `fnmctl bench`: mediciones reproducibles de rendimiento (modo sintético con N dispositivos y modo `--live` de solo lectura con duración real de escaneo, CPU/RAM de los servicios y tamaño de la BD). Metodología y cómo publicar resultados en `docs/10-rendimiento.md`.
- Migraciones de esquema SQLite versionadas (`fnm/db.py`, esquema v2). Las bases de datos de la 0.2 se actualizan solas al arrancar.

- Identificación automática (0.4): `fnm-names` pregunta a cada dispositivo qué servicios anuncia (DNS-SD) y qué es (SSDP/UPnP), guarda modelo y fabricante anunciado, y asigna categoría a los que siguen «Sin categoría» con un motivo visible («Auto · porque anuncia IPP»). Nunca cambia una categoría elegida por una persona. Detalle con «Servicios anunciados». Ajuste `identify_enabled`.
- Dispositivos duplicados por MAC privada (0.4): un dispositivo puede tener varias MAC; sugerencia «Parece el mismo dispositivo que…» en Pendientes y Detalle, «Fusionar con…» manual, y el aviso de un dispositivo nuevo con MAC privada espera hasta 90 s para decir «posiblemente es X» con botón «Fusionar» en Telegram. Fusión automática opcional (`merge_auto`, desactivada). API `GET /api/duplicates`, `GET /api/devices/{id}/duplicates`, `POST /api/devices/{id}/merge`.
- Home Assistant por MQTT (0.4): autodescubrimiento con un `device_tracker` por dispositivo (por defecto, los aprobados; ajustable por dispositivo) y sensores de FNM. Cliente MQTT propio sin dependencias nuevas, TLS opcional, contraseña en `secrets.json`. Al desactivarlo se borran las entidades. Ajustes › Home Assistant con botón «Probar».
- Esquema v3: `device_services`, `device_macs` y columnas `model`, `manufacturer`, `category_source`, `category_reason`, `ha_publish`. Las categorías existentes se marcan como elegidas por una persona.

### Changed
- La unidad `fnm-names` permite tráfico multicast (`IPAddressAllow=multicast`) para enviar el `M-SEARCH` de SSDP; sigue sin salida fuera de la LAN.
- En la clasificación automática, las pistas que comparten muchos tipos de aparato (Spotify Connect, AirPlay, el modelo genérico `MacNN,NN` de los Mac) ceden ante el nombre de host: una PS5 queda como consola y un MacBook como portátil.

### Fixed
- `fnmctl backup` cerraba tarde la conexión de origen (fallo de E/S al restaurar en el mismo proceso en macOS).
- `fnmctl restore` también detiene y vuelve a arrancar `fnm-names`.
- Documentado que Raspberry Pi OS arranca con `cgroup_disable=memory`, por lo que los `MemoryMax` de systemd no se aplican sin `cgroup_enable=memory`.

## [0.2.0] - 2026-12-01
### Changed
- Rediseño completo de la interfaz web con un sistema visual propio: neutros fríos, un solo acento, botones principales en tinta y colores de estado reservados; tema claro y oscuro. Sin degradados, retícula de fondo ni fuentes externas.
- Resumen: las seis tarjetas KPI se sustituyen por un bloque «Red ahora» (dispositivos detectados con barra de presencia y desglose por clasificación). La gráfica de dispositivos detectados ya no tiene relleno y destaca el último valor.
- Pendientes pasa a ser una cola en lista; Dispositivos, Detalle, Actividad, Ajustes, Inicio de sesión y Configuración inicial siguen el mismo estilo (controles segmentados, confianza como icono + texto, filas etiqueta/valor).
- El estado se indica también con la forma del marcador, no solo con el color. Favicon y logotipo actualizados.

### Fixed
- Notificaciones de Telegram/SMTP ya no se bloquean en redes con IPv6 sin salida a internet (IPv4 primero).
- El bot registra en el log cuándo pasa a activo/desactivado/sin token/sin chats.
- Metadatos de licencia actualizados (sin avisos de setuptools); el log del escáner incluye la duración.

## [0.1.0] - 2026-12-01
### Added
- Motor de escaneo con arp-scan, auto-detección de interfaz, bloqueo anti-concurrencia, timeouts.
- Inventario con historial de IP y eventos; búsqueda, filtros, orden, exportación CSV/JSON.
- Confianza Pendiente/Aprobado/Sospechoso; línea base sin avalancha; histéresis, fluctuación y enfriamiento.
- Notificaciones Telegram (botones interactivos, chats autorizados) y SMTP, con prueba desde la UI.
- Interfaz Vue: Overview, Devices, Device Details, Pending Review, Activity, Settings, Login, Setup; ES/EN; claro/oscuro.
- Seguridad: scrypt, sesiones, CSRF, limitación de intentos, código de configuración de un solo uso, CSP, separación de privilegios con systemd.
- Instalador, actualizador, desinstalador, `fnmctl` (backup/restore/reset-password/setup-code), modo simulación.
