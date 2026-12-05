import { Howl, Howler } from 'howler'

type Channel = 'ui' | 'sfx' | 'music'
interface SoundSpec { file: string; channel: Channel; volume: number; loop?: boolean }

const S = (file: string, channel: Channel = 'sfx', volume = 0.7, loop = false): SoundSpec => ({ file, channel, volume, loop })
export const SOUNDS: Record<string, SoundSpec> = {
  'ui.tap': S('ui/tap', 'ui', 0.45), 'ui.open': S('ui/open', 'ui', 0.5), 'ui.oops': S('ui/oops', 'ui', 0.6),
  'ui.door': S('ui/door', 'ui', 0.6), 'ui.pip': S('ui/pip_blip', 'ui', 0.5), 'ui.board': S('ui/board', 'ui', 0.6),
  'reward.sparks_s': S('reward/sparks_s'), 'reward.sparks_m': S('reward/sparks_m'), 'reward.sparks_l': S('reward/sparks_l'),
  'reward.stamp': S('reward/stamp', 'sfx', 0.8), 'reward.rank_up': S('reward/rank_up'),
  'reward.passport_complete': S('reward/passport_complete', 'sfx', 0.8), 'reward.unlock': S('reward/unlock'),
  'music.city': S('music/city_loop', 'music', 0.35, true), 'music.mansion': S('music/mansion_loop', 'music', 0.35, true),
  'music.kitchen': S('music/kitchen_loop', 'music', 0.3, true), 'music.show': S('music/show_theme', 'music', 0.3, true),
  'mystery.creak': S('mystery/creak'), 'mystery.type': S('mystery/type_tick', 'sfx', 0.25), 'mystery.search': S('mystery/search'),
  'mystery.clue': S('mystery/clue', 'sfx', 0.8), 'mystery.files': S('mystery/files'), 'mystery.no_file': S('mystery/no_file'),
  'mystery.time_low': S('mystery/time_low'), 'mystery.suspense': S('mystery/suspense'), 'mystery.solved': S('mystery/solved', 'sfx', 0.85),
  'mystery.wrong': S('mystery/wrong', 'sfx', 0.8), 'mystery.thunder': S('mystery/thunder', 'sfx', 0.6),
  'kitchen.add': S('kitchen/add_item', 'sfx', 0.6), 'kitchen.remove': S('kitchen/remove_item', 'sfx', 0.5),
  'kitchen.allergy': S('kitchen/allergy', 'sfx', 0.6), 'kitchen.start': S('kitchen/start'), 'kitchen.sizzle': S('kitchen/sizzle_loop', 'sfx', 0.35, true),
  'kitchen.chop': S('kitchen/chop'), 'kitchen.whisk': S('kitchen/whisk'), 'kitchen.reject': S('kitchen/reject'),
  'kitchen.redo': S('kitchen/redo'), 'kitchen.drumroll': S('kitchen/drumroll'), 'kitchen.star': S('kitchen/star', 'sfx', 0.6),
  'kitchen.served': S('kitchen/served', 'sfx', 0.85), 'kitchen.safety': S('kitchen/safety'), 'kitchen.refused': S('kitchen/refused'),
  'quiz.go_live': S('quiz/go_live'), 'quiz.round_start': S('quiz/round_start'), 'quiz.question': S('quiz/question'),
  'quiz.tick': S('quiz/tick', 'sfx', 0.35), 'quiz.tick_last': S('quiz/tick_last', 'sfx', 0.45), 'quiz.lock': S('quiz/lock'),
  'quiz.roll': S('quiz/roll'), 'quiz.time_up': S('quiz/time_up'), 'quiz.reveal_rookie': S('quiz/reveal_rookie'),
  'quiz.reveal_professor': S('quiz/reveal_professor'), 'quiz.reveal_joker': S('quiz/reveal_joker'), 'quiz.correct': S('quiz/correct', 'sfx', 0.8),
  'quiz.wrong': S('quiz/wrong'), 'quiz.final': S('quiz/final'), 'quiz.champion': S('quiz/champion', 'sfx', 0.85), 'quiz.wrap': S('quiz/wrap'),
}

interface Settings { muted: boolean; master: number; music: number; sfx: number; musicOn: boolean }
const DEFAULTS: Settings = { muted: false, master: 0.9, music: 0.6, sfx: 0.9, musicOn: false }
const KEY = 'gigsy.sound.v1'

const howls = new Map<string, Howl>()
let loopName: string | null = null
let loopHowl: Howl | null = null
const effectLoops = new Map<string, number>()

function loadSettings(): Settings {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : { ...DEFAULTS }
  } catch {
    return { ...DEFAULTS }
  }
}

function howl(name: string): Howl | null {
  const spec = SOUNDS[name]
  if (!spec) return null
  let h = howls.get(name)
  if (!h) {
    h = new Howl({ src: [`/sounds/${spec.file}.ogg`, `/sounds/${spec.file}.m4a`], loop: !!spec.loop, html5: spec.channel === 'music', preload: true })
    howls.set(name, h)
  }
  return h
}

export function useSound() {
  const settings = useState<Settings>('sound-settings', () => (import.meta.client ? loadSettings() : { ...DEFAULTS }))
  const caption = useState<string>('sound-caption', () => '')

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(settings.value)) } catch { /* storage unavailable */ }
    Howler.mute(settings.value.muted)
    if (loopHowl && loopName) loopHowl.volume(volumeFor(loopName))
  }

  function volumeFor(name: string) {
    const spec = SOUNDS[name]
    const channel = spec.channel === 'music' ? settings.value.music : settings.value.sfx
    return spec.volume * channel * settings.value.master
  }

  function play(name: string, options: { rate?: number; caption?: string } = {}) {
    if (!import.meta.client) return
    if (options.caption) {
      caption.value = options.caption
      setTimeout(() => { if (caption.value === options.caption) caption.value = '' }, 2200)
    }
    if (settings.value.muted) return
    const h = howl(name)
    if (!h) return
    const id = h.play()
    h.volume(volumeFor(name), id)
    if (options.rate) h.rate(options.rate, id)
  }

  function startEffectLoop(name: string) {
    if (!import.meta.client || settings.value.muted || effectLoops.has(name)) return
    const h = howl(name)
    if (!h) return
    const id = h.play()
    h.volume(volumeFor(name), id)
    effectLoops.set(name, id)
  }

  function stopEffectLoop(name: string) {
    const id = effectLoops.get(name)
    if (id !== undefined) howl(name)?.stop(id)
    effectLoops.delete(name)
  }

  function music(name: string | null) {
    if (!import.meta.client) return
    if (loopName === name && loopHowl?.playing()) return
    if (loopHowl) {
      const old = loopHowl
      old.fade(old.volume(), 0, 400)
      setTimeout(() => old.stop(), 450)
    }
    loopName = name
    loopHowl = null
    if (!name || !settings.value.musicOn || settings.value.muted) return
    const h = howl(name)
    if (!h) return
    loopHowl = h
    h.volume(0)
    h.play()
    h.fade(0, volumeFor(name), 600)
  }

  function duck(ms = 1500) {
    if (!loopHowl || !loopName) return
    const full = volumeFor(loopName)
    loopHowl.fade(full, full * 0.3, 200)
    setTimeout(() => loopHowl && loopName && loopHowl.fade(full * 0.3, volumeFor(loopName), 400), ms)
  }

  function toggleMute() {
    settings.value.muted = !settings.value.muted
    save()
    if (!settings.value.muted && loopName) music(loopName)
  }

  function setMusicOn(on: boolean) {
    settings.value.musicOn = on
    save()
    const current = loopName
    loopName = null
    if (on && current) music(current)
    else if (loopHowl) { loopHowl.stop(); loopHowl = null; loopName = current }
  }

  return { settings, caption, play, music, duck, toggleMute, setMusicOn, save, startEffectLoop, stopEffectLoop }
}
