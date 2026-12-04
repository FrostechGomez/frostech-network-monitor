# 04 · API REST

Base: `/api`. JSON. Autenticación por cookie de sesión `fnm_session` (HttpOnly, SameSite=Strict).
Todas las peticiones que modifican estado (POST/PUT/PATCH/DELETE) requieren la cabecera
`X-CSRF-Token` con el token devuelto por `/auth/login`, `/setup` o `/auth/me`.
El esquema OpenAPI generado está en `/api/openapi.json`.

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| GET | `/health` | — | `{status, version, setup_required}` |
| POST | `/setup` | código | Crea el primer administrador. Body: `setup_code, username, password, language` |
| POST | `/auth/login` | — | Body: `username, password`. 429 tras 5 fallos/usuario o 10/IP en 15 min |
| POST | `/auth/logout` | ✓ | Cierra la sesión |
| GET | `/auth/me` | cookie | `{username, csrf_token}` |
| POST | `/auth/password` | ✓ | `current_password, new_password`. Cierra las demás sesiones |
| GET | `/overview` | ✓ | Resumen, categorías, estado del escáner, último escaneo, eventos recientes |
| GET | `/changes` | ✓ | Cambios desde la última visita del usuario: `new`, `gone`, `ip_changed`, `reclassified` (cada uno `{count, items}`), `since`, `truncated`. Una visita nueva empieza tras 30 min sin actividad; se omiten las ediciones del propio usuario desde la web |
| POST | `/changes/ack` | ✓ | «Marcar como revisado»: mueve el inicio de la visita a ahora |
| GET | `/stats/activity?range=24h\|7d\|30d` | ✓ | Series por intervalo: promedio de dispositivos detectados y conteo de eventos |
| GET | `/devices` | ✓ | Filtros: `q, trust, presence, category, random_mac, sort, order, limit, offset`. `q` también busca en `hostname`, `model` y las MAC fusionadas; `sort` admite `hostname` y `model` |
| GET | `/devices/export?format=csv\|json` | ✓ | Exportación completa (CSV protegido contra inyección de fórmulas). Incluye `hostname`, `hostname_source`, `manufacturer`, `model` y `category_source` |
| GET | `/devices/{id}` | ✓ | Dispositivo + `ip_history` + `events`; `hostnames` (nombres por fuente); `services` (`source` mdns/ssdp, `type`, `name`); `macs` (MAC fusionadas); `dhcp` y `router` (lo último que dijeron la escucha de DHCP y el router, o `null`); `duplicates` (sugerencias de fusión) |
| PATCH | `/devices/{id}` | ✓ | `name, category, owner, icon, notes, notify, trust, ha_publish` (parcial). `ha_publish` ∈ `default`/`yes`/`no`. Cambiar `category` la marca como elegida por una persona (`category_source=user`) |
| GET | `/devices/{id}/duplicates` | ✓ | Dispositivos que parecen el mismo (mismo nombre de host, nunca en línea a la vez). Cada uno con `into` (el que se conserva) y `source` |
| GET | `/devices/{id}/connections?days=30` | ✓ | Historial de conexiones (1–3650 días): `{since, now, days, count, online_seconds, presence, items: [{started_at, ended_at, until, open, seconds}]}`, el más reciente primero; `ended_at` es `null` mientras sigue conectado (`until` es su última respuesta) |
| POST | `/devices/{id}/merge` | ✓ | `{source_id}`: fusiona `source_id` en `{id}` (que se conserva). Irreversible. 404 si alguno no existe, 422 `same_device` |
| GET | `/duplicates` | ✓ | Sugerencias de fusión para los dispositivos pendientes: `{items: [{device_id, candidates}]}` |
| GET | `/identify` | ✓ | Pantalla «Identificar»: dispositivos pendientes con `clues` (cada pista: `kind` name/model/web/service/manufacturer/vendor/os/private_mac, `source`, `value`) y `guess` (`category`, `kind`, `value`, `brand`, `confidence` high/medium/low/none), los más seguros primero |
| POST | `/identify/watch` | ✓ | «Buscar desconectando»: recuerda qué dispositivos respondieron al último escaneo. `409 no_scan_yet` si aún no hay ninguno |
| GET | `/identify/watch` | ✓ | `{active, started_at, watched, scans, gone: [… missed], appeared: […]}`; `gone` son los recordados que no respondieron al último escaneo (`missed`: cuántos seguidos), `appeared` los que respondieron y no estaban. Caduca a los 15 min (`expired`) |
| POST | `/identify/watch/scan` | ✓ | Pide un escaneo ya si no hay otro esperando (`{queued}`). `409 no_watch` sin búsqueda activa |
| DELETE | `/identify/watch` | ✓ | Termina la búsqueda |
| POST | `/devices/bulk/trust` | ✓ | `ids[], trust` |
| DELETE | `/devices/{id}` | ✓ | Elimina del inventario (queda evento de auditoría) |
| GET | `/meta` | ✓ | Categorías, valores válidos |
| GET | `/events` | ✓ | `type` (lista separada por comas, hasta 24 tipos), `severity, device_id, before_id, limit` → `{items, next_before_id}` |
| GET | `/scanner` | ✓ | Estado del motor (`alive` = heartbeat < 3 min) |
| GET | `/scans` | ✓ | Historial de escaneos |
| POST | `/scans` | ✓ | Solicita un escaneo manual (202). Idempotente mientras haya uno pendiente |
| GET | `/settings` | ✓ | Ajustes, `secrets` (solo booleanos), interfaces detectadas, últimos errores de notificación, `resolver` (estado de `fnm-names`: `status`, `alive`, `sources`, `named_devices`, `last_run_at`, `last_error`), `ha` (`state` disabled/connecting/connected/error, `last_error`, `connected_at`, `published`), `backups` (igual que `GET /backups`) |
| POST | `/names/refresh` | ✓ | 202: `fnm-names` vuelve a consultar todos los dispositivos en su próximo ciclo |
| PUT | `/settings` | ✓ | Cambios parciales validados (422 si una clave/valor no es válido) |
| PUT | `/settings/secrets` | ✓ | `telegram_bot_token`, `smtp_password`, `mqtt_password` (cadena vacía = eliminar). Nunca se devuelven |
| POST | `/ha/test` | ✓ | Conecta y desconecta del broker MQTT con los ajustes guardados (502 con el error si falla) |
| GET | `/backups` | ✓ | Estado de los respaldos: `state` (ok, none, stale, failed, manual), `count`, `newest` (`name`, `at`, `size`), `last_ok_at`, `error` (`at`, `error`) y la copia fuera de la Pi: `copy_state` (ok, stale, none) y `copied` (`at`, `from`) |
| POST | `/router/test` | ✓ | Lee una vez la lista de clientes del router con los ajustes guardados, sin guardar nada: `{clients, labelled, sample}` (502 con el error si falla) |
| POST | `/notifications/test/{telegram\|email}` | ✓ | Envía una prueba (502 con el error si falla) |
| POST | `/baseline/reset` | ✓ | El siguiente escaneo vuelve a crear línea base sin alertas individuales |

## Errores
`{"detail": "<codigo>"}` con códigos estables (`invalid_credentials`, `too_many_attempts`, `csrf_failed`,
`device_not_found`, `invalid_setup_code`…) que la UI traduce. Validaciones de contraseña: `422 {"detail": {"password": ["too_short", …]}}`.

## Ejemplo
```bash
curl -c c.txt -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"…"}' http://fnm.local:6767/api/auth/login
# → {"username":"admin","csrf_token":"…"}
curl -b c.txt http://fnm.local:6767/api/devices?trust=pending
```
