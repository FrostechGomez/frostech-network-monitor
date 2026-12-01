import { reactive } from 'vue'

const messages = {
  es: {
    app: { name: 'Network Monitor', brand: 'Frostech', simulation: 'Modo simulación — todos los dispositivos y datos son ficticios.' },
    nav: { overview: 'Resumen', devices: 'Dispositivos', pending: 'Pendientes', activity: 'Actividad', settings: 'Ajustes', logout: 'Cerrar sesión', theme: 'Cambiar tema', language: 'English', menu: 'Menú' },
    common: {
      save: 'Guardar', saved: 'Guardado', cancel: 'Cancelar', delete: 'Eliminar', edit: 'Editar', loading: 'Cargando…', retry: 'Reintentar',
      never: 'nunca', search: 'Buscar', all: 'Todos', any: 'Cualquiera', yes: 'Sí', no: 'No', close: 'Cerrar', export: 'Exportar',
      refresh: 'Actualizar', apply: 'Aplicar', test: 'Probar', configured: 'Configurado', not_configured: 'Sin configurar', optional: 'opcional',
      empty: 'Sin datos todavía.', select_all: 'Seleccionar todo', selected: '{n} seleccionados', view_all: 'Ver todo', load_more: 'Cargar más',
    },
    trust: { pending: 'Pendiente', approved: 'Aprobado', suspicious: 'Sospechoso' },
    presence: { online: 'Detectado', offline: 'No detectado', unknown: 'Desconocido' },
    scanner: {
      title: 'Motor de escaneo', idle: 'En espera', scanning: 'Escaneando…', error: 'Error', starting: 'Iniciando', stopped: 'Detenido',
      offline: 'Sin respuesta', scan_now: 'Escanear ahora', queued: 'Escaneo solicitado', last_ok: 'Último escaneo correcto',
      next: 'Próximo escaneo', network: 'Red', scans_24h: 'Escaneos 24 h', dead: 'El servicio de escaneo no responde. Revisa «sudo systemctl status fnm-scanner».',
    },
    overview: {
      title: 'Resumen', subtitle: 'Estado de tu red local según el último escaneo ARP.',
      total: 'Registrados', online: 'Detectados ahora', offline: 'No detectados', approved: 'Reconocidos', pending: 'Pendientes', suspicious: 'Sospechosos',
      new_24h: '{n} nuevos en 24 h', seen_24h: '{n} vistos en 24 h', random: '{n} con MAC privada',
      activity: 'Dispositivos detectados por escaneo', events_chart: 'Eventos de presencia', categories: 'Por categoría', recent: 'Eventos recientes',
      quick: 'Acciones rápidas', of_total: 'de {n} registrados', presence: 'Presencia', trust: 'Clasificación', network_now: 'Red ahora', review: 'Revisar pendientes', export_csv: 'Exportar inventario', settings: 'Configurar red',
      avg: 'Promedio por intervalo', no_scans: 'Todavía no hay escaneos en este periodo.',
    },
    changes: {
      title: 'Desde tu última visita', since: 'Última visita: {when}', none: 'Sin cambios desde tu última visita.', ack: 'Marcar como revisado',
      new: 'Nuevos', gone: 'Desaparecidos', ip_changed: 'Cambios de IP', reclassified: 'Reclasificados',
      times: '{n} cambios', deleted: 'Eliminado del inventario', more: 'Ver {n} más', less: 'Ver menos', capped: 'Se muestran {n} de {total}.',
      truncated: 'Tu última visita es anterior a la retención de eventos: solo se muestran los cambios que aún se conservan.',
    },
    range: { '24h': '24 h', '7d': '7 días', '30d': '30 días' },
    names: { dhcp: 'DHCP', mdns: 'mDNS', netbios: 'NetBIOS', dns: 'DNS inverso' },
    devices: {
      title: 'Dispositivos', subtitle: 'Inventario de todo lo que ha respondido a ARP en tu red.', unnamed: 'Sin nombre',
      name: 'Nombre', ip: 'IP', mac: 'MAC', vendor: 'Fabricante', category: 'Categoría', owner: 'Propietario', trust: 'Confianza',
      presence: 'Presencia', last_seen: 'Última detección', first_seen: 'Primera detección', notes: 'Observaciones', icon: 'Icono',
      random_mac: 'MAC privada', random_mac_hint: 'Dirección MAC aleatoria/privada (bit «localmente administrada»). Puede cambiar con el tiempo y aparecer como un dispositivo nuevo.',
      filter_trust: 'Confianza', filter_presence: 'Presencia', filter_category: 'Categoría', only_random: 'Solo MAC privadas',
      none: 'No hay dispositivos que coincidan con los filtros.', none_yet: 'Aún no se ha descubierto ningún dispositivo. Ejecuta un escaneo.',
      approve: 'Aprobar', suspicious: 'Marcar sospechoso', reset_trust: 'Volver a pendiente', count: '{n} dispositivos',
      clear: 'Limpiar filtros',
      hostname: 'Nombre de host', search_hint: 'Buscar · nombre, host, IP, MAC, fabricante…',
    },
    detail: {
      back: 'Volver', info: 'Identificación', edit: 'Inventario', ip_history: 'Historial de IP', timeline: 'Historial de eventos',
      notify: 'Notificaciones', notify_default: 'Según ajustes globales', notify_all: 'Notificar todo', notify_none: 'Silenciar',
      delete_confirm: '¿Eliminar este dispositivo del inventario? Si vuelve a responder se detectará como nuevo.', not_found: 'Dispositivo no encontrado.',
      trust_note: 'La clasificación es administrativa: no bloquea ni permite el acceso real a la red.',
      names: 'Nombres descubiertos', names_none: 'Todavía no se ha descubierto ningún nombre para este dispositivo.', names_seen: 'Visto {when}',
    },
    pending: {
      title: 'Pendientes de revisión', subtitle: 'Dispositivos que todavía no has clasificado.', empty: 'Todo revisado. No hay dispositivos pendientes.',
      approve_all: 'Aprobar todos', confirm_all: '¿Aprobar los {n} dispositivos pendientes?', rename: 'Nombre (opcional)',
    },
    activity: {
      title: 'Actividad', subtitle: 'Registro de eventos y escaneos.', events: 'Eventos', scans: 'Escaneos', type: 'Tipo', severity: 'Severidad',
      started: 'Inicio', status: 'Estado', found: 'Encontrados', new: 'Nuevos', duration: 'Duración', trigger: 'Origen', schedule: 'Programado', manual: 'Manual',
    },
    event: {
      device_new: 'Nuevo dispositivo', device_offline: 'Dejó de detectarse', device_returned: 'Detectado de nuevo', ip_changed: 'Cambio de IP',
      trust_changed: 'Cambio de clasificación', device_updated: 'Datos editados', device_deleted: 'Dispositivo eliminado', scan_error: 'Error de escaneo',
      scan_recovered: 'Escaneo recuperado', service_started: 'Servicio iniciado', service_stopped: 'Servicio detenido', baseline_completed: 'Línea base creada',
      baseline_device: 'Registrado en línea base', baseline_reset: 'Línea base reiniciada', settings_changed: 'Ajustes modificados', secret_changed: 'Credencial modificada',
      login: 'Inicio de sesión', login_failed: 'Inicio de sesión fallido', setup_completed: 'Configuración inicial', password_changed: 'Contraseña cambiada',
      password_reset_cli: 'Contraseña restablecida (CLI)', duplicate_reply: 'Respuesta ARP duplicada', hostname_changed: 'Cambio de nombre de host',
    },
    settings: {
      names: 'Nombres de host', names_enabled: 'Descubrir nombres de host',
      names_hint: 'Un servicio aparte (fnm-names) pregunta su nombre a cada dispositivo detectado. Solo usa tráfico de tu red local, nunca internet, y no retrasa el escaneo ARP.',
      names_sources: 'Fuentes', names_src_dhcp: 'Fichero de concesiones del servidor DHCP, si es esta misma máquina (dnsmasq, Pi-hole, ISC, Kea).',
      names_src_mdns: 'Bonjour/Avahi: Apple, Android, impresoras, altavoces y Linux.', names_src_netbios: 'Equipos Windows, Samba y muchos NAS.',
      names_src_dns: 'Consulta inversa al DNS de tu red; muchos routers registran el nombre que envía el dispositivo.',
      names_dhcp_missing: 'Sin configurar: indica la ruta en «[names] dhcp_leases» de /etc/fnm/fnm.toml.',
      names_refresh: 'Volver a consultar cada (horas)', names_service: 'Servicio de nombres', names_named: 'Dispositivos con nombre', names_last_run: 'Última consulta',
      names_refresh_now: 'Volver a buscar ahora', names_queued: 'Se volverán a consultar todos los dispositivos en el próximo ciclo.',
      names_state_idle: 'En espera', names_state_resolving: 'Consultando…', names_state_disabled: 'Desactivado', names_state_error: 'Error',
      names_state_starting: 'Iniciando', names_state_stopped: 'Detenido', names_state_offline: 'Sin respuesta',
      title: 'Ajustes', network: 'Red y escaneo', presence: 'Presencia', notifications: 'Notificaciones', data: 'Datos', account: 'Cuenta', about: 'Acerca de',
      interface: 'Interfaz', auto: 'Automática', cidr: 'Segmento (CIDR)', cidr_hint: 'Vacío = el segmento de la interfaz. Máximo 4096 direcciones.',
      interval: 'Intervalo de escaneo (segundos)', timeout: 'Tiempo máximo por escaneo (s)', retry: 'Reintentos ARP', arp_timeout: 'Espera por host (ms)',
      offline_after: 'Considerar no detectado tras (minutos)', missed: 'y tras escaneos fallidos consecutivos', flap_window: 'Ventana de fluctuación (min)',
      flap_threshold: 'Transiciones para considerar fluctuante', cooldown: 'Enfriamiento de notificaciones (min)',
      presence_hint: 'Un dispositivo solo pasa a «no detectado» cuando se cumplen ambas condiciones. Los escaneos fallidos no cuentan.',
      telegram: 'Telegram', telegram_hint: 'Crea un bot con @BotFather, pega el token y envía /start al bot para conocer tu chat ID.',
      token: 'Token del bot', token_placeholder: 'Pega un token nuevo para reemplazarlo', chat_ids: 'Chat IDs autorizados', chat_ids_hint: 'Separados por comas. Solo estos chats pueden usar los botones.',
      email: 'Correo (SMTP)', smtp_host: 'Servidor SMTP', smtp_port: 'Puerto', smtp_security: 'Seguridad', smtp_user: 'Usuario', smtp_password: 'Contraseña SMTP',
      smtp_from: 'Remitente', smtp_to: 'Destinatarios', enabled: 'Activado', which_events: 'Eventos que se notifican', offline_for: 'Avisos de presencia para',
      offline_none: 'Nadie', offline_approved: 'Solo reconocidos', offline_all: 'Todos', test_ok: 'Notificación de prueba enviada.', remove_secret: 'Eliminar',
      events_retention: 'Conservar eventos (días)', scans_retention: 'Conservar escaneos (días)', export: 'Exportar inventario',
      baseline: 'Línea base', baseline_hint: 'Al reiniciarla, el siguiente escaneo registrará los dispositivos nuevos sin enviar una alerta por cada uno.', baseline_reset: 'Reiniciar línea base',
      backup_hint: 'Respaldo completo desde la Pi: sudo fnmctl backup', current_password: 'Contraseña actual', new_password: 'Nueva contraseña',
      password_hint: 'Mínimo 10 caracteres. Se cerrarán las demás sesiones.', change_password: 'Cambiar contraseña', password_changed: 'Contraseña actualizada.',
      language: 'Idioma de notificaciones', version: 'Versión', limitations: 'Limitaciones', limitations_text: 'FNM descubre dispositivos IPv4 mediante ARP en un único segmento de red. No es un IDS, firewall ni NAC: no bloquea dispositivos. No ve otras VLAN, puede no detectar dispositivos que no responden a ARP o duermen, y las MAC privadas pueden aparecer como dispositivos nuevos. Las MAC pueden falsificarse.',
    },
    login: { title: 'Iniciar sesión', subtitle: 'Accede al panel de tu red.', username: 'Usuario', password: 'Contraseña', submit: 'Entrar' },
    setup: {
      title: 'Configuración inicial', subtitle: 'Crea la cuenta de administrador. No existe ninguna contraseña predeterminada.',
      code: 'Código de configuración', code_hint: 'Se muestra al terminar la instalación o con: sudo fnmctl setup-code', confirm: 'Repite la contraseña',
      mismatch: 'Las contraseñas no coinciden.', submit: 'Crear cuenta y entrar', language: 'Idioma',
    },
    errors: {
      generic: 'Algo salió mal.', network: 'No se puede conectar con el servidor.', invalid_credentials: 'Usuario o contraseña incorrectos.',
      too_many_attempts: 'Demasiados intentos. Espera 15 minutos.', invalid_setup_code: 'Código de configuración incorrecto.', already_configured: 'La aplicación ya está configurada.',
      csrf_failed: 'La sesión expiró. Recarga la página.', not_authenticated: 'Inicia sesión.', device_not_found: 'Dispositivo no encontrado.',
      pw_too_short: 'La contraseña debe tener al menos 10 caracteres.', pw_too_long: 'Contraseña demasiado larga.', pw_contains_username: 'La contraseña no puede contener el usuario.',
      pw_too_common: 'Contraseña demasiado común.', setup_code_missing: 'No hay código de configuración. Ejecuta: sudo fnmctl setup-code',
    },
    cat: {
      unknown: 'Sin categoría', router: 'Router', access_point: 'Punto de acceso', switch: 'Switch', server: 'Servidor', nas: 'NAS', computer: 'Ordenador',
      laptop: 'Portátil', phone: 'Teléfono', tablet: 'Tableta', tv: 'Televisión', media: 'Multimedia', console: 'Consola', printer: 'Impresora',
      camera: 'Cámara', iot: 'IoT', smart_home: 'Domótica', speaker: 'Altavoz', wearable: 'Wearable', vm: 'Máquina virtual', other: 'Otro',
    },
  },
  en: {
    app: { name: 'Network Monitor', brand: 'Frostech', simulation: 'Simulation mode — every device and data point is fictitious.' },
    nav: { overview: 'Overview', devices: 'Devices', pending: 'Pending review', activity: 'Activity', settings: 'Settings', logout: 'Sign out', theme: 'Toggle theme', language: 'Español', menu: 'Menu' },
    common: {
      save: 'Save', saved: 'Saved', cancel: 'Cancel', delete: 'Delete', edit: 'Edit', loading: 'Loading…', retry: 'Retry',
      never: 'never', search: 'Search', all: 'All', any: 'Any', yes: 'Yes', no: 'No', close: 'Close', export: 'Export',
      refresh: 'Refresh', apply: 'Apply', test: 'Test', configured: 'Configured', not_configured: 'Not configured', optional: 'optional',
      empty: 'No data yet.', select_all: 'Select all', selected: '{n} selected', view_all: 'View all', load_more: 'Load more',
    },
    trust: { pending: 'Pending', approved: 'Approved', suspicious: 'Suspicious' },
    presence: { online: 'Detected', offline: 'Not detected', unknown: 'Unknown' },
    scanner: {
      title: 'Scan engine', idle: 'Idle', scanning: 'Scanning…', error: 'Error', starting: 'Starting', stopped: 'Stopped',
      offline: 'Not responding', scan_now: 'Scan now', queued: 'Scan requested', last_ok: 'Last successful scan',
      next: 'Next scan', network: 'Network', scans_24h: 'Scans 24 h', dead: 'The scan service is not responding. Check “sudo systemctl status fnm-scanner”.',
    },
    overview: {
      title: 'Overview', subtitle: 'Your local network as seen by the latest ARP scan.',
      total: 'Registered', online: 'Detected now', offline: 'Not detected', approved: 'Recognised', pending: 'Pending', suspicious: 'Suspicious',
      new_24h: '{n} new in 24 h', seen_24h: '{n} seen in 24 h', random: '{n} with private MAC',
      activity: 'Devices detected per scan', events_chart: 'Presence events', categories: 'By category', recent: 'Recent events',
      quick: 'Quick actions', of_total: 'of {n} registered', presence: 'Presence', trust: 'Classification', network_now: 'Network now', review: 'Review pending', export_csv: 'Export inventory', settings: 'Configure network',
      avg: 'Average per interval', no_scans: 'No scans in this period yet.',
    },
    changes: {
      title: 'Since your last visit', since: 'Last visit: {when}', none: 'Nothing changed since your last visit.', ack: 'Mark as reviewed',
      new: 'New', gone: 'Gone', ip_changed: 'IP changes', reclassified: 'Reclassified',
      times: '{n} changes', deleted: 'Deleted from the inventory', more: 'Show {n} more', less: 'Show less', capped: 'Showing {n} of {total}.',
      truncated: 'Your last visit is older than the event retention: only changes still on record are shown.',
    },
    range: { '24h': '24 h', '7d': '7 days', '30d': '30 days' },
    names: { dhcp: 'DHCP', mdns: 'mDNS', netbios: 'NetBIOS', dns: 'Reverse DNS' },
    devices: {
      title: 'Devices', subtitle: 'Inventory of everything that answered ARP on your network.', unnamed: 'Unnamed',
      name: 'Name', ip: 'IP', mac: 'MAC', vendor: 'Vendor', category: 'Category', owner: 'Owner', trust: 'Trust',
      presence: 'Presence', last_seen: 'Last seen', first_seen: 'First seen', notes: 'Notes', icon: 'Icon',
      random_mac: 'Private MAC', random_mac_hint: 'Random/private MAC address (locally administered bit). It may change over time and show up as a new device.',
      filter_trust: 'Trust', filter_presence: 'Presence', filter_category: 'Category', only_random: 'Private MACs only',
      none: 'No devices match these filters.', none_yet: 'No devices discovered yet. Run a scan.',
      approve: 'Approve', suspicious: 'Mark suspicious', reset_trust: 'Back to pending', count: '{n} devices',
      clear: 'Clear filters',
      hostname: 'Host name', search_hint: 'Search · name, host, IP, MAC, vendor…',
    },
    detail: {
      back: 'Back', info: 'Identity', edit: 'Inventory', ip_history: 'IP history', timeline: 'Event history',
      notify: 'Notifications', notify_default: 'Follow global settings', notify_all: 'Notify everything', notify_none: 'Mute',
      delete_confirm: 'Delete this device from the inventory? If it answers again it will be detected as new.', not_found: 'Device not found.',
      trust_note: 'Classification is administrative: it does not block or grant real network access.',
      names: 'Discovered names', names_none: 'No name discovered for this device yet.', names_seen: 'Seen {when}',
    },
    pending: {
      title: 'Pending review', subtitle: 'Devices you have not classified yet.', empty: 'All caught up. Nothing pending review.',
      approve_all: 'Approve all', confirm_all: 'Approve all {n} pending devices?', rename: 'Name (optional)',
    },
    activity: {
      title: 'Activity', subtitle: 'Event and scan log.', events: 'Events', scans: 'Scans', type: 'Type', severity: 'Severity',
      started: 'Started', status: 'Status', found: 'Found', new: 'New', duration: 'Duration', trigger: 'Trigger', schedule: 'Scheduled', manual: 'Manual',
    },
    event: {
      device_new: 'New device', device_offline: 'No longer detected', device_returned: 'Detected again', ip_changed: 'IP changed',
      trust_changed: 'Classification changed', device_updated: 'Details edited', device_deleted: 'Device deleted', scan_error: 'Scan error',
      scan_recovered: 'Scanning recovered', service_started: 'Service started', service_stopped: 'Service stopped', baseline_completed: 'Baseline created',
      baseline_device: 'Registered in baseline', baseline_reset: 'Baseline reset', settings_changed: 'Settings changed', secret_changed: 'Credential changed',
      login: 'Signed in', login_failed: 'Failed sign-in', setup_completed: 'Initial setup', password_changed: 'Password changed',
      password_reset_cli: 'Password reset (CLI)', duplicate_reply: 'Duplicate ARP reply', hostname_changed: 'Host name changed',
    },
    settings: {
      names: 'Host names', names_enabled: 'Discover host names',
      names_hint: 'A separate service (fnm-names) asks every detected device for its name. It only uses traffic on your local network, never the internet, and never delays the ARP scan.',
      names_sources: 'Sources', names_src_dhcp: 'Lease file of the DHCP server, if it runs on this machine (dnsmasq, Pi-hole, ISC, Kea).',
      names_src_mdns: 'Bonjour/Avahi: Apple, Android, printers, speakers and Linux.', names_src_netbios: 'Windows PCs, Samba and many NAS.',
      names_src_dns: 'Reverse lookup on your network DNS; many routers register the name each device sends.',
      names_dhcp_missing: 'Not configured: set the path in “[names] dhcp_leases” in /etc/fnm/fnm.toml.',
      names_refresh: 'Look up again every (hours)', names_service: 'Name service', names_named: 'Devices with a name', names_last_run: 'Last lookup',
      names_refresh_now: 'Look up again now', names_queued: 'Every device will be looked up again on the next cycle.',
      names_state_idle: 'Idle', names_state_resolving: 'Looking up…', names_state_disabled: 'Disabled', names_state_error: 'Error',
      names_state_starting: 'Starting', names_state_stopped: 'Stopped', names_state_offline: 'Not responding',
      title: 'Settings', network: 'Network & scanning', presence: 'Presence', notifications: 'Notifications', data: 'Data', account: 'Account', about: 'About',
      interface: 'Interface', auto: 'Automatic', cidr: 'Segment (CIDR)', cidr_hint: 'Empty = the interface segment. 4096 addresses max.',
      interval: 'Scan interval (seconds)', timeout: 'Max time per scan (s)', retry: 'ARP retries', arp_timeout: 'Per-host wait (ms)',
      offline_after: 'Mark not detected after (minutes)', missed: 'and after consecutive missed scans', flap_window: 'Flapping window (min)',
      flap_threshold: 'Transitions to count as flapping', cooldown: 'Notification cooldown (min)',
      presence_hint: 'A device only becomes “not detected” when both conditions are met. Failed scans never count.',
      telegram: 'Telegram', telegram_hint: 'Create a bot with @BotFather, paste its token and send /start to the bot to learn your chat ID.',
      token: 'Bot token', token_placeholder: 'Paste a new token to replace it', chat_ids: 'Authorised chat IDs', chat_ids_hint: 'Comma separated. Only these chats can use the buttons.',
      email: 'E-mail (SMTP)', smtp_host: 'SMTP server', smtp_port: 'Port', smtp_security: 'Security', smtp_user: 'Username', smtp_password: 'SMTP password',
      smtp_from: 'From', smtp_to: 'Recipients', enabled: 'Enabled', which_events: 'Events that notify', offline_for: 'Presence alerts for',
      offline_none: 'Nobody', offline_approved: 'Recognised only', offline_all: 'Everyone', test_ok: 'Test notification sent.', remove_secret: 'Remove',
      events_retention: 'Keep events (days)', scans_retention: 'Keep scans (days)', export: 'Export inventory',
      baseline: 'Baseline', baseline_hint: 'After a reset, the next scan registers new devices without sending one alert per device.', baseline_reset: 'Reset baseline',
      backup_hint: 'Full backup from the Pi: sudo fnmctl backup', current_password: 'Current password', new_password: 'New password',
      password_hint: 'At least 10 characters. Other sessions will be signed out.', change_password: 'Change password', password_changed: 'Password updated.',
      language: 'Notification language', version: 'Version', limitations: 'Limitations', limitations_text: 'FNM discovers IPv4 devices via ARP on a single network segment. It is not an IDS, firewall or NAC: it does not block devices. It cannot see other VLANs, may miss devices that ignore ARP or sleep, and private MACs may appear as new devices. MAC addresses can be spoofed.',
    },
    login: { title: 'Sign in', subtitle: 'Access your network dashboard.', username: 'Username', password: 'Password', submit: 'Sign in' },
    setup: {
      title: 'Initial setup', subtitle: 'Create the administrator account. There is no default password.',
      code: 'Setup code', code_hint: 'Shown at the end of the installation, or run: sudo fnmctl setup-code', confirm: 'Repeat password',
      mismatch: 'Passwords do not match.', submit: 'Create account and sign in', language: 'Language',
    },
    errors: {
      generic: 'Something went wrong.', network: 'Cannot reach the server.', invalid_credentials: 'Wrong username or password.',
      too_many_attempts: 'Too many attempts. Wait 15 minutes.', invalid_setup_code: 'Wrong setup code.', already_configured: 'The application is already set up.',
      csrf_failed: 'Session expired. Reload the page.', not_authenticated: 'Please sign in.', device_not_found: 'Device not found.',
      pw_too_short: 'Password must be at least 10 characters.', pw_too_long: 'Password too long.', pw_contains_username: 'Password must not contain the username.',
      pw_too_common: 'Password is too common.', setup_code_missing: 'No setup code found. Run: sudo fnmctl setup-code',
    },
    cat: {
      unknown: 'Uncategorised', router: 'Router', access_point: 'Access point', switch: 'Switch', server: 'Server', nas: 'NAS', computer: 'Computer',
      laptop: 'Laptop', phone: 'Phone', tablet: 'Tablet', tv: 'TV', media: 'Media', console: 'Console', printer: 'Printer',
      camera: 'Camera', iot: 'IoT', smart_home: 'Smart home', speaker: 'Speaker', wearable: 'Wearable', vm: 'Virtual machine', other: 'Other',
    },
  },
}

function initialLocale() {
  try {
    const l = localStorage.getItem('fnm.lang')
    if (l === 'es' || l === 'en') return l
  } catch { /* storage unavailable */ }
  return (navigator.language || 'es').toLowerCase().startsWith('en') ? 'en' : 'es'
}

export const i18n = reactive({ locale: initialLocale() })

export function setLocale(l) {
  i18n.locale = l
  document.documentElement.lang = l
  try { localStorage.setItem('fnm.lang', l) } catch { /* ignore */ }
}

export function t(key, vars) {
  const get = (loc) => key.split('.').reduce((o, k) => (o == null ? o : o[k]), messages[loc])
  let s = get(i18n.locale)
  if (s == null) s = get('en')
  if (s == null) return key
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll('{' + k + '}', v)
  return s
}
