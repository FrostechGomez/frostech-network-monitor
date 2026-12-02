# 09 · Limitaciones técnicas

| Tema | Qué pasa | Cómo lo maneja FNM |
|---|---|---|
| **MAC privadas/rotativas** (iOS, Android, Windows) | El mismo teléfono puede aparecer con otra MAC (por red o periódicamente) → “nuevo dispositivo” | Se detecta el bit *locally administered* y se marca “MAC privada” en la UI y notificaciones. No se deduplican (sería adivinar). Sugerencia: desactivar la MAC privada para tu red doméstica en tus propios dispositivos. |
| **Dispositivos que no responden a ARP** | Algunos dispositivos con firewall estricto o en reposo profundo no responden | Histéresis (N escaneos + X minutos) antes de “no detectado”; reintentos configurables. |
| **VLAN y otros segmentos** | ARP no atraviesa routers | Solo se escanea el segmento de la interfaz elegida. Multi-VLAN: futuro. |
| **IPv6** | ARP es solo IPv4 | Fuera del MVP. Un dispositivo solo-IPv6 no se verá. |
| **Falsos positivos** | Escaneos con pérdida de paquetes | Los escaneos fallidos no cuentan; enfriamiento y detección de fluctuación. |
| **Suplantación de MAC** | Un atacante puede clonar una MAC aprobada | No es detectable con fiabilidad. Se registran respuestas duplicadas y cambios de IP como señales. |
| **Nombres de host** | No todos los dispositivos responden a mDNS/NetBIOS, y el DNS inverso depende del router; los leases solo están si la Pi es el servidor DHCP. Si la LAN usa direcciones públicas, `fnm-names` no puede consultarlas | Varias fuentes con prioridad DHCP > mDNS > NetBIOS > DNS; el nombre editado por el usuario siempre gana. Para direcciones públicas: `sudo systemctl edit fnm-names` → `IPAddressAllow=<CIDR>`. Los nombres son autodeclarados y pueden ser falsos. |
| **Escucha de DHCP** | Solo oye las peticiones que el dispositivo difunde al conectarse o al cambiar de red; las renovaciones van directas al router y no llegan. Un aparato que lleva días conectado no se identifica por DHCP hasta que se reconecte. Con redes Wi-Fi aisladas por cliente o VLAN separadas, la Pi no oye esas peticiones. | Para identificar ya un dispositivo, desconéctalo de la red y vuelve a conectarlo. |
| **DHCP** | Las IP cambian | La identidad es la MAC; las IP van a `ip_history`. |
| **Desconexiones temporales** | Móviles que duermen | Histéresis + opción de notificar presencia solo para dispositivos reconocidos (por defecto, presencia no se notifica). |
| **Aislamiento de clientes Wi-Fi** | Algunos AP filtran tráfico entre clientes | La Pi por cable suele ver a los clientes Wi-Fi; si el AP aísla también el tráfico hacia la LAN cableada, esos dispositivos no se verán. |
| **microSD** | Desgaste por escrituras | WAL + `synchronous=NORMAL`, una transacción por escaneo, heartbeat 1/min, sesiones actualizadas como máximo 1/min, retención y `incremental_vacuum`. |
| **Crecimiento de la BD** | Eventos sin límite | Retención configurable (90 d eventos / 30 d escaneos por defecto). |
| **Límites de memoria en Raspberry Pi OS** | El kernel arranca con `cgroup_disable=memory`: los `MemoryMax` de las unidades systemd **no se aplican** y systemd no informa de la RAM | Los servicios son pequeños (≈ 25–60 MB de RSS en una Pi 5). Para que los límites se apliquen, añade `cgroup_enable=memory` al final de `/boot/firmware/cmdline.txt` y reinicia. `fnmctl bench --live` lee la RAM de `/proc` cuando systemd no la da. |
| **RAM/CPU** | Pi 3B con 1 GB | 4 procesos ligeros (`fnm-names` y `fnm-dhcp` con `Nice=5`), sin ORM, límites de memoria systemd. |
| **Diferencias de hardware** | Pi 3B vs 4/5, interfaces `eth0`/`end0` | Detección automática por ruta por defecto; selector manual. |
| **IPv6 roto** | Redes que anuncian IPv6 sin salida real a internet | Telegram y SMTP prueban IPv4 primero con un tiempo de conexión de 5 s. |
| **Internet para notificaciones** | Telegram/SMTP necesitan salida a internet | Reintentos con backoff; eventos de más de 1 h no se envían (evita avalanchas al volver la conexión); la app sigue funcionando. |
| **Categoría automática** | Las reglas (servicios mDNS, UPnP, nombre, fabricante) son heurísticas y pueden equivocarse | Solo actúan sobre «Sin categoría»; la UI marca «Auto» y el motivo; si la corriges, FNM no vuelve a tocarla. |
| **SSDP/mDNS entre subredes** | El `M-SEARCH` multicast y mDNS no cruzan routers ni VLAN | Igual que el ARP: FNM solo identifica su propio segmento. |
| **Fusión de dispositivos** | La sugerencia se basa en el mismo nombre de host; dos aparatos distintos con un nombre personalizado idéntico que nunca coinciden en línea podrían sugerirse | Nunca se fusiona sin confirmación salvo con `merge_auto` (desactivado); se excluyen nombres genéricos (`iPhone`, `android`…); la fusión no se puede deshacer y queda auditada (`device_merged`). |
| **Home Assistant con TLS autofirmado** | La verificación del certificado falla con un broker de certificado propio | Opción «Verificar el certificado» desactivable (solo en tu LAN), o usar un certificado de una CA reconocida. |
