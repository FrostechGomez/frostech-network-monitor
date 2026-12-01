# 08 · Roadmap

| Versión | Contenido | Estado |
|---|---|---|
| 0.1.0 (MVP) | Todo lo del PRD: escáner, inventario, confianza, eventos, Telegram, SMTP, dashboard, ES/EN, instalador, respaldo, simulación | ✅ código + pruebas · 🔧 validación en Pi pendiente |
| 0.2 | Validación de rendimiento en Pi 3B/4/5 publicada; nombres de host (mDNS/NetBIOS/DHCP leases); vista de “cambios desde la última visita” | Planificado |
| 0.3 | Varios usuarios con roles (lectura/admin); webhooks genéricos y ntfy; programación de horarios silenciosos | Planificado |
| 0.4 | Varias interfaces/VLAN (una Pi con subinterfaces 802.1Q); IPv6 vía NDP (pasivo) | Investigación |
| 1.0 | Paquete `.deb`, releases firmadas, guía de proxy HTTPS | — |

## Proceso
Cada módulo se desarrolla con pruebas (`pytest`), se valida en simulación y, antes de publicar, en hardware real. Versionado semántico; cambios en `CHANGELOG.md`.
