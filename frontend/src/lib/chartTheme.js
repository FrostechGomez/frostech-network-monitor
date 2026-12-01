// Shared Chart.js styling following the FNM data-viz rules:
// one y-scale, recessive hairline grid, thin marks, text in ink tokens,
// index-mode (crosshair-style) tooltips. No fills, no gradients.
export function baseOptions(p, { stacked = false, legend = false } = {}) {
  return {
    interaction: { mode: 'index', intersect: false },
    layout: { padding: { top: 4, right: 4 } },
    plugins: {
      legend: legend ? {
        display: true, position: 'top', align: 'start',
        labels: {
          boxWidth: 8, boxHeight: 8, useBorderRadius: true, borderRadius: 2, color: p.text2, padding: 14,
          font: { size: 12 },
        },
      } : { display: false },
      tooltip: {
        backgroundColor: p.surface, titleColor: p.text, bodyColor: p.text2, borderColor: p.gridStrong, borderWidth: 1,
        padding: 10, cornerRadius: 8, boxWidth: 8, boxHeight: 8, boxPadding: 5, usePointStyle: true,
        titleFont: { weight: '600', size: 12 }, bodyFont: { size: 12 }, caretSize: 0,
      },
    },
    scales: {
      x: {
        stacked, grid: { display: false }, border: { color: p.gridStrong },
        ticks: { color: p.text3, maxRotation: 0, autoSkipPadding: 24, font: { size: 11 } },
      },
      y: {
        stacked, beginAtZero: true, grid: { color: p.grid, drawTicks: false }, border: { display: false },
        ticks: { color: p.text3, precision: 0, padding: 10, maxTicksLimit: 5, font: { size: 11 } },
      },
    },
  }
}
