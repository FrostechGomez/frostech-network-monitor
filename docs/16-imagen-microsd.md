# Imagen de microSD

La forma más sencilla de tener FNM en una Raspberry Pi: grabar una imagen y encenderla. Es **Raspberry Pi OS Lite de 64 bits oficial con FNM ya instalado** (el [paquete `.deb`](15-paquete-deb.md)) y un aviso que muestra el código de configuración en el primer arranque. Nada más del sistema cambia.

Sirve para Raspberry Pi 3B, 3B+, 4, 400 y 5, con cable de red. Se descarga de la release: `fnm-X.Y.Z-raspios-lite-arm64.img.xz`.

## 1. Grabar

1. Instala [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
2. **Dispositivo:** tu Raspberry Pi. **Sistema operativo:** «Usar personalizado» y elige el `.img.xz` (no hace falta descomprimirlo). **Almacenamiento:** la microSD.
3. Cuando pregunte por la personalización, **edítala**:
   - nombre del equipo (por ejemplo `fnm`), usuario y contraseña;
   - **activa SSH** (con contraseña o, mejor, con tu clave pública);
   - Wi-Fi solo si no vas a usar cable. FNM funciona mejor por **Ethernet**, conectado a la red que quieres vigilar.
4. Graba, pon la microSD en la Pi, conecta el cable de red y enciéndela.

El primer arranque tarda un par de minutos: el sistema amplía la partición a toda la tarjeta y aplica la personalización. Si no la aplicaste, Raspberry Pi OS pide crear el usuario en el primer arranque con teclado y monitor, y SSH queda desactivado.

## 2. Entrar en FNM

Abre `http://NOMBRE.local:8080` (por ejemplo `http://fnm.local:8080`) o `http://IP-de-la-Pi:8080`. La IP la ves en tu router.

FNM pide el **código de configuración**, que se genera en cada tarjeta en el primer arranque (no hay ninguno común a todas las imágenes). Para verlo, cualquiera de estas:

- **Por SSH:** `sudo fnmctl setup-code`.
- **Con un monitor:** la pantalla de inicio de sesión de la Pi muestra la dirección y el código.
- **Sin SSH ni monitor:** apaga la Pi, pon la microSD en un ordenador y abre `FNM-SETUP.txt` en la partición `bootfs`.

Al crear tu cuenta, el código deja de valer y el aviso desaparece de la pantalla y de `bootfs`.

## 3. Después

- Actualizar: `sudo fnm-update` (comprueba la firma de cada nueva versión).
- Respaldos, copia en un NAS, HTTPS…: igual que en cualquier otra instalación. Ver el [README](../README.es.md).
- La imagen no cambia nada de seguridad del sistema: mantén Raspberry Pi OS al día con `sudo apt update && sudo apt full-upgrade`.

## Comprobar la imagen

Descarga también el `.img.xz.sig` y [`release-signers`](../deploy/release-signers):

```bash
ssh-keygen -Y verify -f release-signers -I fnm-release -n fnm-release \
  -s fnm-X.Y.Z-raspios-lite-arm64.img.xz.sig < fnm-X.Y.Z-raspios-lite-arm64.img.xz
```

Debe decir `Good "fnm-release" signature`. Dentro de la imagen, `/etc/fnm-image` dice de qué versión de FNM y de qué imagen de Raspberry Pi OS se hizo.

## Construirla

```bash
scripts/build-image.sh --deb dist/frostech-network-monitor_X.Y.Z_arm64.deb
```

Descarga la última imagen oficial de Raspberry Pi OS Lite arm64, comprueba su SHA-256 con el que publica Raspberry Pi, amplía la partición del sistema, instala el paquete dentro con `apt` y añade el aviso del código (`packaging/image`). Necesita Docker en un equipo arm64 (un Mac con Apple Silicon, por ejemplo) o con emulación de arm64. Para una release: `FNM_IMAGE=1 scripts/sign-release.sh vX.Y.Z --upload`, que la construye desde el paquete de la etiqueta y la firma.
