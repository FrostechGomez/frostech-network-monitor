// Names people recognise: «Cámara Dahua» instead of «Zhejiang Dahua Technology Co., Ltd.».
// Same rules and word lists as fnm/brands.py (both read fnm/brands.json).
import data from '../../../fnm/brands.json'

const known = Object.entries(data.known).sort((a, b) => b[0].length - a[0].length)
const legal = new Set(data.legal)
const notBrands = new Set(data.not_brands)
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const places = new RegExp('\\b(' + [...data.places].sort((a, b) => b.length - a.length).map(esc).join('|') + ')\\b', 'gi')

export function shortBrand(vendor) {
  if (!vendor) return null
  let s = vendor.split(/\s+/).filter(Boolean).join(' ')
  const low = s.toLowerCase()
  if (notBrands.has(low)) return null
  for (const [key, name] of known) if (low.startsWith(key)) return name
  s = s.replace(places, ' ')
  const words = s.split(/[\s,]+/).filter((w) => w && !legal.has(w.toLowerCase().replace(/^\(|\)$/g, '')))
  if (!words.length) return null
  return words.slice(0, 2).map((w) => (/^[A-Za-z]+$/.test(w) && w === w.toUpperCase() && w.length > 4 ? w[0] + w.slice(1).toLowerCase() : w)).join(' ')
}

/** A host name that reads like a serial number («HB8C_BK2653244_EZVIZ»). */
export function cryptic(name) {
  return !!name && ((name.match(/\d/g) || []).length >= 6 || /^[0-9a-f]{2}([:-]?[0-9a-f]{2}){5}$/i.test(name))
}

export const isNotBrand = (s) => !s || notBrands.has(s.toLowerCase())
