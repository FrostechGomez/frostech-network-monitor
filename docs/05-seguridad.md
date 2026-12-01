# 05 · Arquitectura de seguridad y modelo de amenazas

## Activos
1. Inventario de la red (qué dispositivos existen, fabricantes, propietarios) — información sensible para un atacante.
2. Credenciales: contraseña del administrador, token del bot de Telegram, contraseña SMTP.
3. La propia Raspberry Pi (pivot hacia la LAN si se compromete).

## Actores
| Actor | Capacidad | Mitigaciones |
|---|---|---|
| Dispositivo/usuario malicioso en la LAN | Acceso HTTP al puerto 8080, puede falsificar MAC/IP | Autenticación obligatoria, limitación de intentos, sesiones seguras, CSRF, código de configuración inicial |
| Atacante en internet | Ninguno por defecto | FNM no abre puertos en el router, no usa UPnP, Telegram por *long polling* (sin webhook) |
| Usuario de Telegram no autorizado | Puede escribir al bot | Lista blanca de chat/user IDs; solo responde a `/start` con su propio ID |
| Datos devueltos por la red (nombres de fabricante, etc.) | Texto arbitrario | Escapado en Vue (sin `v-html`), HTML-escape en Telegram, protección de fórmulas en CSV |

## Controles
- **Autenticación:** `scrypt` (N=2¹⁵, r=8, p=1, sal 16 B), comparación en tiempo constante, verificación ficticia cuando el usuario no existe (evita enumeración por tiempo). Política mínima: 10 caracteres, sin contener el usuario.
- **Sin contraseñas por defecto:** el primer administrador se crea en el navegador con un **código de un solo uso** generado en la Pi (archivo 0600, visible con `sudo fnmctl setup-code`). Sin ese código nadie de la LAN puede “ganar la carrera” de la configuración inicial.
- **Sesiones:** token aleatorio de 256 bits; en BD solo se guarda su SHA-256; cookie `HttpOnly; SameSite=Strict` (+`Secure` configurable); expiración 12 h; cambio de contraseña invalida todas las sesiones.
- **CSRF:** token sincronizado por sesión en cabecera `X-CSRF-Token` para métodos no seguros + SameSite=Strict.
- **Limitación de intentos:** 5 fallos por usuario o 10 por IP en 15 min → 429 (persistente en BD, sobrevive reinicios). Fallos registrados como eventos.
- **Inyección:** todas las consultas SQL parametrizadas; nombres de columnas solo desde listas blancas. `arp-scan` se ejecuta con lista de argumentos (sin shell), interfaz validada con regex estricta, CIDR validado con `ipaddress` y separador `--`.
- **XSS:** CSP `default-src 'self'; script-src 'self'` (sin inline), sin `v-html`; `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: no-referrer`.
- **Separación de privilegios:**
  - `fnm-scanner` (usuario `fnm-scan`): solo `CAP_NET_RAW`, `IPAddressDeny=any` (no puede hablar IP con nadie), no puede leer `secrets.json`.
  - `fnm-names` (usuario `fnm-scan`): **ninguna** capacidad; `IPAddressAllow` limitado a `localhost`, `link-local` y rangos privados (10/8, 172.16/12, 192.168/16, 100.64/10): no puede salir a internet. Solo envía consultas unicast (mDNS al 5353, NetBIOS al 137, PTR al DNS de `/etc/resolv.conf`) con un segundo de tiempo máximo. La ruta del fichero de leases DHCP viene de `/etc/fnm/fnm.toml` (root:fnm 0640), **no** de la web, para que un administrador web no pueda hacer leer archivos arbitrarios. Los nombres recibidos se limpian (caracteres de control, longitud ≤ 64) y la UI los muestra como texto (sin `v-html`); en CSV pasan por la misma protección contra fórmulas.
  - `fnm-web` (usuario `fnm`): **ninguna** capacidad, `ProtectSystem=strict`, solo escribe en `/var/lib/fnm`.
  - Ambos: `NoNewPrivileges`, `PrivateTmp`, `ProtectHome`, límites de memoria.
- **Secretos:** `secrets.json` 0600 fuera de la BD y del repositorio; la API solo devuelve `configured: true/false`; los errores de Telegram se sanitizan para eliminar el token; los respaldos **no** incluyen secretos salvo `--include-secrets`.
- **Sin dependencias de CDN:** todos los recursos se sirven desde la Pi.

## Limitaciones conocidas (riesgo aceptado)
- HTTP sin TLS por defecto en la LAN: un atacante con capacidad de *sniffing* en la LAN podría capturar la cookie. Recomendación: proxy inverso con HTTPS (Caddy) y `cookie_secure=true`.
- Un único rol (administrador). Multiusuario/roles: futuro.
- La suplantación de MAC no se puede detectar de forma fiable con ARP: un intruso puede clonar la MAC de un dispositivo aprobado. FNM solo registra señales (respuestas duplicadas, cambios de IP).
- FNM no es un IDS/NAC: clasificar un dispositivo como “sospechoso” no lo bloquea.
- Los nombres de host los anuncia cada dispositivo: cualquiera puede llamarse «impresora-oficina». Son una ayuda para identificar, no una prueba de identidad.
- La BD no está cifrada en reposo: quien tenga acceso físico a la microSD puede leer el inventario (no las contraseñas, que están hasheadas; sí el token de Telegram en `secrets.json`).
