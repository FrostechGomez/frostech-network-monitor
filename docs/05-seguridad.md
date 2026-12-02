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
| Datos devueltos por la red (nombres de fabricante, servicios mDNS, XML UPnP, etc.) | Texto arbitrario, XML hostil | Escapado en Vue (sin `v-html`), HTML-escape en Telegram, protección de fórmulas en CSV |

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
  - `fnm-names` · identificación (0.4): además de lo anterior, consultas DNS-SD unicast al 5353 y como mucho un `M-SEARCH` SSDP cada 10 min al grupo 239.255.255.250 (`IPAddressAllow=multicast`). El XML de descripción UPnP solo se pide a la misma IP privada que respondió (la URL `LOCATION` que apunte a otro sitio se descarta), por HTTP, sin seguir redirecciones, con 2 s y 64 KB como máximo, y se rechaza cualquier documento con `<!DOCTYPE`/`<!ENTITY` (sin XXE ni «billion laughs»). Los textos se limpian (imprimibles, ≤ 80 caracteres).
  - `fnm-web` · Home Assistant (0.4, desactivado por defecto): conexión saliente solo al broker MQTT configurado; la contraseña va en `secrets.json` (nunca en la BD ni en la API) y TLS verifica el certificado salvo que se desactive explícitamente. El cliente es de solo publicación: FNM no se suscribe a ningún tema, así que nada de lo que llegue por MQTT puede cambiar el inventario.
  - `fnm-names` · página web (0.5): con la identificación activada, un único `GET /` por dispositivo y actualización a los puertos 80, 443 u 8080 de su IP privada (el primero que acepte la conexión), 3 s como máximo, ≤ 64 KB leídos y como mucho una redirección, solo a la misma IP. No envía nada más que la línea de petición y un User-Agent fijo (ni cookies ni credenciales), y no verifica el certificado TLS porque la página solo se lee, nunca se usa para autenticar nada. Del resultado guarda el título, el `realm` de autenticación y la cabecera `Server`, limpios (imprimibles, ≤ 80 caracteres) y mostrados como texto.
  - `fnm-dhcp` (usuario `fnm-scan`, 0.5): solo `CAP_NET_RAW`, `IPAddressDeny=any` y sin acceso a `secrets.json`. Abre un único socket `AF_PACKET` con un filtro BPF en el kernel (UDP IPv4 al puerto 67, sin fragmentos), así que el resto del tráfico de la red ni siquiera llega al proceso. **Nunca envía nada**: no responde a DHCP ni puede interferir con el router. El analizador comprueba cada longitud antes de leer, descarta mensajes de servidor y limpia los textos (imprimibles, nombre ≤ 64, cliente ≤ 120 caracteres).
  - Clientes del router (0.5, opcional y desactivado por defecto): un hilo de `fnm-web` lee la lista de clientes del router por su API documentada (OpenWrt ubus, MikroTik REST, Fritz!Box TR-064, UniFi). Solo hace lecturas, nunca cambia nada en el router. La dirección debe resolverse a una IP privada o de enlace local (se rechaza cualquier otra, para que no sirva para enviar la contraseña fuera). La contraseña está en `secrets.json` (0600, solo `fnm`), nunca en la base de datos ni en la API. Los certificados TLS del router no se verifican (casi siempre son autofirmados): quien controle la red local podría hacerse pasar por el router y ver la contraseña, así que conviene usar un usuario de solo lectura. Las respuestas se limitan a 4 MB y los nombres se guardan como texto (≤ 64 caracteres).
  - `fnm-web` (usuario `fnm`): **ninguna** capacidad, `ProtectSystem=strict`, solo escribe en `/var/lib/fnm`.
  - Ambos: `NoNewPrivileges`, `PrivateTmp`, `ProtectHome`, límites de memoria.
- **Secretos:** `secrets.json` 0600 fuera de la BD y del repositorio; la API solo devuelve `configured: true/false`; los errores de Telegram se sanitizan para eliminar el token; los respaldos **no** incluyen secretos salvo `--include-secrets`.
- **Sin dependencias de CDN:** todos los recursos se sirven desde la Pi.

## Limitaciones conocidas (riesgo aceptado)
- Respaldos fuera de la Pi (0.6): el usuario `fnm-backup` solo acepta las claves autorizadas con `fnm-backup-access`, cada una con `restrict` y `command="rrsync -ro /var/backups/fnm/"`: lectura con rsync de esa carpeta y nada más (ni terminal, ni escritura, ni `..`, ni reenvío de puertos). Su contraseña está bloqueada. La carpeta es `fnm:fnm-backup` 2750 y los respaldos 0640, sin `secrets.json`; sí contienen los hashes scrypt de las contraseñas de FNM y los ajustes, así que quien tenga la clave del NAS puede leerlos. El servicio `fnm-backup` corre como `fnm`, sin red (`PrivateNetwork`) y sin acceso a `secrets.json`.
- Actualización (0.6): `fnm-update` se ejecuta como root a petición del administrador; ningún servicio de FNM sale a internet para buscar versiones. Solo acepta etiquetas `vX.Y.Z` publicadas como release en el repositorio oficial, descarga por HTTPS (TLS 1.2 o superior, sin redirecciones a otro protocolo) y, antes de ejecutar nada, comprueba que el archivo contiene una única carpeta, solo archivos y carpetas (ni enlaces ni rutas con `..`) y que `fnm/__init__.py` declara la versión pedida. La autenticidad se apoya en HTTPS y en la cuenta de GitHub del proyecto; las releases todavía no están firmadas (previsto para la 1.0).
- HTTP sin TLS por defecto en la LAN: un atacante con capacidad de *sniffing* en la LAN podría capturar la cookie. Recomendación: proxy inverso con HTTPS (Caddy) y `cookie_secure=true`.
- Un único rol (administrador). Multiusuario/roles: futuro.
- La suplantación de MAC no se puede detectar de forma fiable con ARP: un intruso puede clonar la MAC de un dispositivo aprobado. FNM solo registra señales (respuestas duplicadas, cambios de IP).
- FNM no es un IDS/NAC: clasificar un dispositivo como “sospechoso” no lo bloquea.
- Los nombres de host los anuncia cada dispositivo: cualquiera puede llamarse «impresora-oficina». Son una ayuda para identificar, no una prueba de identidad.
- La BD no está cifrada en reposo: quien tenga acceso físico a la microSD puede leer el inventario (no las contraseñas, que están hasheadas; sí el token de Telegram en `secrets.json`).
