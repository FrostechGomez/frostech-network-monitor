// Shared Chart.js styling following the FNM data-viz rules:
// recessive grid, thin marks, text in ink tokens, crosshair-style tooltips.
export function baseOptions(p, { stacked = false, legend = false } = {}) {
  return {
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: legend ? {
        display: true, position: 'top', align: 'end',
        labels: { boxWidth: 10, boxHeight: 10, useBorderRadius: true, borderRadius: 3, color: p.text2, padding: 12 },
      } : { display: false },
      tooltip: {
        backgroundColor: p.surface, titleColor: p.text, bodyColor: p.text2, borderColor: p.grid, borderWidth: 1,
        padding: 10, cornerRadius: 8, boxWidth: 8, boxHeight: 8, boxPadding: 4, usePointStyle: true,
        titleFont: { weight: '600' },
      },
    },
    scales: {
      x: { stacked, grid: { display: false }, border: { color: p.grid }, ticks: { color: p.text3, maxRotation: 0, autoSkipPadding: 18 } },
      y: { stacked, beginAtZero: true, grid: { color: p.grid, drawTicks: false }, border: { display: false },
           ticks: { color: p.text3, precision: 0, padding: 8, maxTicksLimit: 5 } },
    },
  }
}
