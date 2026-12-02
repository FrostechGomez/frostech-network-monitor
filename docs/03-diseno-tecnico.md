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
                 │   · Home Assistant (opcional) ── MQTT ──▶ broker del usuario        │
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
                 │   · mDNS / DNS-SD / NetBIOS / PTR unicast ──▶ solo LAN              │
                 │   · 1 M-SEARCH SSDP + XML UPnP del que respondió ──▶ solo LAN       │
                 │   · categoría automática, modelo, servicios (device_services)     │
                 │   · fichero de leases DHCP local (ruta en fnm.toml)                 │
                 │   · aplica lo que oyó fnm-dhcp (nombre, sistema)                    │
                 │                                                                     │
                 │   fnm-dhcp (usuario fnm-scan, CAP_NET_RAW, sin tráfico IP)          │
                 │   · socket AF_PACKET + filtro BPF: solo UDP al puerto 67 ◀── LAN    │
                 │   · solo escucha (nunca envía) y escribe dhcp_clients               │
                 └─────────────────────────────────────────────────────────────────────┘
```

**Por qué dos procesos:** el único componente con privilegios de red (CAP_NET_RAW) no habla con internet, no expone puertos y no puede leer los secretos. El servidor web, expuesto en la LAN, no tiene ningún privilegio especial.

**Por qué un tercer proceso para los nombres (0.3):** las consultas mDNS/NetBIOS/DNS necesitan tráfico IP hacia la LAN, que `fnm-scanner` tiene prohibido (`IPAddressDeny=any`), y la web expuesta no debería sondear la red. `fnm-names` no tiene ninguna capacidad, solo puede hablar con rangos privados, link-local y loopback, y nunca abre una transacción mientras espera a la red: el escaneo ARP no lo espera jamás (prueba `test_scan_is_never_blocked_by_slow_lookups`).

**Identificación (0.4):** en el mismo ciclo, `fnm-names` pregunta a cada dispositivo qué servicios anuncia (DNS-SD por unicast al 5353: `_services._dns-sd._udp.local` y, para hasta dos tipos conocidos, el TXT con el modelo) y, como mucho cada 10 min, envía un `M-SEARCH` SSDP; de quien responde descarga el XML de descripción UPnP (solo de esa IP, sin redirecciones, ≤ 64 KB, 2 s, sin DTD/entidades). `fnm/classify.py` aplica reglas puras por orden de especificidad (modelo > servicio mDNS > tipo UPnP > nombre de host > fabricante OUI) y deja un motivo (`mdns:_ipp._tcp`). Solo rellena dispositivos en «Sin categoría» o que clasificó él mismo (`category_source='auto'`); editar la categoría la marca como `user` y lo automático ya no la toca. Se desactiva con `identify_enabled`.

**Página web del dispositivo (0.5):** en el mismo ciclo de identificación, `fnm/names/web.py` pide `GET /` al primer puerto que acepte la conexión de 80, 443 y 8080, sigue como mucho una redirección a la misma IP y guarda el `<title>` (o el `realm` de un 401) y la cabecera `Server` en `devices.web_title/web_server/web_port`. Los títulos genéricos («Login», «index», «Welcome to nginx!»…) se descartan. Muchos routers, cámaras, impresoras, NAS y enchufes se nombran así («TP-Link Archer C6», «HP LaserJet M404»); la regla web va justo después de los servicios mDNS/UPnP y antes del nombre de host. Si el dispositivo no tiene nombre, la interfaz y los avisos usan ese título.

**Clientes del router (0.5, opcional):** `fnm/router/` lee la lista de clientes del router: OpenWrt por ubus (`luci-rpc.getDHCPLeases` y `getHostHints`), MikroTik por la API REST de RouterOS 7 (`/rest/ip/dhcp-server/lease`; el comentario de la concesión es la etiqueta), Fritz!Box por TR-064 (`Hosts:1`, `X_AVM-DE_GetHostListPath`) y UniFi (UniFi OS en el 443 o el controlador clásico en el 8443, `stat/sta`; el nombre del cliente es la etiqueta). Lo hace un hilo de `fnm-web` (`RouterPoller`) cada `router_interval_minutes`, porque la contraseña está en `secrets.json` y solo ese servicio puede leerla. Cada lectura se guarda en `router_clients` (esquema v6) y el nombre (la etiqueta si la hay, si no el que envió el dispositivo) pasa a `device_names` con la fuente `router`, la primera en prioridad: es el nombre que la persona ya eligió. También se guarda si el cliente está por Wi-Fi o por cable y en qué SSID, que aparece como pista en «Identificar».

**Historial de conexiones (0.5):** la tabla `connections` (esquema v7) guarda un tramo por cada periodo en que un dispositivo respondió a los escaneos. `engine.apply_scan` abre uno cuando aparece un dispositivo o vuelve tras estar desconectado, y lo cierra con su última respuesta (`last_seen`), no con el momento en que FNM lo da por desconectado; mientras está abierto, su final es `devices.last_seen`. Solo se escribe en las transiciones, no en cada escaneo. La migración v7 reconstruye el historial a partir de los eventos de presencia que aún se conservan. Al fusionar dos dispositivos se juntan sus historiales. Los tramos cerrados se borran con la misma retención que los eventos. La ficha del dispositivo muestra una barra de 24 h por día (7 o 30 días), el porcentaje de tiempo en la red y los últimos tramos (`GET /api/devices/{id}/connections`).

**Escucha de DHCP (0.5):** al conectarse, cada dispositivo difunde un DHCP DISCOVER/REQUEST que oye todo el segmento, con el nombre que se da (opción 12, o 81 en Windows), su cliente DHCP (opción 60: `android-dhcp-14`, `MSFT 5.0`…) y la lista de opciones que pide (55), característica de cada sistema. `fnm-dhcp` abre un socket `AF_PACKET` en la interfaz de escaneo con un filtro BPF del kernel que solo deja pasar UDP IPv4 al puerto 67, analiza los mensajes de cliente (`fnm/dhcp/packet.py`, sin dependencias) y guarda por MAC en `dhcp_clients` (como mucho una escritura cada 5 min por MAC si nada cambia). Va por MAC y no por dispositivo porque la petición DHCP llega antes de que el escáner vea el aparato: al crearlo, `engine.apply_scan` copia ya el nombre (fuente `dhcp`) y el sistema (`devices.os`), así que el aviso de dispositivo nuevo dice qué es; después, `fnm-names` aplica en cada ciclo lo que se haya oído desde el anterior. `fnm/dhcp/fingerprint.py` deduce el sistema con pocas reglas conservadoras (Android con versión, Windows, Apple, Linux, PlayStation, Nintendo) y se guardan los valores en bruto. En la clasificación el sistema es la pista más débil: solo decide si no hay modelo, servicio, nombre ni fabricante. Solo ve las peticiones difundidas (al conectarse o al cambiar de red); las renovaciones unicast al router no llegan. Se desactiva con `dhcp_listen`.

**Dispositivos duplicados (0.4):** un dispositivo puede tener varias MAC (`device_macs`); `engine.apply_scan` busca primero `devices.mac` y luego esa tabla, y si un mismo dispositivo responde con dos de sus MAC en un escaneo cuenta una sola vez. `fnm/merge.py` sugiere fusiones entre dispositivos con el mismo nombre de host (no genérico como `iPhone`), al menos uno con MAC privada, cuyos intervalos de presencia no se solapan. La fusión conserva el destino (normalmente el más antiguo), mueve eventos, IP, nombres y servicios, pasa la MAC del origen a `device_macs` y deja un evento `device_merged`; no se puede deshacer. El aviso de un dispositivo nuevo con MAC privada espera hasta 90 s (o hasta que `fnm-names` lo consulte) para poder decir «posiblemente es X» con un botón «Fusionar» en Telegram; con `merge_auto` y una sola coincidencia se fusiona sin avisar.

**Aviso que dice qué es (0.5):** todo aviso de dispositivo nuevo espera hasta 90 s, o hasta que `fnm-names` lo haya consultado (normalmente en menos de 30 s), para incluir lo que FNM cree que es: «Probablemente: impresora · HP Inc. (seguro)» y «Por qué: porque anuncia IPP». La suposición es la misma de la pantalla «Identificar» (`fnm/identify.py`). Si no hay pistas, el aviso lo dice y remite a «Buscar desconectando». Con la búsqueda de nombres desactivada solo esperan los de MAC privada.

**Home Assistant (0.4):** un hilo de `fnm-web` (`fnm/ha/bridge.py`) publica por MQTT 3.1.1 con un cliente propio mínimo de solo publicación (`fnm/ha/mqtt.py`, stdlib, TLS con verificación por defecto). Autodescubrimiento: un `device_tracker` por dispositivo publicado (`home`/`not_home`, atributos IP/MAC/host/confianza) y sensores (en línea, total, pendientes, sospechosos, último nuevo), todo retenido, con *last will* `fnm/status=offline`. Sigue los eventos de la tabla `events` y republica solo lo que cambia. Por defecto publica los aprobados (`ha_publish`), con excepción por dispositivo (`devices.ha_publish`). Las entidades anunciadas se guardan en `meta` para poder borrarlas (config retenida vacía) al desactivarlo, incluso tras un reinicio.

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
| `names/` | `fnm-names`: `mdns.py`, `netbios.py`, `dns.py` (PTR), `leases.py` (dnsmasq/Pi-hole, ISC, Kea), `dnssd.py` (servicios DNS-SD), `ssdp.py` (SSDP/UPnP), `dnswire.py`, `store.py`, `resolver.py` | stdlib |
| `classify.py` | Reglas puras: evidencia (modelo, servicios, tipo UPnP, nombre, OUI) → categoría + motivo | stdlib |
| `merge.py` | Sugerencias de duplicados por MAC privada y fusión de dispositivos | stdlib |
| `ha/` | Cliente MQTT mínimo (`mqtt.py`) y puente de autodescubrimiento de Home Assistant (`bridge.py`) | stdlib |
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
| `devices` | inventario | `mac` única; `presence` ∈ online/offline/unknown; `trust` ∈ pending/approved/suspicious; notificación por dispositivo `notify` ∈ default/all/none; `hostname`; `model`, `manufacturer`, `category_source` (user/auto), `category_reason`, `ha_publish` (v3) |
| `device_names` | nombres por fuente (dhcp/mdns/netbios/dns) | v2 |
| `device_services` | servicios anunciados (mdns/ssdp → tipo, nombre) | v3 |
| `device_macs` | MAC adicionales de un dispositivo (fusiones) | v3, `mac` clave primaria |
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
