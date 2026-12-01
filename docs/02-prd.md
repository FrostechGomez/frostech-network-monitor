# 02 · Product Requirements Document (PRD)

## Visión
Frostech Network Monitor (FNM) es una aplicación autohospedada, gratuita y de código abierto que descubre, inventaría y vigila los dispositivos de una red local doméstica o de HomeLab, ejecutándose 24/7 en una Raspberry Pi.

## Qué NO es
FNM **no** es un IDS, un firewall ni una solución NAC. No bloquea, expulsa ni ataca dispositivos. Las clasificaciones de confianza son **administrativas**: describen lo que el administrador sabe de un dispositivo, no controlan su acceso a la red.

## Usuarios
1. **Entusiasta de HomeLab** (público principal de Frostech): quiere saber qué hay en su red y enterarse cuando aparece algo nuevo.
2. **Principiante** que siguió el episodio de arp-scan: necesita una instalación de un comando y una UI comprensible.
3. **Estudiante/contribuidor**: quiere leer y modificar el código.

## Alcance del MVP (v0.1)
| # | Funcionalidad | Prioridad |
|---|---|---|
| F1 | Descubrimiento IPv4 con arp-scan, auto-detección de interfaz/segmento, configuración manual, escaneo periódico y manual, bloqueo anti-concurrencia, timeouts | P0 |
| F2 | Inventario con todos los campos del brief, búsqueda, filtros, orden, edición, exportación CSV/JSON | P0 |
| F3 | Confianza: Pendiente / Aprobado / Sospechoso, independiente de la presencia | P0 |
| F4 | Eventos: nuevo, reaparece, desaparece, cambio IP, cambio clasificación, edición, error escaneo, inicio/parada servicio. Línea base y anti-fluctuación | P0 |
| F5 | Notificaciones Telegram (botones interactivos, usuarios autorizados) y SMTP, activables y con prueba | P0 |
| F6 | Dashboard con métricas reales, gráficas históricas, eventos, categorías, estado del escáner | P0 |
| F7 | Pantallas: Overview, Devices, Device Details, Pending Review, Activity, Settings, Login, Setup | P0 |
| F8 | Modo claro/oscuro, responsive, ES/EN, accesible, sin CDN | P0 |
| F9 | Seguridad: ver `05-seguridad.md` | P0 |
| F10 | Instalador, desinstalador, actualización, respaldo/restauración | P0 |
| F11 | Modo simulación con datos marcados como ficticios | P0 |

## Futuro (fuera del MVP)
- Varios usuarios con roles (lectura / administración).
- Fuentes adicionales: leases DHCP, Pi-hole, mDNS/NetBIOS para nombres.
- Descubrimiento IPv6 (NDP) — ver limitaciones.
- Varias interfaces/VLAN simultáneas.
- Webhooks genéricos, ntfy, Discord, Matrix.
- Detección de cambios de fabricante para la misma MAC (spoofing heurístico).
- Paquete `.deb` y repositorio APT.
- Imagen Docker opcional (no recomendada para Pi 3).

## Métricas de éxito
- Instalación completa en < 10 minutos en una Pi 3B por una persona sin experiencia.
- RSS combinado < 150 MB en reposo con 100 dispositivos (validar en hardware).
- 0 credenciales expuestas en API, frontend o logs (verificado por pruebas).
- Primer escaneo no genera más de 1 notificación (resumen de línea base).
