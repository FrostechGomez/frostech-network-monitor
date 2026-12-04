# 07 · Criterios de aceptación

Validación en hardware: Raspberry Pi 5 Model B 8 GB, Debian 13 (Trixie) 64-bit, Ethernet, 2026-12-01. **La Pi 3B (hardware mínimo objetivo) aún no se ha probado.**

Leyenda: ✅ verificado por prueba automatizada · 🧪 verificado en simulación · 🔧 requiere validación en hardware real (Raspberry Pi)

## Descubrimiento
- ✅ La salida de `arp-scan --plain` se analiza correctamente, incluidas líneas DUP, fabricantes desconocidos y basura.
- ✅ Interfaces/CIDR maliciosos (`eth0; rm -rf /`, `--localnet`, redes > 4096 hosts) son rechazados antes de ejecutar nada.
- ✅ Un binario ausente produce un `scan_error`, no una caída.
- ✅ Dos instancias del escáner no pueden ejecutarse a la vez (bloqueo `flock`).
- ✅ (Pi 5) Con la Pi por Ethernet, el primer escaneo real de un /24 detectó 19 dispositivos y creó la línea base. 🔧 Pendiente: medir duración y repetir en Pi 3B.
- 🔧 Sin `CAP_NET_RAW` el error indica la causa.

## Presencia y eventos
- ✅ El primer escaneo genera una línea base sin eventos `device_new` y con un único evento notificable.
- ✅ Un dispositivo solo pasa a “no detectado” tras N escaneos fallidos **y** X minutos.
- ✅ Los escaneos fallidos no generan “no detectado”.
- ✅ Dispositivos fluctuantes y eventos dentro del enfriamiento no notifican.
- ✅ Cambio de IP → evento + historial.

## Seguridad
- ✅ Todas las rutas de datos devuelven 401 sin sesión.
- ✅ POST sin `X-CSRF-Token` → 403.
- ✅ 5 fallos de login → 429.
- ✅ Configuración inicial imposible sin el código; código eliminado tras usarlo; segunda configuración → 409.
- ✅ Tokens y contraseñas nunca aparecen en `/api/settings` ni en eventos; archivo de secretos con permisos 0600.
- ✅ Cabeceras CSP/frame/nosniff presentes.
- ✅ CSV con celdas `=...` neutralizadas.

## Notificaciones
- ✅ Sin integraciones configuradas, los eventos se marcan como omitidos y la app funciona.
- ✅ Telegram: botones Es mío/No lo reconozco/Renombrar/Detalles/Ignorar; usuarios no autorizados no pueden actuar; renombrado por respuesta.
- ✅ Contenido de fabricante con HTML se escapa en Telegram.
- ✅ (Pi 5) Prueba real de Telegram desde Ajustes: el bot respondió a `/start` con el chat ID y entregó la notificación de prueba. 🔧 Pendiente: botones interactivos con un dispositivo nuevo real y prueba SMTP.
- ✅ Con IPv6 anunciado pero sin salida a internet, las notificaciones usan IPv4 sin esperar (prueba automatizada + verificado en la red real).

## Interfaz
- 🧪 Todas las pantallas cargan con datos simulados en claro/oscuro, ES/EN, escritorio y móvil (375 px).
- 🧪 Estados de carga, error y vacío presentes.

## Rendimiento (validar en Pi 3B antes de publicar requisitos)
- ✅ (Pi 5, 19 dispositivos) RSS en reposo: `fnm-web` 51 MB, `fnm-scanner` 23 MB. 🔧 Pendiente en Pi 3B con 50 dispositivos.
- 🔧 CPU media < 5 % con intervalo de 5 min.
- ✅ (Pi 5, Debian 13 Trixie, Python 3.13) `install.sh` completó sin errores; ambos servicios activos; `systemd-analyze security`: 3.1 (web) y 3.2 (scanner), nivel OK. 🔧 Pendiente: tiempo de instalación en Pi 3B.
