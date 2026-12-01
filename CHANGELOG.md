# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versionado [SemVer](https://semver.org/lang/es/).

## [Unreleased]
### Added
- Resumen: bloque «Desde tu última visita» con dispositivos nuevos, desaparecidos, cambios de IP y reclasificaciones hechas por otros (Telegram) desde la visita anterior, y botón «Marcar como revisado». API `GET /api/changes` y `POST /api/changes/ack`.
- Nombres de host: nuevo servicio `fnm-names` (sin capacidades, solo tráfico LAN) que descubre nombres por mDNS, NetBIOS, DNS inverso y, si la Pi es el servidor DHCP, por su fichero de leases (dnsmasq/Pi-hole, ISC, Kea; ruta en `[names] dhcp_leases`). Se muestran en Dispositivos, Detalle («Nombres descubiertos»), búsqueda, notificaciones y exportación CSV/JSON (`hostname`, `hostname_source`). Configurable en Ajustes › Nombres de host; activado por defecto. Nunca retrasa el escaneo ARP.
- `fnmctl bench`: mediciones reproducibles de rendimiento (modo sintético con N dispositivos y modo `--live` de solo lectura con duración real de escaneo, CPU/RAM de los servicios y tamaño de la BD). Metodología y cómo publicar resultados en `docs/10-rendimiento.md`.
- Migraciones de esquema SQLite versionadas (`fnm/db.py`, esquema v2). Las bases de datos de la 0.2 se actualizan solas al arrancar.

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
