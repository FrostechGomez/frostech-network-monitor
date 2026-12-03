# Manual de Frostech Network Monitor

Esta guía es para cualquier persona, sepa o no de tecnología. Síguela paso a paso, en orden, y copia los comandos **tal cual** (puedes copiarlos y pegarlos).

**Qué hace FNM:** vigila tu red de casa u oficina y apunta cada aparato que se conecta (teléfonos, televisores, cámaras, consolas…). Te dice cuáles conoces, cuáles son nuevos y, si quieres, te avisa por Telegram cuando aparece uno desconocido.

**Qué no hace:** no bloquea ni expulsa aparatos. Solo los registra.

---

## Antes de empezar

Necesitas:

- Una **Raspberry Pi** 3B, 3B+, 4, 400 o 5.
- Un **cable de red** para conectar la Pi al router. Por Wi-Fi funciona peor.
- Una **microSD** de 16 GB o más, solo si vas a empezar desde cero.
- Un ordenador (Windows o Mac) conectado a la **misma red**.

Elige **un** camino:

| Tu caso | Camino |
|---|---|
| Tengo una Pi nueva o quiero empezar de cero | [Camino A: grabar la tarjeta](#camino-a-grabar-la-tarjeta) |
| Mi Pi ya funciona con otras cosas y no quiero borrarla | [Camino B: añadir FNM a tu Pi](#camino-b-añadir-fnm-a-tu-pi) |
| Quiero usar mi NAS o servidor Linux | [Guía de Docker](docs/11-docker.md) |

---

## Camino A: grabar la tarjeta

### A1. Descarga la imagen de FNM
1. Abre la [página de descargas](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest).
2. En **Assets**, descarga el archivo que termina en **`raspios-lite-arm64.img.xz`** (pesa unos 600 MB). No lo descomprimas.

### A2. Grábala con Raspberry Pi Imager
1. Instala y abre [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
2. **Dispositivo:** elige tu modelo de Raspberry Pi.
3. **Sistema operativo:** baja hasta el final y elige **«Usar personalizado»** (*Use custom*). Selecciona el archivo que descargaste.

   > ⚠️ **Este es el paso más importante.** Si eliges «Raspberry Pi OS» de la lista, la tarjeta quedará **sin FNM**. Si te pasó, no hace falta repetir nada: sigue el [Camino B](#camino-b-añadir-fnm-a-tu-pi).

4. **Almacenamiento:** elige tu microSD. Revisa que sea la tarjeta y no otro disco.
5. Rellena la **personalización**. Según la versión de Imager, aparece como pasos seguidos o detrás de un botón **Editar ajustes**:
   - **Nombre del equipo** (*hostname*): `fnm`.
   - **Usuario y contraseña:** los que quieras. **Apúntalos**, los vas a necesitar.
   - **SSH** (acceso remoto): **actívalo**, con contraseña.
   - **Wi-Fi:** déjalo vacío si vas a usar cable.
6. Confirma y espera a que termine de grabar y verificar.

### A3. Enciende la Pi
1. Pon la microSD en la Pi.
2. Conecta el **cable de red** entre la Pi y tu router.
3. Conecta la corriente.
4. **Espera 3 minutos.** La primera vez tarda más porque se prepara sola.

### A4. Abre FNM
En el navegador de tu ordenador abre:

```
http://fnm.local:6767
```

Si no abre, mira [La página no abre](#la-página-no-abre).

Verás la pantalla **Configuración inicial**, que te pide un **código de configuración**. Para conocerlo, [conéctate a la Pi](#cómo-conectarte-a-la-pi) y escribe:

```bash
sudo fnmctl setup-code
```

Te pedirá tu contraseña. Al escribirla **no se ve nada en pantalla**, es normal: escríbela y pulsa Enter. Verás un código de 8 letras y números, por ejemplo `78AF44FE`.

**Sin ordenador para conectarte:** apaga la Pi, pon la microSD en tu ordenador, abre la unidad llamada **bootfs** y abre el archivo **`FNM-SETUP.txt`**. Ahí está el código.

Ahora sigue en [Crear tu cuenta](#crear-tu-cuenta).

---

## Camino B: añadir FNM a tu Pi

Sirve para una Raspberry Pi que ya funciona con Raspberry Pi OS de **64 bits** (Bookworm o más nuevo), y también para un ordenador con Debian 12 o 13 o Ubuntu 24.04 o más nuevo. No borra nada de lo que ya tienes.

1. [Conéctate a tu Pi](#cómo-conectarte-a-la-pi).
2. Copia y pega esta línea completa y pulsa Enter:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash
   ```

3. Escribe tu contraseña si la pide. No se ve al escribirla, es normal.
4. Espera uno o dos minutos. Al terminar verás algo así:

   ```
     ✓ Frostech Network Monitor 1.0.1 is installed and watching your network.

     1. Open in your browser:   http://192.168.1.50:6767
     2. Setup code:             78AF44FE
   ```

5. Abre en tu navegador la dirección del punto **1** y ten a mano el código del punto **2**.

---

## Cómo conectarte a la Pi

Se hace con un programa que ya viene en tu ordenador.

1. Abre la terminal:
   - **Mac:** abre **Terminal** (búscala con ⌘ + Espacio).
   - **Windows:** abre **PowerShell** (búscalo en el menú Inicio).
2. Escribe lo siguiente, cambiando `usuario` por el tuyo y `fnm` por el nombre de tu Pi si le pusiste otro:

   ```bash
   ssh usuario@fnm.local
   ```

3. La primera vez preguntará *«Are you sure you want to continue connecting?»*. Escribe `yes` y pulsa Enter.
4. Escribe tu contraseña. No se ve al escribirla, es normal.

Estás dentro cuando ves algo como `usuario@fnm:~ $`. Para salir, escribe `exit`.

---

## Crear tu cuenta

1. En la pantalla **Configuración inicial** escribe el **código de configuración**.
2. Elige un **usuario** y una **contraseña**. Usa una contraseña buena, solo para FNM.
3. Pulsa **Crear cuenta y entrar**.

El código sirve **una sola vez**. A partir de ahora entras con tu usuario y contraseña.

---

## Primeros pasos

1. **Espera unos minutos.** FNM busca aparatos cada pocos minutos. La primera búsqueda solo apunta lo que ya hay, sin mandarte un aviso por cada aparato.
2. Abre **Identificar**. Ahí verás qué cree FNM que es cada aparato.
   - Pulsa **Aprobar los seguros** para aceptar los que reconoce con seguridad.
   - Ponle nombre a los demás (por ejemplo «TV de la sala») y apruébalos.
   - ¿No sabes qué aparato es uno? Usa **Buscar desconectando**: desconecta o apaga un aparato y FNM te dice cuál desapareció.
3. Si un aparato no lo reconoces de ninguna forma, márcalo como **sospechoso**. Así lo tendrás a la vista.

### Avisos por Telegram (opcional)
Para recibir un mensaje en el teléfono cuando entra un aparato nuevo:

1. En Telegram, abre **@BotFather** y envíale `/newbot`. Sigue sus preguntas (nombre y usuario del bot).
2. BotFather te da un **token**, que es una línea larga con números, dos puntos y letras. Cópialo.
3. En FNM ve a **Ajustes → Notificaciones → Telegram**:
   - pega el token en **Token del bot**;
   - activa **Activado** y pulsa **Guardar**.
4. En Telegram, abre **tu** bot nuevo y envíale `/start`. Te responde con **tu chat ID**, un número.
5. Vuelve a FNM, escribe ese número en **Chat IDs autorizados**, pulsa **Guardar** y luego **Probar**.

Debe llegarte un mensaje de prueba. Desde ese momento, los avisos traen botones para aprobar, marcar sospechoso o renombrar sin abrir la página.

---

## El día a día

| Sección | Para qué sirve |
|---|---|
| **Resumen** | Cuántos aparatos hay, cuántos conectados y los últimos movimientos |
| **Dispositivos** | La lista completa. Pulsa uno para ver su historial, cambiarle el nombre o añadir notas |
| **Identificar** | Los aparatos que aún no has revisado |
| **Actividad** | Qué pasó y cuándo: entradas, salidas, inicios de sesión |
| **Ajustes** | Telegram, correo, respaldos, contraseña e idioma |

---

## Actualizar FNM

De vez en cuando sale una versión nueva. Para instalarla, [conéctate a la Pi](#cómo-conectarte-a-la-pi) y escribe:

```bash
sudo fnm-update
```

Antes de instalar hace un respaldo y comprueba que la versión es auténtica. Tus aparatos, tu cuenta y tus ajustes se conservan.

---

## Respaldos

FNM guarda **un respaldo cada noche** por su cuenta y conserva los de las últimas dos semanas. En **Ajustes → Respaldos** ves cuándo se hizo el último.

Esos respaldos están en la misma tarjeta. Si la tarjeta se estropea, se pierden con ella. Para tener una copia fuera, un NAS puede recogerlos cada noche: [guía de respaldos](docs/12-respaldos.md).

**Volver a un respaldo:**

```bash
sudo fnmctl restore /var/lib/fnm/backups/NOMBRE-DEL-RESPALDO.tar.gz
```

Para ver los nombres de los respaldos: `sudo ls /var/lib/fnm/backups /var/backups/fnm`. FNM se detiene solo mientras restaura y vuelve a arrancar al terminar.

---

## Si algo no va bien

### La página no abre
- Espera 3 minutos después de encender la Pi.
- Revisa que tu ordenador está en la **misma red** que la Pi, sin red de invitados ni VPN activa.
- Prueba con la IP en lugar del nombre: `http://IP-DE-LA-PI:6767`. La IP la ves en la página de tu router, en la lista de equipos conectados (busca «fnm» o «raspberrypi»).
- No olvides el **`:6767`** al final de la dirección.

### Perdí el código de configuración
[Conéctate a la Pi](#cómo-conectarte-a-la-pi) y escribe `sudo fnmctl setup-code`. Si dice *«Setup already completed»*, la cuenta ya existe: entra con tu usuario y contraseña.

### Olvidé mi contraseña de FNM
Conéctate a la Pi y escribe lo siguiente, cambiando `tu-usuario` por el usuario de FNM:

```bash
sudo fnmctl reset-password tu-usuario
```

### Al conectarme sale «REMOTE HOST IDENTIFICATION HAS CHANGED»
Pasa si grabaste la tarjeta de nuevo. No es un ataque si sabes que reinstalaste. Escribe esto en **tu ordenador** y vuelve a conectarte:

```bash
ssh-keygen -R fnm.local
```

### Salen avisos como «setlocale: LC_ALL: cannot change locale»
Son inofensivos y no afectan a FNM. Aparecen al conectarte desde un Mac.

### Al actualizar dice «FNM's database is damaged… Recovered it from the backup»
Los datos de FNM estaban dañados y se recuperaron solos del respaldo más reciente. No tienes que hacer nada. Lo que pasó después de ese respaldo (unos minutos u horas) no está. Lo verás también en **Actividad** y te llegará un aviso por Telegram.

### Grabé la tarjeta y FNM no aparece
Seguramente se eligió «Raspberry Pi OS» en lugar de **«Usar personalizado»**. No pasa nada: sigue el [Camino B](#camino-b-añadir-fnm-a-tu-pi) en esa misma Pi.

---

## Seguridad: tres reglas

1. **Nunca abras el puerto 6767 en tu router.** FNM es solo para tu red de casa.
2. Usa una contraseña de FNM que no uses en otro sitio.
3. Mantén la Pi al día de vez en cuando:

   ```bash
   sudo apt update && sudo apt full-upgrade -y
   ```

   y FNM con `sudo fnm-update`.

---

## Quitar FNM

```bash
sudo apt remove frostech-network-monitor
```

Así se conservan tus datos por si lo vuelves a instalar. Para borrarlo **todo**, incluidos aparatos y cuenta, usa `purge` en lugar de `remove`.

---

¿Algo no funciona o no se entiende? Abre un aviso en [GitHub](https://github.com/FrostechGomez/frostech-network-monitor/issues) contando qué paso del manual estabas siguiendo.
