# 10 · Rendimiento en Raspberry Pi 3B, 4 y 5

Objetivo del hito 0.3: publicar cifras **reproducibles** de lo que cuesta FNM en cada modelo de Raspberry Pi soportado, medidas con el mismo comando y la misma metodología, para que cualquiera pueda repetirlas y compararlas.

## Qué se mide

| Métrica | Cómo | Modo |
|---|---|---|
| Duración del escaneo ARP (p50/p95/máx.) | `scan_runs.duration_ms` de las últimas 24 h (incluye `arp-scan` + motor de presencia) | `--live` |
| Coste del motor de presencia por escaneo | `engine.apply_scan` cronometrado sobre N dispositivos sintéticos (tiempo real y CPU) | sintético |
| Latencia de la API | `/overview`, `/devices`, `/changes`, `/stats/activity?range=30d`, exportación CSV, a través de toda la pila ASGI (middleware incluido) | sintético |
| CPU de los servicios | Δ `CPUUsageNSec` de systemd en una ventana (por defecto 60 s) → % de un núcleo | `--live` |
| RAM de los servicios | `MemoryCurrent` y `MemoryPeak` de systemd (`fnm-scanner`, `fnm-web`, `fnm-names`). En Raspberry Pi OS el controlador de memoria de cgroups viene desactivado (`cgroup_disable=memory`); entonces se usa el RSS y el pico (`VmHWM`) del proceso principal en `/proc` (`memory_source: "proc"`) | `--live` |
| Tamaño de la base de datos | `fnm.db` + WAL tras `prune` y `wal_checkpoint` | ambos |
| Ciclo del servicio de nombres | `resolver_state.last_run_ms` | `--live` |

El **modo sintético** crea una base de datos desechable en `<data_dir>/bench-tmp` (en la misma tarjeta/SSD que la real, para medir el almacenamiento de verdad) con N dispositivos **sintéticos** (MAC `02:fb:…` administradas localmente, IP `10.200.0.0/16`), 30 días de historial a ritmo realista (un escaneo cada 300 s, ~4 eventos de presencia por dispositivo y día, cambios de IP ocasionales, ⅔ con nombre de host) y la borra al terminar. No usa la red ni toca el inventario real, así que se puede ejecutar con los servicios en marcha.

El **modo `--live`** solo lee: abre `fnm.db` en modo de solo lectura y consulta a systemd.

## Equipos y condiciones

| | Pi 3B | Pi 4 | Pi 5 |
|---|---|---|---|
| RAM | 1 GB | 2 GB o 4 GB (anotar) | 4 GB u 8 GB (anotar) |
| Sistema | Raspberry Pi OS Lite **64 bits**, actualizado el mismo día | igual | igual |
| Almacenamiento | microSD A1/A2 de 32 GB (misma marca y modelo en las tres) | igual | igual; opcional repetir con SSD NVMe |
| Red | Ethernet por cable al mismo switch, misma LAN y mismo /24 | igual | igual |
| Alimentación y refrigeración | fuente oficial; disipador | fuente oficial; disipador | fuente oficial 27 W; ventilador activo |

Antes de medir: el informe incluye la temperatura de la CPU (`temp_c`) y la alarma de subtensión (`undervoltage`), leídas de sysfs. Como `fnmctl` se ejecuta como el usuario `fnm`, que no puede abrir `/dev/vcio`, comprueba además a mano `vcgencmd get_throttled`: si no es `0x0`, o si `undervoltage` es `true`, la medición **no es válida** (falta de corriente o temperatura); corrige y repite.

## Procedimiento

1. Instala la versión a medir (`sudo ./install.sh` o `sudo ./update.sh`) y reinicia la Pi.
2. Espera 10 minutos sin tocarla (arranque, `apt`, indexado).
3. **Sintético**, tres veces seguidas; se publica la mediana de las tres:
   ```bash
   sudo fnmctl bench -o /tmp/fnm-bench-synthetic-1.json
   ```
   Por defecto mide 50, 250 y 1000 dispositivos (`--devices 50,250,1000`), 30 días de historial (`--days 30`) y 30 escaneos cronometrados (`--scans 30`).
4. **Real**: deja FNM funcionando al menos 24 h en tu red con los ajustes por defecto (escaneo cada 300 s, nombres activados) y después:
   ```bash
   sudo fnmctl bench --live --window 300 -o /tmp/fnm-bench-live.json
   ```
   Anota cuántos dispositivos tiene tu red (aparece en el informe) y el tamaño del segmento (`/24` normalmente).
5. Copia los JSON fuera de la Pi: `scp <usuario>@<ip>:/tmp/fnm-bench-*.json .` (se escriben con permisos 0644; no contienen secretos).

En desarrollo (sin Pi) el mismo comando funciona con `FNM_DATA_DIR=.dev-data .venv/bin/fnmctl bench`, útil para detectar regresiones entre versiones, pero **esas cifras no se publican** como resultados de hardware.

## Cómo publicar los resultados

1. Guarda cada informe en `docs/benchmarks/` con el nombre `AAAA-MM-DD_<modelo>_<ram>_<almacenamiento>_<modo>.json`, por ejemplo `2026-12-15_pi4_4gb_sd_synthetic.json`. No edites el JSON: es la evidencia.
2. Añade una fila por modelo a las tablas de abajo con la versión de FNM y el enlace al JSON. Para el sintético, usa la mediana de las tres ejecuciones.
3. Abre un pull request titulado `bench: Raspberry Pi <modelo> (<versión>)`. En la descripción, indica cualquier desviación de las condiciones (otra tarjeta, Wi-Fi, otra fuente).
4. Cuando estén los tres modelos, se marca el punto en `docs/08-roadmap.md` y se resume en el README («Requisitos»).

## Resultados

### Sintético (mediana de 3 ejecuciones)

| Modelo | FNM | Dispositivos | `apply_scan` p50 / p95 | CPU por escaneo | `/overview` p50 | `/devices` p50 | `/changes` p50 | BD (30 días) | Informe |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Pi 3B | — | 50 / 250 / 1000 | pendiente | | | | | | |
| Pi 4 | — | 50 / 250 / 1000 | pendiente | | | | | | |
| Pi 5 | — | 50 / 250 / 1000 | pendiente | | | | | | |

### Real (24 h en una red doméstica)

| Modelo | FNM | Dispositivos | Escaneo p50 / p95 | CPU scanner / web / names | RAM pico scanner / web / names | BD | Informe |
|---|---|---:|---:|---:|---:|---:|---|
| Pi 3B | — | | pendiente | | | | |
| Pi 4 | — | | pendiente | | | | |
| Pi 5 | — | | pendiente | | | | |

## Objetivos propuestos

Referencia para decidir si una versión empeora el rendimiento (se revisarán con las primeras cifras reales):

- Pi 3B con 1000 dispositivos: `apply_scan` p95 < 1 s y `/overview` p50 < 300 ms.
- Ningún servicio cerca de su `MemoryMax` (scanner 120 MB, web 220 MB, names 80 MB).
- Base de datos < 50 MB con 1000 dispositivos y la retención por defecto.
- El servicio de nombres no cambia la duración del escaneo ARP (comparar `--live` con nombres activados y desactivados).
