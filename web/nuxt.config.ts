const CSP = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "media-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "worker-src 'self' blob:",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ')

export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  ssr: false,
  devtools: { enabled: false },
  telemetry: false,
  app: {
    head: {
      title: 'Gigsy · Pick a gig. Find your thing.',
      htmlAttrs: { lang: 'en' },
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'Gigsy City: kids try real jobs with AI co-workers.' },
        { name: 'theme-color', content: '#2d6cdf' },
      ],
      link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
    },
  },
  css: [
    '@fontsource/nunito/400.css',
    '@fontsource/nunito/800.css',
    '@fontsource/fredoka/500.css',
    '@fontsource/fredoka/700.css',
    '@fontsource/special-elite/400.css',
    '@fontsource/playfair-display/700.css',
    '@fontsource/bebas-neue/400.css',
    '@fontsource/jetbrains-mono/500.css',
    '~/assets/main.css',
  ],
  runtimeConfig: {
    gatewayUrl: 'http://127.0.0.1:8300',
    trustedProxies: '127.0.0.1,::1',
  },
  routeRules: {
    '/**': {
      headers: {
        'Content-Security-Policy': CSP,
        'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'no-referrer',
        'X-Frame-Options': 'DENY',
        'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
      },
    },
  },
  nitro: { preset: 'node-server' },
})
