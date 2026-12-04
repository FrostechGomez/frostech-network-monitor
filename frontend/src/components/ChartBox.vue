<template>
  <div class="relative" :style="{ height: height + 'px' }">
    <canvas ref="canvas" role="img" :aria-label="label"></canvas>
  </div>
</template>
<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import {
  Chart, LineController, BarController, LineElement, BarElement, PointElement, LinearScale,
  CategoryScale, Tooltip, Legend,
} from 'chart.js'

Chart.register(LineController, BarController, LineElement, BarElement, PointElement, LinearScale, CategoryScale, Tooltip, Legend)

const props = defineProps({
  build: { type: Function, required: true },   // (palette) => chart.js config
  deps: { default: null },
  height: { type: Number, default: 220 },
  label: String,
})
const canvas = ref(null)
let chart = null
let observer = null

function palette() {
  const s = getComputedStyle(document.documentElement)
  const v = (n) => s.getPropertyValue(n).trim()
  return {
    text: v('--text'), text2: v('--text-2'), text3: v('--text-3'), grid: v('--border'), gridStrong: v('--border-strong'), surface: v('--surface'),
    accent: v('--accent'), line1: v('--accent'), s1: v('--series-1'), s2: v('--series-2'), s3: v('--series-3'), font: '"Inter", ui-sans-serif, system-ui, sans-serif',
  }
}

function render() {
  if (!canvas.value) return
  const p = palette()
  const cfg = props.build(p)
  cfg.options = cfg.options || {}
  cfg.options.animation = false
  cfg.options.maintainAspectRatio = false
  cfg.options.responsive = true
  Chart.defaults.font.family = p.font
  Chart.defaults.font.size = 11
  Chart.defaults.color = p.text3
  if (chart) chart.destroy()
  chart = new Chart(canvas.value, cfg)
}

onMounted(() => {
  render()
  observer = new MutationObserver(render)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'lang'] })
})
onBeforeUnmount(() => { observer?.disconnect(); chart?.destroy() })
watch(() => props.deps, render, { deep: true })
</script>
