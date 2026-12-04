// Phones that sleep their Wi-Fi come and go all day. Within a day, three or more
// departures and returns of one device become a single line: «Came and went 7 times».
const COMINGS = new Set(['device_offline', 'device_returned'])
export function collapse(items) {
  const counts = {}
  for (const e of items) if (COMINGS.has(e.type) && e.device_id) counts[e.device_id] = (counts[e.device_id] || 0) + 1
  const out = [], merged = {}
  for (const e of items) {
    if (!COMINGS.has(e.type) || !e.device_id || counts[e.device_id] < 3) { out.push(e); continue }
    const m = merged[e.device_id]
    if (m) { m.from = e.ts; continue }                       // items are newest first
    merged[e.device_id] = { ...e, id: 'f' + e.id, type: 'flapping', count: counts[e.device_id], from: e.ts, to: e.ts }
    out.push(merged[e.device_id])
  }
  return out
}

