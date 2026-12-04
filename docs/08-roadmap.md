# 08 · Roadmap

## Hacia dónde va FNM

FNM es un **registro de los dispositivos de tu red**: te avisa cuando aparece uno nuevo y te dice qué es. Cada versión tiene que hacer eso mejor (identificar más dispositivos sin trabajo manual, avisos más claros y menos repetidos) y funcionar en más equipos, no sumar funciones de otro tipo.

**Qué lo diferencia** de alternativas como NetAlertX (antes Pi.Alert), WatchYourLAN o Fing, y lo que cada versión debe conservar:
- **Seguridad seria:** separación de privilegios por servicio, sin contraseñas por defecto, nunca sale a internet salvo para notificar.
- **Ligereza:** cabe con holgura en una Pi 3B (cifras en [10 · Rendimiento](10-rendimiento.md)).
- **Interfaz cuidada en español e inglés**, en la que el estado no depende solo del color.
- **Local y privado:** sin cuentas, sin nube y sin telemetría.

## Versiones

| Versión | Contenido | Estado |
|---|---|---|
| 0.1.0 (MVP) | Todo lo del PRD: escáner, inventario, confianza, eventos, Telegram, SMTP, dashboard, ES/EN, instalador, respaldo, simulación | ✅ Publicada · validada en Raspberry Pi 5 |
| 0.2.0 | Rediseño de la interfaz web (sistema visual propio, Resumen con bloque «Red ahora», Pendientes en lista, estado codificado por forma además de color); correcciones de notificaciones Telegram/SMTP con IPv6 sin salida y de registros | ✅ Publicada · validada en Raspberry Pi 5 |
| 0.3 | Nombres de host (mDNS/NetBIOS/DNS inverso/leases DHCP, servicio `fnm-names`); vista «Desde tu última visita»; `fnmctl bench` y metodología de rendimiento en Pi 3B/4/5 | ✅ Publicada dentro de la 0.4.0 · validada en Raspberry Pi 5; faltan las cifras de rendimiento de Pi 3B y Pi 4 |
| 0.4.0 · Identificación | **Categoría y modelo automáticos** a partir de los servicios mDNS anunciados (`_googlecast`, `_ipp`, `_airplay`…), SSDP/UPnP, el nombre de host y el fabricante; **fusión de dispositivos** y sugerencias «¿es el mismo que…?» para MAC privadas (por nombre de host), conservando el historial; integración con **Home Assistant** por MQTT (autodescubrimiento, `device_tracker` de presencia) | ✅ Publicada · validada en Raspberry Pi 5 con una red real de 28 dispositivos (13 clasificados solos y correctos). Home Assistant y la fusión con un móvil que rote su MAC privada solo están verificadas en simulación |
| 0.5 · Saber qué es cada dispositivo | **Base de fabricantes del IEEE incluida y actualizable** (`fnmctl oui update`), en vez del fichero de `arp-scan`, que suele tener años; **escucha pasiva de DHCP** en un servicio aparte con solo `NET_RAW`: nombre que anuncia el dispositivo y tipo de sistema (Android, iOS, Windows, consola…), también con MAC privada; **título de la página web** del dispositivo (cámaras, impresoras, enchufes, routers); **clientes del router** opcionales y de solo lectura (OpenWrt, MikroTik, Fritz!Box y UniFi; Omada queda para más adelante); pantalla **«Identificar»** para los que siguen sin saberse (todas las pistas juntas, suposición con su seguridad, «desconéctalo y te digo cuál era», aprobar varios a la vez); el **aviso de dispositivo nuevo dice qué es probablemente y por qué** | ✅ Publicada · validada en Raspberry Pi 5 con la red real. Los clientes del router y «Buscar desconectando» aún no se han probado con equipos reales |
| 0.6.0 · Funciona en cualquier sitio | **Imagen Docker** multiarquitectura (amd64 y arm64) con `docker-compose.yml`, para NAS (Synology, QNAP, ZimaOS…), Unraid, Proxmox o cualquier servidor Linux además de la Pi: red del host, solo `NET_RAW`, datos en un volumen; **historial de conexión** por dispositivo; **respaldo diario** con copia en un NAS por una clave de solo lectura; **`fnm-update`**: actualizar a la última versión publicada con un comando; **estado de los respaldos** en la web | ✅ Publicada (la imagen Docker y el historial salieron en la 0.5.0) · validada en Raspberry Pi 5: respaldo diario, copia en un NAS con ZimaOS y estado de los respaldos; la Pi pasó de la 0.5.0 a la 0.6.0 con `sudo fnm-update`. La imagen es pública en GHCR desde la 0.7.0 y está probada en un NAS con ZimaOS y la red del host (escaneo, DHCP, nombres y la protección del contenedor) |
| 0.7.0 · Releases firmadas y HTTPS | **Releases firmadas**: `fnm-update` solo instala las que tienen una firma válida de la clave de FNM; **guía de HTTPS** con Caddy (autoridad propia o dominio con Let's Encrypt, sin abrir puertos); IP del cliente bien leída detrás de un proxy | Firma probada con la clave real y `fnm-update` completo en Debian 13; HTTPS probado con Caddy 2.6 en Debian 13. Falta probar la opción con dominio propio |
| Si hace falta | **Resumen diario** y **horarios silenciosos**, solo si los avisos de dispositivos nuevos llegan a ser demasiados | Pendiente de uso real |
| Investigación | Varias interfaces/VLAN (una Pi con subinterfaces 802.1Q); IPv6 vía NDP (pasivo) | Investigación |
| 0.8.0 · Paquete `.deb` | **Paquete `.deb`** (arm64 y amd64) con todas las dependencias dentro: se instala con `apt` sin descargar nada más, se puede poner encima de `install.sh` y `fnm-update` lo actualiza comprobando su firma | ✅ Publicada · probado en contenedores con systemd (Debian 12 y 13), en CI con Ubuntu (amd64) y **validado en Raspberry Pi 5** (Debian 13): instalado encima de `install.sh` con HTTPS y copia al NAS, conservando configuración, secretos, clave del NAS, usuario y los 33 dispositivos |
| 1.0.0 · Lista para grabar | **Imagen de microSD**: Raspberry Pi OS Lite de 64 bits oficial con FNM ya instalado y firmada; cada tarjeta genera su código de configuración en el primer arranque, que se muestra en la pantalla de la Pi y en `bootfs` hasta crear la cuenta (el paquete `.deb`, las releases firmadas y la guía de HTTPS llegaron en la 0.7.0 y la 0.8.0) | ✅ Publicada · imagen construida sobre Raspberry Pi OS Lite trixie (2026-12-02) y su sistema arrancado con systemd en un contenedor arm64: servicios activos, código propio y aviso que desaparece al crear la cuenta. Falta arrancarla en una Pi física |
| 1.0.1 · Un solo comando | **Instalador de un solo comando** (`curl … get.sh \| sudo bash`) para una Pi o un Debian/Ubuntu que ya funciona: descarga la última versión, comprueba su firma y muestra la dirección y el código; **puerto 6767** por defecto; `fnmctl restore` detiene y arranca los servicios solo | ✅ Publicada · instalador probado en Debian 12 y 13 con systemd contra la release real |
| 1.0.2 · Se recupera sola | **Recuperación automática**: si al actualizar los datos están dañados, FNM pone el respaldo sano más reciente, guarda el dañado aparte y avisa; **manual paso a paso** (`MANUAL.md`) para cualquier persona | ✅ Publicada · probado reproduciendo en Debian 13 con systemd el fallo real de una Pi |
| 1.0.3 · Cualquier Pi | **Raspberry Pi OS de 32 bits** (paquete `armhf`) con el instalador de un solo comando, **instalador en español** y **manual de 3 y 4 pasos** | ✅ Publicada · falta probar el paquete armhf en una Pi real |
| 1.0.4 · Más clara | **Interfaz rediseñada**: una pregunta por pantalla, letra Inter incluida, escala fija de tamaños y muchos menos iconos | ✅ Publicada |
| 1.1.0 · Para cualquiera | **Habla como quien la usa**: nombres que se reconocen («Cámara Dahua»), «Es mío / No lo reconozco», **revisión uno a uno**, sin IP ni MAC en la primera capa, actividad agrupada y errores explicados en palabras | ✅ Publicada |

## Fuera del alcance
FNM registra y avisa; no administra la red. Por eso quedan fuera:
- **Bloquear dispositivos** e integraciones con Pi-hole/AdGuard u otros filtros de DNS.
- **Varios usuarios con roles**: una red doméstica rara vez la administra más de una persona.
- **Más canales e integraciones** (webhooks, ntfy, Discord, Matrix…). Telegram, el correo y Home Assistant cubren los avisos; Home Assistant se mantiene, pero no se amplía.
- **Actualizar desde la web**: con Docker se actualiza con la imagen, y en la Pi con `sudo fnm-update`.

La escucha de DHCP vuelve al plan (se descartó en la 0.4): en una red doméstica es la pista más fiable para móviles y ordenadores, porque cada aparato anuncia al conectarse su nombre y su tipo de sistema, también con MAC privada. Va en un servicio aparte, sin acceso a la base de datos más allá de guardar lo que oye, y solo escucha: nunca responde. El client-id DHCP sigue sin servir para unir MAC privadas, porque los sistemas actuales lo derivan de la propia MAC aleatoria.

## Docker: qué hay que saber
- Solo funciona en **Linux**. Para ver los dispositivos de la red, el contenedor usa la red del equipo (`network_mode: host`), y Docker Desktop en macOS o Windows no da ese acceso a la red local.
- Se mantiene la separación de privilegios: el escáner, la web y `fnm-names` siguen siendo procesos separados, y solo el escáner y la escucha de DHCP tienen `NET_RAW`.
- La instalación con `install.sh` en Raspberry Pi OS, Debian o Ubuntu con systemd sigue siendo la opción recomendada para una Pi 3B.

## Proceso
Cada módulo se desarrolla con pruebas (`pytest`), se valida en simulación y, antes de publicar, en hardware real. Versionado semántico; cambios en `CHANGELOG.md`.
