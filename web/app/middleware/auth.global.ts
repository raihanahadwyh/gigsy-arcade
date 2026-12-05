const PUBLIC = ['/login', '/reset']

export default defineNuxtRouteMiddleware(async (to) => {
  const auth = useAuth()
  if (!auth.checked.value) await auth.fetchMe()
  if (PUBLIC.includes(to.path)) {
    if (auth.user.value && to.path === '/login') return navigateTo('/')
    return
  }
  if (!auth.user.value) return navigateTo('/login')
})
