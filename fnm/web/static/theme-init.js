// Applied before first paint to avoid a light/dark flash (CSP-safe: external file).
(function () {
  try {
    var t = localStorage.getItem('fnm.theme')
    if (t !== 'light' && t !== 'dark') t = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
    document.documentElement.setAttribute('data-theme', t)
    var l = localStorage.getItem('fnm.lang')
    if (l === 'en' || l === 'es') document.documentElement.lang = l
  } catch (e) { document.documentElement.setAttribute('data-theme', 'dark') }
})()
