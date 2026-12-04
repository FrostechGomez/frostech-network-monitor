# 06 · Diseño de interfaz

Un panel de instrumentos sobrio para la red de casa. **Cada pantalla responde a una sola pregunta**, y cada bloque está en ella porque ayuda a responderla. Lo que no ayuda se mueve a la pantalla que sí la responde.

## Pantallas

| Pantalla | Pregunta | Qué muestra, en este orden |
|---|---|---|
| Resumen | ¿Está todo bien en mi red ahora? | Una frase de estado con una sola acción («20 aparatos esperan que los revises» → **Revisar ahora**, o «Todo en orden») y debajo las cuatro cifras (conectados, por revisar, reconocidos, no reconocidos; cada una abre su lista) · «Desde tu última visita» · «Últimos movimientos» · «Por revisar» (los cinco más claros) · una gráfica: aparatos conectados por escaneo |
| Dispositivos | ¿Qué hay en mi red? | Búsqueda (también por IP o MAC) y filtros en una fila, tabla ordenable sin columna MAC (la IP solo en pantallas anchas), selección múltiple, exportación CSV/JSON; lista en móvil |
| Ficha de aparato | ¿Qué es y qué hago con él? | Tres capas: cabecera con «¿Lo reconoces?» · «Qué sabemos» y «Editar» (nombre, propietario, categoría, icono; avisos, Home Assistant, notas, fusionar y eliminar plegados en «Más opciones») · historiales · columna «Datos técnicos» (IP, MAC, nombre de red, fabricante completo, servicios, nombres, router, DHCP) |
| Identificar | ¿Qué aparatos tengo que reconocer? | **Revisar uno a uno**: una tarjeta por aparato con «¿Reconoces este aparato?» y tres respuestas (Sí, es mío · No lo reconozco · Después). También la lista en dos grupos, «Sé lo que son» y «Necesito tu ayuda», con «Es mío / No lo reconozco», «Ponerle nombre» plegado, «Marcar como míos los casi seguros» y «Buscar desconectando» |
| Actividad | ¿Qué pasó y cuándo? | Gráfica de llegadas y salidas · registro agrupado por día con filtro «Aparatos / Sistema / Todo» (por defecto, aparatos); tres o más idas y venidas de un aparato en un día se juntan en una línea («Entró y salió 7 veces») · pestaña de escaneos |
| Ajustes | ¿Cómo quiero que funcione? | **Lo habitual** (Notificaciones, Presencia, Respaldos, Cuenta), **Avanzado** (Identificación, Red y escaneo, Router, Home Assistant, Datos) y **Acerca de**. Cada sección dice para qué sirve. Los errores se explican en palabras con el detalle técnico plegado, y un canal activado al que le falta algo lo dice. En móvil el menú es un desplegable |
| Iniciar sesión / Configuración inicial | — | Formulario en una columna; idioma en la cabecera |

El estado del motor de escaneo vive solo al pie del menú lateral y enlaza a Ajustes.

## Lenguaje

- **Hablar como quien usa la app.** «¿Lo reconoces?» con «Es mío / No lo reconozco», no «Aprobar / Sospechoso». Los estados son *Por revisar*, *Reconocido* y *No reconocido*; la seguridad de una suposición, *Casi seguro*, *Probable* y *Poca información*.
- **Nombres que se reconocen.** Un aparato sin nombre propio se llama por lo que parece y su marca corta («Cámara Dahua», en inglés «Dahua camera»), no por el nombre legal del fabricante. Las reglas y la lista de marcas están en `fnm/brands.json`, que leen la web (`frontend/src/lib/brands.js`) y los avisos (`fnm/brands.py`). Un nombre de red que parece un número de serie (seis cifras o más) cede ante ese nombre.
- **Lo técnico, un clic más abajo.** IP, MAC y nombre de red no aparecen en Resumen, Identificar ni Actividad; están en «Datos técnicos» de la ficha y en «Ver pistas».
- **Errores con salida.** Qué pasó y qué probar, sin códigos; el mensaje original queda en «Detalle técnico» (`ProblemNote`).

Las fuentes de estas decisiones (Nielsen Norman Group, GOV.UK Design System, pautas de ajustes de Android, WCAG 2.2, y cómo lo hacen eero, TP-Link Deco, Google Home, Firewalla y Pi-hole) están resumidas en la PR que las introdujo.

## Sistema de diseño (`frontend/src/style.css`)

- **Tipografía:** Inter (variable, latín y latín extendido, ~130 KB) incluida en la app y servida por la propia Pi; la monoespaciada del sistema solo para IP, MAC, CIDR y versiones. Escala fija con utilidades: `t-page` 24 · `t-figure` 30 · `t-section` 16 · `t-card` 14 · texto 14 · `t-meta` 13 · `t-label` 12.
- **Espacios:** 4 · 8 · 12 · 16 · 24 · 32 · 48. Secciones separadas 32–40 px; 16–20 dentro de una tarjeta.
- **Color:** neutros fríos «glaciar» y un único acento petróleo (`#0a6c82` claro / `#5ec3d6` oscuro) para enlaces, lo seleccionado, el foco y la gráfica de una serie. Los botones principales son de tinta. Verde, ámbar, rojo y gris solo indican estado y siempre van con una palabra.
- **Iconos:** Lucide de línea, con moderación: menú principal, tipo de aparato y uno por aviso importante. Nunca en botones normales, títulos, filas de eventos ni en el menú de Ajustes.
- **Estado:** `StatusGlyph` cambia de forma además de color (círculo = presente/reconocido, aro = ausente, cuadrado = por revisar, rombo = problema).
- **Piezas:** `PageHeader` (título, una frase, como mucho dos acciones), `SectionBlock` (título, por qué, contenido; sin tarjeta si no hace falta), `.panel` (tarjeta: solo para datos que se leen juntos), `.rows` / `.row-in` (listas), `.table-x`, `.seg` (control segmentado), `.pill`, `.notice`, `StateBlock` (carga/error/vacío).

## Gráficas

Una sola escala Y; serie única sin leyenda; series múltiples con leyenda, en orden fijo de paleta validada para daltonismo; tooltips con cruz; rejilla discreta; sin animaciones.

## Accesibilidad

Enlace «saltar al contenido», `aria-sort`, `role=tab/radiogroup/switch`, foco visible, estado nunca solo por color (forma + texto), `prefers-reduced-motion` respetado, contraste AA en ambos temas, los dos idiomas completos.

## Rendimiento

Rutas cargadas bajo demanda, sin animaciones de gráficas, refresco cada 15 s pausado cuando la pestaña no es visible.
