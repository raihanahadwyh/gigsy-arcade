export interface Toast { id: number; text: string; tone: 'info' | 'error' | 'ok' }

let counter = 0

export function useToast() {
  const toasts = useState<Toast[]>('toasts', () => [])
  function show(text: string, tone: Toast['tone'] = 'info', ms = 4500) {
    const id = ++counter
    toasts.value = [...toasts.value.slice(-2), { id, text, tone }]
    setTimeout(() => { toasts.value = toasts.value.filter((t) => t.id !== id) }, ms)
    if (tone === 'error') useSound().play('ui.oops')
  }
  function fail(error: unknown) {
    show(friendlyError(error), 'error', 6000)
  }
  return { toasts, show, fail }
}
