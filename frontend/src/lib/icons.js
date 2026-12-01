import {
  Router, Wifi, Network, Server, HardDrive, Monitor, Laptop, Smartphone, Tablet, Tv, Clapperboard, Gamepad2,
  Printer, Cctv, Cpu, House, Speaker, Watch, Boxes, CircleHelp, Shapes,
} from 'lucide-vue-next'

export const CATEGORY_ICONS = {
  unknown: CircleHelp, router: Router, access_point: Wifi, switch: Network, server: Server, nas: HardDrive,
  computer: Monitor, laptop: Laptop, phone: Smartphone, tablet: Tablet, tv: Tv, media: Clapperboard,
  console: Gamepad2, printer: Printer, camera: Cctv, iot: Cpu, smart_home: House, speaker: Speaker,
  wearable: Watch, vm: Boxes, other: Shapes,
}

export function iconFor(device) {
  const key = device?.icon && device.icon !== 'auto' ? device.icon : device?.category
  return CATEGORY_ICONS[key] || CircleHelp
}
