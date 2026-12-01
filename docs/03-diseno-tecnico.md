# 03 · Technical Design Document

## 1. Arquitectura

```
                 ┌─────────────────────────── Raspberry Pi ───────────────────────────┐
                 │                                                                     │
 Navegador ──HTTP──▶ fnm-web (usuario fnm, sin capacidades)                          │
 (LAN)           │   FastAPI + estáticos Vue precompilados                            │
                 │   · API REST /api/*  · sesiones + CSRF                             │
                 │   · notificador (lee eventos no notificados)                       │
                 │   · bot Telegram (long polling)  ── HTTPS ──▶ api.telegram.org     │
                 │   · SMTP ─────────────────────────────────────▶ servidor correo    │
                 │        │  lee/escribe           ▲ secrets.json (0600, solo fnm)     │
                 │        ▼                        │                                   │
                 │   /var/lib/fnm/fnm.db (SQLite WAL, grupo fnm, 0660)                 │
                 │        ▲                                                            │
                 │        │  escribe resultados / eventos, lee solicitudes de escaneo  │
                 │   fnm-scanner (usuario fnm-scan, CAP_NET_RAW ambiente)              │
                 │   · bucle de escaneo + bloqueo de archivo                           │
                 │   · ejecuta arp-scan (lista de argumentos, sin shell)               │
                 │   · motor de presencia / eventos / retención                        │
                 │                                                                     │
                 │   fnm-names (usuario fnm-scan, SIN capacidades)                     │
                 │   · lee dispositivos online, escribe device_names / hostname       │
                 │   · mDNS / NetBIOS / PTR unicast ──▶ solo LAN (IPAddressAllow)      │
                 │   · fichero de leases DHCP local (ruta en fnm.toml)                 │
                 └─────────────────────────────────────────────────────────────────────┘
```

**Por qué dos procesos:** el único componente con privilegios de red (CAP_NET_RAW) no habla con internet, no expone puertos y no puede leer los secretos. El servidor web, expuesto en la LAN, no tiene ningún privilegio especial.

**Por qué un tercer proceso para los nombres (0.3):** las consultas mDNS/NetBIOS/DNS necesitan tráfico IP hacia la LAN, que `fnm-scanner` tiene prohibido (`IPAddressDeny=any`), y la web expuesta no debería sondear la red. `fnm-names` no tiene ninguna capacidad, solo puede hablar con rangos privados, link-local y loopback, y nunca abre una transacción mientras espera a la red: el escaneo ARP no lo espera jamás (prueba `test_scan_is_never_blocked_by_slow_lookups`).

**Comunicación:** solo a través de SQLite. La web inserta en `scan_requests`; el escáner la consulta cada 3 s (lectura barata, sin escritura). El escáner publica su estado en `scanner_state`.

## 2. Módulos (paquete `fnm`)

| Módulo | Responsabilidad | Dependencias |
|---|---|---|
| `config.py` | Configuración estática (TOML + variables de entorno) | stdlib |
| `db.py`, `schema.sql` | Conexión, PRAGMAs, migraciones versionadas | stdlib |
| `netutil.py` | Validación de interfaz/CIDR, detección automática, MAC aleatoria | stdlib |
| `arpscan.py` | Ejecuta y analiza arp-scan | stdlib |
| `simulator.py` | Red ficticia determinista (modo simulación) | stdlib |
| `engine.py` | Lógica pura: resultados → altas, presencia, eventos | stdlib |
| `scanner.py` | Demonio de escaneo | stdlib |
| `names/` | `fnm-names`: `mdns.py`, `netbios.py`, `dns.py` (PTR), `leases.py` (dnsmasq/Pi-hole, ISC, Kea), `dnswire.py`, `store.py`, `resolver.py` | stdlib |
| `changes.py` | Visitas por usuario y resumen «desde tu última visita» a partir de `events` | stdlib |
| `settings.py` | Ajustes de ejecución en BD con valores por defecto validados | stdlib |
| `secrets_store.py` | Tokens/contraseñas en archivo 0600 | stdlib |
| `security.py` | scrypt, sesiones, CSRF, limitador de intentos | stdlib |
| `notify/` | Despachador, Telegram, SMTP, plantillas ES/EN | stdlib |
| `web/` | FastAPI: routers, dependencias, servidor SPA | fastapi |
| `cli.py` | `fnmctl`: init, setup-code, backup, restore, reset-password, simulate | stdlib |

## 3. Algoritmo de presencia y anti-fluctuación

Parámetros (ajustables): `offline_after_minutes` (15), `offline_missed_scans` (2), `flap_window_minutes` (30), `notify_cooldown_minutes` (60).

Por cada escaneo **correcto**:
1. Para cada MAC vista: si no existe → alta con `trust=pending`; si cambió la IP → evento `ip_changed` + `ip_history`; `last_seen=now`, `missed_scans=0`; si estaba `offline` → `online` + evento `device_returned`.
2. Para cada dispositivo `online` no visto: `missed_scans += 1`. Pasa a `offline` (evento `device_offline`) **solo si** se cumplen ambas: `missed_scans ≥ offline_missed_scans` **y** `now - last_seen ≥ offline_after_minutes`.
3. Un escaneo fallido **no** cuenta como "no visto" (no hay falsos "desaparecidos" por errores).
4. Notificaciones de `device_offline`/`device_returned` se suprimen si el mismo dispositivo ya notificó el mismo tipo dentro de `notify_cooldown_minutes`, y los dispositivos marcados como "fluctuantes" (≥ 4 transiciones en `flap_window_minutes`) generan eventos pero no notificaciones.

**Línea base:** mientras `baseline_done=false`, el primer escaneo correcto registra todos los dispositivos con evento `baseline_device` (sin notificar) y emite un único evento `baseline_completed` (que sí se notifica, como resumen). Después `baseline_done=true`.

## 4. Esquema de base de datos

Ver `fnm/schema.sql` (fuente de verdad). Resumen:

| Tabla | Propósito | Notas |
|---|---|---|
| `meta` | `schema_version` | migraciones |
| `users` | administradores | `password_hash` scrypt |
| `sessions` | sesiones del servidor | se guarda **SHA-256 del token**, no el token |
| `devices` | inventario | `mac` única; `presence` ∈ online/offline/unknown; `trust` ∈ pending/approved/suspicious; notificación por dispositivo `notify` ∈ default/all/none |
| `ip_history` | IPs por dispositivo | (device_id, ip) única con first/last_seen |
| `events` | auditoría y actividad | `notified` 0/1/2 (pendiente/enviado/omitido) |
| `scan_runs` | historial de escaneos | base de las gráficas (métricas reales) |
| `scan_requests` | escaneos manuales solicitados | |
| `settings` | ajustes JSON | |
| `scanner_state` | fila única de estado | heartbeat cada 60 s |
| `login_attempts` | limitador persistente | purgado automático |

Índices en `events(ts)`, `events(device_id, ts)`, `events(notified)`, `scan_runs(started_at)`.

## 5. Microsd y crecimiento

- `journal_mode=WAL`, `synchronous=NORMAL`, `temp_store=MEMORY`, `wal_autocheckpoint=1000`.
- Una transacción por escaneo. Dispositivos sin cambios solo actualizan `last_seen` (en la misma transacción).
- Heartbeat del escáner: 1 escritura/min. Con intervalo de 5 min → ~1 700 escrituras pequeñas/día.
- Retención diaria: `events_retention_days` (90), `scans_retention_days` (30); `PRAGMA incremental_vacuum` semanal.
- Logs a journald (en RAM por defecto en Raspberry Pi OS si `Storage=volatile`); el instalador **no** cambia la configuración de journald.

## 6. Configuración

- Estática: `/etc/fnm/fnm.toml` (ver `config.example.toml`): host/puerto, rutas, modo simulación, `cookie_secure`.
- Dinámica: tabla `settings`, editable desde la UI.
- Secretos: `/var/lib/fnm/secrets.json` (0600, propietario `fnm`). Nunca se devuelven por la API: solo `configured: true/false`.

## 7. Frontend

Vue 3 + Vue Router (hash) + Tailwind + Chart.js + iconos Lucide, compilado con Vite a `fnm/web/static`. Sin peticiones a CDN; fuentes del sistema. i18n propio (ES/EN) sin dependencias. Refresco automático cada 15 s con pausa cuando la pestaña no está visible.
