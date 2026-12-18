#!/usr/bin/env python3
"""Generate the original Arcanum sound effects.

Every sound in this file is synthesized from scratch with physical
modeling style DSP: moving filtered noise for whoosh and flame,
inharmonic bell partials for glass and arcane chimes, formant
filtered harmonic voices for choir and goblin sounds, resonant
modes for bone and wood, impulse crackle for fire and paper, and
brown noise rumble for thunder. No samples are used anywhere.

Output: mono 16 bit WAV files at 32000 Hz in assets/audio, peak
normalized to about -3 dBFS, trimmed and faded to avoid clicks.
Generation is deterministic: each sound uses a fixed seed derived
from BASE_SEED, so rerunning this script reproduces the same files.

Requires: Python 3.9+, numpy, scipy.
Usage:    python3 tools/generate_audio.py
"""

import math
import os
import wave

import numpy as np
from scipy.signal import fftconvolve, lfilter

SR = 32000
BASE_SEED = 20261218
TARGET_PEAK_DB = -3.0


# ----------------------------------------------------------------------
# Small DSP helpers
# ----------------------------------------------------------------------

def rng_for(index):
    """Deterministic random generator for one sound."""
    return np.random.default_rng(BASE_SEED + index * 7919)


def seconds(duration):
    return int(round(duration * SR))


def time_axis(n):
    return np.arange(n, dtype=np.float64) / SR


def white_noise(rng, n):
    return rng.standard_normal(n)


def colored_noise(rng, n, exponent):
    """Noise with a 1/f^exponent spectrum, made in the frequency domain."""
    spectrum = np.fft.rfft(rng.standard_normal(n))
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    freqs[0] = freqs[1]
    spectrum *= (freqs / 1000.0) ** (-exponent / 2.0)
    out = np.fft.irfft(spectrum, n=n)
    rms = np.sqrt(np.mean(out ** 2)) or 1.0
    return out * (0.35 / rms)


def _biquad(kind, freq, q, gain_db=0.0):
    """RBJ biquad coefficients for lowpass, highpass, bandpass, peaking."""
    freq = float(np.clip(freq, 20.0, SR * 0.49))
    w0 = 2.0 * math.pi * freq / SR
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)
    if kind == "lowpass":
        b = np.array([(1 - cos_w0) / 2, 1 - cos_w0, (1 - cos_w0) / 2])
        a = np.array([1 + alpha, -2 * cos_w0, 1 - alpha])
    elif kind == "highpass":
        b = np.array([(1 + cos_w0) / 2, -(1 + cos_w0), (1 + cos_w0) / 2])
        a = np.array([1 + alpha, -2 * cos_w0, 1 - alpha])
    elif kind == "bandpass":
        # Constant 0 dB peak gain version, good for moving whoosh.
        b = np.array([alpha, 0.0, -alpha])
        a = np.array([1 + alpha, -2 * cos_w0, 1 - alpha])
    elif kind == "peaking":
        amp = 10.0 ** (gain_db / 40.0)
        b = np.array([1 + alpha * amp, -2 * cos_w0, 1 - alpha * amp])
        a = np.array([1 + alpha / amp, -2 * cos_w0, 1 - alpha / amp])
    else:
        raise ValueError(kind)
    return b / a[0], a / a[0]


def filt(x, kind, freq, q=0.707, gain_db=0.0):
    """Filter x. freq may be a scalar or a per sample trajectory.

    A trajectory is applied in short blocks with carried filter
    state, which gives smooth sweeps without zipper noise.
    """
    x = np.asarray(x, dtype=np.float64)
    if np.isscalar(freq):
        b, a = _biquad(kind, freq, q, gain_db)
        return lfilter(b, a, x)
    freq = np.asarray(freq, dtype=np.float64)
    out = np.empty_like(x)
    block = 128
    state = np.zeros(2)
    for start in range(0, len(x), block):
        stop = min(start + block, len(x))
        center = freq[(start + stop) // 2]
        b, a = _biquad(kind, center, q, gain_db)
        out[start:stop], state = lfilter(b, a, x[start:stop], zi=state)
    return out


def sweep(n, start, end, curve=1.0):
    """Smooth exponential frequency or value trajectory."""
    t = np.linspace(0.0, 1.0, n) ** curve
    return start * (end / start) ** t


def attack_decay(n, attack, tau):
    """Fast raised cosine attack into an exponential decay."""
    t = time_axis(n)
    env = np.exp(-t / tau)
    a = max(1, seconds(attack))
    env[:a] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, a))
    return env


def swell(n, rise=1.6, fall=1.6):
    """Asymmetric smooth swell that starts and ends at zero."""
    t = np.linspace(0.0, 1.0, n)
    env = (t ** rise) * ((1.0 - t) ** fall)
    peak = np.max(env) or 1.0
    return env / peak


def place(canvas, layer, start_sec=0.0):
    """Add layer into canvas at start_sec, clipping at the edges."""
    start = seconds(start_sec)
    stop = min(len(canvas), start + len(layer))
    if stop > start:
        canvas[start:stop] += layer[: stop - start]
    return canvas


def tone(freq, duration, amp=1.0):
    """Sine tone. freq may be a scalar or a per sample trajectory."""
    n = seconds(duration)
    if np.isscalar(freq):
        phase = 2.0 * math.pi * freq * time_axis(n)
    else:
        phase = 2.0 * math.pi * np.cumsum(freq) / SR
    return amp * np.sin(phase)


def bell(freq, duration, amp=1.0, brightness=1.0):
    """Inharmonic bell and glass partials with separate decays."""
    n = seconds(duration)
    t = time_axis(n)
    partials = [
        (1.00, 1.00, 1.00),
        (2.02, 0.55, 0.70),
        (2.74, 0.38, 0.50),
        (3.76, 0.24, 0.34),
        (5.40, 0.12, 0.20),
        (7.90, 0.05, 0.10),
    ]
    out = np.zeros(n)
    for ratio, level, decay_scale in partials:
        if freq * ratio > SR * 0.45:
            continue
        tau = duration * 0.32 * decay_scale
        out += level * (brightness ** (ratio - 1.0)) * np.sin(
            2.0 * math.pi * freq * ratio * t
        ) * np.exp(-t / tau)
    return amp * out


def thump(freq_start, freq_end, duration, amp=1.0):
    """Pitch dropping sine body, the weight under impacts."""
    n = seconds(duration)
    freq = sweep(n, freq_start, freq_end, curve=0.55)
    env = attack_decay(n, 0.004, duration * 0.30)
    return amp * tone(freq, duration) * env


def crackle(rng, duration, density, freq=1800.0, q=0.8, amp=1.0):
    """Random impulse pops through a resonant band, for fire and paper.

    density is impulses per second, either a scalar or a trajectory.
    """
    n = seconds(duration)
    if np.isscalar(density):
        probability = np.full(n, density / SR)
    else:
        probability = np.asarray(density, dtype=np.float64) / SR
    hits = rng.random(n) < probability
    impulses = np.zeros(n)
    count = int(np.sum(hits))
    if count:
        impulses[hits] = rng.exponential(1.0, count)
    pops = filt(impulses, "bandpass", freq, q=q)
    return amp * pops


def resonant_modes(freqs, duration, amp=1.0, decay=0.05):
    """Short decaying sine modes, for bone, wood and stone contacts."""
    n = seconds(duration)
    t = time_axis(n)
    out = np.zeros(n)
    for i, freq in enumerate(freqs):
        level = 1.0 / (1.0 + i * 0.7)
        out += level * np.sin(2.0 * math.pi * freq * t) * np.exp(
            -t / (decay / (1.0 + i * 0.45))
        )
    return amp * out


def voice(rng, f0_start, f0_end, duration, formants, amp=1.0,
          vibrato_hz=5.0, vibrato_depth=0.006, breath=0.12, rolloff=1.45):
    """Formant filtered harmonic voice, choir like and organic.

    formants is a list of (frequency, gain_db, q) vowel resonances.
    The source rolls off like a real voice, so nothing sounds like
    a raw oscillator or a retro square wave.
    """
    n = seconds(duration)
    t = time_axis(n)
    f0 = sweep(n, f0_start, f0_end, curve=0.8)
    f0 = f0 * (1.0 + vibrato_depth * np.sin(2.0 * math.pi * vibrato_hz * t))
    phase = 2.0 * math.pi * np.cumsum(f0) / SR
    source = np.zeros(n)
    for harmonic in range(1, 28):
        source += np.sin(phase * harmonic) / (harmonic ** rolloff)
    out = 0.55 * filt(source, "lowpass", 4200.0)
    for freq, gain_db, q in formants:
        weight = 0.30 * (10.0 ** (gain_db / 20.0) - 1.0)
        out = out + weight * filt(source, "bandpass", freq, q=q)
    if breath > 0:
        air = filt(white_noise(rng, n), "bandpass", formants[0][0] * 1.8, q=0.9)
        out = out + breath * air
    return amp * out


def space(rng, x, decay=0.9, wet=0.25, damp_hz=2600.0):
    """Small synthetic stone hall: decaying damped noise impulse."""
    n = seconds(decay)
    t = time_axis(n)
    impulse = white_noise(rng, n) * np.exp(-t / (decay * 0.28))
    spectrum = np.fft.rfft(impulse)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    spectrum *= np.exp(-freqs / damp_hz)
    impulse = np.fft.irfft(spectrum, n=n)
    impulse /= (np.sqrt(np.sum(impulse ** 2)) or 1.0)
    tail = fftconvolve(x, impulse)[: len(x)]
    return x + wet * tail


def soft_saturate(x, drive=1.4):
    """Gentle tanh glue so layered bodies feel like one object."""
    return np.tanh(drive * x) / math.tanh(drive)


# ----------------------------------------------------------------------
# The sounds
# ----------------------------------------------------------------------

def bolt_cast(rng):
    """Arcane bolt: rising air, two glass notes, a low magical body."""
    dur = 0.55
    n = seconds(dur)
    out = np.zeros(n)
    whoosh = filt(white_noise(rng, n), "bandpass",
                  sweep(n, 550.0, 3000.0, curve=1.3), q=1.1)
    out += 1.0 * whoosh * swell(n, rise=1.15, fall=1.1)
    place(out, bell(1567.98, 0.32, amp=0.20), 0.04)
    place(out, bell(2093.0, 0.28, amp=0.15), 0.15)
    body = tone(sweep(n, 92.0, 147.0, curve=1.2), dur, amp=0.30)
    out += body * swell(n, rise=2.0, fall=1.4)
    out += crackle(rng, dur, swell(n, 1.5, 1.5) * 90.0,
                   freq=5200.0, q=2.2, amp=0.10)
    return out


def fireball_cast(rng):
    """Ignition whoomp: flame roar opening up, growing crackle."""
    dur = 0.85
    n = seconds(dur)
    out = np.zeros(n)
    roar = filt(colored_noise(rng, n, 1.0), "lowpass",
                sweep(n, 260.0, 1900.0, curve=1.5))
    roar = filt(roar, "bandpass", sweep(n, 320.0, 760.0), q=0.55)
    out += 1.7 * roar * swell(n, rise=1.15, fall=0.9)
    flame = filt(white_noise(rng, n), "bandpass",
                 sweep(n, 900.0, 2100.0), q=0.7)
    out += 0.34 * flame * swell(n, rise=2.2, fall=1.0)
    density = 40.0 + 320.0 * np.linspace(0.0, 1.0, n) ** 1.6
    out += crackle(rng, dur, density, freq=2100.0, q=0.7, amp=0.42)
    place(out, thump(84.0, 52.0, 0.45, amp=0.30), 0.02)
    ignition = 500.0 * np.exp(-time_axis(n) / 0.07)
    out += crackle(rng, dur, ignition, freq=2600.0, q=0.8, amp=0.35)
    return soft_saturate(out, drive=1.25)


def fireball_impact(rng):
    """Fire burst: deep thump, opening blast, ember hiss tail."""
    dur = 0.90
    n = seconds(dur)
    out = np.zeros(n)
    blast = filt(colored_noise(rng, n, 1.1), "lowpass",
                 sweep(n, 2800.0, 240.0, curve=0.6))
    out += 2.3 * blast * attack_decay(n, 0.003, 0.30)
    place(out, thump(128.0, 40.0, 0.5, amp=0.52))
    place(out, resonant_modes([92.0, 187.0, 311.0], 0.5, amp=0.20, decay=0.16), 0.0)
    density = 420.0 * np.exp(-time_axis(n) / 0.16) + 26.0
    out += crackle(rng, dur, density, freq=1900.0, q=0.7, amp=0.58)
    hiss = filt(white_noise(rng, n), "highpass", 3800.0)
    out += 0.13 * hiss * attack_decay(n, 0.01, 0.30)
    mid = filt(white_noise(rng, n), "bandpass", 720.0, q=0.55)
    out += 0.50 * mid * attack_decay(n, 0.003, 0.22)
    return soft_saturate(out, drive=1.55)


def spear_cast(rng):
    """Lightning spear charge: narrowing electric air, arc pops."""
    dur = 0.70
    n = seconds(dur)
    out = np.zeros(n)
    charge = filt(white_noise(rng, n), "bandpass",
                  sweep(n, 1100.0, 5200.0, curve=1.4), q=2.4)
    out += 0.95 * charge * swell(n, rise=1.25, fall=0.8)
    density = 30.0 + 260.0 * np.linspace(0.0, 1.0, n) ** 2.0
    arcs = crackle(rng, dur, density, freq=4600.0, q=1.6, amp=0.55)
    out += filt(arcs, "highpass", 1600.0)
    hum = tone(120.0, dur, amp=0.10) + tone(240.0, dur, amp=0.04)
    out += hum * swell(n, rise=2.4, fall=1.2)
    place(out, bell(2637.02, 0.30, amp=0.13, brightness=1.1), 0.30)
    release = filt(white_noise(rng, n), "bandpass",
                   sweep(n, 3400.0, 900.0, curve=2.2), q=1.2)
    place(out, 0.5 * release * attack_decay(n, 0.004, 0.09), 0.52)
    return out


def spear_thunder(rng):
    """Thunder strike: sharp crack, then rolling brown rumble."""
    dur = 1.60
    n = seconds(dur)
    out = np.zeros(n)
    crack = filt(white_noise(rng, n), "highpass", 1400.0)
    out += 0.8 * crack * attack_decay(n, 0.001, 0.05)
    clap = filt(colored_noise(rng, n, 0.8), "bandpass", 420.0, q=0.6)
    out += 1.6 * clap * attack_decay(n, 0.002, 0.18)
    mid = filt(white_noise(rng, n), "bandpass", 850.0, q=0.55)
    out += 0.55 * mid * attack_decay(n, 0.002, 0.28)
    rumble = filt(filt(colored_noise(rng, n, 2.0), "lowpass", 150.0),
                  "highpass", 36.0)
    rolling = (0.55 + 0.45 * np.sin(2.0 * math.pi * 1.7 * time_axis(n) + 0.6))
    out += 1.45 * rumble * rolling * attack_decay(n, 0.01, 0.95)
    for delay, level in [(0.34, 0.70), (0.68, 0.48), (1.02, 0.30)]:
        echo = filt(colored_noise(rng, n, 1.2), "bandpass", 380.0, q=0.6)
        place(out, level * echo * attack_decay(n, 0.02, 0.42), delay)
    place(out, thump(96.0, 34.0, 0.9, amp=0.42))
    return soft_saturate(out, drive=1.5)


def circle_cast(rng):
    """Magic circle: soft choir chord, bell ring, slow shimmer."""
    dur = 1.40
    n = seconds(dur)
    out = np.zeros(n)
    formants = [(730.0, 9.0, 1.1), (1090.0, 6.0, 1.4), (2440.0, 3.0, 2.0)]
    env = swell(n, rise=1.9, fall=1.5)
    for f0, level in [(220.0, 0.42), (329.63, 0.30), (440.0, 0.24)]:
        out += level * voice(rng, f0, f0 * 1.005, dur, formants,
                             breath=0.05) * env
    out += tone(110.0, dur, amp=0.22) * env
    place(out, bell(880.0, 0.9, amp=0.12), 0.12)
    place(out, bell(1318.51, 0.75, amp=0.08), 0.36)
    shimmer = filt(white_noise(rng, n), "bandpass",
                   sweep(n, 2600.0, 4200.0), q=3.0)
    out += 0.10 * shimmer * env
    return space(rng, out, decay=1.1, wet=0.30, damp_hz=3000.0)


def meteor_fall(rng):
    """Falling meteor: descending fire whoosh, growing rumble."""
    dur = 1.20
    n = seconds(dur)
    out = np.zeros(n)
    whoosh = filt(white_noise(rng, n), "bandpass",
                  sweep(n, 2500.0, 520.0, curve=1.15), q=0.9)
    grow = np.linspace(0.12, 1.0, n) ** 1.5
    out += 1.05 * whoosh * grow
    flame = filt(colored_noise(rng, n, 1.0), "lowpass",
                 sweep(n, 500.0, 1500.0))
    out += 0.55 * flame * grow
    density = 30.0 + 300.0 * np.linspace(0.0, 1.0, n) ** 1.8
    out += crackle(rng, dur, density, freq=2000.0, q=0.7, amp=0.34)
    rumble = filt(colored_noise(rng, n, 1.9), "lowpass", 130.0)
    out += 0.65 * rumble * (np.linspace(0.0, 1.0, n) ** 2.2)
    out = soft_saturate(out, drive=1.2)
    taper = seconds(0.03)
    out[-taper:] *= np.linspace(1.0, 0.72, taper)
    return out


def meteor_impact(rng):
    """Meteor strike: huge body, debris, stone modes, thunder tail."""
    dur = 1.80
    n = seconds(dur)
    out = np.zeros(n)
    blast = filt(colored_noise(rng, n, 1.2), "lowpass",
                 sweep(n, 3200.0, 180.0, curve=0.55))
    out += 1.9 * blast * attack_decay(n, 0.003, 0.42)
    place(out, thump(92.0, 29.0, 1.1, amp=0.62))
    place(out, resonant_modes([58.0, 117.0, 203.0, 349.0], 1.1,
                              amp=0.28, decay=0.42), 0.0)
    density = 520.0 * np.exp(-time_axis(n) / 0.22) + 34.0
    out += crackle(rng, dur, density, freq=1250.0, q=0.65, amp=0.52)
    for delay, level, freq in [(0.16, 0.30, 240.0), (0.38, 0.20, 170.0),
                               (0.72, 0.12, 120.0)]:
        knock = resonant_modes([freq, freq * 1.83, freq * 2.91], 0.4,
                               amp=level, decay=0.11)
        place(out, knock, delay)
    rumble = filt(filt(colored_noise(rng, n, 2.0), "lowpass", 120.0),
                  "highpass", 34.0)
    out += 0.70 * rumble * attack_decay(n, 0.02, 0.90)
    mid = filt(white_noise(rng, n), "bandpass", 640.0, q=0.5)
    out += 0.62 * mid * attack_decay(n, 0.003, 0.38)
    out = soft_saturate(out, drive=1.6)
    return space(rng, out, decay=1.3, wet=0.20, damp_hz=1600.0)


def soul_nova(rng):
    """Soul nova: choir swell and release, bell, breath of souls."""
    dur = 1.60
    n = seconds(dur)
    out = np.zeros(n)
    formants = [(660.0, 9.0, 1.1), (1040.0, 6.0, 1.4), (2380.0, 3.0, 2.0)]
    env = swell(n, rise=2.1, fall=1.35)
    chord = [(174.61, 0.40), (261.63, 0.30), (311.13, 0.24), (349.23, 0.20)]
    for f0, level in chord:
        out += level * voice(rng, f0 * 0.985, f0, dur, formants,
                             vibrato_hz=4.6, breath=0.07) * env
    breath = filt(white_noise(rng, n), "bandpass",
                  sweep(n, 700.0, 1900.0, curve=1.3), q=0.8)
    out += 0.22 * breath * env
    place(out, bell(698.46, 1.25, amp=0.22), 0.42)
    place(out, bell(1046.5, 1.0, amp=0.14), 0.58)
    place(out, thump(72.0, 44.0, 0.8, amp=0.26), 0.38)
    return space(rng, out, decay=1.25, wet=0.32, damp_hz=2800.0)


def footstep_bone(rng):
    """Skeleton step: bone clack, cloth swish, soft ground contact."""
    dur = 0.28
    n = seconds(dur)
    out = np.zeros(n)
    place(out, resonant_modes([1740.0, 2590.0, 3470.0, 4810.0], 0.12,
                              amp=0.55, decay=0.028), 0.0)
    place(out, resonant_modes([1980.0, 2870.0, 3900.0], 0.10,
                              amp=0.30, decay=0.022), 0.075)
    click = filt(white_noise(rng, n), "highpass", 2400.0)
    out += 0.35 * click * attack_decay(n, 0.001, 0.012)
    cloth = filt(white_noise(rng, n), "bandpass",
                 sweep(n, 650.0, 1150.0), q=0.8)
    out += 0.20 * cloth * swell(n, rise=1.4, fall=1.8)
    place(out, thump(105.0, 62.0, 0.16, amp=0.38))
    return out


def goblin_hit(rng):
    """Goblin grunt: short formant voice, breath and body knock."""
    dur = 0.35
    n = seconds(dur)
    out = np.zeros(n)
    formants = [(610.0, 10.0, 1.2), (1180.0, 6.0, 1.5), (2500.0, 2.0, 2.2)]
    grunt = voice(rng, 224.0, 152.0, dur, formants,
                  vibrato_hz=9.0, vibrato_depth=0.02, breath=0.45, rolloff=2.1)
    out += 0.85 * grunt * attack_decay(n, 0.012, 0.11)
    place(out, thump(150.0, 78.0, 0.22, amp=0.42))
    knock = resonant_modes([330.0, 612.0, 940.0], 0.16, amp=0.20, decay=0.05)
    place(out, knock, 0.01)
    return soft_saturate(out, drive=1.25)


def goblin_death(rng):
    """Goblin death: falling voice, long exhale, body flop."""
    dur = 0.90
    n = seconds(dur)
    out = np.zeros(n)
    formants = [(580.0, 10.0, 1.2), (1050.0, 6.0, 1.5), (2300.0, 2.0, 2.2)]
    cry = voice(rng, 262.0, 82.0, 0.62, formants,
                vibrato_hz=7.0, vibrato_depth=0.03, breath=0.48, rolloff=2.0)
    place(out, 0.85 * cry * attack_decay(len(cry), 0.02, 0.30), 0.0)
    exhale = filt(white_noise(rng, n), "bandpass",
                  sweep(n, 1500.0, 520.0), q=0.75)
    place(out, 0.30 * exhale * swell(n, rise=1.2, fall=1.7), 0.08)
    place(out, thump(118.0, 48.0, 0.4, amp=0.55), 0.46)
    cloth = filt(white_noise(rng, n), "lowpass", 850.0)
    place(out, 0.34 * cloth * attack_decay(n, 0.008, 0.14), 0.46)
    place(out, resonant_modes([210.0, 398.0, 655.0], 0.3,
                              amp=0.22, decay=0.09), 0.47)
    return soft_saturate(out, drive=1.2)


def ui_page(rng):
    """Parchment page: granular paper noise with a soft sweep."""
    dur = 0.45
    n = seconds(dur)
    out = np.zeros(n)
    paper = filt(white_noise(rng, n), "bandpass",
                 sweep(n, 950.0, 2300.0, curve=0.8), q=0.65)
    out += 0.75 * paper * swell(n, rise=1.5, fall=1.3)
    density = 90.0 + 520.0 * swell(n, rise=1.6, fall=1.4)
    out += crackle(rng, dur, density, freq=3200.0, q=1.1, amp=0.30)
    low = filt(white_noise(rng, n), "lowpass", 520.0)
    out += 0.16 * low * swell(n, rise=1.8, fall=1.6)
    return out


def ui_select(rng):
    """Selection chime: wood tick into a warm glass bell."""
    dur = 0.50
    n = seconds(dur)
    out = np.zeros(n)
    place(out, resonant_modes([920.0, 1710.0, 2680.0], 0.10,
                              amp=0.30, decay=0.030), 0.0)
    place(out, bell(1760.0, 0.36, amp=0.50, brightness=0.75), 0.012)
    place(out, bell(2637.02, 0.28, amp=0.17, brightness=0.7), 0.07)
    return out


SOUNDS = [
    ("bolt_cast.wav", bolt_cast),
    ("fireball_cast.wav", fireball_cast),
    ("fireball_impact.wav", fireball_impact),
    ("spear_cast.wav", spear_cast),
    ("spear_thunder.wav", spear_thunder),
    ("circle_cast.wav", circle_cast),
    ("meteor_fall.wav", meteor_fall),
    ("meteor_impact.wav", meteor_impact),
    ("soul_nova.wav", soul_nova),
    ("footstep_bone.wav", footstep_bone),
    ("goblin_hit.wav", goblin_hit),
    ("goblin_death.wav", goblin_death),
    ("ui_page.wav", ui_page),
    ("ui_select.wav", ui_select),
]


# ----------------------------------------------------------------------
# Finishing and writing
# ----------------------------------------------------------------------

def finish(x, rng):
    """DC block, trim silence, anti click fades, peak normalize."""
    x = filt(x, "highpass", 28.0, q=0.707)
    x = filt(x, "lowpass", 12500.0, q=0.707)
    level = np.abs(x)
    peak = np.max(level) or 1.0
    above = np.where(level > peak * 10.0 ** (-60.0 / 20.0))[0]
    if len(above):
        pad = seconds(0.005)
        start = max(0, above[0] - pad)
        stop = min(len(x), above[-1] + pad)
        x = x[start:stop]
    fade_in = min(seconds(0.003), len(x) // 4)
    fade_out = min(seconds(0.008), len(x) // 4)
    if fade_in > 1:
        x[:fade_in] *= 0.5 - 0.5 * np.cos(
            np.linspace(0.0, math.pi, fade_in))
    if fade_out > 1:
        x[-fade_out:] *= 0.5 + 0.5 * np.cos(
            np.linspace(0.0, math.pi, fade_out))
    peak = np.max(np.abs(x)) or 1.0
    target = 10.0 ** (TARGET_PEAK_DB / 20.0)
    x = x * (target / peak)
    # True peak guard: 4x FFT oversampling catches intersample
    # overshoot from deep rumble, then only ever turns level down.
    spectrum = np.fft.rfft(x)
    padded = np.zeros(len(spectrum) * 4, dtype=complex)
    padded[: len(spectrum)] = spectrum
    oversampled = np.fft.irfft(padded, n=len(x) * 4) * 4.0
    true_peak = np.max(np.abs(oversampled)) or 1.0
    true_peak_limit = 10.0 ** (-2.5 / 20.0)
    if true_peak > true_peak_limit:
        x = x * (true_peak_limit / true_peak)
    # TPDF dither at 16 bit depth, deterministic through rng.
    dither = (rng.random(len(x)) - rng.random(len(x))) / 32768.0
    quantized = np.clip(np.round((x + dither) * 32767.0), -32768, 32767)
    return quantized.astype(np.int16)


def write_wav(path, samples):
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(samples.tobytes())


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.normpath(os.path.join(script_dir, "..", "assets", "audio"))
    os.makedirs(out_dir, exist_ok=True)
    total = 0
    for index, (name, builder) in enumerate(SOUNDS):
        rng = rng_for(index)
        samples = finish(builder(rng), rng)
        path = os.path.join(out_dir, name)
        write_wav(path, samples)
        size = os.path.getsize(path)
        total += size
        print("%-22s %6.2f s  %8d bytes" % (name, len(samples) / SR, size))
    print("%-22s %6s    %8d bytes (%.2f MB)"
          % ("TOTAL", "", total, total / 1_000_000.0))


if __name__ == "__main__":
    main()
