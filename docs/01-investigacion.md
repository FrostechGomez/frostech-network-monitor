# 01 · Investigación y viabilidad

> Estado: borrador v0.1 · Fecha: 2026-12-01

## 1. ¿Es viable en una Raspberry Pi 3B (1 GB)?

| Recurso | Presupuesto FNM | Justificación |
|---|---|---|
| RAM servicio web (FastAPI + Uvicorn, 1 worker) | ~45–70 MB | Un único proceso, sin ORM, sin uvloop/httptools obligatorios. |
| RAM servicio de escaneo | ~15–25 MB | Solo biblioteca estándar de Python; **no importa FastAPI**. |
| CPU por escaneo /24 | < 2 s de arp-scan, picos breves | arp-scan es C nativo; el análisis de resultados es O(n). |
| Escrituras en microSD | Solo cuando hay cambios + 1 fila por escaneo | SQLite en modo WAL, `synchronous=NORMAL`, una transacción por escaneo. |
| Almacenamiento | < 50 MB con retención por defecto | Retención configurable de eventos (90 d) y escaneos (30 d). |

**Conclusión:** viable. El cuello de botella real es la escritura en la microSD, no la CPU. Estas cifras son estimaciones de diseño y deben **medirse en hardware real** (ver `07-criterios-aceptacion.md`, sección Rendimiento) antes de publicar requisitos definitivos.

## 2. arp-scan

- Paquete `arp-scan` en Debian/Raspberry Pi OS (Bookworm incluye 1.10.x).
- Necesita sockets *raw* → requiere `CAP_NET_RAW`. No necesita root completo.
- Flags usados: `--interface=<if> --plain --retry=N --timeout=MS <cidr>`.
  - `--plain` produce `IP<TAB>MAC<TAB>Fabricante` sin cabeceras (fácil de analizar de forma robusta).
  - Puede devolver duplicados (`(DUP: n)`) cuando dos MAC responden por la misma IP, o una MAC responde varias veces. FNM los conserva como señal (posible conflicto IP o suplantación).
- Solo IPv4 y solo el segmento L2 local (ARP no cruza routers).

## 3. Proyectos de referencia (solo enfoque; no se ha copiado código)

| Proyecto | Licencia | Enfoque | Lecciones para FNM |
|---|---|---|---|
| **NetAlertX** (antes Pi.Alert) | GPL-3.0 | Muy completo: múltiples métodos de descubrimiento (arp-scan, Pi-hole, DHCP leases, nmap), sistema de plugins, muchas integraciones. PHP + Python, normalmente en Docker. | Potente, pero pesado y con mucha superficie para una Pi 3 de 1 GB. FNM se enfoca en una sola técnica bien hecha, menos dependencias y separación de privilegios explícita. |
| **WatchYourLAN** | MIT | Escáner ligero en Go con arp-scan, interfaz web simple, notificaciones vía Shoutrrr, historial. Distribuido en Docker/binario. | Demuestra que arp-scan + SQLite + UI simple es suficiente. FNM añade gestión de confianza, acciones interactivas en Telegram, línea base y anti-fluctuación documentados. |

Como NetAlertX es GPL-3.0, **no se reutiliza su código** en FNM (MIT). Se tomaron solo ideas de alto nivel.

## 4. Decisiones de stack

| Propuesta original | Decisión | Motivo |
|---|---|---|
| Python + FastAPI | ✅ Se mantiene | Validación con Pydantic, OpenAPI gratis, buen rendimiento con 1 worker. |
| SQLite | ✅ Con `sqlite3` de la stdlib, sin ORM | Menos RAM, menos dependencias, consultas parametrizadas explícitas. |
| Vue.js + Tailwind + Chart.js | ✅ Compilado con Vite **antes** de publicar | Node.js solo en desarrollo; la Pi sirve archivos estáticos. |
| Hash de contraseñas | `hashlib.scrypt` (stdlib) | Función de derivación con dureza de memoria, recomendada por OWASP; evita compilar `argon2` en ARM. |
| Telegram Bot API | Long polling (`getUpdates`) con `urllib` | No requiere exponer la Pi a internet (los webhooks sí). |
| SMTP | `smtplib` de la stdlib | Sin dependencias. |
| systemd | Dos unidades: `fnm-web` y `fnm-scanner` | Separación de privilegios real. |

Dependencias de producción en total: `fastapi`, `uvicorn`, (y transitivas `pydantic`, `starlette`, `anyio`, `h11`). Todas tienen *wheels* para `aarch64`.

## 5. Riesgos identificados

- **MAC aleatorias** (iOS/Android/Windows): un mismo teléfono aparece como "nuevo" en cada red/rotación. FNM detecta el bit *locally administered* y lo marca en la UI; no puede deduplicarlas de forma fiable.
- **Aislamiento de clientes Wi-Fi**: si el AP aísla clientes, la Pi (por cable) normalmente sí ve los dispositivos Wi-Fi a través del AP, pero algunos routers filtran ARP entre segmentos.
- **Dispositivos que duermen** (móviles con pantalla apagada) responden a ARP de forma intermitente → requiere histéresis.
- **Dependencia de internet** para Telegram y la mayoría de SMTP: si no hay internet, las notificaciones se reintentan y finalmente se descartan; el inventario sigue funcionando.
