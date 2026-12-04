# Manual de FNM

FNM apunta cada aparato que se conecta a tu red (teléfonos, televisores, cámaras…) y te avisa cuando aparece uno nuevo.

**Necesitas:**
- una Raspberry Pi 2, 3, 4 o 5, conectada al router **con cable de red**;
- un ordenador conectado a la **misma red**.

**Elige una opción:**
- **[Opción 1](#opción-1-tu-raspberry-pi-ya-funciona):** tu Raspberry Pi ya funciona. No se borra nada. *3 pasos.*
- **[Opción 2](#opción-2-raspberry-pi-nueva-o-desde-cero):** Raspberry Pi nueva o quieres empezar de cero. *4 pasos.*

---

## Opción 1: tu Raspberry Pi ya funciona

### Paso 1. Conéctate a la Raspberry Pi
1. Abre la terminal de tu ordenador:
   - **Mac:** pulsa ⌘ + Espacio, escribe `Terminal` y pulsa Enter.
   - **Windows:** abre el menú Inicio, escribe `PowerShell` y pulsa Enter.
2. Escribe esto, con **tu** usuario y **el nombre** de tu Raspberry Pi, y pulsa Enter:
   ```bash
   ssh usuario@raspberrypi.local
   ```
3. Si pregunta `Are you sure…?`, escribe `yes` y pulsa Enter.
4. Escribe tu contraseña y pulsa Enter.

> 💡 Al escribir la contraseña **no se ve nada**. Es normal.

### Paso 2. Instala FNM
Copia esta línea, pégala en la terminal y pulsa Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash
```

Si pide la contraseña, escríbela otra vez. Espera unos minutos, hasta que veas esto:

```
  ✓ FNM está instalado · is installed

  1. Abre en tu navegador · Open in your browser:
       http://192.168.1.50:6767

  2. Escribe este código · Enter this setup code:
       78AF44FE
```

Tu dirección y tu código serán distintos.

### Paso 3. Crea tu cuenta
1. Abre en tu navegador la dirección del punto **1**.
2. Escribe el código del punto **2**.
3. Elige un usuario y una contraseña.
4. Pulsa **Crear cuenta y entrar**.

✅ **Listo.** Sigue en [Después de instalar](#después-de-instalar).

---

## Opción 2: Raspberry Pi nueva o desde cero

> ⚠️ Esto **borra la tarjeta microSD**. Necesitas una de 16 GB o más.

### Paso 1. Descarga FNM
1. Entra en la [página de descargas](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest).
2. Baja hasta **Assets**.
3. Descarga el archivo que termina en **`raspios-lite-arm64.img.xz`**. No lo abras.

### Paso 2. Graba la tarjeta
1. Instala y abre [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
2. **Dispositivo:** tu modelo de Raspberry Pi.
3. **Sistema operativo:** baja hasta el final y elige **Usar personalizado** (*Use custom*). Elige el archivo que descargaste.

   > ⚠️ **Muy importante:** elige **Usar personalizado**. Si eliges otro sistema de la lista, la tarjeta quedará sin FNM.

4. **Almacenamiento:** tu tarjeta microSD.
5. En la **personalización**, rellena solo esto:
   - **Nombre del equipo:** `fnm`
   - **Usuario** y **contraseña:** los que quieras. **Apúntalos.**
   - **SSH:** actívalo, con contraseña.
6. Graba y espera a que termine.

> La imagen sirve para Raspberry Pi 3, 4 y 5. En una **Raspberry Pi 2** usa la [Opción 1](#opción-1-tu-raspberry-pi-ya-funciona).

### Paso 3. Enciende la Raspberry Pi
1. Pon la tarjeta en la Raspberry Pi.
2. Conecta el cable de red al router.
3. Conecta la corriente y **espera 3 minutos**.

### Paso 4. Crea tu cuenta
1. Abre la terminal y conéctate, como en el [Paso 1 de la Opción 1](#paso-1-conéctate-a-la-raspberry-pi), con:
   ```bash
   ssh usuario@fnm.local
   ```
2. Escribe esto y pulsa Enter. Te muestra tu código:
   ```bash
   sudo fnmctl setup-code
   ```
3. Abre en tu navegador **http://fnm.local:6767**.
4. Escribe el código, elige un usuario y una contraseña y pulsa **Crear cuenta y entrar**.

✅ **Listo.**

---

## Después de instalar

**Revisa tus aparatos (5 minutos):**
1. Espera unos minutos a que FNM encuentre tus aparatos.
2. Entra en **Identificar** y pulsa **Revisar uno a uno**.
3. FNM te enseña un aparato cada vez y te pregunta si lo reconoces. Responde **Sí, es mío**, **No lo reconozco** o **Después**. Si quieres, escribe un nombre antes de responder, como «Tele del salón».

*Atajo:* en **Identificar**, **Marcar como míos los casi seguros** marca de una vez los que FNM tiene claros.

**¿No sabes qué aparato es uno?** Pulsa **Buscar desconectando**, apaga un aparato y FNM te dice cuál era.

**¿Quieres avisos en Telegram?** *(opcional)*
1. En Telegram, abre **@BotFather**, envíale `/newbot` y responde a sus dos preguntas.
2. Copia el **token** que te da, una línea larga con números y letras.
3. En FNM: **Ajustes → Notificaciones → Telegram**. Pega el token, activa **Activado** y pulsa **Guardar**.
4. En Telegram, abre **tu bot** y envíale `/start`. Te responde con un número.
5. En FNM, pega ese número en **Chat IDs autorizados**, pulsa **Guardar** y luego **Probar**.

---

## Actualizar

Cuando quieras, conéctate a la Raspberry Pi ([Paso 1](#paso-1-conéctate-a-la-raspberry-pi)) y escribe:

```bash
sudo fnm-update
```

Tus aparatos, tu cuenta y tus ajustes se conservan. FNM hace un respaldo cada noche por su cuenta.

---

## Si algo falla

| Problema | Solución |
|---|---|
| La página no abre | Espera 3 minutos. Escribe la dirección completa, con **`:6767`** al final. Prueba con la IP: aparece en tu router, en la lista de equipos conectados. |
| `ssh` dice *Could not resolve hostname* | El nombre no es correcto. Usa la IP de la Raspberry Pi en lugar del nombre: `ssh usuario@192.168.1.50`. |
| Perdí el código | Conéctate y escribe `sudo fnmctl setup-code`. |
| Olvidé mi contraseña de FNM | Conéctate y escribe `sudo fnmctl reset-password` seguido de tu usuario de FNM. |
| *REMOTE HOST IDENTIFICATION HAS CHANGED* | Pasa si regrabaste la tarjeta. En tu ordenador escribe `ssh-keygen -R fnm.local` y vuelve a conectarte. |
| *este sistema es demasiado antiguo* | Tu Raspberry Pi OS es viejo. Usa la [Opción 2](#opción-2-raspberry-pi-nueva-o-desde-cero). |
| Avisos como *setlocale* o *perl: warning* | Son inofensivos. Ignóralos. |
| Grabé la tarjeta y FNM no aparece | No elegiste **Usar personalizado**. Haz la [Opción 1](#opción-1-tu-raspberry-pi-ya-funciona) en esa misma Raspberry Pi. |

---

## Una regla de seguridad

**Nunca abras el puerto 6767 en tu router.** FNM es solo para tu red de casa.

---

<details>
<summary>Más cosas (para quien lo necesite)</summary>

- **Quitar FNM:** `sudo apt remove frostech-network-monitor`. Conserva tus datos. Con `purge` en lugar de `remove`, se borra todo.
- **Volver a un respaldo:** `sudo fnmctl restore ARCHIVO`. Los respaldos están en `/var/backups/fnm`.
- **Copiar los respaldos a un NAS:** [guía de respaldos](docs/12-respaldos.md).
- **En un NAS o servidor con Docker:** [guía de Docker](docs/11-docker.md).
- **Ayuda:** abre un aviso en [GitHub](https://github.com/FrostechGomez/frostech-network-monitor/issues) y di en qué paso te quedaste.

</details>
