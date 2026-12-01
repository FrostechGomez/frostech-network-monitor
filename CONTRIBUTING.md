# Contribuir

¡Gracias por tu interés! FNM es un proyecto educativo: el código debe ser legible para quien está aprendiendo.

## Entorno
```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
FNM_DATA_DIR=.dev-data .venv/bin/fnmctl dev --history-days 7
cd frontend && npm install && npm run dev   # UI con recarga en caliente (proxy a :8080)
```

## Reglas
- **Python 3.11** como mínimo (Raspberry Pi OS Bookworm). El escáner (`fnm/scanner.py` y lo que importa) usa solo la biblioteca estándar.
- Toda consulta SQL parametrizada. Nunca `shell=True`.
- Ninguna dependencia nueva de producción sin justificar su coste en RAM en una Pi 3B.
- La UI no puede cargar recursos externos (CSP lo impide).
- Toda funcionalidad nueva con pruebas. Las pruebas en simulación **no** sustituyen las pruebas en hardware: indícalo en el PR.
- Antes de enviar un PR que toque `frontend/`, ejecuta `npm run build` y confirma los cambios en `fnm/web/static`.
- Commits descriptivos; añade una línea en `CHANGELOG.md` bajo *Unreleased*.

## Qué no aceptamos
Funcionalidades intrusivas: ARP spoofing, desautenticación Wi-Fi, bloqueo de dispositivos, escaneo de puertos agresivo.
