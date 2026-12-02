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
| 0.5 · Docker y avisos claros | **Imagen Docker** multiarquitectura (amd64 y arm64) con `docker-compose.yml`, para NAS (Synology, QNAP, ZimaOS…), Unraid, Proxmox o cualquier servidor Linux además de la Pi: red del host, `NET_RAW` solo para el escáner y datos en un volumen. **Cada aviso explica el motivo**: fabricante, MAC privada, a qué hora apareció y por qué se le asignó esa categoría | Planificado |
| 0.6 · Identificar más | **Clientes del router** (UniFi, OpenWrt, Fritz!Box, MikroTik, Omada), opcional y de solo lectura: nombre, banda Wi-Fi y punto de acceso de cada cliente, para los dispositivos que no anuncian nada; **historial de conexión** por dispositivo («¿cuándo estuvo conectada la impresora esta semana?»); más reglas de clasificación a partir de redes reales | Planificado |
| Si hace falta | **Resumen diario** y **horarios silenciosos**, solo si los avisos de dispositivos nuevos llegan a ser demasiados | Pendiente de uso real |
| Investigación | Varias interfaces/VLAN (una Pi con subinterfaces 802.1Q); IPv6 vía NDP (pasivo) | Investigación |
| 1.0 | Paquete `.deb` e imagen de microSD lista para grabar, releases firmadas, guía de proxy HTTPS | — |

## Fuera del alcance
FNM registra y avisa; no administra la red. Por eso quedan fuera:
- **Bloquear dispositivos** e integraciones con Pi-hole/AdGuard u otros filtros de DNS.
- **Varios usuarios con roles**: una red doméstica rara vez la administra más de una persona.
- **Más canales e integraciones** (webhooks, ntfy, Discord, Matrix…). Telegram, el correo y Home Assistant cubren los avisos; Home Assistant se mantiene, pero no se amplía.
- **Actualizar desde la web**: con Docker se actualiza con la imagen, y en la Pi con `update.sh`.

La huella DHCP (opción 55) también queda fuera: exige capturar DHCP de forma pasiva con `CAP_NET_RAW` y no aporta tanto como los servicios mDNS y UPnP. El client-id DHCP no sirve para unir MAC privadas, porque los sistemas actuales lo derivan de la propia MAC aleatoria.

## Docker: qué hay que saber
- Solo funciona en **Linux**. Para ver los dispositivos de la red, el contenedor usa la red del equipo (`network_mode: host`), y Docker Desktop en macOS o Windows no da ese acceso a la red local.
- Se mantiene la separación de privilegios: el escáner, la web y `fnm-names` siguen siendo procesos separados, y solo el escáner tiene `NET_RAW`.
- La instalación con `install.sh` en Raspberry Pi OS, Debian o Ubuntu con systemd sigue siendo la opción recomendada para una Pi 3B.

## Proceso
Cada módulo se desarrolla con pruebas (`pytest`), se valida en simulación y, antes de publicar, en hardware real. Versionado semántico; cambios en `CHANGELOG.md`.
