# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versionado [SemVer](https://semver.org/lang/es/).

## [Unreleased]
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
