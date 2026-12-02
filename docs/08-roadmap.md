# 08 · Roadmap

## Hacia dónde va FNM

Para ser útil a diario, FNM tiene que dar **más valor por cada aviso con menos trabajo manual**: reconocer solo qué es cada dispositivo, no avisar dos veces del mismo móvil y conectarse con lo que el usuario ya tiene en casa.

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
| 0.3 | Nombres de host (mDNS/NetBIOS/DNS inverso/leases DHCP, servicio `fnm-names`); vista «Desde tu última visita»; `fnmctl bench` y metodología de rendimiento en Pi 3B/4/5 | En revisión · no se publica por separado: entra en la 0.4.0. Instalada en Raspberry Pi 5; faltan las cifras de Pi 3B y Pi 4 |
| 0.4.0 · Identificación | **Categoría y modelo automáticos** a partir de los servicios mDNS anunciados (`_googlecast`, `_ipp`, `_airplay`…), SSDP/UPnP, el nombre de host y el fabricante; **fusión de dispositivos** y sugerencias «¿es el mismo que…?» para MAC privadas (por nombre de host), conservando el historial; integración con **Home Assistant** por MQTT (autodescubrimiento, `device_tracker` de presencia) | En revisión (rama `milestone-0.4`) · instalada en Raspberry Pi 5 con una red real de 28 dispositivos: 13 clasificados solos y correctos. Falta probar Home Assistant con un broker MQTT real y la fusión con un móvil que rote su MAC privada (ambas solo verificadas en simulación) |
| 0.5 · Avisos útiles | Avisos accionables: **motivo** de cada aviso (fabricante, MAC privada, hora), **resumen diario** en vez de un aviso por evento, **horarios silenciosos**; webhooks genéricos y ntfy; **clientes del router** (UniFi, OpenWrt, Fritz!Box, MikroTik) para nombres, banda Wi-Fi y punto de acceso; historial de presencia por dispositivo | Planificado |
| 0.6 · Instalación y uso | **Imagen Docker** (red del host + `NET_RAW`) para NAS y servidores además de la Pi; actualización desde la web; varios usuarios con roles (lectura/admin); integración opcional con Pi-hole/AdGuard (nombres y bloqueo desde FNM) | Planificado |
| Investigación | Varias interfaces/VLAN (una Pi con subinterfaces 802.1Q); IPv6 vía NDP (pasivo) | Investigación |
| 1.0 | Paquete `.deb` e imagen de microSD lista para grabar, releases firmadas, guía de proxy HTTPS | — |

La huella DHCP (opción 55) queda fuera de 0.4: exige capturar DHCP de forma pasiva con `CAP_NET_RAW` y no aporta tanto como los servicios mDNS y UPnP. El client-id DHCP tampoco sirve para unir MAC privadas, porque los sistemas actuales lo derivan de la propia MAC aleatoria.

Las prioridades de 0.4 atacan lo que más hace abandonar una herramienta así: tener que identificar a mano cada dispositivo y recibir una y otra vez avisos del mismo móvil con MAC aleatoria. Varios usuarios con roles pasa de 0.4 a 0.6, porque una red doméstica rara vez la administra más de una persona.

## Proceso
Cada módulo se desarrolla con pruebas (`pytest`), se valida en simulación y, antes de publicar, en hardware real. Versionado semántico; cambios en `CHANGELOG.md`.
