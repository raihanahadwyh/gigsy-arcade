export interface Me { username: string; game_id: string; role: string; email?: string }

export function useAuth() {
  const user = useState<Me | null>('me', () => null)
  const checked = useState<boolean>('me-checked', () => false)

  async function fetchMe() {
    try {
      const data = await api<{ user: Me }>('/api/me')
      user.value = data.user
    } catch {
      user.value = null
    }
    checked.value = true
    return user.value
  }

  async function login(email: string, password: string) {
    const data = await api<{ user: Me }>('/api/auth/login', { body: { email, password } })
    user.value = data.user
    checked.value = true
  }

  async function register(email: string, username: string, password: string, again: string) {
    const data = await api<{ user: Me }>('/api/auth/register', { body: { email, username, password, password_again: again } })
    user.value = data.user
    checked.value = true
  }

  async function logout(everywhere = false) {
    try { await api(everywhere ? '/api/auth/logout-all' : '/api/auth/logout', { body: {} }) } catch { /* already out */ }
    user.value = null
    await navigateTo('/login')
  }

  return { user, checked, fetchMe, login, register, logout }
}
