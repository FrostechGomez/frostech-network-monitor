# Releases firmadas

Desde la 0.7, cada release de FNM va firmada y `sudo fnm-update` solo instala una cuya firma sea válida. Antes, la única garantía era que la descarga venía de GitHub por HTTPS. Si alguien entrara en la cuenta de GitHub del proyecto, podría publicar una versión con su propio código y todas las Pi la instalarían como root. Con la firma no basta con eso: también necesitaría la clave privada de firma, que está en el ordenador de quien publica, cifrada con una frase de contraseña, y nunca en GitHub.

## Qué se firma y cómo se comprueba

- **El manifiesto, no el archivo.** GitHub genera el `.tar.gz` de cada etiqueta y no promete que mantenga siempre los mismos bytes. Por eso se firma `fnm-X.Y.Z.manifest`, que tiene la versión y el SHA-256 de cada archivo de la release. Va como adjunto de la release, junto con su firma `fnm-X.Y.Z.manifest.sig`.
- **Firma de OpenSSH** (`ssh-keygen -Y sign`, clave Ed25519, espacio de nombres `fnm-release`). La Pi la comprueba con `ssh-keygen`, que ya trae el sistema, así que no hace falta instalar nada más.
- **Al actualizar,** `fnm-update`:
  1. descarga el archivo de la etiqueta, lo comprueba y lo extrae en una carpeta temporal;
  2. comprueba la firma del manifiesto con las claves de `/usr/local/lib/fnm/release-signers`;
  3. comprueba que los archivos extraídos son **exactamente** los del manifiesto: ni uno más, ni uno menos, ni uno distinto;
  4. solo entonces ejecuta su `update.sh`.

  Si algo falla, no instala nada.
- **Los paquetes `.deb` y la imagen de microSD se firman enteros** (`frostech-network-monitor_X.Y.Z_ARCH.deb.sig`), porque son archivos que construye y sube quien publica y no cambian. Si FNM se instaló con el paquete, `fnm-update` descarga el `.deb`, comprueba su firma y que dentro diga `frostech-network-monitor`, esa versión y esa arquitectura, y solo entonces lo instala con `apt`. Ver [el paquete .deb](15-paquete-deb.md).
- **La clave y el código que comprueban son los ya instalados,** nunca los que vienen en la descarga. Una release no puede traer su propia clave para darse por buena.
- **El manifiesto incluye la versión,** así que una release antigua firmada no sirve para hacerse pasar por una nueva.

## Releases sin firma

Las releases anteriores a la 0.7.0 no están firmadas. `fnm-update` se niega a instalarlas salvo que se le pida expresamente:

```bash
sudo fnm-update --version v0.6.0 --allow-unsigned
```

**El paso de la 0.6.0 a la 0.7.0 no se comprueba.** Lo hace el `fnm-update` de la 0.6.0, que aún no sabe de firmas. Desde la 0.7.0 en adelante, todas se comprueban.

## Publicar una release (quien mantiene FNM)

Una sola vez, crea la clave de firma en tu ordenador, con una frase de contraseña:

```bash
ssh-keygen -t ed25519 -C fnm-release -f ~/.ssh/fnm-release
```

- **Guarda una copia** de `~/.ssh/fnm-release` y de su frase en un lugar seguro, fuera del ordenador (por ejemplo, un gestor de contraseñas). Si se pierde, ver más abajo.
- Añade la clave pública a `deploy/release-signers` así: `fnm-release namespaces="fnm-release"` seguido del contenido de `~/.ssh/fnm-release.pub`.

Para cada versión:

1. Sube la versión, actualiza el CHANGELOG y fusiona en `main`.
2. Crea la etiqueta y súbela:
   ```bash
   git tag -a vX.Y.Z -m "FNM X.Y.Z" && git push origin vX.Y.Z
   ```
3. Crea la release **como borrador**. `fnm-update` no ve los borradores.
   ```bash
   gh release create vX.Y.Z --verify-tag --draft --notes-file notas.md
   ```
4. Firma y adjunta el manifiesto y los paquetes. Necesita Docker en un Mac y pide la frase de la clave tres veces: el manifiesto y los dos `.deb`.
   ```bash
   scripts/sign-release.sh vX.Y.Z --upload
   ```
   El script descarga el mismo archivo que descargará la Pi, lo comprueba, escribe el manifiesto, lo firma y comprueba la firma con `deploy/release-signers` igual que haría una Pi. Después construye los `.deb` (arm64 y amd64) **a partir de ese mismo código ya comprobado**, los firma y comprueba cada firma igual que `fnm-update`. Con `FNM_NO_DEB=1` se salta los paquetes.
   Para una versión con imagen de microSD, `FNM_IMAGE=1 scripts/sign-release.sh vX.Y.Z --upload`: construye también la imagen desde el paquete arm64 recién hecho (unos 6 minutos y 600 MB más que subir), la firma y comprueba la firma. Pide la frase una cuarta vez.
5. Publica el borrador:
   ```bash
   gh release edit vX.Y.Z --draft=false
   ```

## Cambiar la clave

1. Crea la nueva clave y añádela a `deploy/release-signers` **sin quitar la antigua**.
2. Publica una release **firmada con la antigua**. Al instalarla, cada Pi recibe la lista con las dos claves.
3. Desde la siguiente, firma con la nueva. Quita la antigua de la lista en una release posterior.

**Si la clave se pierde o alguien la roba,** las Pi no pueden aceptar una clave nueva por sí solas, y así tiene que ser. Hay que actualizar cada Pi a mano una vez desde el código (`git pull && sudo ./update.sh` en la carpeta de FNM), que instala la nueva lista de claves. Si la clave fue robada, avisa en el repositorio y no publiques nada con ella.

## Qué no cubre

- **La imagen Docker** (GHCR) todavía no va firmada. Se actualiza con `docker compose pull`, que confía en GHCR y en la cuenta del proyecto.
- **Instalar con `git clone` y `./install.sh`, o actualizar con `./update.sh`,** instala el código de esa carpeta tal como está, sin comprobar ninguna firma.
