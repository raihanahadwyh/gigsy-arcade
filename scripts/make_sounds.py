"""Generate every Gigsy sound effect and music loop from code (no third-party audio), then encode .ogg and .m4a.

    python scripts/make_sounds.py            needs numpy and ffmpeg

All output is original and owned by the project (see web/public/sounds/CREDITS.md).
"""
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

RATE = 44100
OUT = Path(__file__).resolve().parent.parent / "web" / "public" / "sounds"
rng = np.random.default_rng(7)


def t(seconds):
    return np.arange(int(RATE * seconds)) / RATE


def env(n, attack=0.005, release=0.1, total=None):
    total = total or n / RATE
    e = np.ones(n)
    a = min(n, max(1, int(attack * RATE)))
    r = min(n, max(1, int(release * RATE)))
    e[:a] = np.linspace(0, 1, a)
    e[-r:] *= np.linspace(1, 0, r)
    return e


def tone(freq, seconds, kind="sine", attack=0.005, release=0.1, vibrato=0.0):
    x = t(seconds)
    f = freq * (1 + vibrato * np.sin(2 * np.pi * 5 * x))
    phase = 2 * np.pi * np.cumsum(f) / RATE
    if kind == "sine":
        w = np.sin(phase)
    elif kind == "square":
        w = np.sign(np.sin(phase)) * 0.5
    elif kind == "saw":
        w = 2 * ((phase / (2 * np.pi)) % 1) - 1
        w *= 0.5
    elif kind == "tri":
        w = 2 * np.abs(2 * ((phase / (2 * np.pi)) % 1) - 1) - 1
    else:
        w = np.sin(phase)
    return w * env(len(x), attack, release)


def sweep(f0, f1, seconds, kind="sine", release=0.08):
    x = t(seconds)
    f = np.geomspace(f0, f1, len(x))
    phase = 2 * np.pi * np.cumsum(f) / RATE
    w = np.sin(phase) if kind == "sine" else np.sign(np.sin(phase)) * 0.5
    return w * env(len(x), 0.005, release)


def noise(seconds, color="white", release=0.1, attack=0.003):
    n = int(RATE * seconds)
    w = rng.standard_normal(n)
    if color == "brown":
        w = np.cumsum(w)
        w -= np.convolve(w, np.ones(400) / 400, mode="same")
        w /= np.max(np.abs(w)) + 1e-9
    elif color == "pink":
        w = np.convolve(w, np.ones(8) / 8, mode="same")
    return w * env(n, attack, release) * 0.6


def lowpass(x, k=20):
    return np.convolve(x, np.ones(k) / k, mode="same")


def seq(*parts, gap=0.0):
    out = []
    for p in parts:
        out.append(p)
        if gap:
            out.append(np.zeros(int(gap * RATE)))
    return np.concatenate(out)


def mix(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


def at(sound, start, total):
    out = np.zeros(int(total * RATE))
    i = int(start * RATE)
    end = min(len(out), i + len(sound))
    out[i:end] += sound[:end - i]
    return out


def note(name):
    names = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    base = names[name[0]] + (1 if "#" in name else 0) - (1 if name[1:2] == "b" else 0)
    octave = int(name[-1])
    return 440 * 2 ** ((base + (octave - 4) * 12) / 12)


def chord(names, seconds, kind="tri", release=0.3):
    return mix(*[tone(note(n), seconds, kind, release=release) * 0.35 for n in names])


def arp(names, step, kind="square", release=0.05):
    return seq(*[tone(note(n), step, kind, release=release) for n in names])


def reverbish(x, delay=0.09, decay=0.35, taps=4):
    out = np.copy(x)
    for i in range(1, taps + 1):
        d = int(delay * i * RATE)
        out = np.concatenate([out, np.zeros(d)])
        out[d:d + len(x)] += x * (decay ** i)
    return out


def loop_music(pattern_fn, bars, bpm):
    beat = 60 / bpm
    total = bars * 4 * beat
    out = np.zeros(int(total * RATE) + RATE)
    for start, sound in pattern_fn(beat, bars):
        i = int(start * RATE)
        end = min(len(out), i + len(sound))
        out[i:end] += sound[:end - i]
    return out[:int(total * RATE)]


SOUNDS = {}

# UI
SOUNDS["ui/tap"] = lambda: mix(tone(1400, 0.05, "sine", release=0.04) * 0.6, noise(0.02, release=0.015) * 0.2)
SOUNDS["ui/open"] = lambda: lowpass(noise(0.28, "pink", release=0.2, attack=0.08), 30) * 1.2
SOUNDS["ui/oops"] = lambda: seq(tone(note("E5"), 0.14, "tri"), tone(note("C5"), 0.22, "tri", release=0.18))
SOUNDS["ui/door"] = lambda: seq(tone(note("E5"), 0.25, "sine", release=0.2), tone(note("C5"), 0.45, "sine", release=0.4)) * 0.8
SOUNDS["ui/pip_blip"] = lambda: seq(tone(1200, 0.06, "square"), tone(1600, 0.07, "square"), gap=0.02) * 0.6
SOUNDS["ui/board"] = lambda: mix(seq(*[noise(0.04, release=0.03) * 0.7 for _ in range(14)], gap=0.025), at(noise(0.6, release=0.55) * 0.5, 0.9, 1.6))

# Rewards
SOUNDS["reward/sparks_s"] = lambda: seq(*[tone(f, 0.07, "sine", release=0.06) for f in (1568, 2093, 2637)])
SOUNDS["reward/sparks_m"] = lambda: seq(*[tone(f, 0.07, "sine", release=0.06) for f in (1568, 2093, 2637, 2093, 2637, 3136)])
SOUNDS["reward/sparks_l"] = lambda: reverbish(seq(*[tone(f, 0.06, "sine", release=0.05) for f in (1568, 2093, 2637, 3136) * 3]))
SOUNDS["reward/stamp"] = lambda: mix(lowpass(noise(0.15, "brown", release=0.12), 10) * 1.6, at(seq(*[tone(f, 0.08) for f in (2637, 3136, 3951)]), 0.18, 0.6))
SOUNDS["reward/rank_up"] = lambda: reverbish(seq(arp(["C5", "E5", "G5"], 0.12, "saw"), chord(["C5", "E5", "G5", "C6"], 0.8, "saw", 0.6)))
SOUNDS["reward/passport_complete"] = lambda: reverbish(mix(
    seq(arp(["G4", "C5", "E5", "G5"], 0.14, "saw"), chord(["C5", "E5", "G5", "C6"], 1.4, "saw", 1.0)),
    at(lowpass(noise(2.2, "pink", release=1.6, attack=0.4), 6) * 0.6, 0.6, 3.0)))
SOUNDS["reward/unlock"] = lambda: seq(lowpass(noise(0.12, release=0.1), 8), arp(["C6", "G6"], 0.1, "sine"), tone(note("C7"), 0.6, "sine", release=0.5))

# Mystery
SOUNDS["mystery/creak"] = lambda: sweep(180, 120, 0.6, "square", release=0.3) * 0.35 * (1 + 0.5 * np.sin(2 * np.pi * 23 * t(0.6)))
SOUNDS["mystery/type_tick"] = lambda: mix(noise(0.025, release=0.02) * 0.9, tone(2500, 0.02, release=0.015) * 0.2)
SOUNDS["mystery/search"] = lambda: seq(*[lowpass(noise(0.08, "pink", release=0.06), 6) for _ in range(4)], gap=0.18)
SOUNDS["mystery/clue"] = lambda: reverbish(seq(sweep(800, 3200, 0.12), tone(3200, 0.35, "sine", release=0.3, vibrato=0.01)))
SOUNDS["mystery/files"] = lambda: seq(*[lowpass(noise(0.05, "pink", release=0.04), 4) for _ in range(6)], gap=0.04)
SOUNDS["mystery/no_file"] = lambda: lowpass(noise(0.25, "pink", release=0.2, attack=0.05), 12)
SOUNDS["mystery/time_low"] = lambda: seq(*[tone(1000, 0.05, "square", release=0.04) for _ in range(6)], gap=0.12) * 0.5
SOUNDS["mystery/suspense"] = lambda: tone(note("D3"), 2.4, "saw", attack=0.6, release=0.8, vibrato=0.004) * 0.6 + tone(note("D#4"), 2.4, "sine", attack=0.8, release=0.8) * 0.3
SOUNDS["mystery/solved"] = lambda: reverbish(seq(arp(["C5", "E5", "G5", "C6"], 0.13, "saw"), chord(["C5", "E5", "G5", "C6"], 1.2, "saw", 0.9)))
SOUNDS["mystery/wrong"] = lambda: reverbish(seq(tone(note("D4"), 0.25, "saw"), tone(note("C#4"), 0.25, "saw"), tone(note("A#3"), 1.0, "saw", release=0.8), tone(note("F5"), 0.4, "sine", release=0.35)))
SOUNDS["mystery/thunder"] = lambda: lowpass(noise(2.2, "brown", release=1.8, attack=0.02), 40) * 2.0

# Kitchen
SOUNDS["kitchen/add_item"] = lambda: sweep(500, 1100, 0.09, release=0.06)
SOUNDS["kitchen/remove_item"] = lambda: sweep(1100, 500, 0.09, release=0.06)
SOUNDS["kitchen/allergy"] = lambda: seq(tone(1760, 0.08, release=0.06), tone(2217, 0.16, release=0.14))
SOUNDS["kitchen/start"] = lambda: mix(tone(2000, 0.03, "square", release=0.02), at(lowpass(noise(0.9, "pink", release=0.6, attack=0.15), 5), 0.05, 1.0))
SOUNDS["kitchen/sizzle_loop"] = lambda: noise(4.0, "white", release=0.01, attack=0.01) * 0.25 * (1 + 0.3 * np.sin(2 * np.pi * 0.7 * t(4.0)))
SOUNDS["kitchen/chop"] = lambda: seq(*[lowpass(noise(0.04, release=0.03), 3) * 1.4 for _ in range(3)], gap=0.11)
SOUNDS["kitchen/whisk"] = lambda: seq(*[lowpass(noise(0.12, "pink", release=0.08, attack=0.03), 2) for _ in range(3)], gap=0.03)
SOUNDS["kitchen/reject"] = lambda: mix(lowpass(noise(0.2, "brown", release=0.15), 15) * 1.5, tone(180, 0.2, "square", release=0.15) * 0.3)
SOUNDS["kitchen/redo"] = lambda: reverbish(mix(tone(523, 0.5, "tri", release=0.45), tone(1240, 0.5, "sine", release=0.45) * 0.5, tone(1870, 0.5, "sine", release=0.45) * 0.3))
SOUNDS["kitchen/drumroll"] = lambda: seq(*[noise(0.03, release=0.025) * (0.4 + i / 60) for i in range(40)], gap=0.012)
SOUNDS["kitchen/star"] = lambda: tone(note("C6"), 0.18, "sine", release=0.15)
SOUNDS["kitchen/served"] = lambda: mix(seq(tone(3000, 0.35, "sine", release=0.33), tone(3000, 0.5, "sine", release=0.48)), at(lowpass(noise(1.4, "pink", release=1.0, attack=0.2), 6) * 0.8, 0.5, 2.0))
SOUNDS["kitchen/safety"] = lambda: seq(tone(note("G5"), 0.18, "sine"), tone(note("C6"), 0.18, "sine"), tone(note("E6"), 0.45, "sine", release=0.4))
SOUNDS["kitchen/refused"] = lambda: seq(tone(note("G3"), 0.3, "saw", vibrato=0.01), tone(note("F#3"), 0.3, "saw", vibrato=0.01), tone(note("F3"), 0.8, "saw", release=0.6, vibrato=0.02)) * 0.7

# Quiz
SOUNDS["quiz/go_live"] = lambda: mix(lowpass(noise(0.1, "brown", release=0.08), 8) * 1.5, at(sweep(120, 480, 1.0, release=0.4) * 0.5, 0.1, 1.2))
SOUNDS["quiz/round_start"] = lambda: reverbish(mix(seq(arp(["G4", "C5", "E5"], 0.1, "saw"), chord(["C5", "E5", "G5"], 0.6, "saw", 0.5)), at(lowpass(noise(0.8, "pink", release=0.6, attack=0.2), 6) * 0.5, 0.3, 1.2)))
SOUNDS["quiz/question"] = lambda: seq(sweep(300, 1600, 0.15), tone(1600, 0.1, "sine", release=0.08))
SOUNDS["quiz/tick"] = lambda: tone(1800, 0.03, "square", release=0.02) * 0.5
SOUNDS["quiz/tick_last"] = lambda: tone(2400, 0.05, "square", release=0.04) * 0.6
SOUNDS["quiz/lock"] = lambda: mix(lowpass(noise(0.06, release=0.05), 4) * 1.4, tone(240, 0.08, "square", release=0.06) * 0.4)
SOUNDS["quiz/roll"] = lambda: mix(sweep(200, 900, 0.5, release=0.1) * 0.4, lowpass(noise(0.5, "pink", release=0.2, attack=0.1), 3) * 0.5)
SOUNDS["quiz/time_up"] = lambda: tone(note("A3"), 0.6, "saw", release=0.4) * 0.6
SOUNDS["quiz/reveal_rookie"] = lambda: seq(tone(note("E5"), 0.08, "square"), tone(note("G5"), 0.12, "square")) * 0.5
SOUNDS["quiz/reveal_professor"] = lambda: tone(note("C4"), 0.3, "sine", release=0.25)
SOUNDS["quiz/reveal_joker"] = lambda: seq(sweep(400, 1600, 0.2, release=0.05), sweep(1600, 500, 0.25, release=0.1)) * 0.6
SOUNDS["quiz/correct"] = lambda: reverbish(mix(seq(tone(note("C6"), 0.1), tone(note("E6"), 0.1), tone(note("G6"), 0.35, release=0.3)), at(lowpass(noise(0.9, "pink", release=0.7, attack=0.2), 6) * 0.5, 0.3, 1.3)))
SOUNDS["quiz/wrong"] = lambda: seq(tone(note("C4"), 0.15, "tri"), tone(note("G#3"), 0.3, "tri", release=0.25))
SOUNDS["quiz/final"] = lambda: seq(SOUNDS["kitchen/drumroll"](), tone(note("C5"), 0.05), lowpass(noise(0.6, release=0.55), 2) * 0.8)
SOUNDS["quiz/champion"] = lambda: reverbish(seq(arp(["C5", "E5", "G5", "C6", "E6", "G6"], 0.09, "saw"), chord(["C5", "E5", "G5", "C6"], 1.4, "saw", 1.0)))
SOUNDS["quiz/wrap"] = lambda: mix(lowpass(noise(0.05, release=0.04), 2) * 2.0, at(lowpass(noise(1.5, "pink", release=1.1, attack=0.25), 6) * 0.7, 0.15, 1.8))


def city(beat, bars):
    melody = ["C5", "E5", "G5", "E5", "F5", "A5", "G5", "E5", "D5", "F5", "E5", "C5", "D5", "G4", "C5", "C5"]
    roots = ["C3", "F3", "G3", "C3"]
    for b in range(bars):
        yield b * 4 * beat, chord([roots[b % 4], "E4" if roots[b % 4] == "C3" else "A4", "G4"], 4 * beat, "tri", 0.4) * 0.5
        for i in range(4):
            yield (b * 4 + i) * beat, tone(note(melody[(b * 4 + i) % 16]), beat * 0.9, "sine", release=0.2) * 0.35
            yield (b * 4 + i + 0.5) * beat, noise(0.03, release=0.02) * 0.15


def mansion(beat, bars):
    bass = ["D2", "D2", "A#1", "A1"]
    for b in range(bars):
        yield b * 4 * beat, tone(note(bass[b % 4]), 4 * beat, "sine", attack=0.3, release=1.0) * 0.6
        for i, n in enumerate(["D4", "F4", "A4", "C#5"]):
            yield (b * 4 + i) * beat, tone(note(n), beat * 1.4, "tri", release=0.8) * 0.18
        yield (b * 4 + 1) * beat, tone(2000, 0.02, "square", release=0.015) * 0.15
        yield (b * 4 + 3) * beat, tone(1800, 0.02, "square", release=0.015) * 0.15


def kitchen_music(beat, bars):
    walk = ["C3", "E3", "G3", "A3", "F3", "A3", "C4", "D4", "G3", "B3", "D4", "F4", "C3", "G3", "E3", "C3"]
    for b in range(bars):
        for i in range(4):
            yield (b * 4 + i) * beat, tone(note(walk[(b * 4 + i) % 16]), beat * 0.8, "tri", release=0.15) * 0.45
            yield (b * 4 + i) * beat, noise(0.04, release=0.03) * 0.12
            yield (b * 4 + i + 0.66) * beat, noise(0.03, release=0.02) * 0.08
        yield (b * 4 + 1) * beat, chord(["E4", "G4", "B4"], beat * 0.5, "square", 0.1) * 0.25
        yield (b * 4 + 3) * beat, chord(["F4", "A4", "C5"], beat * 0.5, "square", 0.1) * 0.25


def show(beat, bars):
    riff = ["C5", "C5", "G4", "A#4", "C5", "D#5", "D5", "C5"]
    for b in range(bars):
        yield b * 4 * beat, chord(["C3", "G3"], 4 * beat, "saw", 0.3) * 0.35
        for i in range(8):
            yield (b * 4 + i * 0.5) * beat, tone(note(riff[i]), beat * 0.4, "square", release=0.05) * 0.18
        for i in range(4):
            yield (b * 4 + i) * beat, lowpass(noise(0.08, "brown", release=0.06), 6) * (0.9 if i % 2 == 0 else 0.0)
            yield (b * 4 + i + 0.5) * beat, noise(0.03, release=0.02) * 0.12


MUSIC = {"music/city_loop": (city, 8, 108), "music/mansion_loop": (mansion, 8, 64),
         "music/kitchen_loop": (kitchen_music, 8, 120), "music/show_theme": (show, 8, 126)}


def normalise(x, peak=0.85):
    x = np.nan_to_num(x)
    m = np.max(np.abs(x)) or 1.0
    return x / m * peak


def write(name, data):
    data = normalise(data)
    target = OUT / f"{name}.ogg"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        with wave.open(tmp.name, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(RATE)
            wav.writeframes((data * 32767).astype("<i2").tobytes())
        bitrate = "64k" if name.startswith("music") else "48k"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name, "-c:a", "libopus", "-b:a", bitrate, str(target)], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name, "-c:a", "aac", "-b:a", bitrate, str(OUT / f"{name}.m4a")], check=True)
        Path(tmp.name).unlink()


def main():
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is needed to encode the sounds.")
    for name, make in SOUNDS.items():
        write(name, make())
    for name, (pattern, bars, bpm) in MUSIC.items():
        write(name, loop_music(pattern, bars, bpm))
    print(f"Wrote {len(SOUNDS) + len(MUSIC)} sounds to {OUT}")


if __name__ == "__main__":
    main()
