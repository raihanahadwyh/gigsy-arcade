export interface Brain { id: string; name: string; emoji: string; about: string; traits: { speed?: number; smarts?: number; where?: string }; local: boolean; ready: boolean }

export function useBrain() {
  const brains = useState<Brain[]>('brains', () => [])
  const current = useState<string>('brain-current', () => '')
  const practiceOnly = useState<boolean>('brain-practice-only', () => false)
  const active = computed(() => brains.value.find((b) => b.id === current.value) || null)

  async function load() {
    try {
      const data = await api('/api/models')
      brains.value = data.brains
      current.value = data.current
      practiceOnly.value = data.practice_only
    } catch { /* signed out */ }
  }

  async function choose(id: string) {
    const data = await api('/api/me/model', { body: { profile: id } })
    brains.value = data.brains
    current.value = data.current
    return active.value
  }

  return { brains, current, practiceOnly, active, load, choose }
}
