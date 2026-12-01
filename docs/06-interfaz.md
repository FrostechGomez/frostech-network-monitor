# 06 · Diseño de interfaz

**Identidad “Frost”:** superficies tinta-marino, retícula técnica sutil de fondo, un único acento “hielo” (`#5ee1ff` oscuro / `#0a84b0` claro) y colores de estado reservados (verde detectado/aprobado, ámbar pendiente, rojo sospechoso/error). Tipografía del sistema + monoespaciada para IP/MAC. Logotipo: copo hexagonal / nodo de red.

| Pantalla | Contenido principal |
|---|---|
| Login / Configuración inicial | Tarjeta centrada; selector de idioma; código de un solo uso |
| Overview | 6 indicadores (enlazan a listas filtradas), gráfica de dispositivos detectados por escaneo (24 h/7 d/30 d), barras apiladas de eventos de presencia, estado del motor, acciones rápidas, eventos recientes, distribución por categoría |
| Devices | Búsqueda, filtros en una fila, orden por columna, selección múltiple con acciones de confianza, exportación CSV/JSON, tarjetas en móvil |
| Device details | Selector de confianza, formulario de inventario, selector de icono, notificaciones por dispositivo, identificación (MAC privada explicada), historial de IP, línea de tiempo |
| Pending review | Tarjetas con renombrado rápido + Aprobar/Sospechoso, “Aprobar todos” |
| Activity | Registro de eventos filtrable con paginación por cursor; historial de escaneos |
| Settings | Red y escaneo, Presencia, Notificaciones (Telegram/SMTP con prueba), Datos, Cuenta, Acerca de (limitaciones) |

**Componentes:** `StatTile`, `TrustBadge`, `PresenceDot`, `DeviceIcon`, `EventItem`, `ChartBox` (Chart.js, sin animaciones, se repinta al cambiar el tema), `StateBlock` (carga/error/vacío), `ScannerPill`.

**Gráficas:** una sola escala Y; serie única sin leyenda; series múltiples con leyenda, en orden fijo de paleta validada para daltonismo; tooltips con cruz; rejilla discreta.

**Accesibilidad:** enlace “saltar al contenido”, `aria-sort`, `role=tab/radiogroup/switch`, foco visible, estado nunca solo por color (icono + texto), `prefers-reduced-motion` respetado, contraste AA en ambos temas.

**Rendimiento:** rutas cargadas bajo demanda, sin animaciones de gráficas, refresco cada 15 s pausado cuando la pestaña no es visible; ~120 KB gzip en total.
