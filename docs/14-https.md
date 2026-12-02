# HTTPS con un proxy inverso

FNM sirve su web por HTTP en el puerto 8080. Dentro de casa es aceptable, pero en la red viajan sin cifrar la contraseña al iniciar sesión y la cookie de sesión. Quien pueda escuchar el tráfico de la red (otro equipo en una Wi-Fi compartida, un dispositivo comprometido) podría verlas y entrar en FNM. Además, el navegador marca la página como «No segura».

La solución es poner delante un **proxy inverso con HTTPS**. Esta guía usa [Caddy](https://caddyserver.com): obtiene y renueva solo los certificados, y en una Pi 3B ocupa unos 30–40 MB de memoria. FNM sigue escuchando solo en la propia Pi (`127.0.0.1`), y desde la red únicamente se llega a Caddy, por HTTPS.

**No abras ningún puerto en el router.** HTTPS no convierte a FNM en un servicio para internet. Para entrar desde fuera de casa, usa una VPN (WireGuard, Tailscale…).

## Elegir el certificado

| | A · Autoridad propia de Caddy | B · Dominio propio con Let's Encrypt |
|---|---|---|
| Necesitas | Nada más | Un dominio, y que su DNS (Cloudflare, deSEC, Route 53…) se pueda manejar con una API |
| Dirección | `https://raspberrypi.local` o `https://192.168.1.50` | `https://fnm.casa.tudominio.com` |
| En cada dispositivo | Instalar una vez el certificado raíz de Caddy | Nada: lo reconoce cualquier navegador |
| Sale a internet | No | Caddy habla con Let's Encrypt y con la API de tu DNS para renovar |

Si no tienes dominio, la **A** es la más sencilla. Si ya tienes uno, la **B** evita tocar cada dispositivo.

## 1. Preparar FNM

En `/etc/fnm/fnm.toml`, sección `[server]`:

```toml
host = "127.0.0.1"               # solo Caddy, en la misma Pi, llega a FNM
port = 8080
cookie_secure = true             # la cookie de sesión solo viaja por HTTPS
trusted_proxies = ["127.0.0.1"]  # para saber la IP real de quien entra
```

```bash
sudo systemctl restart fnm-web
```

Desde ese momento, `http://IP-de-la-Pi:8080` deja de responder desde otros equipos. Se entra por Caddy.

`trusted_proxies` sirve para que FNM sepa desde qué IP entra cada persona: la usa para limitar los intentos de inicio de sesión y para mostrar las sesiones. Detrás de un proxy, todas las conexiones llegan desde `127.0.0.1`, así que FNM lee la IP real en la cabecera `X-Forwarded-For`. Solo la cree si la conexión viene de una dirección de esa lista, y la lee de derecha a izquierda, que es como la escriben los proxies. Así nadie puede inventarse otra IP para saltarse el límite.

## 2. A · Caddy con su propia autoridad

```bash
sudo apt install -y caddy
```

En `/etc/caddy/Caddyfile`, cambia el nombre y la IP por los de tu Pi:

```
{
	skip_install_trust
}

raspberrypi.local, 192.168.1.50 {
	tls internal
	reverse_proxy 127.0.0.1:8080
}
```

`skip_install_trust` evita que Caddy intente añadir su autoridad a la propia Pi con `sudo`. No lo necesita, porque el certificado lo usan tus otros dispositivos, y sin esa línea cada arranque deja «caddy : user NOT in sudoers» en el log.

```bash
sudo systemctl reload caddy
```

`tls internal` hace que Caddy cree su propia autoridad de certificación y firme con ella un certificado para esos nombres. También redirige `http://` a `https://` solo.

**Instalar el certificado raíz en cada dispositivo.** Hasta que lo hagas, el navegador avisará de que la conexión no es privada. Primero cópialo de la Pi:

```bash
sudo cp /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt ~/fnm-ca.crt && sudo chown "$USER" ~/fnm-ca.crt
```

Después, desde el ordenador:

```bash
scp usuario@raspberrypi.local:fnm-ca.crt .
```

En cada sistema:

- **iPhone / iPad:** envíatelo (AirDrop o correo) y ábrelo. Instálalo en Ajustes › General › VPN y gestión de dispositivos. Después actívalo en Ajustes › General › Información › Ajustes de confianza de certificados.
- **Android:** Ajustes › Seguridad › Más ajustes › Cifrado y credenciales › Instalar un certificado › Certificado de CA. El nombre exacto del menú varía según la marca.
- **macOS:** ábrelo con Acceso a Llaveros, añádelo a «Sistema», ábrelo y en «Confiar» elige «Confiar siempre».
- **Windows:** doble clic › Instalar certificado › Equipo local › «Entidades de certificación raíz de confianza».
- **Firefox** usa su propio almacén: Ajustes › Privacidad y seguridad › Certificados › Ver certificados › Autoridades › Importar.

**Ten en cuenta:** un dispositivo que confía en esa autoridad aceptaría cualquier certificado firmado con ella, no solo el de FNM. Su clave privada está en la Pi, legible solo por el usuario `caddy`. Protege la Pi como protegerías esa confianza: con contraseña y sin servicios expuestos. Si la Pi se pierde o la reinstalas, borra el certificado de los dispositivos.

## 2. B · Dominio propio con Let's Encrypt

El certificado se obtiene demostrando a Let's Encrypt, por DNS, que el dominio es tuyo. **No hace falta abrir ningún puerto** y la Pi sigue siendo solo de la red local.

1. En tu DNS, crea un registro `A` como `fnm.casa.tudominio.com` → `192.168.1.50` (la IP local de la Pi).
   - Algunos routers bloquean las respuestas DNS que apuntan a IPs privadas (protección contra *DNS rebinding*). Si el nombre no resuelve en casa, permite ese dominio en el router o crea el nombre en el DNS local del router.
2. Instala Caddy y cámbialo por una versión con el módulo de tu proveedor de DNS. El Caddy de Debian no trae módulos de DNS ni permite añadirlos, así que se usa el de [caddyserver.com](https://caddyserver.com/download) sin perder el servicio del paquete. Este ejemplo es para Cloudflare en una Pi de 64 bits; la lista de proveedores está en [caddy-dns](https://github.com/caddy-dns).
   ```bash
   sudo apt install -y caddy
   curl -fsSL -o caddy-dns "https://caddyserver.com/api/download?os=linux&arch=arm64&p=github.com/caddy-dns/cloudflare"
   sudo dpkg-divert --divert /usr/bin/caddy.default --rename /usr/bin/caddy
   sudo install -m 0755 caddy-dns /usr/bin/caddy.custom
   sudo update-alternatives --install /usr/bin/caddy caddy /usr/bin/caddy.default 10
   sudo update-alternatives --install /usr/bin/caddy caddy /usr/bin/caddy.custom 50
   ```
   Así, `apt upgrade` no la sustituye. Para actualizarla: `sudo caddy upgrade`, que conserva el módulo.
3. Crea en tu proveedor un token de API que **solo pueda editar los registros DNS de esa zona**. Guárdalo en la Pi, donde solo lo lea Caddy:
   ```bash
   sudo systemctl edit caddy
   ```
   En el editor, escribe:
   ```
   [Service]
   Environment=CF_API_TOKEN=el-token
   ```
4. En `/etc/caddy/Caddyfile`:
   ```
   fnm.casa.tudominio.com {
   	tls {
   		dns cloudflare {env.CF_API_TOKEN}
   	}
   	reverse_proxy 127.0.0.1:8080
   }
   ```
5. Reinicia Caddy:
   ```bash
   sudo systemctl restart caddy
   ```
   Comprueba que obtuvo el certificado:
   ```bash
   journalctl -u caddy -n 30
   ```
   Caddy lo renueva solo antes de que caduque.

## Con Docker

Igual, con Caddy en el mismo equipo (instalado en el sistema o en otro contenedor con `network_mode: host`). En `docker-compose.yml`, dentro de `environment`:

```yaml
      FNM_HOST: "127.0.0.1"
      FNM_COOKIE_SECURE: "true"
      FNM_TRUSTED_PROXIES: "127.0.0.1"
```

Si Caddy no usa la red del equipo, sus conexiones llegan desde la red de Docker. En ese caso pon esa red en `FNM_TRUSTED_PROXIES` (por ejemplo `172.18.0.0/16`) y deja `FNM_HOST` en `0.0.0.0`.

## Comprobar

- `https://raspberrypi.local` (o tu dominio) abre FNM con el candado y sin avisos.
- `http://…` redirige a `https://…`.
- `http://IP-de-la-Pi:8080` ya no responde desde otro equipo.
- Al iniciar sesión, en las herramientas del navegador (Aplicación › Cookies) la cookie `fnm_session` aparece como **Secure**.

## Volver atrás

En `/etc/fnm/fnm.toml` deja `host = "0.0.0.0"` y `cookie_secure = false`, y reinicia:

```bash
sudo systemctl restart fnm-web
```

Para quitar Caddy:

```bash
sudo apt remove caddy
```

## Otros proxies

Sirve cualquier proxy inverso que termine TLS y añada la IP del cliente a `X-Forwarded-For`: nginx, Traefik, HAProxy… En nginx, por ejemplo:

```nginx
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

FNM solo usa `X-Forwarded-For`. No necesita `Host`, `X-Forwarded-Proto` ni WebSockets.
