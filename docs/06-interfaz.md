# 06 · Diseño de interfaz

Un panel de instrumentos sobrio para la red de casa. **Cada pantalla responde a una sola pregunta**, y cada bloque está en ella porque ayuda a responderla. Lo que no ayuda se mueve a la pantalla que sí la responde.

## Pantallas

| Pantalla | Pregunta | Qué muestra, en este orden |
|---|---|---|
| Resumen | ¿Está todo bien en mi red ahora? | Franja de estado (conectados ahora, pendientes, aprobados, sospechosos; cada cifra abre su lista) · «Desde tu última visita» · «Últimos movimientos» (solo llegadas, salidas y cambios de IP) · «Pendientes de identificar» (los cinco más claros) · una gráfica: aparatos conectados por escaneo (24 h / 7 d / 30 d) |
| Dispositivos | ¿Qué hay en mi red? | Búsqueda y filtros en una fila (la categoría muestra cuántos hay), tabla ordenable, selección múltiple con acciones de confianza, exportación CSV/JSON; lista en móvil |
| Ficha de aparato | ¿Qué es y qué hago con él? | Cabecera con «Tu decisión» (Pendiente / Aprobado / Sospechoso) · «Qué sabemos» (cada dato una vez) · «Editar» (el selector de iconos se abre con un botón) · historial de conexiones · historial de eventos · columna lateral «Pistas técnicas» (servicios, nombres, router, DHCP, IP anteriores, otras MAC) |
| Identificar | ¿Qué aparatos tengo que reconocer? | «Sé lo que son» y «Necesito tu ayuda»; una fila por aparato con lo que FNM cree, su seguridad y los botones; las pistas se abren con «Ver pistas»; «Aprobar los seguros» y «Buscar desconectando» |
| Actividad | ¿Qué pasó y cuándo? | Gráfica de llegadas y salidas · registro agrupado por día con filtro «Aparatos / Sistema / Todo» (por defecto, aparatos) · pestaña de escaneos |
| Ajustes | ¿Cómo quiero que funcione? | Menú en tres grupos: **Avisos** (Notificaciones, Presencia), **Conexiones** (Home Assistant, Router, Identificación), **Sistema** (Red y escaneo, Respaldos, Datos, Cuenta, Acerca de). Cada sección empieza con una frase que dice para qué sirve. En móvil el menú es un desplegable |
| Iniciar sesión / Configuración inicial | — | Formulario en una columna; idioma en la cabecera |

El estado del motor de escaneo vive solo al pie del menú lateral y enlaza a Ajustes.

## Sistema de diseño (`frontend/src/style.css`)

- **Tipografía:** Inter (variable, latín y latín extendido, ~130 KB) incluida en la app y servida por la propia Pi; la monoespaciada del sistema solo para IP, MAC, CIDR y versiones. Escala fija con utilidades: `t-page` 24 · `t-figure` 30 · `t-section` 16 · `t-card` 14 · texto 14 · `t-meta` 13 · `t-label` 12.
- **Espacios:** 4 · 8 · 12 · 16 · 24 · 32 · 48. Secciones separadas 32–40 px; 16–20 dentro de una tarjeta.
- **Color:** neutros fríos «glaciar» y un único acento petróleo (`#0a6c82` claro / `#5ec3d6` oscuro) para enlaces, lo seleccionado, el foco y la gráfica de una serie. Los botones principales son de tinta. Verde, ámbar, rojo y gris solo indican estado y siempre van con una palabra.
- **Iconos:** Lucide de línea, con moderación: menú principal, tipo de aparato y uno por aviso importante. Nunca en botones normales, títulos, filas de eventos ni en el menú de Ajustes.
- **Estado:** `StatusGlyph` cambia de forma además de color (círculo = presente/aprobado, aro = ausente, cuadrado = pendiente/revisar, rombo = problema).
- **Piezas:** `PageHeader` (título, una frase, como mucho dos acciones), `SectionBlock` (título, por qué, contenido; sin tarjeta si no hace falta), `.panel` (tarjeta: solo para datos que se leen juntos), `.rows` / `.row-in` (listas), `.table-x`, `.seg` (control segmentado), `.pill`, `.notice`, `StateBlock` (carga/error/vacío).

## Gráficas

Una sola escala Y; serie única sin leyenda; series múltiples con leyenda, en orden fijo de paleta validada para daltonismo; tooltips con cruz; rejilla discreta; sin animaciones.

## Accesibilidad

Enlace «saltar al contenido», `aria-sort`, `role=tab/radiogroup/switch`, foco visible, estado nunca solo por color (forma + texto), `prefers-reduced-motion` respetado, contraste AA en ambos temas, los dos idiomas completos.

## Rendimiento

Rutas cargadas bajo demanda, sin animaciones de gráficas, refresco cada 15 s pausado cuando la pestaña no es visible.
